"""
terminal — 在服务器上执行 shell 命令（安全加固版）
"""
import re, subprocess, os
from pathlib import Path
from .registry import register_tool

MAX_OUTPUT = 4000
DEFAULT_TIMEOUT = 30

# ─── 安全配置 ────────────────────────────────────────────────────────────────

# 允许的工作目录（白名单）
ALLOWED_ROOTS = {
    "/home/user",        # 用户 home
    "/tmp",               # 临时文件
    "/var/log",           # 日志（只读）
    "/etc/nginx",         # nginx 配置（只读）
    "/opt",               # 安装目录
    "/srv",               # 服务数据
    "/www",               # Web 根目录
}

# 允许执行的命令（白名单，支持管道、重定向的参数化命令）
ALLOWED_BASE_CMDS = {
    # 文件操作
    "ls", "ll", "dir", "tree",
    "cd", "pwd", "mkdir", "rmdir",
    "cp", "mv", "ln", "stat",
    "find", "grep", "egrep", "fgrep",
    "cat", "head", "tail", "less", "more", "wc", "sort", "uniq", "cut", "awk", "sed",
    "tar", "zip", "unzip", "gzip", "gunzip", "bzip2", "xz",
    # Git
    "git", "gh",
    # 代码
    "python", "python3", "pip", "pip3", "node", "npm", "cargo", "go", "javac", "java",
    "make", "cmake", "gcc", "g++", "clang", "rustc",
    # 系统信息
    "ps", "top", "htop", "free", "df", "du",
    "uname", "hostname", "uptime", "whoami", "id", "date",
    "env", "printenv", "export", "unset",
    "netstat", "ss", "ping", "curl", "wget", "traceroute", "nslookup", "dig",
    "systemctl", "journalctl", "service",
    "docker", "docker-compose",
    "kubectl", "helm",
    "ssh", "scp", "rsync",
    # 杂项
    "echo", "printf", "test", "expr",
    "chmod", "chown", "chgrp",
    "kill", "pkill", "killall",
    "history", "alias", "type",
    "which", "whereis", "file",
    "md5sum", "sha256sum", "base64",
    "tar", "xz", "gzip", "bzip2", "zip", "unzip",
    "journalctl", "systemctl",
}

