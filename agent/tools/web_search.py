"""
web_search — 基于 ddgs 包
"""
import os
from .registry import register_tool

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None


def _get_proxy():
    for env_key in ("DDGS_PROXY", "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        val = os.environ.get(env_key, "")
        if val:
            return val
    return None


@register_tool(
    name="web_search",
    description="搜索网页获取实时信息。支持中文。返回标题、链接和摘要。",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词，尽量用中文简明表述",
            },
            "num_results": {
                "type": "integer",
                "description": "返回结果数量，默认 5",
                "default": 5,
            },
        },
        "required": ["query"],
    },
)
def web_search(query: str, num_results: int = 5) -> str:
    if DDGS is None:
        return "错误：ddgs 未安装。请运行：pip install ddgs"

    try:
        results = list(DDGS(proxy=_get_proxy()).text(query, max_results=num_results))
        if not results:
            return f"未找到「{query}」的搜索结果"

        lines = [f"🔍 搜索「{query}」结果："]
        for r in results:
            body = r.get("body", "").replace("\n", " ").strip()
            lines.append(
                f"  ▸ {r.get('title', '')}\n    {r.get('href', '')}\n    {body}"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"搜索出错：{e}"