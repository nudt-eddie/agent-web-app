# MCP server integration (placeholder)
# 每个 MCP server 是独立进程，通过 stdio 通信
# 这里定义接口，实际 MCP server 需额外启动

MCP_SERVERS = [
    # {
    #     "name": "filesystem",
    #     "command": ["npx", "-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
    #     "description": "本地文件系统 MCP 服务"
    # },
]


def list_mcp_tools():
    """返回已配置的 MCP 工具列表"""
    return [{"name": s["name"], "description": s.get("description", "")} for s in MCP_SERVERS]