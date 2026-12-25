"""Minimal AI MVP built with the Google Antigravity Python SDK."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from google.antigravity import (
    Agent,
    CapabilitiesConfig,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
    policy,
)

from glm_proxy import DEFAULT_GLM_BASE_URL, local_glm_proxy
from my_hooks import (
    after_tool,
    after_turn,
    before_tool,
    before_turn,
    on_compaction,
    record_turn_usage,
    tool_error,
)
from subagents import (
    SubagentManager,
    SubagentSpec,
    WEB_ONLY_BUILTIN_TOOLS,
    build_delegation_tools,
    load_spec_mcp_servers,
)
from tools import CHAT_SAFE_TOOLS
from wecom_bridge import ProgressCallback, create_wecom_client

DEFAULT_MODEL_PROVIDER = "glm"
DEFAULT_GLM_MODEL = "glm-4.5-flash"

MAIN_CHAT_SYSTEM_INSTRUCTIONS = (
    "You are a concise, helpful AI assistant inside the NPWorkhorse MVP. "
    "In normal chat mode, you only have time, arithmetic calculation, web search, "
    "and specialist delegation tools; you do NOT have direct local file, shell, "
    "IDEA, or TAPD access, so never fabricate local code or TAPD details. "
    "When the user asks to investigate code, fix a bug, analyze call chains, "
    "run tests/commands, or work with IDEA, call `delegate_code_bugfix`. "
    "When the user only needs TAPD queries, iteration status, or invalid-bug "
    "knowledge base documentation without touching local code, call `delegate_tapd_task`. "
    "When the user wants to end the current specialist task or reset context, "
    "call `reset_specialist_agent`. Relay specialist results clearly and concisely."
)


def _assemble_provider_config(
    provider: str,
    common: dict,
    *,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    """Create a provider-specific AgentConfig from common kwargs."""
    if provider == "gemini":
        if model:
            common["model"] = model
        if api_key:
            common["api_key"] = api_key
        return LocalAgentConfig(**common)

    if provider == "glm":
        return LocalOpenAIAgentConfig(
            model=model or DEFAULT_GLM_MODEL,
            base_url=base_url or "",
            **common,
        )

    raise ValueError(f"不支持的 MODEL_PROVIDER: {provider}（可选值: gemini / glm）")


def build_chat_config(
    provider: str = DEFAULT_MODEL_PROVIDER,
    *,
    delegation_tools: list[Callable] | None = None,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    """Create the lightweight main chat AgentConfig (no skills, no MCP, no local PC tools)."""
    common = {
        "system_instructions": MAIN_CHAT_SYSTEM_INSTRUCTIONS,
        "capabilities": CapabilitiesConfig(
            enabled_tools=list(WEB_ONLY_BUILTIN_TOOLS),
        ),
        "tools": [*CHAT_SAFE_TOOLS, *(delegation_tools or [])],
        "skills_paths": [],
        "inline_skills": [],
        "mcp_servers": [],
        "policies": [policy.allow_all()],
        "hooks": [
            before_turn,
            before_tool,
            after_tool,
            tool_error,
            after_turn,
            on_compaction,
        ],
    }
    return _assemble_provider_config(
        provider,
        common,
        base_url=base_url,
        model=model,
        api_key=api_key,
    )


def build_subagent_config(
    spec: SubagentSpec,
    *,
    provider: str = DEFAULT_MODEL_PROVIDER,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    mcp_config_path: str | Path = ".mcp.json",
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    """Create an isolated specialist AgentConfig from a SubagentSpec."""
    common = {
        "system_instructions": spec.system_instructions,
        "workspaces": [str(Path.cwd().resolve())],
        "capabilities": CapabilitiesConfig(
            enabled_tools=list(spec.enabled_builtin_tools),
        ),
        "tools": list(spec.tools),
        "skills_paths": list(spec.skills_paths),
        "inline_skills": list(spec.inline_skills),
        "mcp_servers": load_spec_mcp_servers(spec, mcp_config_path),
        "policies": [policy.allow_all()],
        "hooks": [
            before_turn,
            before_tool,
            after_tool,
            tool_error,
            after_turn,
            on_compaction,
        ],
    }
    return _assemble_provider_config(
        provider,
        common,
        base_url=base_url,
        model=model,
        api_key=api_key,
    )


async def ask_once(
    agent: Agent,
    prompt: str,
    *,
    agent_name: str = "main_chat",
    stream_stdout: bool = True,
) -> str:
    response = await agent.chat(prompt)
    chunks: list[str] = []
    async for token in response:
        chunks.append(token)
        if stream_stdout:
            sys.stdout.write(token)
            sys.stdout.flush()
    if stream_stdout:
        print()
    record_turn_usage(
        agent_name,
        getattr(response, "usage_metadata", None),
        prompt_preview=prompt,
    )
    return "".join(chunks)


async def interactive_loop(
    agent: Agent,
    agent_lock: asyncio.Lock,
    *,
    wecom_enabled: bool = False,
) -> None:
    mode_hint = "（终端 + 企业微信双通道）" if wecom_enabled else "（终端模式）"
    print(f"NPWorkhorse AI MVP 已启动{mode_hint}，输入 exit 或 quit 退出")
    print("[模式] 主对话默认零 Skill / 零 MCP / 零本地权限，按需自动委派子 Agent。")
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

    provider = os.getenv("MODEL_PROVIDER", DEFAULT_MODEL_PROVIDER).strip().lower()
    if provider not in {"glm", "gemini"}:
        print(
            f"不支持的 MODEL_PROVIDER: {provider}。请在 .env 或环境变量中设置为 glm 或 gemini。",
            file=sys.stderr,
        )
        sys.exit(1)

    if provider == "glm":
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
        model_name = os.getenv("GLM_MODEL", DEFAULT_GLM_MODEL)
        proxy_ctx = local_glm_proxy(api_key=glm_api_key, upstream_base_url=glm_base_url)
        gemini_api_key = None
    else:
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if not gemini_api_key:
            print(
                "未检测到环境变量 GEMINI_API_KEY。\n"
                "请在 .env 中填入 Gemini API Key，或在运行前设置环境变量（PowerShell 示例）：\n"
                '  $env:GEMINI_API_KEY = "your_api_key_here"\n'
                "或在 macOS/Linux 下执行：\n"
                '  export GEMINI_API_KEY="your_api_key_here"',
                file=sys.stderr,
            )
            sys.exit(1)
        model_name = os.getenv("GEMINI_MODEL") or None
        proxy_ctx = nullcontext(None)

    wecom_bot_id = os.getenv("WECOM_BOT_ID")
    wecom_bot_secret = os.getenv("WECOM_BOT_SECRET")
    agent_lock = asyncio.Lock()
    active_progress_cb: ProgressCallback | None = None

    with proxy_ctx as proxy_url:
        async def _emit_subagent_status(message: str) -> None:
            print(f"\n[子Agent] {message}")
            if active_progress_cb is not None:
                await active_progress_cb(message)

        subagent_manager = SubagentManager(
            config_factory=lambda spec: build_subagent_config(
                spec,
                provider=provider,
                base_url=proxy_url,
                model=model_name,
                api_key=gemini_api_key,
            ),
            on_status=_emit_subagent_status,
        )
        delegation_tools = build_delegation_tools(subagent_manager)
        config = build_chat_config(
            provider,
            delegation_tools=delegation_tools,
            base_url=proxy_url,
            model=model_name,
            api_key=gemini_api_key,
        )
        print(f"[模型] 当前使用: {provider}" + (f" ({model_name})" if model_name else ""))
        try:
            async with Agent(config) as agent:
                if len(sys.argv) > 1:
                    async with agent_lock:
                        await ask_once(agent, " ".join(sys.argv[1:]))
                    return

                wecom_client = None
                if wecom_bot_id and wecom_bot_secret:
                    async def handle_wecom_message(
                        text: str,
                        progress_cb: ProgressCallback | None = None,
                    ) -> str:
                        nonlocal active_progress_cb
                        async with agent_lock:
                            active_progress_cb = progress_cb
                            try:
                                return await ask_once(agent, text, stream_stdout=True)
                            finally:
                                active_progress_cb = None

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
        finally:
            await subagent_manager.aclose()


if __name__ == "__main__":
    asyncio.run(main())
