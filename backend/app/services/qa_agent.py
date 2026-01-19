"""QA Agent 服务 - 基于 LCEL 的简化实现.

使用 LangChain 表达式语言 (LCEL) 实现简洁的组合式 Agent 逻辑:
- 管道操作符 (|) 用于链式调用
- bind_tools 实现自动工具路由
- RunnablePassthrough 用于数据流转
- 内置流式输出支持
"""

import asyncio
import re
from collections import deque
from datetime import datetime
from typing import AsyncGenerator

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.core.logger import get_cli_logger
from app.prompts.templates import (
    get_system_prompt,
    get_general_chat_prompt,
    get_response_generation_prompt,
)
from app.tools.tools import AVAILABLE_TOOLS, TOOL_NAMES


# ==================== 对话历史管理 ====================

class ConversationHistory:
    """对话历史管理."""

    def __init__(self, max_rounds: int = 10) -> None:
        self._history: deque[BaseMessage] = deque(maxlen=max_rounds * 4 )

    def add(self, message: BaseMessage) -> None:
        self._history.append(message)

    def get_messages(self) -> list[BaseMessage]:
        return list(self._history)

    def clear(self) -> None:
        self._history.clear()


# ==================== 工具调用日志 ====================

class ToolCallLogger:
    """记录工具调用事件."""

    def __init__(self) -> None:
        self._events: list[dict] = []

    def log(self, tool_name: str, tool_input: dict, result: str, duration_ms: float, error: str | None = None) -> None:
        self._events.append({
            "tool": tool_name,
            "display_name": TOOL_NAMES.get(tool_name, tool_name),
            "input": tool_input,
            "result": result,
            "error": error,
            "duration_ms": duration_ms,
            "timestamp": datetime.now().isoformat(),
        })

    def get_summary(self) -> str:
        if not self._events:
            return ""
        lines = ["\n工具调用记录："]
        for e in self._events:
            status = "成功" if not e["error"] else f"失败: {e['error']}"
            lines.append(f"  - {e['display_name']}: {status} ({e['duration_ms']:.2f}ms)")
        return "\n".join(lines)

    def get_tool_calls_display(self) -> str:
        """获取工具调用的详细显示信息."""
        if not self._events:
            return ""
        lines = ["\n调用工具："]
        for e in self._events:
            status = "成功" if not e["error"] else f"失败"
            # 显示工具名称和关键参数
            input_str = ", ".join(f"{k}={v}" for k, v in e["input"].items() if k not in ["key"])
            lines.append(f"  📌 {e['display_name']}: {input_str} - {status}")
        return "\n".join(lines)

    def clear(self) -> None:
        self._events.clear()


# ==================== QA Agent ====================

