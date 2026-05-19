"""
web_fetch — 获取网页正文内容
"""
import re, html as html_module
from .registry import register_tool

try:
    import httpx
except ImportError:
    httpx = None


def _html_to_text(html: str, max_chars: int = 8000) -> str:
    """从 HTML 中提取纯文本"""
    # 先解 HTML 实体
    text = html_module.unescape(html)
    # 去掉 <script> <style> <head> 等非内容标签
    text = re.sub(r"<(script|style|head|noscript|iframe|svg|button|input|select|textarea)[^>]*>.*?</\1>", "",
                  text, flags=re.DOTALL | re.IGNORECASE)
    # 去掉所有 HTML 标签
    text = re.sub(r"<[^>]+>", "", text)
    # 合并多余空白
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.strip()
    if len(text) > max_chars:
        text = text[:max_chars] + f"\n\n...（已截断，共 {len(text)} 字符）"
    return text


@register_tool(
    name="web_fetch",
    description="获取指定网页的正文内容。自动去除 HTML 标签返回纯文本。返回前 8000 字符。",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "网页 URL，例如 'https://news.ycombinator.com/'",
            },
            "max_chars": {
                "type": "integer",
                "description": "最大返回字符数，默认 8000",
                "default": 8000,
            },
        },
        "required": ["url"],
    },
)
def web_fetch(url: str, max_chars: int = 8000) -> str:
    if httpx is None:
        return "错误：httpx 未安装"

    if not url.startswith(("http://", "https://")):
        return f"错误：URL 必须以 http:// 或 https:// 开头"

    try:
        resp = httpx.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
            follow_redirects=True,
            timeout=20,
        )
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if "html" not in content_type and "text" not in content_type:
            return f"⚠️ 内容类型为 {content_type}，可能不是网页内容：\n{resp.text[:500]}"

        text = _html_to_text(resp.text, max_chars)
        return f"📄 {url}\n[HTTP {resp.status_code}] {len(text)} 字符\n\n{text}"
    except httpx.PoolTimeout:
        return "错误：连接超时（20秒）"
    except httpx.HTTPStatusError as e:
        return f"错误：HTTP {e.response.status_code}"
    except httpx.ConnectError:
        return "错误：无法连接到目标网址，请检查 URL 或网络"
    except Exception as e:
        return f"错误：{e}"