"""
工具注册中心 — 用 @tool 装饰器声明式注册所有工具
每个工具只需一处定义，自动生成 OpenAI tool schema
"""
from dataclasses import dataclass, field
from typing import Callable

# ─── 注册表核心 ───────────────────────────────────────────────────────────────


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable
    examples: list[str] = field(default_factory=list)


_TOOL_REGISTRY: dict[str, Tool] = {}


def register_tool(name: str, description: str, parameters: dict, examples: list[str] = None):
    """装饰器：注册工具函数到全局注册表"""
    def decorator(fn: Callable):
        _TOOL_REGISTRY[name] = Tool(
            name=name,
            description=description,
            parameters=parameters,
            fn=fn,
            examples=examples or [],
        )
        return fn
    return decorator


# ─── 公开 API ─────────────────────────────────────────────────────────────────

def get_tool(name: str) -> Tool | None:
    return _TOOL_REGISTRY.get(name)


def list_tools() -> list[dict]:
    """返回给 engine 构建 system prompt 和 tool schema"""
    return [
        {
            "name": t.name,
            "description": t.description,
            "parameters": t.parameters,
        }
        for t in _TOOL_REGISTRY.values()
    ]


def get_callable(name: str) -> Callable | None:
    t = _TOOL_REGISTRY.get(name)
    return t.fn if t else None


# ─── 导入所有工具模块（触发装饰器执行）───────────────────────────────────────
# 必须在 __init__.py 里 from-import 本模块之后，
# 再 import 子模块，让装饰器执行注册