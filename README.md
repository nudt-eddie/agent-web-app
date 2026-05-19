# Agent Web App

基于大语言模型的 AI Agent 前端对话平台，支持 Tool Calling、Skill 触发、流式输出（Thinking + 工具调用过程 + 最终回复）。

```
特性：用户系统 · OpenAI 兼容 API · 流式 SSE · 沙箱 Terminal · 可扩展工具/技能系统 · MCP 协议
```

---

## 目录

- [Demo 展示](#demo-展示)
- [快速开始](#快速开始)
- [功能概览](#功能概览)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [用户系统与安全](#用户系统与安全)
- [工具系统](#工具系统)
- [技能系统](#技能系统)
- [MCP 扩展](#mcp-扩展)
- [配置参考](#配置参考)
- [部署指南](#部署指南)
- [故障排查](#故障排查)

---

## Demo 展示

### 1. 登录页

![Login Page](screenshots/01-login.png)

### 2. 聊天界面

![Chat Interface](screenshots/02-chat.png)

### 3. 设置页

![Settings Page](screenshots/03-settings.png)

---

## 快速开始

### 环境要求

- Python ≥ 3.10
- uv（推荐）或 pip

### 启动

```bash
# 一键启动（前端 :8080 + 后端 :8000）
./run.sh

# 指定端口
./run.sh 9000
```

访问 **http://localhost:8080**（或自定义端口）完成注册、设置 API Key 后即可对话。

> **首次使用**：注册账号 → 点击左侧「⚙️ 设置」→ 填入 API Base URL 与 API Key → 开始对话。

---

## 功能概览

| 模块 | 说明 |
|---|---|
| **用户系统** | 注册 / 登录，基于 JWT（HS256，24h 过期），密码 bcrypt 存储 |
| **模型配置** | 每个用户独立配置 API Base URL、模型名、temperature、max_tokens |
| **流式对话** | SSE 实时推送 Thinking、Tool Call、Tool Result、Final 全流程 |
| **工具调用** | 内置 7 个工具：Calculator、Web Search、Web Fetch、File Read/Write/Search、Terminal |
| **技能系统** | 12 个可配置 Skill，通过关键词匹配触发（翻译、代码、数据分析、图像生成等） |
| **MCP 协议** | 预留 Model Context Protocol 扩展接口，可对接任意 MCP Server |
| **会话管理** | 多会话、标题修改、会话历史持久化（SQLite） |

---

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                      Browser (SPA)                       │
│         http://localhost:8080 (frontend_proxy.py)        │
└───────────────────────┬─────────────────────────────────┘
                        │  HTTP / SSE
┌───────────────────────▼─────────────────────────────────┐
│                   Backend  :8000                         │
│                  FastAPI + Uvicorn                       │
│  ┌──────────┐  ┌──────────┐  ┌────────────────────────┐  │
│  │  Auth    │  │ Sessions │  │  /agent/chat (SSE 流)  │  │
│  └──────────┘  └──────────┘  └──────────┬─────────────┘  │
│                                          │                │
│                              ┌───────────▼───────────┐   │
│                              │   Agent Engine        │   │
│                              │   (AsyncOpenAI SDK)   │   │
│                              │   Tool / Skill 调度   │   │
│                              └───────────┬───────────┘   │
└──────────────────────────────────────────┼────────────────┘
                                           │ tool_call
            ┌──────────────────────────────┼──────────────┐
            │          Agent / Tools       │              │
            │  ┌─────────────┐  ┌──────────▼──┐  ┌──────┐ │
            │  │ calculator  │  │   terminal  │  │  ... │ │
            │  │ web_search  │  │  (subprocess)│  │      │ │
            │  │ file_ops    │  └─────────────┘  └──────┘ │
            │  └─────────────┘                             │
            └──────────────────────────────────────────────┘
```

**通信方式：**
- 前端 → 代理服务器（`:8080`）→ FastAPI 后端（`:8000`）
- 代理服务器：`frontend_proxy.py`，纯 Python 无需 Nginx，静态文件 + API 反代
- Agent → LLM 流式 SSE：LLM 输出片段实时推送，前端逐段渲染

---

## 目录结构

```
agent-web-app/
├── run.sh                     # 一键启动脚本
├── frontend_proxy.py          # 静态文件服务 + API 反代（Python）
│
├── backend/                   # FastAPI 后端
│   ├── main.py                # 路由、认证、中间件、Agent 调用入口
│   ├── database.py            # SQLAlchemy ORM、SQLite 数据库、模型
│   ├── models.py              # Pydantic 请求/响应 Schema
│   └── requirements.txt       # 后端依赖
│
├── agent/                     # Agent 核心引擎
│   ├── engine.py              # 流式 Agent 实现（AsyncOpenAI + Tool 调度）
│   ├── requirements.txt       # Agent 依赖
│   │
│   ├── tools/                 # 工具层
│   │   ├── __init__.py        # 工具注册、TOOL_CALLABLE 字典
│   │   ├── registry.py        # @register_tool 装饰器
│   │   ├── calculator.py      # 安全数学计算（AST 白名单）
│   │   ├── web_search.py      # DuckDuckGo 网页搜索
│   │   ├── web_fetch.py       # HTTP 获取并转为纯文本
│   │   ├── file_ops.py        # 文件读写、全文搜索
│   │   └── terminal.py        # 沙箱 Shell 执行（多层安全校验）
│   │
│   ├── skills/                # 技能层
│   │   ├── __init__.py        # 技能注册、列表导出
│   │   ├── registry.py        # @register_skill 装饰器
│   │   ├── translator.py      # 多语言翻译（deep-translator）
│   │   ├── code_assistant.py  # 代码编写与调试
│   │   ├── data_analysis.py   # 数据分析与可视化（pandas/matplotlib）
│   │   ├── image_generator.py # 图像生成
│   │   ├── music_composer.py  # 音乐创作
│   │   ├── video_editor.py    # 视频编辑助手
│   │   ├── paper_search.py    # 学术论文搜索
│   │   ├── paper_read.py      # 论文阅读与解析（pymupdf）
│   │   ├── paper_survey.py    # 文献综述
│   │   ├── web_search_skill.py# 网页搜索封装
│   │   └── environment_info.py# 系统信息（CPU/内存/磁盘）
│   │
│   └── mcp/                   # MCP 协议扩展
│       └── __init__.py        # MCP Server 配置与初始化
│
└── frontend/
    └── index.html             # 单文件 SPA（HTML/CSS/JS，无构建步骤）
```

---

## 用户系统与安全

### 认证机制

| 项目 | 说明 |
|---|---|
| 密码 | bcrypt 哈希，不可逆 |
| Token | JWT（HS256），24h 有效 |
| 存储 | 浏览器 `localStorage`，每次请求携带 `Authorization: Bearer <token>` |
| API Key | 用户自定义，加密存入 SQLite，LLM 调用时动态注入 |

### JWT Secret

> 生产环境 **必须** 修改（请使用足够随机的字符串）：
> ```bash
> export JWT_SECRET="$(openssl rand -hex 32)"
> ./run.sh
> ```

### 密码强度

注册时建议提示用户使用强密码，后端仅作基础长度校验（≥6 字符）。

### 数据库加密（生产建议）

SQLite 文件建议配合 [sqlcipher](https://github.com/sqlcipher/sqlcipher) 或在应用层加密存储敏感数据。

---

## 工具系统

### 内置工具

| 工具 | 功能 | 安全性 |
|---|---|---|
| `calculator` | 安全数学表达式求值 | AST 白名单，仅支持 `+-\*/%\*\*()` 及 math 模块函数 |
| `web_search` | DuckDuckGo 搜索，返回标题+摘要 | 受 Proxy 环境变量控制 |
| `web_fetch` | GET 请求 URL，返回纯文本 | 内容类型校验，最大 8000 字符截断 |
| `file_read` | 读取服务器本地文件 | 敏感路径阻断（40+ 模式），系统目录白名单 |
| `file_write` | 写入本地文件（自动创建父目录） | 敏感路径阻断，系统目录白名单 |
| `file_search` | 按名称或内容递归搜索文件 | 搜索根目录系统目录白名单，最多扫描 5000 个文件 |
| `terminal` | 在服务器执行 Shell 命令 | **多层安全校验**，详见下节 |

### Terminal 沙箱机制

`terminal.py` 在执行前经过 **三层检查**，任意一层失败均拒绝执行：

#### 第 1 层：危险命令模式（正则阻断）

80+ 条正则规则，覆盖以下类别：

- **强制删除**：`rm -rf /`、`rm -rf /etc`、sudo rm
- **Fork 炸弹**：`:(){ :|:& };:`
- **磁盘写入**：`dd of=/dev/sd*`
- **提权**：`sudo`、`su`、`chmod 777`、`chown ...:root`、`setfacl`
- **网络后门**：`nc -e`、`ncat --exec`、Python/Perl/Ruby 动态开端口
- **系统修改**：`iptables`、`firewalld`、包管理强制操作
- **关机重启**：`reboot`、`shutdown`、`init 0/6`
- **文件覆盖**：`> /etc/`、`sed -i`、`tee /etc/`
- **远程下载执行**：`wget ... | sh`、`curl ... | bash`
- **云凭据**：`aws_access_key`、`169.254.169.254` 元数据地址
- **容器逃逸**：`--privileged`、`--cap-add ALL`、`mount --bind /proc`
- **SSH/认证文件**：`authorized_keys`、`/etc/shadow`、`/etc/sudoers`
- **数据库危险操作**：DROP、FLUSHALL、无 WHERE 的 DELETE
- **Git 危险操作**：`filter-branch`、`force push`、`rm -rf .git`

#### 第 2 层：目录白名单

仅允许访问以下目录：`/home`、`/tmp`、`/var/log`、`/etc/nginx`、`/opt`、`/srv`、`/www`。

禁止访问：`/etc/shadow`、`/etc/sudoers`、`/root/.ssh`、`/sys`、`/proc/1`、`/proc/sys`、`/boot/grub`、`/root`。

#### 第 3 层：命令白名单

仅允许调用白名单中的基础命令（60+ 个），包括：`ls`、`git`、`python`、`node`、`docker`、`grep`、`find`、`awk`、`sed`、`curl`、`wget`、`ps`、`df`、`du` 等。

#### 其他限制

- 最大执行时间：默认 30s，最高 120s
- 输出截断：最大 4000 字符
- 所有命令从根目录 `cwd="/"` 执行

### File Ops 敏感路径过滤

`file_ops.py` 对 `file_read`、`file_write`、`file_search` 三个操作统一进行 **两层安全检查**：

#### 第 1 层：敏感文件模式（正则阻断）

40+ 条正则规则，覆盖以下类别：

| 类别 | 典型匹配 |
|---|---|
| 环境变量 & 凭据 | `.env*`、`credentials.json`、`secrets.*`、`config.yaml`、`settings.json` |
| 私钥 / 证书 | `*.pem`、`*.key`、`*.crt`、`*.p12`、`*.jks`、`id_rsa*` |
| SSH | `~/.ssh/`、`authorized_keys` |
| 系统文件 | `/etc/shadow`、`/etc/sudoers`、`/etc/gshadow`、`/etc/security/*` |
| 云平台凭据 | `.aws/credentials`、`.azure/*`、`gcloud/service_account.json` |
| 浏览器凭据 | `.netrc`、`cookies.txt`、`logins.json`、`gnome-keyring` |
| 数据库文件 | `*.db`、`*.sqlite*`、`.pgpass`、`.my.cnf` |
| Docker / 容器 | `.docker/config.json`、`.dockerenv` |

#### 第 2 层：系统目录白名单

禁止作为操作根目录：`/etc/shadow`、`/etc/sudoers`、`/etc/gshadow`、`/etc/security`、`/root/.ssh`、`/root/.aws`、`/root/.azure`、`/.ssh`、`/.aws`、`/.azure`、`.docker`、`/.config/gcloud`、`/proc/1`、`/proc/sys`、`/sys/kernel/security`、`/boot/grub`。

### 添加自定义工具

1. 在 `agent/tools/` 目录创建新工具文件，例如 `my_tool.py`：

```python
from .registry import register_tool

@register_tool(
    name="my_tool",
    description="描述工具用途",
    parameters={
        "type": "object",
        "properties": {
            "arg1": {"type": "string", "description": "参数说明"}
        },
        "required": ["arg1"]
    }
)
def my_tool(arg1: str) -> str:
    # 工具逻辑
    return result
```

2. 在 `agent/tools/__init__.py` 的 `TOOL_DEFINITIONS` 列表追加工具定义（JSON Schema 格式），在 `TOOL_CALLABLE` 字典注册处理函数。

---

## 技能系统

Skill 是 Agent 对话能力的扩展，通过**关键词匹配**在 System Prompt 中激活。无需修改引擎代码，只需注册即可。

### 内置技能

| 技能 | 触发关键词（示例） |
|---|---|
| 翻译 | `翻译`、`translate`、`中英互译` |
| 代码助手 | `写代码`、`代码`、`debug` |
| 数据分析 | `分析数据`、`画图`、`数据可视化` |
| 图像生成 | `生成图片`、`画一张`、`image` |
| 音乐创作 | `作曲`、`写歌`、`music` |
| 视频编辑 | `剪辑视频`、`video` |
| 论文搜索 | `搜论文`、`paper search` |
| 论文阅读 | `读论文`、`paper read` |
| 文献综述 | `文献综述`、`survey` |
| 网页搜索 | `搜索`、`search`、`web search` |
| 系统信息 | `系统信息`、`环境信息`、`environment` |

### 添加自定义技能

1. 在 `agent/skills/` 创建技能文件，使用 `@register_skill` 装饰器注册。
2. 在 `agent/skills/__init__.py` 导入以触发注册。
3. 技能返回结构化提示词，Agent 将其纳入 System Prompt 上下文。

---

## MCP 扩展

MCP（Model Context Protocol）允许将外部工具和服务接入 Agent。

### 配置方法

编辑 `agent/mcp/__init__.py`，取消注释 MCP_SERVERS 配置块，填入对应 MCP Server 的命令或 URL：

```python
MCP_SERVERS = {
    "my_server": {
        "command": ["/path/to/mcp-server", "--arg", "value"],
        # 或：
        # "url": "http://localhost:3000/mcp"
    }
}
```

MCP Server 的工具定义会自动注册到 Agent，在 System Prompt 中可用。

---

## 配置参考

### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `JWT_SECRET` | （空，需手动设置） | JWT 签名密钥，**生产必改**，使用 `openssl rand -hex 32` 生成 |
| `FRONTEND_PORT` | `8080` | 前端代理端口 |
| `BACKEND_PORT` | `8000` | 后端端口 |
| `DATABASE_URL` | `sqlite:///./agent_web.db` | 数据库连接字符串 |
| `HTTP_PROXY` | — | 可选，web_search 工具的 HTTP 代理 |
| `HTTPS_PROXY` | — | 可选，web_search 工具的 HTTPS 代理 |

### 用户端配置（设置页面）

| 配置项 | 说明 |
|---|---|
| API Base URL | OpenAI 兼容 API 地址，如 `https://api.openai.com/v1` |
| API Key | 访问令牌 |
| 模型 | 模型名称，如 `gpt-4o`、`claude-3-sonnet` 等 |
| Temperature | 采样温度，默认 `0.7` |
| Max Tokens | 最大生成 token 数，默认 `4096` |

> 点击「检测」按钮可自动从 API Base URL 获取可用模型列表。

---

## 部署指南

### 开发环境

```bash
./run.sh
```

### 生产环境

#### 1. 修改 JWT Secret

```bash
export JWT_SECRET="$(openssl rand -hex 32)"
./run.sh
```

#### 2. 使用 Gunicorn（推荐生产部署）

```bash
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  backend.main:app
```

#### 3. Nginx 反向代理（可选）

推荐架构：

```
用户 → Nginx (:443 HTTPS) → frontend_proxy (:8080)
                                     ↓ proxy_pass
                               FastAPI (:8000)
```

示例 Nginx 配置片段：
```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header Authorization $http_authorization;
}

location / {
    proxy_pass http://127.0.0.1:8080;
}
```

#### 4. HTTPS

将证书配置在 Nginx 层（推荐），或直接在 `frontend_proxy.py` 前架设 TLS 终止代理。

#### 5. 数据库安全

- SQLite 仅适合开发/小规模使用
- 生产环境建议迁移至 PostgreSQL：将 `DATABASE_URL` 改为 `postgresql://user:pass@host/dbname`
- 对数据库文件进行文件系统级加密

#### 6. 进程管理

推荐使用 systemd 管理服务：

```ini
[Unit]
Description=Agent Web App
After=network.target

[Service]
Environment="JWT_SECRET=your-secret-here"
ExecStart=/path/to/venv/bin/python /path/to/frontend_proxy.py
Restart=always

[Install]
WantedBy=multi-user.target
```

---

## 故障排查

### 启动失败：port already in use

```bash
# 查看端口占用
lsof -i :8080
lsof -i :8000

# 使用其他端口
./run.sh 9000
```

### 注册/登录报错 401

检查前端代理是否正常运行：`curl http://localhost:8080/api/health`

### Terminal 工具提示"命令不在白名单"

确认命令的基础部分在 `ALLOWED_BASE_CMDS` 白名单中。也可在 `terminal.py` 中添加该命令。

### 模型无法连接

1. 确认 API Base URL 正确（需包含 `/v1`）
2. 确认 API Key 有效且未过期
3. 检查网络连通性：`curl -H "Authorization: Bearer YOUR_KEY" YOUR_BASE_URL/models`

### SSE 流式无响应

检查后端日志，确认 Agent Engine 正常初始化、模型服务可达。

### 前端静态资源加载异常

确保通过 `frontend_proxy.py` 访问（不是直接打开 HTML 文件），否则跨域请求会被浏览器拦截。

## 测试截图

### 1. 登录页

![Login Page](screenshots/01-login.png)

### 2. 聊天界面

![Chat Interface](screenshots/02-chat.png)

### 3. 设置页

![Settings Page](screenshots/03-settings.png)

---

## 扩展指南

### 添加新工具

参考 [工具系统 - 添加自定义工具](#添加自定义工具)。

### 添加新技能

参考 [技能系统 - 添加自定义技能](#添加自定义技能)。

### 接入新模型

在设置页面填入对应 API Base URL 与 API Key，无需修改代码。

支持的 API 规范：OpenAI Chat Completions API（同步/流式均支持）。

---

## 许可证

本项目仅供学习和参考，使用者需自行承担使用风险。