# LangChain 多任务问答助手

基于 LangChain LCEL (LangChain Expression Language) 构建的智能问答助手，支持工具调用、流式输出和多轮对话记忆。

## 功能特性

- **LLM 集成**：支持 DeepSeek、OpenAI、Anthropic 等多种 LLM 提供商
- **工具调用**：天气查询（高德地图 API）、新闻搜索（Tavily API）等内置工具
- **流式输出**：实时流式响应，提升交互体验
- **对话记忆**：自动维护多轮对话历史
- **响应验证**：自动检测并处理无效响应（如占位符、工具调用格式错误）
- **智能重试**：响应异常时自动重试，提升用户体验
- **CLI 交互**：简洁的命令行界面，支持多种快捷命令
- **类型安全**：基于 Pydantic 的配置管理和参数验证
- **日志系统**：基于 loguru 的日志系统，支持自动轮转和分级存储
- **工程化**：代码规范、日志记录、错误处理完善

## 技术栈

| 组件 | 技术 |
|------|------|
| 语言 | Python 3.12+ |
| 框架 | LangChain 0.3+ |
| LLM | ChatOpenAI (兼容多种提供商) |
| 配置管理 | Pydantic Settings |
| 日志系统 | loguru |
| 异步支持 | asyncio + aiohttp |
| 代码质量 | ruff, mypy, pytest |

## 项目结构

```
backend/
├── app/
│   ├── main.py              # CLI 入口
│   ├── core/
│   │   ├── config.py        # 配置管理（Pydantic Settings）
│   │   ├── logger.py        # 日志系统（loguru）
│   │   └── city_code.py     # 城市编码管理
│   ├── services/
│   │   └── qa_agent.py      # QA Agent 核心逻辑（LCEL 实现）
│   ├── prompts/
│   │   └── templates.py     # Prompt 模板
│   └── tools/
│       └── tools.py         # 内置工具（天气、新闻）
├── logs/                    # 日志文件目录（自动创建）
├── .env                     # 环境配置（需自行创建）
├── .env.example             # 环境配置模板
├── requirements.txt         # Python 依赖
├── pyproject.toml          # 项目配置
└── README.md               # 本文档
```

## 安装步骤

### 1. 克隆项目

```bash
git clone https://github.com/Qian-456/Multi_Task_Assistant.git
cd backend
```

### 2. 创建虚拟环境

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

## 配置说明

复制 `.env.example` 为 `.env` 并配置相关参数：

```bash
cp .env.example .env
```

### 必需配置

| 参数 | 说明 | 示例 |
|------|------|------|
| `LLM_PROVIDER` | LLM 提供商 | `deepseek`, `openai`, `anthropic` |
| `LLM_API_KEY` | API 密钥 | `sk-xxxxx` |
| `LLM_BASE_URL` | API 端点 | `https://api.deepseek.com/v1` |
| `LLM_MODEL` | 模型名称 | `deepseek-chat` |

### 可选配置

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `LLM_TEMPERATURE` | 采样温度 (0.0-2.0) | `0.7` |
| `LLM_MAX_TOKENS` | 最大生成 token 数 | `2048` |
| `APP_MAX_HISTORY_ROUNDS` | 最大对话轮数 | `10` |
| `APP_LOG_LEVEL` | 日志级别 | `INFO` |
| `APP_DEBUG_MODE` | 调试模式 | `false` |

### 服务 API 配置

| 参数 | 说明 |
|------|------|
| `SERVICE_WEATHER_API_KEY` | 高德地图天气 API Key |
| `SERVICE_WEATHER_BASE_URL` | 高德地图 API 端点 |
| `SERVICE_TAVILY_API_KEY` | Tavily 搜索 API Key |
| `SERVICE_TIMEOUT` | 服务请求超时（秒） |

> **注意**：环境变量 `SERVICE_NEWS_API_KEY` 已重命名为 `SERVICE_TAVILY_API_KEY`，系统会自动兼容旧名称。

