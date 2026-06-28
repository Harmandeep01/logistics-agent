from langchain_core.tools import tool

@tool
def calculator(expression: str) -> str:
    """Evaluates a basic math expression like '2 + 2' or '15 * 4'."""
    try:
        return str(eval(expression))
    except Exception as e:
        return f"Error: {e}"