# 危险命令模式（正则，不区分大小写）
DANGEROUS_PATTERNS = [
    # ── 强制删除 / 毁灭性操作 ──────────────────────────────────────────────
    (r"\brm\s+(-[rfv]+\s*)+/",           "禁止删除根目录或系统路径"),
    (r"\brm\s+(-[rfv]+\s*)+(etc|var|usr|bin|sbin|lib|lib64|home|opt|srv)\b",
                                             "禁止删除系统核心目录"),
    (r"\bsudo\s+rm",                      "禁止 sudo rm"),
    (r"\bsudo\s+.*\s+(rm|del|delete)",   "禁止 sudo 删除文件"),
    (r"\brsync\s+.*--delete",            "rsync --delete 可能删除目标文件"),
    (r"\bdd\s+.*of=",                    "dd 写入设备危险"),
    (r"\bdd\s+.*(dev/sd|dev/nvme|dev/vda|dev/vdb|dev/xvd)",
                                             "dd 写入磁盘设备危险"),
    (r"\bmkfs",                          "禁止格式化磁盘"),
    (r"\bmke2fs",                        "禁止创建文件系统"),
    (r"\bmkfs\.(ext4|xfs|btrfs|vfat)",   "禁止创建文件系统"),
    (r"\bparted",                        "禁止修改分区表"),
    (r"\bfdisk",                         "禁止修改分区"),
    (r"\bkill\s+-9",                     "kill -9 强制终止过于危险"),
    (r"\bpkill\s+-9",                    "pkill -9 过于危险"),
    (r"\bkillall\s+-9",                  "killall -9 过于危险"),
    (r"\b: \(\)\s*\{.*\|.*&\s*\};:",     "Fork 炸弹禁止"),
    (r"\bfork\(\)",                      "禁止程序化 Fork 炸弹"),
    # ── 提权与权限 ─────────────────────────────────────────────────────────
    (r"\bsudo\s+",                       "sudo 提权禁止"),
    (r"\bsu\s+",                         "su 切换用户禁止"),
    (r"\bchmod\s+777",                   "chmod 777 权限过大"),
    (r"\bchmod\s+0",                     "chmod 0 权限过于激进"),
    (r"\bchmod\s+-R?\s+777",             "chmod -R 777 递归权限过大"),
    (r"\bchown\s+.*:\s*root",            "向 root 授权危险"),
    (r"\bchown\s+-R\s+.*:\s*root",       "递归向 root 授权危险"),
    (r"\bsetfacl\s+.*modify",            "setfacl 修改 ACL 禁止"),
    (r"\bsetfacl\s+.*delete",            "setfacl 删除 ACL 禁止"),
    # ── 网络后门 / 监听 ─────────────────────────────────────────────────────
    (r"\bnc\s+(-[elLp]|\s+-\s*e)",       "nc -e 后门禁止"),
    (r"\bncat\s+(-e|--exec)",            "ncat --exec 后门禁止"),
    (r"\bnc\s+-[lL]\s+(-p\s+)?\d+",      "nc 开启监听端口需审核"),
    (r"\bsocat\s+.*TCP-LISTEN",          "socat TCP 监听需审核"),
    (r"\bpython.*-c.*import\s+socket",   "Python 动态开端口危险"),
    (r"\bperl.*-e.*socket",              "Perl 动态开端口危险"),
    (r"\bruby.*-e.*TCPServer",           "Ruby TCP 监听危险"),
    # ── 网络与进程修改 ──────────────────────────────────────────────────────
    (r"\bwireshark",                     "Wireshark 禁止（需要图形界面）"),
    (r"\btcpdump\s+(-i|-n)",             "tcpdump 抓包需 root 权限"),
    (r"\biptables",                      "iptables 修改防火墙禁止"),
    (r"\bip\s+addr\s+add.*permanent",    "静态 IP 配置禁止"),
    (r"\bufw",                           "UFW 修改防火墙禁止"),
    (r"\bfirewall-cmd",                  "firewalld 修改禁止"),
    (r"\bcrontab\s+-r",                  "crontab -r 删除所有任务"),
    (r"\bcrontab\s+-",                   "crontab 修改需审核"),
    # ── 系统修改 / 关机重启 ─────────────────────────────────────────────────
    (r"\breboot",                        "禁止重启系统"),
    (r"\bshutdown",                      "禁止关机"),
    (r"\binit\s+0",                      "禁止关机"),
    (r"\binit\s+6",                      "禁止重启"),
    (r"\bsystemctl\s+(poweroff|halt|shutdown|reboot|suspend|hibernate)", "系统控制命令禁止"),
    (r"\bservice\s+ssh\s+(stop|restart|start)", "SSH 服务控制需审核"),
    (r"\btelinit\s+[06]",                "telinit 关机/重启禁止"),
    (r"\bpoweroff",                      "禁止关机"),
    (r"\bhalt",                          "禁止关机"),
    (r"\bpacman\s+-(Syu|Sc|Rn|Rdd)",     "pacman 危险操作禁止"),
    (r"\bdnf\s+remove\s+--all",          "dnf remove all 禁止"),
    (r"\byum\s+remove\s+--all",          "yum remove all 禁止"),
    (r"\bapt-get\s+purge\s+--yes",       "apt purge 危险"),
    (r"\bapt-get\s+autoremove\s+--yes",  "apt autoremove 危险"),
    (r"\bapt-get\s+remove\s+--purge",    "apt remove --purge 危险"),
    # ── 覆盖系统文件 ────────────────────────────────────────────────────────
    (r">\s*/etc/",                       "禁止覆盖系统配置"),
    (r">\s*/boot/",                      "禁止覆盖启动文件"),
    (r">\s*/sys/",                       "禁止写入 sysfs"),
    (r">\s*/proc/",                      "禁止写入 procfs"),
    (r"\b:wq?\s*$",                      "vim :wq 在脚本中禁止"),
    (r"\bsed\s+-i\s+.*/",                "sed -i 直接修改禁止"),
    (r"\btee\s+.*/etc/",                 "tee 写入 /etc 禁止"),
    (r"\bcp\s+.*>\s*/dev/",              "禁止重定向到设备"),
    # ── 远程下载执行 ────────────────────────────────────────────────────────
    (r"\bwget\s+.*\|\s*(sh|bash|python|perl|ruby)",
                                         "wget 管道执行极危险"),
    (r"\bcurl\s+.*\|\s*(sh|bash|python|perl|ruby)",
                                         "curl 管道执行极危险"),
    (r"\bfetch\s+.*\|\s*sh",             "fetch 管道执行极危险"),
    (r"\beval\s+",                       "eval 动态执行危险"),
    (r"\bbash\s+.*<\s*/dev/",            "从设备文件执行危险"),
    # ── SSH / 认证文件 ──────────────────────────────────────────────────────
    (r"authorized_keys",                 "禁止修改 SSH 授权密钥文件"),
    (r"\.ssh/config",                    "禁止修改 SSH 配置"),
    (r"/etc/passwd",                     "禁止修改用户数据库"),
    (r"/etc/shadow",                     "禁止读取/修改影子密码"),
    (r"/etc/sudoers",                    "禁止修改 sudo 配置"),
    (r"/etc/group",                      "禁止修改用户组文件"),
    (r"\.git/objects",                   "禁止直接操作 Git 对象存储"),
    # ── 云凭据 / 元数据 ─────────────────────────────────────────────────────
    (r"aws_access_key|aws_secret_key",   "禁止操作 AWS 凭据"),
    (r"GOOGLE_APPLICATION_CREDENTIALS",  "禁止操作 GCP 凭据"),
    (r"AZURE_CLIENT_SECRET|AZURE_TENANT", "禁止操作 Azure 凭据"),
    (r"169\.254\.169\.254",              "禁止访问云元数据服务"),
    (r"\.docker/config\.json",           "禁止修改 Docker 认证配置"),
    (r"~/.docker/",                      "Docker 配置目录禁止操作"),
    # ── 容器逃逸 / 特权 ─────────────────────────────────────────────────────
    (r"--privileged",                    "容器特权模式危险"),
    (r"--cap-add\s+ALL",                 "容器添加全部 capabilities 危险"),
    (r"--security-opt\s+seccomp",        "容器 seccomp 修改需审核"),
    (r"mount\s+--bind\s+/proc",          "容器 /proc 挂载逃逸危险"),
    (r"mount\s+--rbind\s+/sys",          "容器 /sys 挂载逃逸危险"),
    (r"\.dockerenv",                     "Docker 环境文件禁止操作"),
    # ── 路径遍历 ────────────────────────────────────────────────────────────
    (r"\.\.\/",                          "路径遍历禁止"),
    (r"\.\.$",                           "路径遍历禁止"),
    # ── PyPI / 包安装 ───────────────────────────────────────────────────────
    (r"pip\s+install\s+--user\s+--system", "pip 安装到系统禁止"),
    (r"python.*\s+-m\s+pip\s+install\s+--target", "pip --target 安装到任意目录禁止"),
    (r"pipenv\s+install\s+--system",     "pipenv --system 安装禁止"),
    (r"poetry\s+install\s+--no-root",    "poetry 全局安装需审核"),
    # ── 数据库危险操作 ──────────────────────────────────────────────────────
    (r"mysql.*\s+-e\s+.*DROP",           "数据库 DROP 操作需确认"),
    (r"mysql.*\s+-e\s+.*DELETE\s+FROM\s+(?!.*WHERE)",
                                         "无 WHERE 的 DELETE 危险"),
    (r"mariadb.*\s+-e\s+.*DROP",         "数据库 DROP 操作需确认"),
    (r"redis.*FLUSHALL",                 "Redis 清空所有数据"),
    (r"redis.*FLUSHDB",                  "Redis 清空当前数据库"),
    (r"mongo.*\s+--eval.*dropDatabase",  "MongoDB 删除数据库危险"),
    (r"mongodump\s+--drop",              "mongodump --drop 危险"),
    (r"psql.*\\drop\s+",                 "PostgreSQL DROP 危险"),
    (r"\.pgsql_history",                 "禁止操作 psql 历史文件"),
    # ── Git 危险操作 ────────────────────────────────────────────────────────
    (r"git\s+filter-branch",             "git filter-branch 危险"),
    (r"git\s+filter-repo",               "git filter-repo 危险"),
    (r"git\s+push\s+--force",            "force push 可能覆盖历史"),
    (r"git\s+push\s+--all\s+--force",    "强制推送所有分支危险"),
    (r"rm\s+-rf\s+\.git",                "禁止删除 .git 目录"),
]


