# NPWorkhorse
Nuclear-Powered Workhorse

**Endless energy. Relentless execution. Your Ultimate Workhorse.**

## Google Antigravity SDK 最小 AI MVP

使用 `google-antigravity` Python SDK 搭建的最小流式对话 MVP，支持单次提问和终端多轮对话。

### 前置条件

- Python 3.10+
- Gemini API Key（可在 Google AI Studio 获取）

### 安装依赖

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 配置环境变量

方式一：复制 `.env.example` 为 `.env` 并填入你的 `GEMINI_API_KEY`（`mvp.py` 启动时会自动加载 `.env`）：

```powershell
Copy-Item .env.example .env
```

方式二：直接在当前终端中设置环境变量：

```powershell
$env:GEMINI_API_KEY = "your_api_key_here"
```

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

- `mvp.py` 已将工作区绑定到当前目录（`workspaces=[str(Path.cwd().resolve())]`），并同时启用 SDK 内置工具与自定义基础工具。
- 如需进一步收紧/放开执行权限（如命令确认、仅限工作区写入），可在 `LocalAgentConfig` 中传入 `policies=[...]`（参考 `google.antigravity.hooks.policy`）。
