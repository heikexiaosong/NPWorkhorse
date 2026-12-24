"""Minimal AI MVP built with the Google Antigravity Python SDK."""

import asyncio
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from google.antigravity import (
    Agent,
    BuiltinTools,
    CapabilitiesConfig,
    LocalOpenAIAgentConfig,
)

from glm_proxy import DEFAULT_GLM_BASE_URL, local_glm_proxy
from tools import BASIC_TOOLS
from wecom_bridge import create_wecom_client

DEFAULT_GLM_MODEL = "glm-4.5-flash"

BUILTIN_AGENT_TOOLS = [
    # 文件与代码探索
    BuiltinTools.VIEW_FILE,
    BuiltinTools.LIST_DIR,
    BuiltinTools.FIND_FILE,
    BuiltinTools.SEARCH_DIR,
    # 文件编辑与命令执行
    BuiltinTools.CREATE_FILE,
    BuiltinTools.EDIT_FILE,
    BuiltinTools.RUN_COMMAND,
    # 联网检索
    BuiltinTools.SEARCH_WEB,
    BuiltinTools.READ_URL_CONTENT,
]


def build_config(base_url: str, model: str) -> LocalOpenAIAgentConfig:
    """Create an agent configuration backed by GLM with built-in and custom tools."""
    return LocalOpenAIAgentConfig(
        model=model,
        base_url=base_url,
        system_instructions=(
            "You are a concise, helpful AI assistant inside the NPWorkhorse MVP. "
            "Use the built-in agent tools and custom tools when you need to inspect "
            "or edit workspace files, run commands, search the web, get the current "
            "time, or perform exact arithmetic calculations."
        ),
        workspaces=[str(Path.cwd().resolve())],
        capabilities=CapabilitiesConfig(
            enabled_tools=BUILTIN_AGENT_TOOLS,
        ),
        tools=BASIC_TOOLS,
    )


async def ask_once(agent: Agent, prompt: str, *, stream_stdout: bool = True) -> str:
    response = await agent.chat(prompt)
    chunks: list[str] = []
    async for token in response:
        chunks.append(token)
        if stream_stdout:
            sys.stdout.write(token)
            sys.stdout.flush()
    if stream_stdout:
        print()
    return "".join(chunks)


async def interactive_loop(
    agent: Agent,
    agent_lock: asyncio.Lock,
    *,
    wecom_enabled: bool = False,
) -> None:
    mode_hint = "（终端 + 企业微信双通道）" if wecom_enabled else "（终端模式）"
    print(f"NPWorkhorse AI MVP 已启动{mode_hint}，输入 exit 或 quit 退出")
    while True:
        try:
            # 使用 asyncio.to_thread 避免阻塞事件循环，确保企微心跳与消息回调正常运行
            prompt = (await asyncio.to_thread(input, "\n你 > ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit"}:
            print("已退出。")
            break

        async with agent_lock:
            print("AI > ", end="", flush=True)
            await ask_once(agent, prompt)


async def main() -> None:
    load_dotenv()

    glm_api_key = os.getenv("GLM_API_KEY")
    if not glm_api_key:
        print(
            "未检测到环境变量 GLM_API_KEY。\n"
            "请在 .env 中填入智谱 GLM API Key，或在运行前设置环境变量（PowerShell 示例）：\n"
            '  $env:GLM_API_KEY = "your_glm_api_key_here"\n'
            "或在 macOS/Linux 下执行：\n"
            '  export GLM_API_KEY="your_glm_api_key_here"',
            file=sys.stderr,
        )
        sys.exit(1)

    glm_base_url = os.getenv("GLM_BASE_URL", DEFAULT_GLM_BASE_URL)
    glm_model = os.getenv("GLM_MODEL", DEFAULT_GLM_MODEL)
    wecom_bot_id = os.getenv("WECOM_BOT_ID")
    wecom_bot_secret = os.getenv("WECOM_BOT_SECRET")
    agent_lock = asyncio.Lock()

    with local_glm_proxy(api_key=glm_api_key, upstream_base_url=glm_base_url) as proxy_url:
        config = build_config(base_url=proxy_url, model=glm_model)
        async with Agent(config) as agent:
            if len(sys.argv) > 1:
                async with agent_lock:
                    await ask_once(agent, " ".join(sys.argv[1:]))
                return

            wecom_client = None
            if wecom_bot_id and wecom_bot_secret:
                async def handle_wecom_message(text: str) -> str:
                    async with agent_lock:
                        return await ask_once(agent, text, stream_stdout=False)

                wecom_client = create_wecom_client(
                    bot_id=wecom_bot_id,
                    secret=wecom_bot_secret,
                    on_text_message=handle_wecom_message,
                )
                await wecom_client.connect()
            else:
                print("[企微] 未配置 WECOM_BOT_ID / WECOM_BOT_SECRET，跳过企微接入。")

            try:
                await interactive_loop(
                    agent,
                    agent_lock,
                    wecom_enabled=wecom_client is not None,
                )
            finally:
                if wecom_client is not None:
                    wecom_client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
