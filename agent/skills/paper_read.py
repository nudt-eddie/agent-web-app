"""
paper_read — 下载并阅读 arXiv/OpenReview PDF，总结关键内容
"""
import re, os
from pathlib import Path
from .registry import register_skill

try:
    import httpx
except ImportError:
    httpx = None

try:
    import fitz  # pymupdf
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False


CACHE_DIR = Path("/tmp/paper_cache")
CACHE_DIR.mkdir(exist_ok=True)


@register_skill(
    name="paper_read",
    description="根据 arXiv ID 下载 PDF 并提取正文，生成结构化总结（研究问题、方法、结果）。",
    trigger_keywords=[
        "阅读论文", "看论文", "PDF", "arxiv", "paper", "读这篇", "下载论文",
        "论文摘要", "理解论文",
    ],
    examples=[
        "阅读 arXiv:2301.00001",
        "总结 https://arxiv.org/abs/2305.12345 这篇论文",
        "下载并阅读 https://arxiv.org/pdf/2305.12345.pdf",
    ],
)
async def paper_read(task: str, ctx: dict) -> str:
    if httpx is None:
        return "错误：httpx 未安装"
    if not HAS_PYMUPDF:
        return "错误：pymupdf 未安装（pip install pymupdf）"

    # 从 task 提取 arXiv ID 或 PDF URL
    pdf_url, arxiv_id = _extract_pdf_url(task)
    if not pdf_url and not arxiv_id:
        return (
            "请提供 arXiv 论文链接或 ID，例如：\n"
            "- '阅读 arXiv:2301.00001'\n"
            "- '总结 https://arxiv.org/abs/2305.12345'\n"
            "- '下载 https://arxiv.org/pdf/2305.12345.pdf'"
        )

    # 构建 PDF URL
    if not pdf_url:
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

    # 下载
    cache_file = CACHE_DIR / f"{arxiv_id or 'paper'}.pdf"
    try:
        if not cache_file.exists():
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                r = await client.get(pdf_url)
                r.raise_for_status()
                cache_file.write_bytes(r.content)

        # 提取文字
        text = _extract_text(cache_file)
        if not text.strip():
            return "⚠️ PDF 无法提取文字（可能是扫描版或加密 PDF）"

        # 截取前 8000 字符（正文）
        body = text[:8000]

        # 用 LLM 总结
        summary = await _summarize(body, ctx)

        lines = [
            f"## 📄 论文: {arxiv_id or pdf_url}\n",
            f"来源: {pdf_url}\n",
            f"**全文 {len(text)} 字符（展示前 {len(body)} 字符）**\n",
            "### 📋 AI 总结\n",
            summary,
        ]
        return "\n".join(lines)

    except httpx.HTTPStatusError:
        return f"❌ 下载失败：HTTP {r.status_code}，请检查 ID 是否正确"
    except Exception as e:
        return f"❌ 读取出错：{e}"


def _extract_pdf_url(task: str) -> tuple[str, str]:
    """从 task 中提取 PDF URL 和 arXiv ID"""
    # arXiv ID 格式：2301.00001 或 arxiv:2301.00001
    m = re.search(r"(?:arxiv[:：\s]*)?(\d{4}\.\d{4,})", task)
    arxiv_id = m.group(1).strip() if m else ""

    # 直接的 PDF 链接
    m2 = re.search(r"https://arxiv.org/pdf/[^\s<>\"']+\.pdf", task)
    pdf_url = m2.group(0).strip() if m2 else ""

    return pdf_url, arxiv_id


def _extract_text(pdf_path: Path) -> str:
    """用 pymupdf 提取 PDF 纯文本"""
    try:
        doc = fitz.open(pdf_path)
        parts = []
        for page in doc:
            text = page.get_text("text")
            if text.strip():
                parts.append(text)
        doc.close()
        return "\n".join(parts)
    except Exception:
        return ""


async def _summarize(text: str, ctx: dict) -> str:
    """用 LLM 总结论文内容"""
    api_key = ctx.get("api_key") or os.environ.get('API_KEY', '')
    base_url = ctx.get("base_url") or os.environ.get('BASE_URL', '')
    model = ctx.get("model", os.environ.get('MODEL', 'gpt-4o'))

    prompt = f"""你是一个学术论文阅读助手。请仔细阅读以下论文内容，然后以以下结构输出总结：

## 论文总结

### 🎯 研究问题
（这篇论文要解决什么问题？）

### 💡 核心方法
（提出了什么方法？关键技术是什么？）

### 📊 实验结果
（在哪些数据集上验证？效果如何？）

### 🔍 主要贡献
（论文的主要贡献和创新点是什么？）

### ⚠️ 局限性 / 未来方向
（论文有哪些不足？有哪些可改进的方向？）

---
以下是论文内容：
{text[:6000]}
"""
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个专业的学术论文阅读助手。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1500,
        )
        return resp.choices[0].message.content or "总结生成失败"
    except Exception as e:
        return f"（LLM 总结失败：{e}）\n\n以下为论文前 3000 字符供人工阅读：\n{text[:3000]}"