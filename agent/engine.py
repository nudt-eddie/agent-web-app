"""
Agent Engine — 流式 LLM Agent
支持 Tool Calling / Skills / MCP，流式输出 thinking / tool_call / final
"""
import json, re, asyncio, os
from typing import AsyncIterator, Optional
from openai import AsyncOpenAI
from .tools import TOOL_CALLABLE, TOOLS, list_tools
from .skills import list_skills, get_skill as _get_skill_fn
from .mcp import list_mcp_tools

# 默认参数（不包含任何实际 API 配置，生产部署时请通过用户配置传入）
DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_TOKENS = 4096


def build_system_prompt() -> str:
    tools = list_tools()
    skills = list_skills()
    mcp = list_mcp_tools()

    tool_desc = "\n".join(
        f"- **{t['name']}**: {t['description']}" for t in tools
    )
    skill_desc = "\n".join(
        f"- **{s['name']}**: {s['description']} (触发词: {', '.join(s.get('trigger_keywords',[]))})"
        for s in skills
    )
    mcp_desc = "\n".join(
        f"- **{m['name']}**: {m['description']}" for m in mcp
    )

    return f"""你是一个 AI Agent，拥有以下能力：

## 工具（Tool）
{tool_desc}

## 技能（Skill）
{skill_desc}

## MCP 服务
{mcp_desc if mcp else "(未配置 MCP 服务)"}

## 输出格式要求
当用户请求需要调用工具时，必须返回 JSON 格式的 tool_call 响应：
{{
  "type": "tool_call",
  "tool": "工具名",
  "params": {{"参数名": "参数值"}}
}}

当用户请求需要技能（如翻译、代码生成、系统信息等）时，在 <skill_call> 标签中返回技能调用：
<skill_call>skill_name|任务描述</skill_call>

当工具/技能执行完毕，你会收到结果，然后继续回答用户。
当不需要工具或技能时，直接返回文本回复。

## 重要原则
- 每次只调用一个工具或技能
- 先思考（用 <thinking> 标签包裹），再决定是否调用
- 工具调用结果返回后，基于结果继续回答或进行下一步
"""


class Agent:
    def __init__(self, api_key: str, model: str, base_url: str,
                 temperature: float = DEFAULT_TEMPERATURE, max_tokens: int = DEFAULT_MAX_TOKENS):
        if not api_key or not model or not base_url:
            raise ValueError("api_key、model、base_url 均不能为空，请通过设置页面配置后重试")
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.system_prompt = build_system_prompt()
        self._tool_schemas = TOOLS

    async def run(self, user_message: str, history: Optional[list] = None, session_id: Optional[str] = None) -> AsyncIterator[dict]:
        """
        核心运行方法，流式 yield 事件：
          - type: "thinking"  → 模型思考中
          - type: "tool_call" → 工具调用（包含 call / result）
          - type: "final"     → 最终回复
          - type: "error"     → 错误信息
        """
        messages = [{"role": "system", "content": self.system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        max_turns = 10
        for turn in range(max_turns):
            try:
                stream = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    tool_choice="auto",
                    tools=self._build_openai_tools(),
                )

                # 收集完整响应，处理 tool_calls
                full_response = ""
                tool_calls = []
                current_tool_call = None
                thinking_buf = ""

                async for chunk in stream:
                    delta = chunk.choices[0].delta
                    content = delta.content or ""

                    if content:
                        full_response += content
                        thinking_buf += content
                        # 提取所有完整的思考块，yield 中间内容
                        while True:
                            m = re.search(r"<thinking>.*?</thinking>|<think>.*?</think>|<thought>.*?</thought>", thinking_buf, re.DOTALL)
                            if not m:
                                break
                            start, end = m.start(), m.end()
                            # 发送标签前的非标签文本
                            before = thinking_buf[:start]
                            stripped_before = re.sub(r"<[^>]+>", "", before).strip()
                            if stripped_before:
                                yield {"type": "thinking", "content": stripped_before}
                            # 发送标签内内容
                            inner = m.group()[m.group().index('>')+1:m.group().rindex('<')]
                            if inner.strip():
                                yield {"type": "thinking", "content": inner.strip()}
                            thinking_buf = thinking_buf[end:]

                    # 处理 tool_call 增量
                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            while len(tool_calls) <= idx:
                                tool_calls.append({"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                            if tc.id:
                                tool_calls[idx]["id"] = tc.id
                            if tc.function and tc.function.name:
                                tool_calls[idx]["function"]["name"] = tc.function.name
                            if tc.function and tc.function.arguments:
                                tool_calls[idx]["function"]["arguments"] += tc.function.arguments

                # flush 残留 thinking_buf
                if thinking_buf.strip():
                    stripped = re.sub(r"<[^>]+>", "", thinking_buf).strip()
                    if stripped:
                        yield {"type": "thinking", "content": stripped}

                # 检查是否需要执行工具
                if tool_calls:
                    messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})
                    for tc in tool_calls:
                        func_name = tc["function"]["name"]
                        raw_args = tc["function"]["arguments"]
                        try:
                            params = json.loads(raw_args) if raw_args else {}
                        except json.JSONDecodeError:
                            params = {}

                        # emit tool_call 开始
                        yield {"type": "tool_call", "tool": func_name, "params": params, "raw_args": raw_args}

                        # 执行工具
                        if func_name in TOOL_CALLABLE:
                            result = await asyncio.to_thread(TOOL_CALLABLE[func_name], **params)
                        else:
                            result = f"未知工具: {func_name}"

                        # emit tool_call 结果
                        yield {"type": "tool_call_result", "tool": func_name, "result": result}

                        # 把结果加入对话历史
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": result,
                        })
                    continue  # 继续下一轮对话

                # 检查是否有 skill_call（模型在内容中输出）
                skill_matches = list(re.finditer(r"<skill_call>([^|<]+)\|(.+?)</skill_call>", full_response, re.DOTALL))
                if skill_matches:
                    for m in skill_matches:
                        skill_name = m.group(1).strip()
                        task_desc = m.group(2).strip()
                        skill_fn = _get_skill_fn(skill_name)
                        if skill_fn:
                            result = await skill_fn(task_desc, {
                                "api_key": self.client.api_key,
                                "base_url": str(self.client.base_url),
                                "model": self.model,
                            })
                            yield {"type": "skill_call", "skill": skill_name, "result": result}
                            # 把结果注入消息历史，模型继续处理
                            messages.append({"role": "assistant", "content": full_response})
                            messages.append({"role": "system", "content": f"[Skill: {skill_name}] 结果：{result}"})
                        else:
                            messages.append({"role": "assistant", "content": full_response})
                            messages.append({"role": "system", "content": f"Skill '{skill_name}' 未找到。"})
                    continue  # 继续对话，让模型基于 skill 结果回复

                # 无 tool_call，输出最终回复
                if full_response.strip():
                    clean = re.sub(r"<thinking>.*?</thinking>|<think>.*?</think>|<think>.*?</think>", "", full_response, flags=re.DOTALL).strip()
                    if clean:
                        yield {"type": "final", "content": clean}
                        messages.append({"role": "assistant", "content": full_response})
                return

            except Exception as e:
                yield {"type": "error", "content": str(e)}
                return

        yield {"type": "error", "content": "达到最大对话轮次限制"}

    def _build_openai_tools(self):
        """把 tools/*.json 转成 OpenAI tool schema"""
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t.get("parameters", {"type": "object", "properties": {}}),
                }
            }
            for t in self._tool_schemas
        ]