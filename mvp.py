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
    LocalAgentConfig,
)

from tools import BASIC_TOOLS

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


def build_config() -> LocalAgentConfig:
    """Create an agent configuration with SDK built-in and custom tools enabled."""
    return LocalAgentConfig(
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


async def ask_once(agent: Agent, prompt: str) -> None:
    response = await agent.chat(prompt)
    async for token in response:
        sys.stdout.write(token)
        sys.stdout.flush()
    print()


async def interactive_loop(agent: Agent) -> None:
    print("NPWorkhorse AI MVP 已启动（输入 exit 或 quit 退出）")
    while True:
        try:
            prompt = input("\n你 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit"}:
            print("已退出。")
            break

        print("AI > ", end="", flush=True)
        await ask_once(agent, prompt)


async def main() -> None:
    load_dotenv()

    if not os.getenv("GEMINI_API_KEY"):
        print(
            "未检测到环境变量 GEMINI_API_KEY。\n"
            "请复制 .env.example 为 .env 并填入密钥，或在运行前设置环境变量（PowerShell 示例）：\n"
            '  $env:GEMINI_API_KEY = "your_api_key_here"\n'
            "或在 macOS/Linux 下执行：\n"
            '  export GEMINI_API_KEY="your_api_key_here"',
            file=sys.stderr,
        )
        sys.exit(1)

    config = build_config()
    async with Agent(config) as agent:
        if len(sys.argv) > 1:
            await ask_once(agent, " ".join(sys.argv[1:]))
        else:
            await interactive_loop(agent)


if __name__ == "__main__":
    asyncio.run(main())
