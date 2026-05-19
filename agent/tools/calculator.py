"""
calculator — 安全数学计算
"""
import ast, operator, math, re
from .registry import register_tool

SAFE_MATH_FUNCTIONS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "pow": pow, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
    "tan": math.tan, "log": math.log, "log10": math.log10,
    "exp": math.exp, "floor": math.floor, "ceil": math.ceil,
    "pi": math.pi, "e": math.e,
}


@register_tool(
    name="calculator",
    description="执行数学计算。输入一个 Python 算术表达式，返回计算结果。支持 +, -, *, /, **, %, math 库函数。",
    parameters={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "数学表达式，例如 '2**10 + 3*7' 或 'sqrt(144) + pi'",
            }
        },
        "required": ["expression"],
    },
)
def calculator(expression: str) -> str:
    try:
        # 限制可用字符，只允许数字/运算符/空格/数学函数名
        allowed = set("0123456789.+-*/%() ,sqrtlogpexpinsincoattfloorceil")
        if not all(c in allowed or c.isalnum() for c in expression):
            return f"错误：表达式包含非法字符"

        tree = ast.parse(expression, mode="eval")
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id not in SAFE_MATH_FUNCTIONS:
                return f"错误：不允许使用 '{node.id}'"
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                if func_name and func_name not in SAFE_MATH_FUNCTIONS:
                    return f"错误：不允许使用函数 '{func_name}'"

        result = eval(expression, {"__builtins__": {}}, SAFE_MATH_FUNCTIONS)
        return str(result)
    except ZeroDivisionError:
        return "错误：除数不能为零"
    except Exception as e:
        return f"计算错误：{e}"