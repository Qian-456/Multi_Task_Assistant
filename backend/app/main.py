# -*- coding: utf-8 -*-
"""主程序 CLI 入口 - 多任务问答助手.

使用方法:
    python -m app.main

命令:
    /help    - 显示帮助
    /clear   - 清除对话历史
    /history - 显示对话历史
    /tools   - 显示可用工具
    /quit    - 退出程序
"""

import asyncio
import sys
import loguru

# 注意：UTF-8 编码已在 logger.py 中自动设置
from app.core.config import settings
from app.core.logger import app_logger, log_conversation
from app.services.qa_agent import QAAgent
from app.tools.tools import AVAILABLE_TOOLS


class CLI:
    """命令行界面."""

    def __init__(self) -> None:
        """初始化 CLI."""
        self._agent = QAAgent()
        self._running = True
        self._logger = app_logger

    def _print_banner(self) -> None:
        """打印欢迎横幅."""
        print("=" * 60)
        print(" LangChain 多任务问答助手")
        print("=" * 60)
        print("我可以帮您解决以下问题：")
        print(" 1. 天气查询 (例如: '今天北京天气如何？')")
        print(" 2. 新闻搜索 (例如: '最近有什么科技新闻？')")
        print(" 3. 闲聊对话 (例如: '你好，讲个笑话吧')")
        print("-" * 60)
        print("命令: /help /clear /history /tools /quit")
        print("=" * 60)
        self._logger.info("应用启动")

    def _print_help(self) -> None:
        """显示帮助信息."""
        print("\n 帮助信息:")
        print("  /help    - 显示此帮助")
        print("  /clear   - 清除对话历史")
        print("  /history - 显示对话历史")
        print("  /tools   - 显示可用工具")
        print("  /quit    - 退出程序")
        self._logger.debug("显示帮助信息")

    def _print_tools(self) -> None:
        """显示可用工具."""
        print("\n 可用工具:")
        for tool in AVAILABLE_TOOLS:
            print(f"  - {tool.name}: {tool.description}")
        self._logger.debug(f"显示可用工具，共 {len(AVAILABLE_TOOLS)} 个")

    def _print_history(self) -> None:
        """显示对话历史."""
        from langchain_core.messages import HumanMessage

        history = self._agent._history.get_messages()
        if not history:
            print("\n 暂无对话历史")
            self._logger.debug("用户请求查看历史，但历史为空")
            return

        print("\n 对话历史:")
        for idx, msg in enumerate(history, 1):
            prefix = "用户" if isinstance(msg, HumanMessage) else "助手"
            content = msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
            print(f"  [{idx}] {prefix}: {content}")
        self._logger.debug(f"显示对话历史，共 {len(history)} 条消息，{len(history) // 2} 轮对话")

    async def _process_query(self, query: str) -> None:
        """处理用户查询.

        Args:
            query: 用户查询文本
        """
        self._logger.info(f"接收到用户查询: {query}")
        print("\n 助手: ", end="", flush=True)

        try:
            self._logger.info("助手正在思考...")

            response_parts = []
            async for chunk in self._agent.chat(query):
                print(chunk, end="", flush=True)
                response_parts.append(chunk)

            print()
            full_response = "".join(response_parts)

            # 记录对话
            log_conversation(
                session_id="cli_session",
                user_input=query,
                assistant_response=full_response,
                tools_used=self._agent.get_tool_history(clear=True)  # 获取并清空历史
            )
            self._logger.info(f"助手响应完成，长度: {len(full_response)}")

        except Exception as err:
            print(f"\n 错误: {err}")
            self._logger.error(f"处理查询失败: {err}")

    def _handle_command(self, cmd: str) -> bool:
        """处理命令.

        Args:
            cmd: 命令字符串

        Returns:
            是否继续运行（False 表示退出）
        """
        cmd = cmd.lower().strip()
        self._logger.debug(f"处理命令: {cmd}")

        if cmd in ["/quit", "/exit", "/q"]:
            self._logger.info("用户请求退出")
            return False
        elif cmd == "/help":
            self._print_help()
        elif cmd == "/clear":
            self._agent.clear_session()
            print("\n 对话历史已清除")
            self._logger.info("对话历史已清除")
        elif cmd == "/history":
            self._print_history()
        elif cmd == "/tools":
            self._print_tools()
        else:
            print(f"\n 未知命令: {cmd}（输入 /help 查看帮助）")
            self._logger.warning(f"未知命令: {cmd}")

        return True

    async def run(self) -> None:
        """运行主循环."""
        self._print_banner()
        self._logger.info("会话开始")

        while self._running:
            try:
                # 读取用户输入
                user_input = input("\n 用户: ").strip()

                if not user_input:
                    continue

                # 检查是否为命令
                if user_input.startswith("/"):
                    self._running = self._handle_command(user_input)
                else:
                    # 处理查询
                    await self._process_query(user_input)


            except KeyboardInterrupt:
                print("\n\n 再见！")
                self._logger.info("用户中断（Ctrl+C）")
                break
            except EOFError:
                print("\n\n 再见！")
                self._logger.info("输入结束（EOF）")
                break

        self._logger.info("会话结束")


async def main() -> int:
    """主入口函数.

    Returns:
        退出码（0 表示成功，1 表示失败）
    """
    try:
        # 验证配置
        settings.validate()

        # 显示配置（调试用）
        if settings.app.debug_mode:
            settings.log_startup()

        # 运行 CLI
        cli = CLI()
        await cli.run()

        return 0

    except Exception as err:
        print(f"\n 启动失败: {err}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
