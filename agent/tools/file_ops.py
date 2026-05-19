"""
file_ops — 文件读写和搜索（含敏感路径过滤）
"""
import os, re
from pathlib import Path
from .registry import register_tool

MAX_LINES = 1000

# ─── 敏感路径阻断 ─────────────────────────────────────────────────────────────

# 禁止读写/搜索的路径模式（正则，不区分大小写）
SENSITIVE_PATTERNS = [
    # 环境变量 & 凭据文件
    r"\.env(\.local|\.development|\.production|\.\w+)?$",
    r"\.env\.example$",
    r"credentials\.json$",
    r"secrets\.json$",
    r"token[s]?\.(json|txt|yaml|yml)$",
    r"\. credentials$",
    r"secrets\.ya?ml$",
    r"config\.ya?ml$",
    r"config\.json$",
    r"settings\.ya?ml$",
    r"settings\.json$",
    # 私钥 / 证书
    r"\.pem$",
    r"\.key$",
    r"\.crt$",
    r"\.p12$",
    r"\.jks$",
    r"\.pfx$",
    r"\.keystore$",
    r"\.truststore$",
    r"(^|/)id_(rsa|ed25519|ecdsa|dsa)($|\.)",
    r"\.github/credentials$",
    # Git 凭据 & 历史
    r"\.git-credentials$",
    r"\.gitconfig$",
    r"\.gitignore$",
    # SSH
    r"\.ssh/",
    r"authorized_keys$",
    r"\.ssh$",
    # 系统关键文件
    r"^/etc/shadow$",
    r"^/etc/sudoers",
    r"^/etc/passwd$",
    r"^/etc/group$",
    r"^/etc/gshadow$",
    r"^/etc/security/",
    r"^/root/",
    # 浏览器 & 桌面凭据
    r"\.netrc$",
    r"cookies\.txt$",
    r"places\.sqlite$",
    r"logins\.json$",
    r"\.kwallet",
    r"gnome-keyring",
    r"keychain",
    r"Keychain",
    # 数据库文件
    r"\.db$",
    r"\.sqlite$",
    r"\.sqlite3$",
    r"\.pgpass$",
    r"\.my\.cnf$",
    r"\.mongo\.conf",
    # Docker / 容器
    r"\.docker/config\.json$",
    r"\.dockerenv$",
    # 云平台凭据
    r"\.aws/credentials$",
    r"\.aws/config$",
    r"\.azure/",
    r"\.config/gcloud/",
    r"application_credentials\.json$",
    r"service_account\.json$",
    # 压缩包中的敏感文件（递归）
    r"\.tar\.gz$",
    r"\.zip$",
    r"\.7z$",
    r"\.rar$",
    # 各类 token / session 文件
    r"\.session$",
    r"\.cookie$",
    r"\.cache/.*token",
    # 临时密钥
    r"tmp.*key",
    r"temp.*secret",
]


def _is_sensitive_path(path: str) -> str | None:
    """检测路径是否敏感；返回 None 表示安全，返回 str 表示拦截原因"""
    path_lc = path.lower()
    for pattern in SENSITIVE_PATTERNS:
        if re.search(pattern, path_lc):
            return f"路径 '{path}' 包含敏感内容（匹配模式：{pattern}），禁止操作"
    return None


def _check_path_access(path: str) -> str | None:
    """通用路径安全检查：禁止访问系统关键目录"""
    try:
        resolved = Path(path).expanduser().resolve()
    except Exception:
        return None  # 无法解析则放行，由后续文件系统权限兜底

    for forbid_prefix in (
        "/etc/shadow",
        "/etc/sudoers",
        "/etc/gshadow",
        "/etc/security",
        "/root/.ssh",
        "/root/.aws",
        "/root/.azure",
        "/.ssh",
        "/.aws",
        "/.azure",
        "/.docker",
        "/.config/gcloud",
        "/proc/1",
        "/proc/sys",
        "/sys/kernel/security",
        "/boot/grub",
    ):
        if str(resolved).startswith(forbid_prefix):
            return f"禁止访问系统保护路径：{forbid_prefix}"
    return None


