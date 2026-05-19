"""
image_generator — 图像生成
"""
import os, base64
from pathlib import Path
from .registry import register_skill

try:
    from openai import AsyncOpenAI
except ImportError:
    AsyncOpenAI = None


@register_skill(
    name="image_generator",
    description="根据文字描述生成图像，支持创意绘图、插画、海报设计等。",
    trigger_keywords=["画图", "生成图片", "绘图", "image", "生成图像", "画", "创作图片", "画一个"],
    examples=["画一幅日落风景", "生成一张赛博朋克风格海报"],
)
async def image_generator(task: str, ctx: dict) -> str:
    if AsyncOpenAI is None:
        return "错误：openai 未安装"

    api_key = ctx.get("api_key") or os.environ.get('API_KEY', '')
    base_url = ctx.get("base_url") or os.environ.get('BASE_URL', '')

    # 从 task 中提取 prompt
    prompt = task.strip()
    if not prompt:
        return "请描述你想画什么，例如：'画一幅日落风景'"

    try:
        client = AsyncOpenAI(api_key=api_key, base_url=base_url)

        # 先尝试 DALL-E 3 风格的图像生成接口
        # 注意：大多数兼容 API 用 text-to-image 接口
        resp = await client.images.generate(
            model="dall-e-3",  # 可能被兼容 API 忽略
            prompt=prompt,
            n=1,
            size="1024x1024",
        )

        img_url = resp.data[0].url
        return f"## 🎨 生成的图像\n\n![{prompt[:50]}]({img_url})\n\n**Prompt**: {prompt}\n\n*点击图片查看大图*"

    except Exception as e:
        # 兼容接口可能不支持 DALL-E，尝试其他方式
        err_str = str(e)
        if "image" in err_str.lower() or "dall" in err_str.lower():
            return (
                f"当前 API 不支持图像生成。\n"
                f"可用方案：\n"
                f"1. 配置支持 DALL-E 的 API（如 OpenAI Azure）\n"
                f"2. 接入 Stable Diffusion / ComfyUI 等本地服务\n"
                f"错误详情：{e}"
            )
        return f"图像生成出错：{e}"