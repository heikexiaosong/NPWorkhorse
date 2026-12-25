"""Basic safe custom toolset for the NPWorkhorse AI MVP.

The Google Antigravity SDK accepts plain typed Python functions with docstrings
directly via ``LocalAgentConfig(tools=...)``. No decorator is required.
"""

import ast
from datetime import datetime
import operator
from pathlib import Path

WORKSPACE_ROOT = Path.cwd().resolve()

_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _resolve_workspace_path(relative_path: str) -> Path:
    """Resolve a path and ensure it stays within the current workspace."""
    target = (WORKSPACE_ROOT / relative_path).resolve()
    try:
        target.relative_to(WORKSPACE_ROOT)
    except ValueError as exc:
        raise ValueError(f"路径超出工作区范围: {relative_path}") from exc
    return target


def _safe_eval(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("指数过大，已拒绝计算")
        return _BINARY_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"不支持的表达式节点: {type(node).__name__}")


def get_current_time() -> str:
    """Get the current local date and time in ISO 8601 format."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def list_files(directory: str = ".") -> str:
    """List files and subdirectories inside a workspace directory.

    Args:
        directory: Relative directory path within the workspace. Defaults to ".".

    Returns:
        A newline-separated list of entries, with "/" appended to directories.
    """
    try:
        target = _resolve_workspace_path(directory)
    except ValueError as exc:
        return f"错误: {exc}"

    if not target.exists():
        return f"错误: 目录不存在: {directory}"
    if not target.is_dir():
        return f"错误: 不是目录: {directory}"

    entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    if not entries:
        return "(空目录)"
    return "\n".join(f"{p.name}/" if p.is_dir() else p.name for p in entries)


def read_text_file(path: str, max_chars: int = 4000) -> str:
    """Read a UTF-8 text file from the workspace.

    Args:
        path: Relative file path within the workspace.
        max_chars: Maximum number of characters to return. Defaults to 4000.

    Returns:
        The file content (truncated if it exceeds max_chars), or an error message.
    """
    if max_chars <= 0:
        return "错误: max_chars 必须大于 0"

    try:
        target = _resolve_workspace_path(path)
    except ValueError as exc:
        return f"错误: {exc}"

    if not target.exists():
        return f"错误: 文件不存在: {path}"
    if not target.is_file():
        return f"错误: 不是文件: {path}"

    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"错误: 无法以 UTF-8 解码文件: {path}"

    if len(content) > max_chars:
        return content[:max_chars] + f"\n... (已截断，总长度 {len(content)} 字符)"
    return content


def calculate(expression: str) -> str:
    """Safely evaluate a basic arithmetic expression.

    Supports +, -, *, /, //, %, **, parentheses, and integer/float literals.

    Args:
        expression: Arithmetic expression string, e.g. "(12 + 8) * 3.5".

    Returns:
        The calculation result as a string, or an error message.
    """
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree.body)
        return str(result)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as exc:
        return f"错误: {exc}"


CHAT_SAFE_TOOLS = [
    get_current_time,
    calculate,
]

BASIC_TOOLS = [
    get_current_time,
    list_files,
    read_text_file,
    calculate,
]
