"""
web_search skill — 包装工具层的 web_search
"""
from .registry import register_skill


@register_skill(
    name="web_search",
    description="搜索网页获取实时信息，支持查找新闻、百科、技术文档等网络资源。",
    trigger_keywords=["搜索", "查找", "网上查", "search", "最新消息", "新闻", "查一下"],
    examples=["搜索 Python 教程", "查一下今天的新闻", "搜索最新 AI 进展"],
)
async def web_search_skill(task: str, ctx: dict) -> str:
    # skill task 直接就是搜索词
    query = task.strip()
    if not query:
        return "请告诉我搜索什么，例如：'搜索 Python 教程'"

    # 调用工具层的 web_search（同步函数，用 asyncio.to_thread）
    import asyncio
    from agent.tools import TOOL_CALLABLE

    fn = TOOL_CALLABLE.get("web_search")
    if not fn:
        return "web_search 工具未注册"

    try:
        result = await asyncio.to_thread(fn, query, 5)
        return result
    except Exception as e:
        return f"搜索出错：{e}"