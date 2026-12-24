"""Minimal AI MVP built with the Google Antigravity Python SDK."""

import asyncio
import os
import sys

from dotenv import load_dotenv
from google.antigravity import Agent, LocalAgentConfig


def build_config() -> LocalAgentConfig:
    """Create a read-only agent configuration by default for safety."""
    return LocalAgentConfig(
        system_instructions=(
            "You are a concise, helpful AI assistant inside the NPWorkhorse MVP."
        ),
        # 如需开启写入/命令执行等工具权限，可取消下行注释并导入 CapabilitiesConfig:
        # capabilities=CapabilitiesConfig(),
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
