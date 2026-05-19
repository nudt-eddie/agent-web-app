#!/bin/bash
# Agent Web App — 一键启动
#
# 首次使用前，请先配置 config.local.yaml（见 .gitignore，不会被提交）:
#   jwt:
#     secret: $(openssl rand -hex 32)
#   agent:
#     default_model: "your-model-name"
#     default_base_url: "https://api.example.com/v1"
#     default_api_key: "sk-your-key"
#
# 也可通过环境变量传入：
#   export JWT__SECRET=$(openssl rand -hex 32)
#   ./run.sh

set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

FRONTEND_PORT="${1:-8080}"

# ── 颜色 ──
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

echo -e "${GREEN}════════════════════════════════════${NC}"
echo -e "${GREEN}  AI Agent Web App 启动脚本${NC}"
echo -e "${GREEN}════════════════════════════════════${NC}"

# ── JWT_SECRET 检查 ──
# 优先级：环境变量 > config.local.yaml > 空（启动时会退出）
if [ -z "$JWT_SECRET" ]; then
  # 从 config.local.yaml 读取（如果存在且有值）
  JWT_SECRET=$("$APP_DIR/venv/bin/python" -c "
import yaml, os
from pathlib import Path
p = Path('$APP_DIR/config.local.yaml')
if p.exists():
    with open(p) as f:
        cfg = yaml.safe_load(f) or {}
    print(cfg.get('jwt', {}).get('secret', '') or os.environ.get('JWT_SECRET', ''))
else:
    print(os.environ.get('JWT_SECRET', ''))
" 2>/dev/null || echo "")
fi

if [ -z "$JWT_SECRET" ]; then
  echo -e "${RED}✗ JWT_SECRET 未配置${NC}"
  echo ""
  echo "首次使用请选择以下方式之一配置 JWT 密钥："
  echo ""
  echo "方式 1 — 创建 config.local.yaml（推荐，不会被 git 提交）:"
  echo "  $ nano config.local.yaml"
  echo "  # 填入:"
  echo "  jwt:"
  echo "    secret: $(openssl rand -hex 32)"
  echo ""
  echo "方式 2 — 导出环境变量:"
  echo "  $ export JWT_SECRET=\$(openssl rand -hex 32)"
  echo "  $ ./run.sh"
  echo ""
  exit 1
fi

# ── Python 环境检查 ──
if ! command -v python3 &>/dev/null; then
  echo -e "${RED}✗ 未找到 python3${NC}"
  exit 1
fi

# ── 创建虚拟环境（如需要）──
if [ ! -d "venv" ]; then
  echo -e "${YELLOW}→ 创建虚拟环境 venv ...${NC}"
  python3 -m venv venv
fi

# ── 安装依赖 ──
echo -e "${YELLOW}→ 安装 Python 依赖 ...${NC}"
"$APP_DIR/venv/bin/pip" install -q PyYAML
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/agent/requirements.txt"

# ── 启动后端 ──
echo -e "${YELLOW}→ 启动 FastAPI 后端 (端口 8000) ...${NC}"
JWT_SECRET="$JWT_SECRET" "$APP_DIR/venv/bin/python" -m uvicorn backend.main:app \
  --host 0.0.0.0 --port 8000 \
  --reload \
  &
BACKEND_PID=$!
sleep 2

# ── 启动前端（带 API 代理的自定义服务器）──
echo -e "${YELLOW}→ 启动前端服务器 (端口 ${FRONTEND_PORT}，API 代理到 8000) ...${NC}"
BACKEND_PORT=8000 FRONTEND_PORT=$FRONTEND_PORT \
  "$APP_DIR/venv/bin/python" "$APP_DIR/frontend_proxy.py" \
  --backend-port 8000 \
  --port "$FRONTEND_PORT" \
  &
FRONTEND_PID=$!

echo ""
echo -e "${GREEN}✓ 全部启动成功！${NC}"
echo ""
echo -e "  前端 UI :  ${YELLOW}http://localhost:${FRONTEND_PORT}${NC}"
echo -e "  API     :  ${YELLOW}http://localhost:8000${NC}"
echo -e "  文档    :  ${YELLOW}http://localhost:8000/docs${NC}"
echo ""
echo -e "${YELLOW}停止服务: kill $BACKEND_PID $FRONTEND_PID${NC}"
echo ""
echo -e "${GREEN}════════════════════════════════════${NC}"

# ── 等待后台进程 ──
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait