"""
translator — 多语言翻译
"""
from .registry import register_skill

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None


# 语言代码映射
LANG_MAP = {
    "中文": "zh-CN", "英文": "en", "日语": "ja", "韩文": "ko",
    "法语": "fr", "德语": "de", "西班牙语": "es", "意大利语": "it",
    "俄语": "ru", "葡萄牙语": "pt", "阿拉伯语": "ar",
    "en": "en", "zh": "zh-CN", "ja": "ja", "ko": "ko",
    "fr": "fr", "de": "de", "es": "es",
}


@register_skill(
    name="translator",
    description="多语言翻译工具，支持中英日韩等主流语言的互译。自动识别源语言。",
    trigger_keywords=["翻译", "translate", "中英", "英中", "日译中", "翻译成", "把...翻译"],
    examples=["把 hello world 翻译成中文", "翻译成日语: 你好世界"],
)
async def translator(task: str, ctx: dict) -> str:
    if GoogleTranslator is None:
        return "错误：deep-translator 未安装。请运行：pip install deep-translator"

    # 从 task 中解析源语言、目标语言和文本
    # 格式: "把 <文本> 翻译成 <语言>" 或 "<文本> -> <语言>"
    text, target_lang = _parse_task(task)
    if not text or not target_lang:
        return "格式不对，请用：把 <文本> 翻译成 <语言>\n例如：把 hello 翻译成中文"

    target_code = LANG_MAP.get(target_lang, target_lang)
    if target_code not in LANG_MAP.values():
        available = ", ".join(LANG_MAP.keys())
        return f"不支持的目标语言 '{target_lang}'，可用：{available}"

    try:
        result = GoogleTranslator(source="auto", target=target_code).translate(text)
        return f"**{target_lang}**:\n\n{result}"
    except Exception as e:
        return f"翻译出错：{e}"


def _parse_task(task: str) -> tuple[str, str]:
    """从 task 字符串提取原文和目标语言"""
    task = task.strip()

    # "把 <text> 翻译成 <lang>"
    for sep in ["翻译成", "翻译为", "译成", "成", "->", "→"]:
        if sep in task:
            parts = task.split(sep, 1)
            if len(parts) == 2:
                text = parts[0].replace("把", "").strip()
                target = parts[1].strip().rstrip("。.")
                return text, target

    # 没找到格式，整体作为要翻译的文本，目标是中文
    return task, "中文"