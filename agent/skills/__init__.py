"""
Skills 层 — 从装饰器注册表生成列表
兼容 engine.py 的导入契约
"""
from .registry import list_skills as _raw_list, get_skill_callable

# 触发所有 @register_skill 装饰器执行
from . import environment_info
from . import translator
from . import code_assistant
from . import data_analysis
from . import image_generator
from . import video_editor
from . import web_search_skill
from . import music_composer
from . import paper_search
from . import paper_read
from . import paper_survey

# ─── 公开 API ─────────────────────────────────────────────────────────────────

SKILLS = _raw_list()  # [{name, description, trigger_keywords}]


def list_skills():
    """返回 skill 列表（供 engine build_system_prompt 用）"""
    return SKILLS


def get_skill(name: str):
    return get_skill_callable(name)