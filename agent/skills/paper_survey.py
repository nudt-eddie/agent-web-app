"""
paper_survey — 批量调研：搜索多个相关论文并生成结构化调研报告
"""
import re
from .registry import register_skill


@register_skill(
    name="paper_survey",
    description="对某个研究主题进行系统调研：搜索多篇相关论文并生成结构化调研报告。",
    trigger_keywords=[
        "论文调研", "文献综述", "survey", "literature review", "综述",
        "调研报告", "研究综述", "领域调研",
    ],
    examples=[
        "对 diffusion model 进行论文调研",
        "生成 RLHF 领域的文献综述",
        "调研 LLM 幻觉问题相关的论文",
    ],
)
async def paper_survey(task: str, ctx: dict) -> str:
    topic = re.sub(r"^(论文调研|文献综述|调研|survey)\s*", "", task.strip())
    if not topic:
        return "请提供调研主题，例如：'对 diffusion model 进行论文调研'"

    # 调用 paper_search 获取结果
    search_fn = ctx.get("_paper_search_fn")
    search_result = ""
    if search_fn:
        try:
            import asyncio
            search_result = await asyncio.to_thread(search_fn, f"搜索 {topic} 论文", ctx)
        except Exception:
            pass

    if not search_result:
        # 直接调 arXiv API（复用 paper_search 的逻辑）
        search_result = await _do_search(topic)

    if not search_result.strip():
        return f"未找到「{topic}」相关论文，请尝试更换关键词"

    # 调用 LLM 生成综述
    survey = await _generate_survey(topic, search_result, ctx)

    return survey


async def _do_search(topic: str) -> str:
    try:
        import httpx, html as html_module
        params = {
            "search_query": f"all:{topic}",
            "start": 0,
            "max_results": 10,
            "sortBy": "relevance",
        }
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get("http://export.arxiv.org/api/query", params=params)
            r.raise_for_status()

        entries = re.findall(r"<entry>(.*?)</entry>", r.text, re.DOTALL)
        if not entries:
            return ""

        lines = [f"## arXiv 搜索「{topic}」结果\n"]
        for entry in entries:
            title_m = re.search(r"<title>(.*?)</title>", entry, re.DOTALL)
            title = html_module.unescape(title_m.group(1).replace("\n", " ").strip()) if title_m else "无标题"
            authors = re.findall(r"<name>(.*?)</name>", entry)[:3]
            summary_m = re.search(r"<summary>(.*?)</summary>", entry, re.DOTALL)
            summary = html_module.unescape(summary_m.group(1).replace("\n", " ").strip()[:200]) if summary_m else ""
            published_m = re.search(r"<published>(.*?)</published>", entry)
            year = published_m.group(1)[:4] if published_m else "N/A"
            arxiv_id_m = re.search(r"https://arxiv.org/abs/([0-9.]+)", entry)
            arxiv_id = arxiv_id_m.group(1) if arxiv_id_m else ""
            lines.append(f"**{title}** | {', '.join(authors)} | {year}")
            if summary:
                lines.append(f"摘要：{summary}...")
            if arxiv_id:
                lines.append(f"链接：https://arxiv.org/abs/{arxiv_id}\n")

        return "\n".join(lines)
    except Exception:
        return ""


async def _generate_survey(topic: str, search_results: str, ctx: dict) -> str:
    api_key = ctx.get("api_key") or os.environ.get('API_KEY', '')
    base_url = ctx.get("base_url") or os.environ.get('BASE_URL', '')
    model = ctx.get("model", os.environ.get('MODEL', 'gpt-4o'))

    prompt = f"""你是一个学术研究助手。请根据以下论文搜索结果，为「{topic}」这个研究主题生成一份结构化文献调研报告。

要求：
1. 对论文进行分类和对比
2. 指出各论文的方法差异和优劣
3. 总结该领域的发展脉络和关键里程碑
4. 指出当前主流方法和局限性
5. 推荐值得深入阅读的论文

格式使用 Markdown，要求条理清晰、专业。

---
论文搜索结果：
{search_results[:8000]}
"""
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个专业的学术研究助手，擅长文献综述和技术调研。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=3000,
        )
        content = resp.choices[0].message.content or ""
        return (
            f"# 📚 「{topic}」文献调研报告\n\n"
            f"_自动生成 · 数据来源：arXiv · 共参考上述论文_\n\n---\n\n"
            f"{content}"
        )
    except Exception as e:
        return f"调研报告生成失败：{e}\n\n以下为搜索结果（请人工整理）：\n\n{search_results}"