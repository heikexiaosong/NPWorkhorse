# NPWorkhorse
Nuclear-Powered Workhorse

**Endless energy. Relentless execution. Your Ultimate Workhorse.**

## Google Antigravity SDK 最小 AI MVP

使用 `google-antigravity` Python SDK 搭建的最小流式对话 MVP，支持单次提问和终端多轮对话。

### 前置条件

- Python 3.10+
- 智谱 GLM API Key（可在 https://open.bigmodel.cn/ 获取）

### 安装依赖

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 配置环境变量

方式一：复制 `.env.example` 为 `.env` 并填入你的 `GLM_API_KEY`（`mvp.py` 启动时会自动加载 `.env`）：

```powershell
Copy-Item .env.example .env
```

可在 `.env` 中按需调整模型与接口地址：

```env
GLM_API_KEY=your_glm_api_key_here
GLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
GLM_MODEL=glm-4.5-flash
```

方式二：直接在当前终端中设置环境变量：

```powershell
$env:GLM_API_KEY = "your_glm_api_key_here"
```

### 接入企业微信智能机器人（可选）

在 `.env` 中配置 `WECOM_BOT_ID` 和 `WECOM_BOT_SECRET` 后，`mvp.py` 会通过 `wecom-aibot-python-sdk` 建立 WebSocket 长连接，**同时支持终端输入和企业微信文本消息作为同一个 Agent 的输入**（通过 `asyncio.Lock` 串行化多轮对话）：

```env
WECOM_BOT_ID=your_bot_id
WECOM_BOT_SECRET=your_bot_secret
```

未配置时自动降级为仅终端模式。

### 运行

```powershell
# 交互式多轮对话
python mvp.py

# 单次提问
python mvp.py "用三句话介绍 NPWorkhorse 项目"
```

### 工具集

#### 1. SDK 自带 Agent 工具集（`mvp.py` 中通过 `CapabilitiesConfig(enabled_tools=...)` 启用）

- **文件与代码探索**：`VIEW_FILE`、`LIST_DIR`、`FIND_FILE`、`SEARCH_DIR`
- **文件编辑与命令执行**：`CREATE_FILE`、`EDIT_FILE`、`RUN_COMMAND`
- **联网检索**：`SEARCH_WEB`、`READ_URL_CONTENT`

#### 2. 自定义基础工具集（`tools.py` 中通过 `LocalAgentConfig(tools=BASIC_TOOLS)` 注册）

- `get_current_time()`：获取当前本地时间（ISO 8601）
- `list_files(directory=".")`：列出工作区目录内容（限制在工作区内）
- `read_text_file(path, max_chars=4000)`：读取工作区 UTF-8 文本文件（限制在工作区内并支持截断）
- `calculate(expression)`：基于 AST 白名单的安全四则/幂运算计算器

### 说明

- `google-antigravity 0.1.24` 的 `LocalOpenAIAgentConfig` 仅转发 `model` 与 `base_url`（不直接透传 `api_key` / 自定义请求头），因此 `glm_proxy.py` 会在本地 `127.0.0.1` 随机端口启动一个临时透传代理，自动注入 `Authorization: Bearer <GLM_API_KEY>` 并将响应流式转发回 SDK。
- `mvp.py` 已将工作区绑定到当前目录（`workspaces=[str(Path.cwd().resolve())]`），并同时启用 SDK 内置工具与自定义基础工具。
- 如需进一步收紧/放开执行权限（如命令确认、仅限工作区写入），可在 `LocalOpenAIAgentConfig` 中传入 `policies=[...]`（参考 `google.antigravity.hooks.policy`）。