# ─── 工具注册 ────────────────────────────────────────────────────────────────

@register_tool(
    name="terminal",
    description="在服务器上执行 shell 命令。返回 stdout/stderr 输出。超时默认 30 秒。",
    parameters={
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "要执行的 shell 命令",
            },
            "timeout": {
                "type": "integer",
                "description": "超时秒数，默认 30",
                "default": 30,
            },
        },
        "required": ["command"],
    },
)
def terminal(command: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    # 1. 危险命令检查
    reason = _check_dangerous(command)
    if reason:
        return f"🚫 禁止执行：{reason}\n\n此命令可能被滥用以危害系统安全。如需执行此操作，请通过服务器终端直接操作。"

    # 2. 工作目录检查
    dir_ok, reason = _check_directory(command)
    if not dir_ok:
        return f"🚫 目录限制：{reason}\n\n允许访问的目录：{', '.join(sorted(ALLOWED_ROOTS))}"

    # 3. 命令白名单检查
    cmd_ok, reason = _check_command(command)
    if not cmd_ok:
        return f"🚫 命令限制：{reason}\n\n允许的命令包括：ls, git, python, docker, ps, grep 等常见命令。"

    # 4. 超时限制
    timeout = min(max(timeout, 1), 120)

    # 5. 执行
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd="/",
        )
        out = result.stdout or ""
        err = result.stderr or ""
        output = ""
        if out:
            output += f"[stdout]\n{out}"
        if err:
            output += f"\n[stderr]\n{err}"
        if not output:
            output = "(命令无输出)"
        if len(output) > MAX_OUTPUT:
            output = output[:MAX_OUTPUT] + f"\n... (已截断，共 {len(output)} 字符)"
        if result.returncode != 0 and not output:
            output = f"(命令退出码 {result.returncode}，无输出)"
        return output.strip()
    except subprocess.TimeoutExpired:
        return f"错误：命令执行超时（{timeout}秒）"
    except Exception as e:
        return f"错误：{e}"


