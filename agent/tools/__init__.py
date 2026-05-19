"""
工具层 — 从装饰器注册表生成 TOOLS / TOOL_CALLABLE
兼容 engine.py 的导入契约
"""
from .registry import list_tools as _raw_list, get_callable

# 触发所有 @register_tool 装饰器执行
from . import calculator
from . import web_search
from . import web_fetch
from . import file_ops
from . import terminal

# ─── 公开 API（供 engine.py 使用）────────────────────────────────────────────

TOOLS = _raw_list()  # [{name, description, parameters}] — 给 OpenAI tool schema 用

TOOL_CALLABLE = {
    t["name"]: get_callable(t["name"])
    for t in TOOLS
    if get_callable(t["name"])
}


def list_tools():
    """[{name, description}] — 给 system prompt 用"""
    return [{"name": t["name"], "description": t["description"]} for t in TOOLS]