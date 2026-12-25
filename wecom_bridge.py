"""WeCom (企业微信) AI Bot WebSocket bridge powered by wecom-aibot-python-sdk."""

from collections.abc import Awaitable, Callable
from typing import Any

ProgressCallback = Callable[[str], Awaitable[None]]
MessageHandler = Callable[[str, ProgressCallback | None], Awaitable[str]]


def extract_text_content(frame: Any) -> str:
    """Extract plain text content from a WeCom message frame."""
    body = frame.get("body", {}) if isinstance(frame, dict) else getattr(frame, "body", {})
    if not isinstance(body, dict):
        return ""
    text_obj = body.get("text", {})
    if not isinstance(text_obj, dict):
        return ""
    return str(text_obj.get("content", "")).strip()


def create_wecom_client(
    *,
    bot_id: str,
    secret: str,
    on_text_message: MessageHandler,
) -> Any:
    """Create and configure a WeCom WSClient that forwards text messages to an Agent."""
    from aibot import WSClient, WSClientOptions, generate_req_id

    ws_client = WSClient(WSClientOptions(bot_id=bot_id, secret=secret))

    @ws_client.on("authenticated")
    def _on_authenticated() -> None:
        print("\n[企微] 机器人 WebSocket 连接并认证成功。")

    @ws_client.on("message.text")
    async def _on_text(frame: Any) -> None:
        content = extract_text_content(frame)
        if not content:
            return

        print(f"\n[企微] 收到消息: {content}")
        stream_id = generate_req_id("stream")
        await ws_client.reply_stream(frame, stream_id, "思考中...", finish=False)

        async def _report_progress(status_text: str) -> None:
            await ws_client.reply_stream(frame, stream_id, status_text, finish=False)

        try:
            reply = await on_text_message(content, _report_progress)
            final_text = reply.strip() if reply and reply.strip() else "（无回复内容）"
        except Exception as exc:
            final_text = f"处理消息时出错：{exc}"

        print(f"[企微] 已回复 ({len(final_text)} 字符)")
        await ws_client.reply_stream(frame, stream_id, final_text, finish=True)

    return ws_client
