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

### 说明

- `mvp.py` 默认使用只读模式的 `LocalAgentConfig`，如需启用文件写入/命令执行等工具权限，可传入 `capabilities=CapabilitiesConfig()`。