class QAAgent:
    """多任务问答助手 - 基于 LCEL 实现.

    核心流程:
    1. llm.bind_tools() → LLM 自动决定是否调用工具
    2. 检查 tool_calls → 存在则执行工具，否则直接回答
    3. 流式输出响应
    """

    def __init__(self, settings=None) -> None:
        self.settings = settings or get_settings()
        self._llm = self._create_llm()
        self._tools = AVAILABLE_TOOLS
        self._tools_map = {t.name: t for t in self._tools}
        self._history = ConversationHistory(max_rounds=self.settings.app.max_history_rounds)
        self._tool_logger = ToolCallLogger()
        self._logger = get_cli_logger()

        # 创建带工具绑定的 LLM
        self._llm_with_tools = self._llm.bind_tools(self._tools)

        # 工具决策 chain：使用工具决策 prompt + 工具绑定
        self._tool_decision_prompt = ChatPromptTemplate.from_messages([
            ("system", get_system_prompt()),  # TOOL_DECISION_SYSTEM_PROMPT
            MessagesPlaceholder(variable_name="history"),
        ])
        self._tool_decision_chain = self._tool_decision_prompt | self._llm_with_tools

        # 通用对话 chain：使用通用对话 prompt（不调用工具时）
        self._general_chat_prompt = get_general_chat_prompt()
        self._general_chain = self._general_chat_prompt | self._llm | StrOutputParser()

        # 回答生成 chain：使用回答生成 prompt（工具执行后）
        self._response_generation_prompt = get_response_generation_prompt()
        self._response_generation_chain = self._response_generation_prompt | self._llm | StrOutputParser()

    def _create_llm(self) -> ChatOpenAI:
        config = self.settings.llm.get_langchain_config()
        return ChatOpenAI(
            api_key=config["api_key"],
            base_url=config["base_url"],
            model=config["model"],
            temperature=config["temperature"],
            max_tokens=config["max_tokens"],
            streaming=True,
        )

    def _get_current_time_context(self) -> str:
        """获取当前时间上下文."""
        now = datetime.now()
        return f"\n当前时间: {now.strftime('%Y-%m-%d %H:%M:%S')} (星期{'一二三四五六日'[now.weekday()]})"

    async def _execute_tool(self, tool_name: str, tool_input: dict) -> str:
        """执行工具并记录."""
        import asyncio
        import time
        start = time.time()

        try:
            # 自动注入当前时间到工具参数中
            tool_input_with_time = {**tool_input, "current_time": datetime.now().isoformat()}

            tool = self._tools_map[tool_name]
            if hasattr(tool, "ainvoke"):
                result = await tool.ainvoke(tool_input_with_time)
            else:
                result = tool.invoke(tool_input_with_time)

            duration = (time.time() - start) * 1000
            self._tool_logger.log(tool_name, tool_input, str(result), duration)
            return str(result)

        except Exception as err:
            duration = (time.time() - start) * 1000
            self._tool_logger.log(tool_name, tool_input, "", duration, error=str(err))
            raise RuntimeError(f"工具执行失败: {err}") from err

    def _is_valid_response(self, content: str) -> bool:
        """检查响应内容是否有效.

        无效内容包括：
        - 占位符如 [Response streamed]
        - 原始工具调用格式如 <| DSML | function_calls> 或 <｜DSML｜function_calls>
        - 过短的内容
        """
        if not content or not content.strip():
            return False

        content_stripped = content.strip()
        content_lower = content_stripped.lower()

        # 检查占位符和无效模式（支持半角和全角字符）
        invalid_patterns = [
            "[response streamed]",
            "[streamed]",
            "<| dsml |",           # 半角格式
            "<｜dsml｜",            # 全角格式
            "<|function_calls|>",   # 半角格式
            "<｜function_calls｜>", # 全角格式
            "<function_calls>",    # 简化格式
            "<function_call>",
            "<invoke ",            # 工具调用标记
            "<invoke>",            # 工具调用标记
            "</invoke>",
            "<parameter ",
            "</｜DSML｜",           # 全角结束标签
            "</DSML>",
        ]

        for pattern in invalid_patterns:
            if pattern in content_lower or pattern.replace("|", "｜") in content_lower:
                return False

        # 检查是否主要由特殊标记组成（工具调用格式）
        # 计算普通文本字符的比例（中文、英文、数字、常用标点）
        text_chars = re.findall(r'[\u4e00-\u9fff\w\s.,!?;:()""""\-+]', content_stripped)
        if len(text_chars) < len(content_stripped) * 0.3:  # 普通文本少于30%
            return False

        # 检查是否过短
        if len(content_stripped) < 10:
            return False

        return True

    async def _stream_and_collect(self, async_generator) -> str:
        """收集流式输出的完整内容."""
        content_parts = []
        async for chunk in async_generator:
            if hasattr(chunk, "content"):
                content_parts.append(chunk.content)
            elif isinstance(chunk, str):
                content_parts.append(chunk)
        return "".join(content_parts)

    async def chat(self, query: str, max_retries: int = 2) -> AsyncGenerator[str, None]:
        """处理用户查询并流式输出.

        Args:
            query: 用户查询文本
            max_retries: 响应无效时的最大重试次数
        """
        if not query or not query.strip():
            yield "请输入有效的问题。"
            return

        # 每次对话开始时清空工具调用统计
        self._tool_logger.clear()

        # 添加当前时间到查询上下文中
        query_with_time = query + self._get_current_time_context()

        # 记录用户查询
        self._logger.log_user_query(query)

        # 添加用户消息
        self._history.add(HumanMessage(content=query))

        for retry_count in range(max_retries + 1):
            try:
                # 显示思考状态
                yield "\r🤔 模型思考中...   "

                # 调用工具决策 chain（包含 system prompt）
                response: AIMessage = await self._tool_decision_chain.ainvoke({"history": self._history.get_messages()})

                # 检查是否有工具调用
                if response.tool_calls:
                    # 工具调用路径
                    self._history.add(response)

                    # 清除思考状态并换行
                    yield "\n"

                    # 提前显示将要调用的工具列表
                    tool_names = [call["name"] for call in response.tool_calls]
                    tool_display_names = [TOOL_NAMES.get(name, name) for name in tool_names]
                    tool_count = len(response.tool_calls)

                    # 记录工具调用开始
                    self._logger.status_tool_call_start(tool_display_names)

                    yield f"🔧 模型决定调用以下工具: {', '.join(tool_display_names)}\n\n"

                    # 并发执行所有工具
                    async def execute_single_tool(call: dict, index: int) -> tuple:
                        """执行单个工具并返回结果."""
                        tool_name = call["name"]
                        tool_args = call["args"]
                        display_name = TOOL_NAMES.get(tool_name, tool_name)
                        call_id = call["id"]

                        # 显示当前正在执行的工具
                        args_display = ", ".join(f"{k}={v}" for k, v in tool_args.items() if k not in ["key"])
                        output_lines = [
                            f"[{index}/{tool_count}] 正在调用 {display_name}...\n",
                            f"      参数: {args_display}\n"
                        ]

                        try:
                            result = await self._execute_tool(tool_name, tool_args)
                            output_lines.append(f"      ✓ 调用成功\n\n")
                            return (call_id, result, "".join(output_lines), None)
                        except Exception as err:
                            output_lines.append(f"      ✗ 调用失败: {err}\n\n")
                            return (call_id, str(err), "".join(output_lines), err)

                    # 创建所有工具的并发任务
                    tasks = [
                        execute_single_tool(call, idx)
                        for idx, call in enumerate(response.tool_calls, 1)
                    ]

                    # 并发执行所有工具
                    results = await asyncio.gather(*tasks)

                    # 统计成功/失败数量并记录
                    success_count = sum(1 for _, _, _, err in results if err is None)
                    self._logger.status_tool_call_end(success_count, tool_count)

                    # 显示执行结果并添加到历史
                    for call_id, result, yield_output, error in results:
                        # 先显示执行状态
                        yield yield_output
                        # 添加工具消息到历史
                        self._history.add(ToolMessage(content=result, tool_call_id=call_id))

                    # 显示生成最终结果状态
                    yield f"📝 工具执行完成，正在生成最终回答...\n\n"

                    # 获取最终回答（使用回答生成 chain）
                    full_response = ""
                    async for chunk in self._response_generation_chain.astream(
                        {"history": self._history.get_messages()}
                    ):
                        full_response += chunk
                        yield chunk

                    # 验证响应内容
                    if self._is_valid_response(full_response):
                        # 记录系统响应
                        self._logger.log_system_response(full_response)
                        # 添加有效的助手回答到历史
                        self._history.add(AIMessage(content=full_response))
                        return  # 成功，退出重试循环
                    else:
                        # 响应无效，移除刚添加的工具调用记录，准备重试
                        if retry_count < max_retries:
                            # 回滚：移除最后添加的几条消息
                            for _ in range(len(response.tool_calls) + 2):  # 工具调用 + 工具结果 + AI响应
                                if self._history._history:
                                    self._history._history.pop()
                            yield "\n⚠️ 回答生成异常，正在重试...\n"
                            await asyncio.sleep(0.5)
                            continue
                        else:
                            # 重试次数用尽，记录错误并返回默认消息
                            self._logger.error(
                                f"响应生成失败，已重试 {max_retries} 次。"
                                f"用户问题: {query[:100]}{'...' if len(query) > 100 else ''}"
                            )
                            self._history.add(AIMessage(content="用户问题过于复杂无法回答"))
                            yield "\n抱歉，我遇到了一些问题，请换个方式提问。"
                            return

                else:
                    # 通用对话路径 - 显示生成状态
                    yield "\r" + " " * 30 + "\r"  # 清除"模型思考中"
                    yield "📝 生成回答中...\n"

                    # 收集完整响应并流式输出
                    full_response = ""
                    async for chunk in self._general_chain.astream(
                        {"query": query_with_time, "history": self._history.get_messages()}
                    ):
                        full_response += chunk
                        yield chunk

                    # 验证响应内容
                    if self._is_valid_response(full_response):
                        # 记录系统响应
                        self._logger.log_system_response(full_response)
                        # 添加有效的助手回答到历史
                        self._history.add(AIMessage(content=full_response))
                        return  # 成功，退出重试循环
                    else:
                        # 响应无效，准备重试
                        if retry_count < max_retries:
                            # 回滚：移除用户消息和无效响应
                            if self._history._history:
                                self._history._history.pop()
                            yield "\n⚠️ 回答生成异常，正在重试...\n"
                            await asyncio.sleep(0.5)
                            continue
                        else:
                            # 重试次数用尽，记录错误并返回默认消息
                            self._logger.error(
                                f"通用对话响应生成失败，已重试 {max_retries} 次。"
                                f"用户问题: {query[:100]}{'...' if len(query) > 100 else ''}"
                            )
                            yield "\n抱歉，我遇到了一些问题，请换个方式提问。"
                            return

            except Exception as err:
                self._logger.error(
                    f"处理请求时发生异常: {err}. "
                    f"用户问题: {query[:100]}{'...' if len(query) > 100 else ''}"
                )
                yield f"\n处理出错: {err}"
                return

    def clear_session(self) -> None:
        """清除会话历史."""
        self._history.clear()
        self._tool_logger.clear()

    def get_tool_history(self) -> str:
        """获取工具调用历史摘要."""
        return self._tool_logger.get_summary()


# ==================== 测试代码 ====================

if __name__ == "__main__":
    import asyncio

    async def test():
        agent = QAAgent()

        queries = [
            "你好",
            "查询北京天气（城市编码：110000）",
            "有什么科技新闻？",
        ]

        for q in queries:
            print(f"\n用户: {q}")
            print("助手: ", end="")
            try:
                async for chunk in agent.chat(q):
                    print(chunk, end="", flush=True)
                print()
                if agent.get_tool_history():
                    print(agent.get_tool_history())
            except Exception as e:
                print(f"错误: {e}")

    print("提示：需要配置 LLM_API_KEY")
    asyncio.run(test())
