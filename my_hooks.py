import json
from datetime import datetime, timezone
from pathlib import Path

from google.antigravity import hooks, types

LOG_FILE = Path("logs/agent_trace.jsonl")
TOKEN_LOG_FILE = Path("logs/token_usage.jsonl")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def serialize(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    return obj


def write_event(event_type: str, **data):
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "event": event_type,
        **data,
    }

    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(
            record,
            ensure_ascii=False,
            default=str
        ) + "\n")


def record_turn_usage(
    agent_name: str,
    usage: types.UsageMetadata | None,
    *,
    prompt_preview: str = "",
) -> None:
    """Record and print token usage for a single agent turn."""
    preview = " ".join(prompt_preview.split())[:80]
    if usage is None:
        payload = {
            "agent": agent_name,
            "prompt_tokens": None,
            "completion_tokens": None,
            "cached_tokens": None,
            "thoughts_tokens": None,
            "total_tokens": None,
            "prompt_preview": preview,
        }
        print(f"[Token][{agent_name}] 本轮未返回 usage 数据")
    else:
        prompt_tokens = usage.prompt_token_count or 0
        completion_tokens = usage.candidates_token_count or 0
        cached_tokens = usage.cached_content_token_count or 0
        thoughts_tokens = usage.thoughts_token_count or 0
        total_tokens = usage.total_token_count or (prompt_tokens + completion_tokens)
        payload = {
            "agent": agent_name,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cached_tokens": cached_tokens,
            "thoughts_tokens": thoughts_tokens,
            "total_tokens": total_tokens,
            "prompt_preview": preview,
        }
        print(
            f"[Token][{agent_name}] 输入={prompt_tokens} (缓存={cached_tokens}), "
            f"输出={completion_tokens} (思考={thoughts_tokens}), 合计={total_tokens}"
        )

    write_event("turn_token_usage", **payload)
    TOKEN_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    token_record = {
        "time": datetime.now(timezone.utc).isoformat(),
        **payload,
    }
    with TOKEN_LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(token_record, ensure_ascii=False, default=str) + "\n")


# 用户输入
@hooks.pre_turn
def before_turn(prompt: types.Content) -> types.HookResult:
    write_event(
        "user_prompt",
        prompt=serialize(prompt),
    )
    return types.HookResult(allow=True)


# 工具调用之前：包括 MCP
@hooks.pre_tool_call_decide
def before_tool(call: types.ToolCall) -> types.HookResult:
    write_event(
        "tool_start",
        call_id=call.id,
        step_id=call.step_id,
        tool_name=call.name,
        server_name=call.server_name,
        arguments=serialize(call.args),
        tool_type="mcp" if call.server_name else "builtin_or_custom",
    )
    return types.HookResult(allow=True)


# 工具成功之后
@hooks.post_tool_call
def after_tool(result: types.ToolResult):
    write_event(
        "tool_success",
        call_id=result.id,
        tool_name=result.name,
        result=serialize(result),
    )


# 工具失败
@hooks.on_tool_error
def tool_error(err: Exception) -> str | None:
    write_event(
        "tool_error",
        tool_name=getattr(err, "tool_name", None),
        server_name=getattr(err, "server_name", None),
        call_id=getattr(err, "call_id", None),
        error=str(err),
    )
    return None


# 模型完成一轮回复
@hooks.post_turn
def after_turn(response_text: str):
    write_event(
        "model_response",
        content=response_text,
    )


# 上下文压缩
@hooks.on_compaction
def on_compaction(step: types.Step):
    write_event(
        "context_compaction",
        step=serialize(step),
    )