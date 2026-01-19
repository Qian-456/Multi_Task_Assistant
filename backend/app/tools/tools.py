"""天气和新闻查询工具模块.

天气工具使用高德地图天气 API - 真实实现。
新闻工具使用 Tavily Search API - 真实实现。
"""

import asyncio
from datetime import datetime
from typing import Literal

import aiohttp

from app.core.city_code import get_city_manager
from app.core.config import get_settings


# ==================== Helper Functions ====================

async def _fetch_amap_weather(
    city: str,
    extensions: Literal["base", "all"] = "base",
) -> dict:
    """调用高德地图天气 API.

    Args:
        city: 城市 adcode
        extensions: base=实况天气, all=预报天气

    Returns:
        API 响应 JSON 数据
    """
    settings = get_settings()

    # 构建请求 URL
    base_url = settings.service.weather_base_url.rstrip("/")
    url = f"{base_url}/weather/weatherInfo"

    # 构建查询参数
    params = {
        "key": settings.service.weather_api_key,
        "city": city,
        "extensions": extensions,
        "output": "JSON",
    }

    # 发送请求
    timeout = aiohttp.ClientTimeout(total=settings.service.timeout)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url, params=params) as response:
            response.raise_for_status()
            return await response.json()


async def _fetch_tavily_news(
    query: str,
    max_results: int = 10,
    days: int = 3,
) -> dict:
    """调用 Tavily Search API 进行新闻搜索.

    Args:
        query: 搜索查询
        max_results: 最大结果数 (1-10)
        days: 搜索最近几天的新闻 (1-7)

    Returns:
        API 响应 JSON 数据

    Tavily API 返回格式:
    {
        "answer": "AI生成的回答摘要",
        "query": "搜索查询",
        "results": [
            {
                "title": "新闻标题",
                "url": "新闻链接",
                "content": "内容摘要",
                "score": 0.9,
                "published_date": "发布时间(可选)"
            }
        ],
        "response_time": 1.37
    }
    """
    settings = get_settings()

    # Tavily API 端点
    url = "https://api.tavily.com/search"

    # 构建请求参数
    params = {
        "api_key": settings.service.tavily_api_key,
        "query": query,
        "search_depth": "basic",
        "max_results": min(max_results, 10),
        "days": min(days, 7),
        "include_answer": False,
        "include_raw_content": False,
        "include_images": False,
        "topic": "news",  # 限定为新闻搜索
    }

    # 发送请求
    timeout = aiohttp.ClientTimeout(total=settings.service.timeout)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, json=params) as response:
            response.raise_for_status()
            return await response.json()


def _format_live_weather(data: dict) -> str:
    """格式化实况天气数据.

    Args:
        data: API 返回的 lives 数据

    Returns:
        格式化的天气信息字符串
    """
    if not data or "lives" not in data or not data["lives"]:
        return "无法获取天气数据"

    live = data["lives"][0]
    city = live.get("city", live.get("adcode", "未知"))

    result = (
        f"📍 {city}天气（实况）\n"
        f"  温度：{live.get('temperature', '-')}°C\n"
        f"  天气：{live.get('weather', '-')}\n"
        f"  湿度：{live.get('humidity', '-')}%\n"
        f"  风向风力：{live.get('winddirection', '-')} {live.get('windpower', '-')}\n"
        f"  更新时间：{live.get('reporttime', '-')}"
    )
    return result


def _format_forecast_weather(data: dict) -> str:
    """格式化天气预报数据.

    Args:
        data: API 返回的 forecast/casts 数据

    Returns:
        格式化的天气预报字符串
    """
    if not data or "forecasts" not in data or not data["forecasts"]:
        return "无法获取天气预报数据"

    forecast = data["forecasts"][0]
    city = forecast.get("city", forecast.get("adcode", "未知"))
    reporttime = forecast.get("reporttime", "")

    result = f"📍 {city}天气预报："

    casts = forecast.get("casts", [])
    week_map = {"1": "周一", "2": "周二", "3": "周三", "4": "周四",
                "5": "周五", "6": "周六", "7": "周日"}

    for cast in casts:
        date = cast.get("date", "")
        week = cast.get("week", "")
        weekday = week_map.get(week, f"周{week}" if week else "")
        day_weather = cast.get("dayweather", "")
        night_weather = cast.get("nightweather", "")
        day_temp = cast.get("daytemp", "")
        night_temp = cast.get("nighttemp", "")

        # 天气描述（白天和夜间相同则只显示一次）
        weather = day_weather if day_weather == night_weather else f"{day_weather}转{night_weather}"

        result += f"\n  {date} ({weekday})：{weather}，{night_temp}°C ~ {day_temp}°C"

    if reporttime:
        result += f"\n\n🕒 预报时间：{reporttime}"

    return result


