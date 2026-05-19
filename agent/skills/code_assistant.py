"""
code_assistant — 代码生成与调试
"""
import json
from .registry import register_skill


@register_skill(
    name="code_assistant",
    description="辅助编写和调试代码，支持 Python/JavaScript/Shell 等多种语言。",
    trigger_keywords=["写代码", "debug", "代码", "写个脚本", "code", "帮我写", "修复bug", "优化代码"],
    examples=["写一个快速排序", "帮我写个 Python 脚本", "这段代码哪里有问题"],
)
async def code_assistant(task: str, ctx: dict) -> str:
    """
    通过 LLM 生成代码，传入当前对话历史让模型更好地理解上下文。
    """
    api_key = ctx.get("api_key") or os.environ.get('API_KEY', '')
    base_url = ctx.get("base_url") or os.environ.get('BASE_URL', '')
    model = ctx.get("model", os.environ.get('MODEL', 'gpt-4o'))

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key, base_url=base_url)

        messages = [
            {
                "role": "system",
                "content": (
                    "你是一个专业的代码助手。用户会给你一个编程任务，"
                    "你直接输出代码（用 markdown ``` 代码块包裹）和必要的中文说明。\n"
                    "代码要求：正确、可运行、简洁。\n"
                    "只输出代码和简短说明，不要重复解释任务。"
                )
            },
            {"role": "user", "content": task},
        ]

        resp = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.3,
            max_tokens=2000,
        )
        content = resp.choices[0].message.content or ""
        return content

    except Exception as e:
        return f"代码生成出错：{e}"