@register_tool(
    name="file_read",
    description="读取本地文件内容。支持任意文本文件。超过 1000 行自动截断。",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "文件路径，例如 '/home/user/project/README.md'",
            },
            "limit": {
                "type": "integer",
                "description": "最多读取行数，默认 1000",
                "default": 1000,
            },
        },
        "required": ["path"],
    },
)
def file_read(path: str, limit: int = MAX_LINES) -> str:
    # 安全检查
    reason = _is_sensitive_path(path) or _check_path_access(path)
    if reason:
        return f"🚫 禁止读取：{reason}"

    p = Path(path).expanduser()
    if not p.exists():
        return f"错误：文件不存在 '{path}'"
    if not p.is_file():
        return f"错误：'{path}' 不是普通文件"
    try:
        size = p.stat().st_size
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        truncated = len(lines) > limit
        if truncated:
            lines = lines[:limit]
        content = "\n".join(lines)
        prefix = f"[共 {len(lines)} 行，已截断（原始 {size} 字节）]\n" if truncated else f"[{len(lines)} 行，{size} 字节]\n"
        return prefix + content
    except PermissionError:
        return f"错误：没有权限读取 '{path}'"
    except Exception as e:
        return f"错误：{e}"


@register_tool(
    name="file_write",
    description="写入内容到本地文件。自动创建父目录。content 可以是字符串或换行分隔的多行文本。",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "目标文件路径，例如 '/tmp/test.txt'",
            },
            "content": {
                "type": "string",
                "description": "要写入的内容，换行符 \\n 表示换行",
            },
        },
        "required": ["path", "content"],
    },
)
def file_write(path: str, content: str) -> str:
    # 安全检查
    reason = _is_sensitive_path(path) or _check_path_access(path)
    if reason:
        return f"🚫 禁止写入：{reason}"

    p = Path(path).expanduser()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        size = p.stat().st_size
        lines = content.count("\n") + 1
        return f"✅ 已写入 {lines} 行，{size} 字节到 {path}"
    except PermissionError:
        return f"错误：没有写权限 '{path}'"
    except Exception as e:
        return f"错误：{e}"


@register_tool(
    name="file_search",
    description="在指定目录下递归搜索文件。可按文件名模式或文件内容关键词匹配。",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词（文件名或文件内容）",
            },
            "root": {
                "type": "string",
                "description": "搜索根目录，默认 '.'（项目根目录）",
                "default": ".",
            },
            "ext": {
                "type": "string",
                "description": "限定文件扩展名，例如 'py' 或 'py,txt'（逗号分隔），默认不限制",
                "default": "",
            },
        },
        "required": ["query"],
    },
)
def file_search(query: str, root: str = ".", ext: str = "") -> str:
    # 安全检查：禁止从敏感目录开始搜索
    reason = _check_path_access(root)
    if reason:
        return f"🚫 禁止搜索：{reason}"

    p = Path(root).expanduser().resolve()
    if not p.exists():
        return f"错误：目录不存在 '{root}'"

    exts = [e.strip(".") for e in ext.split(",") if e.strip()] if ext else []
    results = []
    max_results = 50

    try:
        for i, entry in enumerate(p.rglob("*")):
            if i > 5000:
                break
            if not entry.is_file():
                continue
            if exts and entry.suffix.lstrip(".") not in exts:
                continue

            name = entry.name.lower()
            if query.lower() in name:
                rel = entry.relative_to(p)
                results.append(f"  📄 {rel} ({entry.stat().st_size} bytes)")
                continue

            if entry.stat().st_size > 5 * 1024 * 1024:
                continue  # 跳过 > 5MB
            try:
                text = entry.read_text(encoding="utf-8", errors="replace")
                if query in text:
                    rel = entry.relative_to(p)
                    line_no = text[: text.index(query)].count("\n") + 1
                    results.append(f"  📄 {rel}:{line_no} ({entry.stat().st_size} bytes)")
            except Exception:
                pass

            if len(results) >= max_results:
                break

        if not results:
            return f"未找到包含 '{query}' 的文件（已扫描 {p} 下 5000+ 文件）"
        header = f"在 {p} 下找到 {len(results)} 个结果：\n"
        return header + "\n".join(results[:max_results])
    except PermissionError:
        return f"错误：没有权限访问 '{root}'"
    except Exception as e:
        return f"错误：{e}"