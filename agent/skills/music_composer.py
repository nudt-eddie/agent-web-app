"""
music_composer — 音乐创作助手
"""
import json
from .registry import register_skill


CHORD_PROGRESSION_EXAMPLES = [
    "C-G-Am-F（流行经典）", "Am-F-C-G（卡农）", "Dm-G-Em-A（251）",
    "C-E-Am-G（1645）", "Ab-Eb-Fm-Bb（欧美抒情）",
]
SCALES = {
    "C大调": "C D E F G A B",
    "A小调": "A B C D E F G",
    "G大调": "G A B C D E F#",
    "D大调": "D E F# G A B C#",
    "降B大调": "Bb C D Eb F G A",
}


@register_skill(
    name="music_composer",
    description="音乐创作助手，支持生成旋律、编曲建议、乐理知识解答。",
    trigger_keywords=["作曲", "写歌", "音乐", "旋律", "music", "编曲", "和弦", "写旋律"],
    examples=["写一段旋律", "给我一个和弦进行", "解释一下和弦进行"],
)
async def music_composer(task: str, ctx: dict) -> str:
    task_lower = task.lower()

    # 分析任务类型
    if any(kw in task_lower for kw in ["旋律", "写旋律", "生成旋律", "给我一段旋律"]):
        return _generate_melody(task)
    elif any(kw in task_lower for kw in ["和弦", "进行", "progression", "chord"]):
        return _chord_progression(task)
    elif any(kw in task_lower for kw in ["乐理", "解释", "是什么", "教我"]):
        return _music_theory(task)
    elif any(kw in task_lower for kw in ["编曲", "配器", "arrangement"]):
        return _arrangement_suggestions(task)
    else:
        return _music_assistant(task)


def _generate_melody(task: str) -> str:
    import random
    scale = "C D E F G A B C5".split()
    key = random.choice(list(SCALES.keys()))
    notes = random.choices(scale, weights=[3, 3, 4, 2, 4, 3, 3, 2], k=8)

    lines = ["## 🎵 生成的旋律\n"]
    lines.append(f"**调性**: {key}\n")
    lines.append("**简谱**: " + " - ".join(notes) + "\n")
    lines.append("**MIDI 数值**: " + " ".join(str(_note_to_midi(n)) for n in notes) + "\n")
    lines.append(
        f"\n播放建议：用钢琴或任意 MIDI 乐器按以上音高顺序演奏，"
        f"节拍建议 4/4 拍，每音四分音符。\n"
        f"可导入 [Online MIDI Editor](https://onlinesequencer.net) 在线试听。"
    )
    return "\n".join(lines)


def _chord_progression(task: str) -> str:
    import random
    prog = random.choice(CHORD_PROGRESSION_EXAMPLES)
    lines = [
        "## 🎸 和弦进行推荐\n",
        f"**推荐**: `{prog}`\n",
        "**特点**: " + _describe_prog(prog) + "\n",
        "\n**常见用法**:\n",
    ]
    if "卡农" in prog or "Am-F-C-G" in prog:
        lines.append("- 用于大量华语流行歌曲（如《童话》《修炼爱情》）\n")
        lines.append("- 情绪递进：从悲伤到坚定\n")
    elif "1645" in prog:
        lines.append("- 欧美流行最常见的进行\n")
        lines.append("- 适合 R&B、Pop、Funk\n")
    elif "251" in prog:
        lines.append("- Jazz 经典进行\n")
        lines.append("- 需加 Extensions（9th、13th）增色\n")

    lines.append("\n**所有可用进行**:\n")
    for p in CHORD_PROGRESSION_EXAMPLES:
        lines.append(f"- `{p}`")
    return "\n".join(lines)


def _music_theory(task: str) -> str:
    lines = ["## 🎓 乐理知识\n"]
    if "和弦" in task:
        lines.append(
            "**和弦**是由三个或以上音高不同的音同时构成。\n\n"
            "**三和弦类型**:\n"
            "- 大三和弦（Major）: 根+大3度+纯5度 → 明亮\n"
            "- 小三和弦（Minor）: 根+小3度+纯5度 → 柔和\n"
            "- 减三和弦（Dim）: 根+小3度+减5度 → 紧张\n"
            "- 增三和弦（Aug）: 根+大3度+增5度 → 梦幻\n\n"
            "**七和弦扩展**:\n"
            "Maj7 / Min7 / Dom7 / Dim7 / Half-dim7\n"
            "→ 可继续扩展为 9th / 11th / 13th"
        )
    elif "音阶" in task or "调" in task:
        lines.append("**主要大调音阶**:\n")
        for k, notes in SCALES.items():
            lines.append(f"- **{k}**: {notes}")
    else:
        lines.append(
            "**基本乐理概念**:\n"
            "- **音程**: 两音之间的距离（度）\n"
            "- **调式**: 以某音为根音的音阶组织\n"
            "- **节奏**: 节拍的规律性组织\n"
            "- **和声**: 多声部音乐的纵向组合\n\n"
            "可继续问我：\n"
            "- '什么是和弦进行'\n"
            "- 'C大调和A小调的区别'\n"
            "- '如何作曲'"
        )
    return "\n".join(lines)


def _arrangement_suggestions(task: str) -> str:
    return (
        "## 🎻 编曲建议\n\n"
        "**基础编曲层次**:\n"
        "1. **节奏层**: 鼓（Kick+Snare+HiHat）\n"
        "2. **低音层**: Bass / SubBass\n"
        "3. **和声层**: 钢琴 / 吉他 / 弦乐\n"
        "4. **旋律层**: 主旋律（Lead）+ 副旋律（Counter）\n"
        "5. **点缀层**: 特效音、打击乐\n\n"
        "**风格参考**:\n"
        "- Pop: 钢琴为主，弦乐点缀\n"
        "- EDM: 合成器音色，强鼓点\n"
        "- Jazz: 即兴 Solo + Walking Bass\n"
        "- Lo-fi: 低保真、钢琴 Loop、底噪"
    )


def _music_assistant(task: str) -> str:
    return (
        "## 🎹 音乐创作助手\n\n"
        "我可以帮你：\n"
        "- 🎵 '写一段旋律'\n"
        "- 🎸 '给我一个和弦进行'\n"
        "- 🎓 '解释一下和弦是什么'\n"
        "- 🎻 '给点编曲建议'\n\n"
        f"当前支持的调性：{', '.join(SCALES.keys())}\n"
        f"常用和弦进行：{', '.join(CHORD_PROGRESSION_EXAMPLES)}\n\n"
        "告诉我你想创作什么风格的音乐？"
    )


def _describe_prog(prog: str) -> str:
    if "卡农" in prog:
        return "情感丰富，从忧郁到希望，广泛用于抒情歌曲"
    elif "1645" in prog:
        return "欧美流行经典，听感熟悉、正能量"
    elif "251" in prog:
        return "Jazz 标准进行，专业感强"
    return "好听且通用，适合多种风格"


def _note_to_midi(note: str) -> int:
    base = {"C": 60, "D": 62, "E": 64, "F": 65, "G": 67, "A": 69, "B": 71}
    n = note.strip()
    if n[-1].isdigit():
        oct_diff = int(n[-1]) - 4
        n = n[:-1]
    else:
        oct_diff = 0
    return base.get(n, 60) + oct_diff * 12