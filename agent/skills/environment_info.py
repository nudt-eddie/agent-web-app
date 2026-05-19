"""
environment_info — 获取系统环境信息
"""
import platform, os, shutil
from datetime import datetime
from .registry import register_skill

try:
    import psutil
except ImportError:
    psutil = None


@register_skill(
    name="environment_info",
    description="获取当前系统的软硬件环境信息，包括 CPU、内存、磁盘、Python 版本等。",
    trigger_keywords=["系统信息", "环境", "服务器状态", "system info", "environment", "查看配置", "硬件"],
    examples=["查看系统环境", "我的服务器配置怎么样"],
)
async def environment_info(task: str, ctx: dict) -> str:
    lines = ["## 🖥️ 系统环境信息\n"]

    # 基本信息
    lines.append("### 基本信息")
    lines.append(f"- **主机名**: {platform.node()}")
    lines.append(f"- **操作系统**: {platform.platform()}")
    lines.append(f"- **架构**: {platform.machine()} ({platform.processor() or 'unknown'})")
    lines.append(f"- **Python 版本**: {platform.python_version()}")
    lines.append(f"- **当前时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # CPU
    lines.append("\n### 🧠 CPU")
    lines.append(f"- **型号**: {platform.processor() or 'N/A'}")
    if psutil:
        lines.append(f"- **核心数**: {psutil.cpu_count(logical=False)} 物理 / {psutil.cpu_count(logical=True)} 逻辑")
        lines.append(f"- **当前占用**: {psutil.cpu_percent(interval=0.5)}%")
        freq = psutil.cpu_freq()
        if freq:
            lines.append(f"- **频率**: {freq.current:.0f} MHz")
    else:
        lines.append(f"- **核心数**: {os.cpu_count()}")

    # 内存
    if psutil:
        mem = psutil.virtual_memory()
        lines.append("\n### 💾 内存")
        lines.append(f"- **总计**: {_size(mem.total)}")
        lines.append(f"- **已用**: {_size(mem.used)} ({mem.percent}%)")
        lines.append(f"- **可用**: {_size(mem.available)}")
        lines.append(f"- **使用率**: {mem.percent}%")
        if mem.percent > 80:
            lines.append("⚠️ 内存使用率较高，建议关注")

    # 磁盘
    lines.append("\n### 💿 磁盘")
    try:
        for part in (psutil.disk_partitions() if psutil else []):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                lines.append(f"- **{part.mountpoint}** ({part.fstype}): {_size(usage.total)} / 已用 {usage.percent}%")
            except PermissionError:
                pass
    except Exception:
        pass

    # 网络
    if psutil:
        net = psutil.net_io_counters()
        lines.append("\n### 🌐 网络")
        lines.append(f"- **发送**: {_size(net.bytes_sent)}")
        lines.append(f"- **接收**: {_size(net.bytes_recv)}")

    # 负载
    if hasattr(os, 'getloadavg'):
        load = os.getloadavg()
        lines.append(f"\n### 📊 负载 (1/5/15 min): {load[0]:.2f} / {load[1]:.2f} / {load[2]:.2f}")

    return "\n".join(lines)


def _size(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"