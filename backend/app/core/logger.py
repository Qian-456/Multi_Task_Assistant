"""日志配置模块 - 基于 loguru.

支持：
- 终端彩色输出（简洁格式）
- 文件日志（详细信息，自动轮转）
- 错误单独存储
- 自动处理编码问题
"""

import io
import sys
from pathlib import Path
from typing import Optional

from loguru import logger

from app.core.config import get_settings


# ==================== 编码处理 ====================

_utf8_setup_done = False


def _setup_utf8_output() -> None:
    """设置 UTF-8 编码输出（修复 Windows GBK 问题）."""
    global _utf8_setup_done
    if _utf8_setup_done:
        return

    if sys.platform == "win32":
        # Windows 下重新配置 stdout/stderr 为 UTF-8
        # 检查当前编码，如果不是 UTF-8 则重新包装
        if hasattr(sys.stdout, 'buffer'):
            current_encoding = getattr(sys.stdout, 'encoding', None)
            if current_encoding != 'utf-8':
                sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
        if hasattr(sys.stderr, 'buffer'):
            current_encoding = getattr(sys.stderr, 'encoding', None)
            if current_encoding != 'utf-8':
                sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)

    _utf8_setup_done = True


# 启动时立即设置编码
_setup_utf8_output()


# ==================== 日志级别 ====================

class LogLevel:
    """日志级别定义."""
    TRACE = "TRACE"
    DEBUG = "DEBUG"
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


# ==================== Logger 配置 ====================

def setup_logger(
    log_level: str = "INFO",
    log_dir: Optional[Path] = None,
    rotation: str = "1 day",
    retention: str = "7 days",
) -> None:
    """配置 loguru logger.

    Args:
        log_level: 日志级别 (TRACE, DEBUG, INFO, SUCCESS, WARNING, ERROR, CRITICAL)
        log_dir: 日志目录，默认为项目根目录下的 logs
        rotation: 日志轮转时间，默认 "1 day"
        retention: 日志保留时间，默认 "7 days"
    """
    # 默认日志目录
    if log_dir is None:
        log_dir = Path(__file__).parent.parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    # 移除默认 handler
    logger.remove()

    # 添加终端输出（只显示 WARNING 及以上，避免干扰用户）
    logger.add(
        sys.stdout,
        format="<level>{message}</level>",
        level="WARNING",  # 终端只显示警告和错误
        colorize=True,
        enqueue=True,
    )

    # 添加完整日志文件（所有级别、详细信息）
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level=log_level,
        rotation=rotation,
        retention=retention,
        compression="zip",
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )

    # 添加错误日志文件（只记录错误及以上级别）
    logger.add(
        log_dir / "error_{time:YYYY-MM-DD}.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}\n{exception}",
        level="ERROR",
        rotation=rotation,
        retention=retention,
        compression="zip",
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )


# ==================== 模块 Logger ====================

_logger_initialized = False


def get_logger() -> None:
    """获取 logger 实例（loguru 使用全局 logger）.

    loguru 不需要创建 logger 实例，直接使用全局 logger 即可.
    """
    global _logger_initialized

    if not _logger_initialized:
        settings = get_settings()
        setup_logger(
            log_level=settings.app.log_level,
        )
        _logger_initialized = True


# ==================== CLI 专用 Logger ====================

class CLILogger:
    """CLI 专用日志记录器 - 提供便捷的日志方法."""

    def __init__(self) -> None:
        """初始化 CLI logger."""
        get_logger()  # 确保日志系统已初始化

    def debug(self, message: str) -> None:
        """记录调试信息."""
        logger.debug(message)

    def info(self, message: str) -> None:
        """记录一般信息."""
        logger.info(message)

    def success(self, message: str) -> None:
        """记录成功信息."""
        logger.success(message)

    def warning(self, message: str) -> None:
        """记录警告信息."""
        logger.warning(message)

    def error(self, message: str) -> None:
        """记录错误信息."""
        logger.error(message)

    def critical(self, message: str) -> None:
        """记录严重错误."""
        logger.critical(message)

    # ==================== CLI 状态日志 ====================

    def status_thinking(self) -> None:
        """记录模型思考状态."""
        logger.debug("模型思考中...")

    def status_tool_call_start(self, tools: list) -> None:
        """记录工具调用开始."""
        logger.info(f"开始调用工具: {', '.join(tools)}")

    def status_tool_call_end(self, success_count: int, total: int) -> None:
        """记录工具调用结束."""
        if success_count == total:
            logger.success(f"所有工具调用成功 ({success_count}/{total})")
        else:
            logger.warning(f"部分工具调用失败 ({success_count}/{total} 成功)")

    def status_generating(self) -> None:
        """记录生成回答状态."""
        logger.debug("生成回答中...")

    # ==================== 工具执行日志 ====================

    def log_tool_start(self, tool_name: str, args: dict) -> None:
        """记录工具执行开始."""
        args_str = ", ".join(f"{k}={v}" for k, v in args.items())
        logger.debug(f"[工具] {tool_name} 开始执行，参数: {args_str}")

    def log_tool_success(self, tool_name: str, duration_ms: float) -> None:
        """记录工具执行成功."""
        logger.success(f"[工具] {tool_name} 执行成功，耗时: {duration_ms:.2f}ms")

    def log_tool_error(self, tool_name: str, error: str) -> None:
        """记录工具执行失败."""
        logger.error(f"[工具] {tool_name} 执行失败: {error}")

    # ==================== 用户交互日志 ====================

    def log_user_query(self, query: str) -> None:
        """记录用户查询."""
        logger.info(f"[用户] {query}")

    def log_system_response(self, response: str) -> None:
        """记录系统响应."""
        logger.debug(f"[系统] {response[:100]}...")

    def log_session_start(self) -> None:
        """记录会话开始."""
        logger.info("=" * 50)
        logger.success("会话开始")
        logger.info("=" * 50)

    def log_session_end(self) -> None:
        """记录会话结束."""
        logger.info("=" * 50)
        logger.info("会话结束")
        logger.info("=" * 50)


# ==================== 导出 ====================

# 默认 logger 实例
cli_logger = CLILogger()

# 便捷函数
def get_cli_logger() -> CLILogger:
    """获取 CLI logger 实例."""
    return cli_logger


# 导出 loguru logger 供直接使用
__all__ = ["logger", "get_logger", "CLILogger", "get_cli_logger"]


if __name__ == "__main__":
    # 测试 logger
    from loguru import logger as test_logger

    setup_logger()

    test_logger.debug("这是调试信息")
    test_logger.info("这是一般信息")
    test_logger.success("这是成功信息")
    test_logger.warning("这是警告信息")
    test_logger.error("这是错误信息")
    test_logger.critical("这是严重错误")

    # 测试 CLI logger
    cli = get_cli_logger()
    cli.log_session_start()
    cli.log_user_query("今天天气怎么样？")
    cli.status_tool_call_start(["search_weather"])
    cli.log_tool_success("search_weather", 125.5)
    cli.log_session_end()
