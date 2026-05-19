"""
paper_search — 从 arXiv 和 OpenReview 搜索论文
"""
import re, html as html_module
from .registry import register_skill

try:
    import httpx
except ImportError:
    httpx = None


@register_skill(
    name="paper_search",
    description="从 arXiv 和 OpenReview 搜索学术论文，返回标题、作者、摘要和 PDF 链接。",
    trigger_keywords=[
        "论文", "paper", "arxiv", "学术", "找论文", "搜索论文", "文献调研",
        "survey", "论文调研", "研究论文", "openreview",
    ],
    examples=["搜索 attention 机制的论文", "找近三年的 diffusion model 论文"],
)
async def paper_search(task: str, ctx: dict) -> str:
    if httpx is None:
        return "错误：httpx 未安装（pip install httpx）"

    # 解析搜索词（去掉命令前缀）
    query = re.sub(r"^(搜索|找|查找|search)\s*", "", task.strip())
    if not query:
        return "请提供搜索关键词，例如：'搜索 attention 机制的论文'"

    lines = []
    arxiv_results = await _search_arxiv(query, max_results=8)
    lines.append(arxiv_results)

    # OpenReview 结果（实验性）
    or_results = await _search_openreview(query, max_results=5)
    if or_results:
        lines.append(or_results)

    return "\n\n".join(lines)


async def _search_arxiv(query: str, max_results: int = 8) -> str:
    """调用 arXiv Atom Feed API"""
    try:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get("http://export.arxiv.org/api/query", params=params)
            r.raise_for_status()

        entries = re.findall(
            r"<entry>(.*?)</entry>", r.text, re.DOTALL
        )
        if not entries:
            return f"📚 arXiv 未找到「{query}」相关论文"

        lines = [f"📚 arXiv 搜索「{query}」结果（{len(entries)} 篇）：\n"]
        for i, entry in enumerate(entries, 1):
            title = re.search(r"<title>(.*?)</title>", entry, re.DOTALL)
            title = html_module.unescape(title.group(1).replace("\n", " ").strip()) if title else "无标题"

            authors = re.findall(r"<name>(.*?)</name>", entry)
            authors_str = ", ".join(authors[:3])
            if len(authors) > 3:
                authors_str += f" 等{len(authors)}人"

            summary = re.search(r"<summary>(.*?)</summary>", entry, re.DOTALL)
            summary = html_module.unescape(summary.group(1).replace("\n", " ").strip()[:300]) if summary else ""
            summary_suffix = "..." if summary else ""

            pdf_link = re.search(r"<link[^>]+title=\"pdf\"[^>]+href=\"(.*?)\"", entry)
            if not pdf_link:
                pdf_link = re.search(r"https://arxiv.org/pdf/[^\s<>\"']+", entry)
            pdf_url = pdf_link.group(1).strip() if pdf_link else ""
            arxiv_id_match = re.search(r"https://arxiv.org/abs/([0-9.]+)", entry)
            abs_url = f"https://arxiv.org/abs/{arxiv_id_match.group(1)}" if arxiv_id_match else ""

            published = re.search(r"<published>(.*?)</published>", entry)
            year = published.group(1)[:4] if published else "N/A"

            lines.append(
                f"**{i}. {title}**\n"
                f"   👤 {authors_str} · 📅 {year}\n"
                f"   💬 {summary}{summary_suffix}\n"
                + (f"   📄 [arXiv]({abs_url}) · [PDF]({pdf_url})" if abs_url else "")
            )

        return "\n".join(lines)

    except Exception as e:
        return f"❌ arXiv 搜索出错：{e}\n（可能网络不可达）"


async def _search_openreview(query: str, max_results: int = 5) -> str:
    """调用 OpenReview API"""
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                "https://api.openreview.net/notes",
                params={
                    "query": query,
                    "limit": max_results,
                    "details": "allDetails",
                },
                headers={"Accept": "application/json"},
            )
        if r.status_code != 200:
            return ""

        data = r.json()
        notes = data.get("notes", [])
        if not notes:
            return ""

        lines = [f"\n📄 OpenReview 搜索「{query}」结果（{len(notes)} 篇）：\n"]
        for i, note in enumerate(notes, 1):
            title = note.get("content", {}).get("title", [{}])[0].get("value", "无标题")
            authors_raw = note.get("content", {}).get("authors", [""])[0].get("value", "")
            authors = authors_raw[:200] if isinstance(authors_raw, str) else str(authors_raw)

            forum = note.get("forum", "")
            pdf_link = f"https://openreview.net/pdf?id={note.get('id','')}"
            venue = note.get("content", {}).get("venue", [{}])[0].get("value", "OpenReview")

            lines.append(
                f"**{i}. {title}**\n"
                f"   👤 {authors[:80]}\n"
                f"   📍 {venue}\n"
                f"   📄 [PDF]({pdf_link})" + (f" · [讨论](https://openreview.net/forum?id={note.get('id','')})" if forum else "")
            )
        return "\n".join(lines)

    except Exception:
        return ""  # 静默失败，不影响主要结果