## 运行方法

```bash
python app/main.py
```

启动成功后会显示欢迎界面和使用示例：

```
============================================================
 LangChain 多任务问答助手
============================================================
我可以帮您解决以下问题：
 1. 天气查询 (例如: '今天北京天气如何？')
 2. 新闻搜索 (例如: '最近有什么科技新闻？')
 3. 闲聊对话 (例如: '你好，讲个笑话吧')
------------------------------------------------------------
命令: /help /clear /history /tools /quit
============================================================
```

## CLI 命令

| 命令 | 说明 |
|------|------|
| `/help` | 显示帮助信息 |
| `/clear` | 清除对话历史 |
| `/history` | 显示对话历史 |
| `/tools` | 显示可用工具列表 |
| `/quit` 或 `/q` | 退出程序 |

## 使用示例

### 基础对话

```
用户: 你好
助手: 🤔 模型思考中... 📝 生成回答中...
你好！👋 很高兴见到你！我是你的智能助手，可以帮你查询天气、搜索新闻，或者陪你聊聊天。有什么我可以帮你的吗？😊
```

### 天气查询

```
用户: 北京今天天气怎么样？
助手: 🤔 模型思考中...
🔧 模型决定调用以下工具: 天气查询（高德地图）

[1/1] 正在调用 天气查询（高德地图）...
      参数: city=北京, extensions=base
      ✓ 调用成功

📝 工具执行完成，正在生成最终回答...

根据查询结果，北京今天天气不错：

🌤️ **实况天气**
- 温度：22°C
- 天气：晴朗
- 湿度：45%
- 风向风力：东风 3级

今天是个好天气，适合外出活动！
```

### 新闻搜索

```
用户: 有什么科技新闻？
助手: 🤔 模型思考中...
🔧 模型决定调用以下工具: 新闻搜索（Tavily）

[1/1] 正在调用 新闻搜索（Tavily）...
      参数: query=科技, category=tech, count=5
      ✓ 调用成功

📝 工具执行完成，正在生成最终回答...

根据当前日期为您检索，找到以下 **科技** 相关的最新新闻：

**📰 今日科技热点**

1. **中国科技股迎来新热潮**：尽管经济环境脆弱，但在商业火箭、机器人、飞行汽车等领域的新进展推动下，中国科技股在2026年初表现强劲...

2. **Claude AI 引发轰动**：Anthropic 公司的 Claude Code 正席卷AI世界，其展现出的强大能力让开发者和非技术人士都感到震惊...

这些都是近两天的最新科技动态，焦点主要集中在**人工智能的竞争与发展**、**芯片供应链**以及**科技金融市场**上。
```


## 可用工具

| 工具名称 | 描述 | 参数 |
|----------|------|------|
| `search_weather` | 天气查询（高德地图 API） | city（城市名称或编码）、extensions（base/all） |
| `search_news` | 新闻搜索（Tavily API） | query（搜索关键词）、category（类别）、count（条数） |

### 常用城市

支持直接使用城市名称查询，系统会自动转换为编码：

| 北京 | 上海 | 广州 | 深圳 | 杭州 | 南京 | 武汉 | 西安 |
|------|------|------|------|------|------|------|------|
| 110000 | 310000 | 440100 | 440300 | 330100 | 320100 | 420100 | 610100 |

## 响应验证与重试

系统会自动检测并处理无效的 LLM 响应：

### 检测的无效模式

- **占位符**：`[Response streamed]`、`[streamed]`
- **原始工具调用格式**：`<| DSML | function_calls>`、`<｜DSML｜function_calls>`
- **过短内容**：少于 10 字符
- **低文本比例**：普通文本字符少于 30%

### 自动重试流程

```
首次调用 → 验证响应 → 有效 → 返回结果
                → 无效 → ⚠️ 回答生成异常，正在重试...
                          → 重试 → 有效 → 返回结果
                                 → 无效 → ⚠️ 回答生成异常，正在重试...
                                            → 重试 → 有效 → 返回结果
                                                   → 无效 → 抱歉，我遇到了一些问题，请换个方式提问。
```

