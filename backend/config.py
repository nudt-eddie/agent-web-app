"""
config — 读取 config.yaml 和 config.local.yaml 配置
优先使用 config.local.yaml 中的值（本地覆盖），其次 config.yaml
"""
import os, yaml
from pathlib import Path

_BASE = Path(__file__).parent.parent  # 项目根目录


def _load_yaml(path: Path) -> dict:
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


_local = _load_yaml(_BASE / "config.local.yaml")
_default = _load_yaml(_BASE / "config.yaml")


def _get(section: str, key: str, default=""):
    # 环境变量优先级最高（格式：APP__FRONTEND_PORT, JWT__SECRET 等）
    env_key = f"{section.upper()}__{key.upper()}"
    if env_key in os.environ:
        return os.environ[env_key]
    # config.local.yaml 次之
    if section in _local and key in _local[section]:
        val = _local[section][key]
        if val is not None:
            return val
    # config.yaml 最后
    if section in _default and key in _default[section]:
        return _default[section][key]
    return default


class Config:
    # App
    app_host = _get("app", "host", "0.0.0.0")
    frontend_port = int(_get("app", "frontend_port", 8080))
    backend_port = int(_get("app", "backend_port", 8000))

    # JWT
    jwt_secret = _get("jwt", "secret", "")
    jwt_algorithm = _get("jwt", "algorithm", "HS256")
    jwt_token_expire_hours = int(_get("jwt", "token_expire_hours", 24))

    # Database
    database_url = _get("database", "url", "sqlite:///./agent_web.db")

    # Agent defaults（可由用户在设置页面覆盖）
    agent_default_temperature = float(_get("agent", "default_temperature", 0.7))
    agent_default_max_tokens = int(_get("agent", "default_max_tokens", 4096))
    agent_default_model = _get("agent", "default_model", "")
    agent_default_base_url = _get("agent", "default_base_url", "")
    agent_default_api_key = _get("agent", "default_api_key", "")


config = Config()