def _format_tavily_news(data: dict, category: str = "") -> str:
    """格式化 Tavily 新闻搜索结果.

    Args:
        data: Tavily API 返回的数据
        category: 新闻类别

    Returns:
        格式化的新闻列表字符串
    """
    if not data or "results" not in data or not data["results"]:
        return "未找到相关新闻"

    results = data["results"]
    category_map = {
        "general": "综合",
        "tech": "科技",
        "business": "商业",
        "sports": "体育",
    }
    category_name = category_map.get(category, "新闻")

    # 构建结果
    output = f"📰 {category_name} ({len(results)}条)：\n"

    for idx, item in enumerate(results, 1):
        title = item.get("title", "无标题")
        url = item.get("url", "")
        content = item.get("content", "")
        published_date = item.get("published_date", "")

        # 清理 content 中的时间戳（如果有的话）
        # 例如: "19:30\n 沃尔玛与小红书达成深度合作"
        lines = content.split("\n")
        clean_content = []
        for line in lines:
            line = line.strip()
            # 跳过纯时间行
            if line and not line.replace(":", "").replace(" ", "").isdigit():
                clean_content.append(line)

        # 使用标题或清理后的内容
        if clean_content:
            description = clean_content[0] if clean_content else title
        else:
            description = title

        output += f"\n{idx}. {description}"

        # 添加发布时间（如果有）
        if published_date:
            output += f"\n   📅 {published_date}"

        # 添加链接
        if url:
            output += f"\n   🔗 {url}"

        output += "\n"

    # 添加查询时间
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    output += f"\n🕒 更新时间：{timestamp}"

    return output


# ==================== Tool Definitions ====================

def search_weather(
    city: str,
    extensions: Literal["base", "all"] = "base",
) -> str:
    """查询指定城市的天气信息（高德地图 API）.

    当用户询问天气时使用此工具。支持实况天气和预报天气查询。

    Args:
        city: 城市名称（如：北京、上海、广州）或 adcode（如：110000）
        extensions: 气象类型，base=实况天气，all=预报天气

    Returns:
        天气信息字符串

    Raises:
        RuntimeError: API 调用失败时抛出异常
    """
    # 城市名称自动转换为 adcode
    city_manager = get_city_manager()
    adcode = city_manager.get_adcode(city)

    # 同步调用异步函数
    try:
        data = asyncio.run(_fetch_amap_weather(adcode, extensions))

        # 检查 API 响应状态
        if data.get("status") != "1":
            info = data.get("info", "未知错误")
            infocode = data.get("infocode", "")
            raise RuntimeError(f"API 调用失败: {info} (错误码: {infocode})")

        # 根据类型格式化输出
        if extensions == "base":
            return _format_live_weather(data)
        else:
            return _format_forecast_weather(data)

    except aiohttp.ClientError as err:
        raise RuntimeError(f"网络请求失败: {err}") from err
    except Exception as err:
        raise RuntimeError(f"天气查询失败: {err}") from err


def search_news(
    query: str,
    category: Literal["general", "tech", "business", "sports"] = "general",
    count: int = 5,
) -> str:
    """使用 Tavily API 搜索最新新闻.

    当用户询问新闻、时事、最新资讯时使用此工具。

    Args:
        query: 搜索关键词（如：AI、足球、股市）
        category: 新闻类别 (general=综合, tech=科技, business=商业, sports=体育)
        count: 返回新闻条数 (1-10)

    Returns:
        新闻列表字符串

    Raises:
        RuntimeError: API 调用失败时抛出异常
    """
    # 根据类别构建搜索查询
    category_keywords = {
        "general": "",
        "tech": "科技 技术 AI",
        "business": "商业 经济 股市",
        "sports": "体育 足球 篮球",
    }

    keywords = category_keywords.get(category, "")
    if keywords:
        search_query = f"{query} {keywords}" if query else keywords
    else:
        search_query = query if query else "今日新闻"

    # 限制结果数量
    count = max(1, min(10, count))

    try:
        data = asyncio.run(_fetch_tavily_news(search_query, max_results=count))
        return _format_tavily_news(data, category)

    except aiohttp.ClientError as err:
        raise RuntimeError(f"网络请求失败: {err}") from err
    except Exception as err:
        raise RuntimeError(f"新闻搜索失败: {err}") from err


# ==================== LangChain 工具注册 ====================

# 使用 @tool 装饰器创建 LangChain 兼容的工具
from langchain_core.tools import tool

amap_weather_query = tool(search_weather)
tavily_news_search = tool(search_news)

# 导出工具列表
AVAILABLE_TOOLS = [amap_weather_query, tavily_news_search]

# 工具名称映射（用于日志记录和显示）
TOOL_NAMES = {
    "search_weather": "天气查询（高德地图）",
    "search_news": "新闻搜索（Tavily）",
}


# ==================== Debug / Testing ====================

if __name__ == "__main__":
    import sys
    import io

    # 设置 UTF-8 编码输出
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

    # 测试天气工具（真实 API）
    print("=" * 60)
    print("测试天气工具（高德地图 API - 实况天气）：")
    print("=" * 60)
    try:
        result = search_weather(city="北京", extensions="base")
        print(result)
    except Exception as e:
        print(f"错误: {e}")

    print("\n" + "=" * 60)
    print("测试天气工具（高德地图 API - 预报天气）：")
    print("=" * 60)
    try:
        result = search_weather(city="上海", extensions="all")
        print(result)
    except Exception as e:
        print(f"错误: {e}")

    # 测试新闻工具（Tavily API）
    print("\n" + "=" * 60)
    print("测试新闻工具（Tavily API）：")
    print("=" * 60)
    try:
        result = search_news(query="AI", category="tech", count=5)
        print(result)
    except Exception as e:
        print(f"错误: {e}")