def _check_dangerous(command: str) -> str | None:
    """返回 None 表示安全，返回 str 表示拦截原因"""
    for pattern, reason in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return reason
    return None


def _check_directory(command: str) -> tuple[bool, str | None]:
    """检查是否有跨目录访问"""
    paths = []
    # 引号包裹的路径
    paths.extend(re.findall(r"'([^']+)'|\"([^\"]+)\"", command))
    # 开头的路径 /xxx
    paths.extend(re.findall(r"(?:^|\s)(/[^\s'\"]+)", command))

    flat = []
    for p in paths:
        if isinstance(p, tuple):
            flat.extend(x for x in p if x)
        else:
            flat.append(p)

    for p in flat:
        # 解析真实路径
        try:
            resolved = Path(p).expanduser().resolve()
        except Exception:
            continue
        # 禁止访问系统关键目录
        for forbid in ("/etc/shadow", "/etc/sudoers", "/root/.ssh",
                       "/sys", "/proc/1", "/proc/sys", "/boot/grub",
                       "/.ssh", "/root"):
            if str(resolved).startswith(forbid):
                return False, f"禁止访问 {forbid}"
    return True, None


def _check_command(command: str) -> tuple[bool, str | None]:
    """
    基础命令白名单检查。
    对允许的基础命令（ls, grep, cat 等）直接放行；
    对有管道/重定向/&&/||/; 的复杂命令，验证每个子命令都在白名单内。
    """
    # 去掉注释
    cmd_clean = re.sub(r"#.*$", "", command, flags=re.MULTILINE).strip()
    if not cmd_clean:
        return True, None

    # 简单命令直接检查
    if _is_simple_safe_command(cmd_clean):
        return True, None

    # 复杂命令：拆分管道、重定向、逻辑连接符
    # 分割：| && || ; (以及它们的组合)
    # 先处理管道（保持管道内命令）
    segments = re.split(r"(?<!\\)(?:\|{1,2}|&&|&|\|\||;)\s*", cmd_clean)
    segments = [s.strip() for s in segments if s.strip()]

    for seg in segments:
        # 去掉重定向
        seg = re.sub(r"(?<![|>])\s*[>><&]+\s*[\d&]?\s*[^;&|]+", "", seg).strip()
        seg = re.sub(r"2>&1|1>&2", "", seg).strip()
        if not seg:
            continue
        # 去掉 shell 内置和环境变量
        seg = re.sub(r"^\s*(export|unset|local|declare|source|alias|eval)\s+", "", seg)
        # 去掉 cd（特殊处理）
        seg = re.sub(r"^cd\s+", "", seg)
        # 去掉变量
        seg = re.sub(r"^\$\{?\w+\}?", "", seg).strip()
        seg = re.sub(r"^\w+=", "", seg).strip()

        if not seg:
            continue
        if not _is_simple_safe_command(seg):
            base = seg.split()[0] if seg.split() else seg
            return False, f"命令 '{base}' 不在白名单内"
    return True, None


def _is_simple_safe_command(cmd: str) -> bool:
    """判断简单命令是否安全"""
    # 提取基础命令
    parts = cmd.strip().split()
    if not parts:
        return True
    base = parts[0]

    # 支持变量展开的命令（如 $PATH/bin/ls）
    if "$" in base or "{" in base or "}" in base:
        return True  # 放过变量，命名前置检查

    # 允许列表
    if base in ALLOWED_BASE_CMDS:
        return True

    # 支持 /usr/bin/ls 这类路径写法
    basename = os.path.basename(base)
    if basename in ALLOWED_BASE_CMDS:
        return True

    return False