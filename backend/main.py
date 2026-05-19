"""
Agent Web App — FastAPI 后端
所有敏感配置从 config.yaml / config.local.yaml 读取（见 .gitignore）
"""
import os
import sys
from pathlib import Path

# 确保项目根目录在 sys.path（uvicorn 以模块方式启动时需要）
sys.path.insert(0, str(Path(__file__).parent.parent))

from contextlib import asynccontextmanager
from datetime import datetime, timedelta

import bcrypt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.orm import Session

from backend.config import config
from backend.database import Base, engine, get_db
from backend.models import (
    ApiKeyUpdate, ChatRequest, ModelConfigUpdate,
    SessionTitleUpdate, UserLogin, UserRegister,
)


# ─── JWT Config ───────────────────────────────────────────────────────────────
SECRET_KEY = config.jwt_secret
ALGORITHM = config.jwt_algorithm
ACCESS_TOKEN_EXPIRE_HOURS = config.jwt_token_expire_hours


_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ─── Auth helpers ─────────────────────────────────────────────────────────────
def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        return False


def create_token(data: dict) -> str:
    expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    return jwt.encode({**data, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(_oauth2_scheme), db: Session = Depends(get_db)):
    from backend.database import User
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


# ─── App lifespan ─────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # JWT_SECRET 启动检查
    if not SECRET_KEY:
        import sys
        print("=" * 60)
        print("ERROR: JWT_SECRET is not configured.")
        print("Please set it in config.local.yaml or via JWT__SECRET env var:")
        print("  jwt:")
        print("    secret: $(openssl rand -hex 32)")
        print("=" * 60)
        sys.exit(1)
    Base.metadata.create_all(bind=engine)
    yield


# ─── FastAPI app ──────────────────────────────────────────────────────────────
app = FastAPI(title="Agent Chat API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Auth routes ──────────────────────────────────────────────────────────────
@app.post("/auth/register")
def register(body: UserRegister, db: Session = Depends(get_db)):
    from backend.database import User
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(username=body.username, hashed_password=hash_password(body.password))
    db.add(user)
    db.commit()
    return {"msg": "注册成功"}


@app.post("/auth/login")
def login(body: UserLogin, db: Session = Depends(get_db)):
    from backend.database import User
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_token({"sub": user.username})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/auth/me")
def me(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import UserConfig
    cfg = db.query(UserConfig).filter(UserConfig.user_id == user.id).first()
    return {
        "username": user.username,
        "api_key_set": bool(user.api_key),
        "base_url": cfg.base_url if cfg else None,
        "model": cfg.model if cfg else None,
        "temperature": float(cfg.temperature) if cfg and cfg.temperature else None,
        "max_tokens": int(cfg.max_tokens) if cfg and cfg.max_tokens else None,
    }


@app.put("/auth/apikey")
def set_apikey(body: ApiKeyUpdate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    user.api_key = body.api_key
    db.commit()
    return {"msg": "API key 已保存"}


@app.get("/auth/config")
def get_config(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import UserConfig
    cfg = db.query(UserConfig).filter(UserConfig.user_id == user.id).first()
    if not cfg:
        return {
            "api_key_set": bool(user.api_key),
            "base_url": None, "model": None,
            "temperature": None, "max_tokens": None,
        }
    return {
        "api_key_set": bool(user.api_key),
        "base_url": cfg.base_url,
        "model": cfg.model,
        "temperature": float(cfg.temperature) if cfg.temperature else None,
        "max_tokens": int(cfg.max_tokens) if cfg.max_tokens else None,
    }


@app.put("/auth/config")
def set_config(body: ModelConfigUpdate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import UserConfig
    cfg = db.query(UserConfig).filter(UserConfig.user_id == user.id).first()
    if not cfg:
        cfg = UserConfig(user_id=user.id)
        db.add(cfg)
    if body.base_url is not None:
        cfg.base_url = body.base_url or None
    if body.model is not None:
        cfg.model = body.model or None
    if body.temperature is not None:
        cfg.temperature = str(body.temperature)
    if body.max_tokens is not None:
        cfg.max_tokens = str(body.max_tokens)
    db.commit()
    return {"msg": "配置已保存"}


@app.get("/auth/models")
def detect_models(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import UserConfig
    import httpx

    cfg = db.query(UserConfig).filter(UserConfig.user_id == user.id).first()
    base_url = (cfg.base_url or "").rstrip("/")
    api_key = user.api_key or ""

    if not base_url:
        return {"error": "请先填写 Base URL"}
    if not api_key:
        return {"error": "请先填写 API Key"}

    try:
        with httpx.Client(timeout=15) as client:
            r = client.get(
                f"{base_url}/models",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if r.status_code != 200:
                return {"error": f"请求失败: HTTP {r.status_code}"}
            data = r.json()
            models = []
            for m in data.get("data", []):
                models.append({
                    "id": m.get("id", ""),
                    "object": m.get("object", ""),
                })
            return {"models": models}
    except httpx.ConnectError:
        return {"error": "无法连接到 API，请检查 Base URL"}
    except Exception as e:
        return {"error": str(e)}


# ─── Session routes ────────────────────────────────────────────────────────────
@app.get("/sessions")
def list_sessions(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import ChatSession
    sessions = db.query(ChatSession).filter(ChatSession.user_id == user.id)\
        .order_by(ChatSession.updated_at.desc()).all()
    return [{"id": s.id, "title": s.title, "updated_at": s.updated_at.isoformat()} for s in sessions]


@app.post("/sessions")
def create_session(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import ChatSession
    session = ChatSession(user_id=user.id, title="新对话")
    db.add(session)
    db.commit()
    return {"id": session.id, "title": session.title, "updated_at": session.updated_at.isoformat()}


@app.get("/sessions/{session_id}/messages")
def get_session_messages(session_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import ChatSession, ChatMessage
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id, ChatSession.user_id == user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    msgs = db.query(ChatMessage).filter(ChatMessage.session_id == session_id)\
        .order_by(ChatMessage.created_at).all()
    return [{"role": m.role, "content": m.content, "thinking": m.thinking} for m in msgs]


@app.delete("/sessions/{session_id}")
def delete_session(session_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import ChatSession
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id, ChatSession.user_id == user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    db.delete(session)
    db.commit()
    return {"msg": "已删除"}


@app.patch("/sessions/{session_id}")
def update_session_title(session_id: int, body: SessionTitleUpdate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.database import ChatSession
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id, ChatSession.user_id == user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    session.title = body.title
    db.commit()
    return {"msg": "已更新"}


# ─── Agent routes ─────────────────────────────────────────────────────────────
@app.get("/agent/capabilities")
def capabilities(user=Depends(get_current_user)):
    from agent.tools import list_tools
    from agent.skills import list_skills
    from agent.mcp import list_mcp_tools
    return {
        "tools": list_tools(),
        "skills": list_skills(),
        "mcp": list_mcp_tools(),
    }


@app.post("/agent/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    import json
    from backend.database import ChatSession, ChatMessage
    from datetime import datetime

    # 获取或创建会话
    session = None
    if body.session_id:
        session = db.query(ChatSession).filter(
            ChatSession.id == body.session_id, ChatSession.user_id == user.id).first()
    if not session:
        session = ChatSession(user_id=user.id, title="新对话")
        db.add(session)
        db.commit()
        db.refresh(session)

    # 保存用户消息
    user_msg = ChatMessage(session_id=session.id, role="user", content=body.message)
    db.add(user_msg)

    # 首条消息更新标题
    msg_count = db.query(ChatMessage).filter(ChatMessage.session_id == session.id).count()
    if msg_count == 0:
        session.title = body.message[:30] + ("…" if len(body.message) > 30 else "")

    db.commit()

    api_key = user.api_key or None

    # 用户模型配置（优先用户设置，回退到 config.yaml 全局默认值）
    from backend.database import UserConfig
    cfg = db.query(UserConfig).filter(UserConfig.user_id == user.id).first()
    base_url = cfg.base_url if cfg and cfg.base_url else config.agent_default_base_url or None
    model = cfg.model if cfg and cfg.model else config.agent_default_model or None
    temperature = float(cfg.temperature) if cfg and cfg.temperature else config.agent_default_temperature
    max_tokens = int(cfg.max_tokens) if cfg and cfg.max_tokens else config.agent_default_max_tokens

    thinking_parts = []
    assistant_content = ""
    _session_id = session.id  # 提前取出，避免 DetachedInstanceError

    async def event_stream():
        nonlocal thinking_parts, assistant_content
        yield {"event": "message", "data": json.dumps({"type": "session_start", "session_id": _session_id}, ensure_ascii=False)}

        # 缺失配置检测（全局默认值可兜底，用户不配置也能用）
        missing = []
        if not api_key:
            missing.append("API Key")
        if not base_url:
            missing.append("API Base URL")
        if not model:
            missing.append("模型名称")
        # 仅当 config.yaml 也没有全局默认值时才报错
        if not config.agent_default_api_key and not api_key:
            pass  # 已包含在 missing 中
        if not config.agent_default_base_url and not base_url:
            pass  # 已包含在 missing 中
        if not config.agent_default_model and not model:
            pass  # 已包含在 missing 中
        if missing:
            msg = f"⚠️ 请先在「设置」中配置：{', '.join(missing)}，否则无法发起对话。"
            yield {"event": "message", "data": json.dumps({"type": "error", "content": msg}, ensure_ascii=False)}
            return

        from agent.engine import Agent
        ag = Agent(
            api_key=api_key,
            model=model,
            base_url=base_url,
            temperature=temperature if temperature is not None else config.agent_default_temperature,
            max_tokens=max_tokens or config.agent_default_max_tokens,
        )

        async for event in ag.run(body.message, history=body.history):
            if event.get("type") == "thinking":
                thinking_parts.append(event.get("content", ""))
            elif event.get("type") == "final":
                assistant_content = event.get("content", "")
            yield {"event": "message", "data": json.dumps(event, ensure_ascii=False)}

        # 流结束后保存助手消息
        if assistant_content:
            thinking_text = "".join(thinking_parts)
            db.add(ChatMessage(session_id=_session_id, role="assistant",
                               content=assistant_content, thinking=thinking_text or None))
            db.query(ChatSession).filter(ChatSession.id == _session_id)\
                .update({"updated_at": datetime.utcnow()})
            db.commit()

    return EventSourceResponse(event_stream())


# ─── Health ───────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)