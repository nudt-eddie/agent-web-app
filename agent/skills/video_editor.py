"""
video_editor — 视频剪辑助手（FFmpeg 封装）
"""
import subprocess, os, re
from pathlib import Path
from .registry import register_skill

FFMPEG_OK = bool(subprocess.run(["ffmpeg", "-version"], capture_output=True).returncode == 0)


@register_skill(
    name="video_editor",
    description="视频剪辑助手，支持视频剪切、格式转换、添加字幕、特效建议等。基于 FFmpeg。",
    trigger_keywords=["剪辑视频", "视频编辑", "字幕", "特效", "video", "剪辑", "转码", "压缩视频"],
    examples=["剪切视频 0-30秒", "转码为 mp4", "添加字幕"],
)
async def video_editor(task: str, ctx: dict) -> str:
    if not FFMPEG_OK:
        return "错误：FFmpeg 未安装，请先安装 ffmpeg：apt install ffmpeg"

    lines = ["## 🎬 视频处理\n"]

    # 解析 task 提取操作和参数
    op, input_file, output_file, extra = _parse_task(task)

    if not input_file:
        return (
            "请告诉我处理哪个视频，例如：\n"
            "- '剪切 video.mp4 0-30秒 输出为 cut.mp4'\n"
            "- '转码为 mp4: input.avi'\n"
            "- '压缩大小: big.mp4'"
        )

    input_path = Path(input_file).expanduser()
    if not input_path.exists():
        return f"文件不存在：{input_file}"

    try:
        if op == "info":
            info = _get_video_info(input_path)
            lines.append(f"**文件**: {input_path.name}")
            lines.extend(info)
            return "\n".join(lines)

        elif op == "cut":
            out = output_file or input_path.stem + "_cut" + input_path.suffix
            cmd = ["ffmpeg", "-y", "-i", str(input_path), "-ss", str(extra.get("start", 0)),
                   "-t", str(extra.get("duration", 10)), "-c", "copy", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if r.returncode != 0:
                return f"剪切失败：{r.stderr[-500:]}"
            return f"✅ 已剪切，输出：{out}"

        elif op == "transcode":
            out = output_file or input_path.stem + ".mp4"
            cmd = ["ffmpeg", "-y", "-i", str(input_path), "-c:v", "libx264", "-crf", "23",
                   "-c:a", "aac", "-b:a", "128k", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                return f"转码失败：{r.stderr[-500:]}"
            return f"✅ 已转码为 MP4，输出：{out}"

        elif op == "compress":
            out = output_file or input_path.stem + "_comp.mp4"
            cmd = ["ffmpeg", "-y", "-i", str(input_path), "-c:v", "libx264", "-crf", "28",
                   "-preset", "fast", "-c:a", "aac", "-b:a", "96k", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                return f"压缩失败：{r.stderr[-500:]}"
            orig_size = input_path.stat().st_size
            new_size = Path(out).stat().st_size
            ratio = (1 - new_size / orig_size) * 100 if orig_size else 0
            return f"✅ 压缩完成，{_size(orig_size)} → {_size(new_size)}（减少 {ratio:.1f}%）\n输出：{out}"

        elif op == "subtitle":
            # 简单字幕提示
            return (
                "字幕功能需要先识别字幕（whisper）或手动编辑 SRT 文件。\n"
                "FFmpeg 添加字幕示例：\n"
                "```bash\n"
                "ffmpeg -i input.mp4 -vf subtitles=subs.srt output.mp4\n"
                "```"
            )

        else:
            return (
                "支持的视频操作：\n"
                "- **剪切**: '剪切 video.mp4 0-30秒'\n"
                "- **转码 MP4**: '转码: video.avi'\n"
                "- **压缩**: '压缩: big.mp4'\n"
                "- **查看信息**: '查看视频信息 video.mp4'"
            )

    except subprocess.TimeoutExpired:
        return "错误：处理超时（视频较大，请耐心等待）"
    except Exception as e:
        return f"处理出错：{e}"


def _parse_task(task: str) -> tuple:
    op, input_file, output_file = "info", "", ""
    extra = {}

    task_lower = task.lower()
    if "剪切" in task or "cut" in task_lower or "截取" in task:
        op = "cut"
    elif "转码" in task or "transcode" in task_lower:
        op = "transcode"
    elif "压缩" in task:
        op = "compress"
    elif "字幕" in task:
        op = "subtitle"

    for ext in (".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv"):
        m = re.search(rf"[\w./\-]*{ext}\b", task)
        if m:
            if not input_file:
                input_file = m.group()
            elif not output_file:
                output_file = m.group()

    return op, input_file, output_file, extra


def _get_video_info(path: Path) -> list:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            return [f"无法读取视频信息: {r.stderr[-200:]}"]
        import json
        data = json.loads(r.stdout)
        info = []
        for s in data.get("streams", []):
            if s.get("codec_type") == "video":
                info.append(f"- **分辨率**: {s.get('width')}x{s.get('height')}")
                info.append(f"- **编码**: {s.get('codec_name')}")
                info.append(f"- **帧率**: {s.get('r_frame_rate', 'N/A')}")
            elif s.get("codec_type") == "audio":
                info.append(f"- **音频**: {s.get('codec_name')} {s.get('sample_rate', '')}Hz")
        fmt = data.get("format", {})
        info.append(f"- **时长**: {float(fmt.get('duration', 0)):.1f} 秒")
        info.append(f"- **大小**: {_size(int(fmt.get('size', 0)))}")
        return info
    except Exception as e:
        return [f"读取信息出错：{e}"]


def _size(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"