最大重试次数：2 次

## 日志系统

基于 loguru 实现，支持：

- **终端输出**：只显示警告和错误，不影响用户体验
- **完整日志**：`logs/app_YYYY-MM-DD.log` - 包含所有级别的详细调用信息
- **错误日志**：`logs/error_YYYY-MM-DD.log` - 只记录错误及以上
- **自动轮转**：每天自动创建新文件
- **自动清理**：7 天后自动删除旧日志
- **自动压缩**：旧日志自动压缩为 zip

日志级别可通过 `.env` 中的 `APP_LOG_LEVEL` 配置（影响文件记录）：
- `DEBUG` - 调试信息
- `INFO` - 一般信息（默认）
- `WARNING` - 警告信息
- `ERROR` - 错误信息
- `CRITICAL` - 严重错误

> **注意**：终端默认只显示 WARNING 及以上级别的日志，保持用户界面简洁。完整日志记录到文件中。

## 开发指南

### 代码规范

```bash
# 格式化代码
ruff format .

# 代码检查
ruff check .

# 类型检查
mypy app/
```

### 运行测试

```bash
pytest tests/ -v
pytest tests/ --cov=app --cov-report=html
```

## 核心设计

### 分离的 Prompt 架构

系统使用三种不同的 System Prompt，分别针对不同的场景优化：

| Prompt | 用途 | 使用场景 |
|--------|------|---------|
| `TOOL_DECISION_SYSTEM_PROMPT` | 工具决策 | 决定是否调用工具、提取参数 |
| `GENERAL_CHAT_SYSTEM_PROMPT` | 通用对话 | 不调用工具时的直接对话 |
| `RESPONSE_GENERATION_SYSTEM_PROMPT` | 回答生成 | 工具执行后生成最终回答 |

**优势**：
- 每种 prompt 专注于自己的任务
- 工具决策 prompt 包含详细的参数提取规则
- 通用对话 prompt 更自然友好
- 回答生成 prompt 强调格式化和时间概念（"当天"、"最近"）

### LCEL 架构

```
用户输入 → [工具决策 chain] → LLM (bind_tools) → 有工具调用？
                                              ↓ 是                    ↓ 否
                                    并发执行工具 (asyncio.gather)    [通用对话 chain]
                                              ↓
                                    [回答生成 chain] → 流式输出
                                              ↓
                                    响应验证 → 有效？→ 重试/返回
```

- 使用 `bind_tools()` 实现自动工具路由
- 三种独立的 chain 处理不同场景
- 原生支持流式输出（`astream`）
- 并发工具执行（`asyncio.gather`）
- 响应验证与自动重试机制

### 配置管理

- 使用 Pydantic BaseSettings 实现类型安全的配置
- 模块化设计：LLMSettings、ServiceAPISettings、AppSettings
- 自动从 `.env` 文件加载配置
- 环境变量向后兼容支持

### 错误处理

所有异常均进行上下文包装：

```python
raise RuntimeError(f"工具执行失败: {err}") from err
```

## 故障排除

### 1. API Key 验证失败

检查 `.env` 文件中 `LLM_API_KEY` 是否正确配置。

### 2. 编码问题（Windows）

程序已自动配置 UTF-8 输出，如仍有问题：

```bash
set PYTHONIOENCODING=utf-8
python -m app.main
```

### 3. 依赖安装失败

尝试升级 pip 后重试：

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. 日志乱码

确保使用支持 UTF-8 的终端（如 Windows Terminal、PowerShell 7+）。

### 5. 响应异常重试

如果系统频繁显示 "回答生成异常，正在重试..."，可能的原因：
- LLM API 服务不稳定
- 网络连接问题
- Prompt 配置需要优化
- 问题需要多步工具调用加推理

建议检查网络连接或调整 `LLM_TEMPERATURE` 参数。

## License

MIT
