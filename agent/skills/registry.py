"""
Skill 注册中心 — 用 @register_skill 装饰器声明式注册所有技能
"""
from dataclasses import dataclass, field
from typing import Callable, Awaitable

# ─── 注册表核心 ───────────────────────────────────────────────────────────────


@dataclass
class Skill:
    name: str
    description: str
    trigger_keywords: list[str]
    fn: Callable
    examples: list[str] = field(default_factory=list)


# Callable 签名: async def skill_fn(task: str, ctx: dict) -> str
# ctx 包含: {api_key, base_url, model, tools, ...}
_SKILL_REGISTRY: dict[str, Skill] = {}


def register_skill(
    name: str,
    description: str,
    trigger_keywords: list[str],
    examples: list[str] = None,
):
    """装饰器：注册 skill 函数到全局注册表"""
    def decorator(fn: Callable):
        _SKILL_REGISTRY[name] = Skill(
            name=name,
            description=description,
            trigger_keywords=trigger_keywords,
            fn=fn,
            examples=examples or [],
        )
        return fn
    return decorator


# ─── 公开 API ─────────────────────────────────────────────────────────────────

def get_skill(name: str) -> Skill | None:
    return _SKILL_REGISTRY.get(name)


def list_skills() -> list[dict]:
    return [
        {
            "name": s.name,
            "description": s.description,
            "trigger_keywords": s.trigger_keywords,
        }
        for s in _SKILL_REGISTRY.values()
    ]


def get_skill_callable(name: str) -> Callable | None:
    s = _SKILL_REGISTRY.get(name)
    return s.fn if s else None