"""配置管理模块 - 基于 Pydantic BaseSettings.

提供强类型配置与验证，从环境变量或 .env 文件加载。

配置分为模块化部分：
- LLMSettings: LLM API 配置（DeepSeek 等）
- ServiceAPISettings: 外部服务 API 配置
- AppSettings: 应用行为配置
- Settings: 组合所有配置的主设置类
"""

from datetime import datetime
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """LLM 提供商 API 配置.

    Attributes:
        provider: LLM 提供商名称（deepseek、openai 等）
        api_key: API 认证密钥
        base_url: API 端点基础 URL
        model: 使用的模型标识符
        temperature: 采样温度（0.0-2.0）
        max_tokens: 最大生成 token 数
        timeout: 请求超时时间（秒）
    """

    provider: Literal["deepseek", "openai", "anthropic"] = Field(
        default="deepseek",
        description="LLM 提供商名称",
    )
    api_key: str = Field(
        ...,
        description="LLM API 认证密钥",
    )
    base_url: str = Field(
        default="https://api.deepseek.com/v1",
        description="LLM API 基础 URL",
    )
    model: str = Field(
        default="deepseek-chat",
        description="用于推理的模型名称",
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="LLM 生成的采样温度",
    )
    max_tokens: int = Field(
        default=2048,
        ge=1,
        description="最大生成 token 数",
    )
    timeout: int = Field(
        default=60,
        ge=1,
        description="API 请求超时时间（秒）",
    )

    model_config = SettingsConfigDict(
        env_prefix="LLM_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        """验证 API key 不为空且格式合理."""
        if not v or not v.strip():
            raise ValueError("LLM_API_KEY 不能为空")
        v = v.strip()
        if len(v) < 10:
            raise ValueError("LLM_API_KEY 似乎无效（太短）")
        return v

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, v: str) -> str:
        """验证 base URL 格式."""
        v = v.rstrip("/")
        if not v.startswith(("http://", "https://")):
            raise ValueError("base_url 必须以 http:// 或 https:// 开头")
        return v

    def get_langchain_config(self) -> dict:
        """获取用于 LangChain ChatOpenAI 的配置字典."""
        return {
            "api_key": self.api_key,
            "base_url": self.base_url,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": self.timeout,
        }


class ServiceAPISettings(BaseSettings):
    """外部服务 API 配置.

    管理应用集成的外部服务配置（如天气 API、新闻 API 等）。

    Attributes:
        weather_api_key: 高德地图天气 API 密钥
        weather_base_url: 高德地图天气 API 基础 URL
        tavily_api_key: Tavily 搜索 API 密钥
        timeout: 服务请求超时时间（秒）
    """

    # 高德地图天气服务配置
    weather_api_key: str = Field(
        ...,
        description="高德地图天气 API 密钥",
    )
    weather_base_url: str = Field(
        default="https://restapi.amap.com/v3",
        description="高德地图天气 API 基础 URL",
    )

    # Tavily 搜索 API 配置
    tavily_api_key: str = Field(
        default="",
        description="Tavily 搜索 API 密钥",
    )

    @field_validator("tavily_api_key", mode="before")
    @classmethod
    def validate_tavily_api_key(cls, v: str) -> str:
        """验证 Tavily API key 不为空，兼容旧的环境变量名."""
        import os

        # 如果为空，尝试从旧的环境变量读取
        if not v:
            v = os.getenv("SERVICE_NEWS_API_KEY", "")

        if not v or not str(v).strip():
            raise ValueError("SERVICE_TAVILY_API_KEY 不能为空（或使用旧名 SERVICE_NEWS_API_KEY）")
        return str(v).strip()

    # 通用服务设置
    timeout: int = Field(
        default=30,
        ge=1,
        description="服务请求超时时间（秒）",
    )

    model_config = SettingsConfigDict(
        env_prefix="SERVICE_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("weather_base_url")
    @classmethod
    def validate_service_url(cls, v: str) -> str:
        """验证服务 URL 格式."""
        v = v.rstrip("/")
        if not v.startswith(("http://", "https://")):
            raise ValueError("服务 URL 必须以 http:// 或 https:// 开头")
        return v


class AppSettings(BaseSettings):
    """应用行为配置.

    Attributes:
        max_history_rounds: 最大对话历史轮数
        stream_enabled: 启用流式输出
        log_level: 日志详细程度级别
        debug_mode: 启用调试输出
    """

    max_history_rounds: int = Field(
        default=10,
        ge=1,
        le=50,
        description="内存中保留的最大对话轮数",
    )
    stream_enabled: bool = Field(
        default=True,
        description="启用响应的流式输出",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="日志级别",
    )
    debug_mode: bool = Field(
        default=False,
        description="启用调试模式以获取详细输出",
    )

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("max_history_rounds")
    @classmethod
    def validate_history_rounds(cls, v: int) -> int:
        """验证历史轮数在可接受范围内."""
        if v < 1:
            raise ValueError("max_history_rounds 必须至少为 1")
        if v > 100:
            raise ValueError("max_history_rounds 不能超过 100")
        return v


class Settings:
    """组合所有配置部分的主设置类.

    提供所有应用设置的单一入口点，按逻辑部分组织以提高可维护性.

    Example:
        >>> settings = get_settings()
        >>> print(settings.llm.model)
        'deepseek-chat'
        >>> print(settings.service.weather_api_key)
        'mock_key'
        >>> print(settings.app.max_history_rounds)
        10
    """

    def __init__(
        self,
        llm: LLMSettings | None = None,
        service: ServiceAPISettings | None = None,
        app: AppSettings | None = None,
    ):
        """初始化设置，可选参数用于测试覆盖.

        Args:
            llm: LLM 设置（为 None 时使用环境变量）
            service: 服务 API 设置（为 None 时使用环境变量）
            app: 应用设置（为 None 时使用环境变量）
        """
        self._llm = llm or LLMSettings()
        self._service = service or ServiceAPISettings()
        self._app = app or AppSettings()

    @property
    def llm(self) -> LLMSettings:
        """获取 LLM 配置部分."""
        return self._llm

    @property
    def service(self) -> ServiceAPISettings:
        """获取服务 API 配置部分."""
        return self._service

    @property
    def app(self) -> AppSettings:
        """获取应用配置部分."""
        return self._app

    def log_startup(self) -> None:
        """记录启动配置用于调试."""
        print(f"[{datetime.now().isoformat()}] 配置已加载:")
        print(f"\n[LLM 配置]")
        print(f"  提供商: {self.llm.provider}")
        print(f"  模型: {self.llm.model}")
        print(f"  基础 URL: {self.llm.base_url}")
        print(f"  温度: {self.llm.temperature}")
        print(f"  最大 Tokens: {self.llm.max_tokens}")
        print(f"  超时: {self.llm.timeout}s")
        # 掩码 API key 以保护安全
        masked_key = f"{self.llm.api_key[:4]}...{self.llm.api_key[-4:]}"
        print(f"  API Key: {masked_key}")

        print(f"\n[服务 API 配置]")
        print(f"  天气 API URL: {self.service.weather_base_url}")
        print(f"  天气 API Key: {self.service.weather_api_key[:4]}...{self.service.weather_api_key[-4:]}")
        print(f"  Tavily API Key: {self.service.tavily_api_key[:4]}...{self.service.tavily_api_key[-4:]}")
        print(f"  超时: {self.service.timeout}s")

        print(f"\n[应用配置]")
        print(f"  最大历史轮数: {self.app.max_history_rounds}")
        print(f"  启用流式输出: {self.app.stream_enabled}")
        print(f"  日志级别: {self.app.log_level}")
        print(f"  调试模式: {self.app.debug_mode}")

    def validate(self) -> None:
        """验证所有配置部分.

        Raises:
            ValueError: 如果任何配置无效
        """
        # 通过访问字段触发验证
        _ = self.llm.api_key
        _ = self.llm.base_url
        _ = self.service.weather_base_url
        _ = self.service.weather_api_key
        _ = self.service.tavily_api_key
        _ = self.app.max_history_rounds


@lru_cache
def get_settings() -> Settings:
    """获取缓存的设置实例.

    此函数被缓存以避免重复实例化和多次读取环境变量.

    Returns:
        Settings: 已验证的设置实例

    Example:
        >>> settings = get_settings()
        >>> settings.llm.model
        'deepseek-chat'
    """
    return Settings()


# 调试用：验证设置可以正确加载
if __name__ == "__main__":
    try:
        settings = get_settings()
        settings.validate()
        settings.log_startup()
        print("\n[✓] 设置验证：通过")
    except Exception as err:
        print(f"[✗] 设置验证：失败 - {err}")
        raise
