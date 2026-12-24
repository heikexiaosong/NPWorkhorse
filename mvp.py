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

    with local_glm_proxy(api_key=glm_api_key, upstream_base_url=glm_base_url) as proxy_url:
        config = build_config(base_url=proxy_url, model=glm_model)
        async with Agent(config) as agent:
            if len(sys.argv) > 1:
                await ask_once(agent, " ".join(sys.argv[1:]))
            else:
                await interactive_loop(agent)


if __name__ == "__main__":
    asyncio.run(main())
