"""
data_analysis — 数据分析与可视化
"""
import os, json, re
from pathlib import Path
from .registry import register_skill

try:
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_PLOT = True
except ImportError:
    HAS_PLOT = False
    pd = None


CHART_TYPES = ["折线图", "柱状图", "饼图", "散点图", "直方图"]


@register_skill(
    name="data_analysis",
    description="数据分析与可视化，支持统计分析、数据清洗、图表生成。",
    trigger_keywords=["分析数据", "数据可视化", "统计", "分析", "chart", "图表", "数据分析", "画图"],
    examples=["分析这个CSV文件", "画一个柱状图", "统计数据分布"],
)
async def data_analysis(task: str, ctx: dict) -> str:
    if pd is None:
        return "错误：pandas 未安装（pip install pandas matplotlib）"

    lines = ["## 📊 数据分析结果\n"]

    # 解析任务：从 task 中提取文件名和分析类型
    filename, chart_type = _parse_task(task)

    if not filename:
        # 没有文件名，尝试从历史中找最近的 CSV
        return (
            "请告诉我分析哪个文件，例如：\n"
            "- '分析 data/sales.csv'\n"
            "- '画柱状图 reports/test.csv'\n"
            "- '统计当前目录的 CSV 文件'\n"
        )

    filepath = Path(filename).expanduser()
    if not filepath.exists():
        return f"文件不存在：{filename}"

    try:
        df = pd.read_csv(filepath)
        lines.append(f"### 📁 {filepath.name}\n")
        lines.append(f"- **行数**: {len(df)}")
        lines.append(f"- **列数**: {len(df.columns)}")
        lines.append(f"- **列名**: `{', '.join(df.columns)}`\n")

        # 数值列统计
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        if numeric_cols:
            lines.append("### 📈 数值统计\n")
            stats = df[numeric_cols].describe().round(2).to_string()
            lines.append(f"```\n{stats}\n```\n")

        # 非数值列
        str_cols = df.select_dtypes(include="object").columns.tolist()
        if str_cols:
            lines.append(f"### 🔤 文本列: `{', '.join(str_cols)}`\n")
            for col in str_cols[:3]:
                top = df[col].value_counts().head(3)
                lines.append(f"**{col}** 最多: {dict(top)}")

        # 图表生成
        if any(ct in task for ct in CHART_TYPES) and numeric_cols:
            chart_path = _generate_chart(df, numeric_cols, chart_type, filepath.stem)
            if chart_path:
                lines.append(f"\n### 📉 图表\n![{chart_type}](file://{chart_path})")
                lines.append(f"\n图表已保存到: `{chart_path}`")

        return "\n".join(lines)

    except Exception as e:
        return f"分析出错：{e}"


def _parse_task(task: str) -> tuple[str, str]:
    filename = ""
    chart_type = "折线图"

    for kw in CHART_TYPES:
        if kw in task:
            chart_type = kw
            break

    # 常见文件路径模式
    for ext in (".csv", ".xlsx", ".json", ".txt"):
        m = re.search(rf"[\w./\-]{5,}\{ext}\b", task)
        if m:
            filename = m.group()
            break

    return filename, chart_type


def _generate_chart(df, numeric_cols, chart_type, base_name):
    if not HAS_PLOT:
        return None
    try:
        col = numeric_cols[0]
        save_path = f"/tmp/chart_{base_name}_{col}.png"
        plt.figure(figsize=(10, 5))

        if chart_type == "柱状图":
            df[col].head(20).plot(kind="bar", color="steelblue")
        elif chart_type == "饼图":
            df[col].value_counts().head(10).plot(kind="pie", autopct="%1.1f%%")
        elif chart_type == "散点图":
            if len(numeric_cols) > 1:
                df.plot(x=numeric_cols[0], y=numeric_cols[1], kind="scatter", alpha=0.5)
        elif chart_type == "直方图":
            df[col].plot(kind="hist", bins=30, color="steelblue", alpha=0.7)
        else:  # 折线图
            df[col].plot(kind="line", color="steelblue")

        plt.title(f"{chart_type} - {col}")
        plt.tight_layout()
        plt.savefig(save_path, dpi=100)
        plt.close()
        return save_path
    except Exception:
        return None