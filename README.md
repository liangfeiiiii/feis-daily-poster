# 每日海报工坊（feis-daily-poster）

面向 Antigravity 的每日海报自动化工作流插件，采用苹果风黑白极简控制台界面，支持 **macOS 与 Windows 双端运行**，全程零视觉 Token（不把大图读取进模型上下文）。

作者：**非叔的AIGC**

## 工作流概览

1. **素材导入**：支持选择图片文件夹、单张/多张图片，或直接解析包含图文与提示词的 `.md` 文档（兼容标准 Markdown `![alt](path)`、Obsidian `![[image.png]]` 与 `<img src="...">`）。
2. **Prompt Card 排版**：调用 `prompt-card-maker` 渲染 1536×2048（3:4）茶白提示词卡片至 `~/Downloads/YYYYMMDD/`。
3. **Seko 海报生成**：通过内置跨平台 `seko_mcp_bridge.py` 直连 Seko 远程 MCP，支持自定义 **Model / Quality / Resolution / Ratio / Prompt**（默认 `gimage-2`、`low`、`1K`、`3:4`），免确认直跑，直接通过 `node.result.items[0].url` 拉取 **无水印原始 PNG**。
4. **即梦双档高清放大**：调用 `dreamina-canvas` 官方 CLI 原生智能超清能力（默认 `pro`、`2K`、`detail 50`，支持 `2K / 4K / 8K` 与细节强度调节），落盘至 `~/Downloads/YYYYMMDD/` 后自动删除临时 1K 原海报。
5. **自媒体文案归档**：只需在面板里填写可选的抖音任务标签与写作要求，点击 **「交给 AI 全流程执行」**，由对话中的 AI 自动起中文文件名、翻译提示词、撰写文案、跑 `de-ai-writing` 复评（≤ 2.0 分）并追加到 `【语录】自媒体网感.md`。

## 仓库结构

```text
feis-daily-poster/
├── plugin.json                 # Antigravity 插件清单
├── mcp_config.json             # MCP 服务配置模板
├── server.py                   # 跨平台零依赖 Python MCP App 后端
├── assets/logo.svg             # 插件图标
├── ui/app.html                 # 苹果极简黑白单文件 UI
├── skills/daily-poster/        # 配套工作流技能
├── companion/seko/             # 随包附带 Seko OAuth 桥接插件（不含任何令牌）
├── install.ps1                 # Windows 一键安装脚本
└── install.sh                  # macOS / Linux 一键安装脚本
```

## 安装前置条件

1. 已安装 **Antigravity** 桌面端。
2. 已安装 **Python 3.10+**（Windows 安装时请勾选 `Add Python to PATH`）。本插件后端 **零第三方 Python 依赖**。
3. 如需使用 Prompt Card 排版，请同时在以下目录放置 `prompt-card-maker` 技能（以及系统已安装 Chrome 或 Edge）：
   - Windows：`%USERPROFILE%\.gemini\config\skills\prompt-card-maker\`
   - macOS：`~/.gemini/config/skills/prompt-card-maker/`
4. 如需使用即梦高清放大，请先安装并登录官方 **`dreamina-canvas`** CLI，确保命令行可直接执行 `dreamina-canvas --help`。

## Windows 电脑安装步骤

1. 克隆仓库到本地任意目录：

   ```powershell
   git clone https://github.com/liangfeiiiii/feis-daily-poster.git
   cd feis-daily-poster
   ```

2. 运行一键安装脚本（自动探测当前 Python 路径，安装 `daily-poster` 与配套 `seko` 桥接插件）：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

3. 完成一次 Seko 账号 OAuth 登录授权（会自动弹出浏览器，点击确认即可）：

   ```powershell
   python "$env:USERPROFILE\.gemini\config\plugins\seko\seko_mcp_bridge.py" --login
   ```

   授权成功后令牌会保存在本地 `%USERPROFILE%\.gemini\config\plugins\seko\seko_token.json`，后续自动通过 `refresh_token` 续期。

4. 重启 Antigravity 桌面端，打开 **Plugins** 页面确认 `daily-poster` 与 `seko` 均已启用，即可在左侧栏或右侧 `+` 菜单打开 **每日海报工坊**。

## macOS / Linux 安装步骤

```bash
git clone https://github.com/liangfeiiiii/feis-daily-poster.git
cd feis-daily-poster
chmod +x install.sh && ./install.sh
python3 ~/.gemini/config/plugins/seko/seko_mcp_bridge.py --login
```

重启或刷新 Antigravity 界面后即可使用。

## 可选环境变量

如果你的本地输出目录或 Obsidian 仓库路径与默认不同，可在运行前配置以下环境变量：

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DAILY_POSTER_OUTPUT_ROOT` | `~/Downloads` | 当日成品文件夹根目录（自动建 `YYYYMMDD` 子目录） |
| `DAILY_POSTER_ARCHIVE_MD` | `~/Documents/wiki/Inbox/【语录】自媒体网感.md` | 自媒体文案追加归档文件 |
| `DAILY_POSTER_WIKI_ASSETS` | `~/Documents/wiki/assets` | 解析 Obsidian `![[图片]]` 时的附加搜索目录 |
| `DREAMINA_CANVAS_BIN` | 自动从 `PATH` 探测 | 显式指定 `dreamina-canvas(.exe)` 路径 |

## 常见排障

- **Windows 报错 `Not signed in to Seko`**：重新执行一次 `python "$env:USERPROFILE\.gemini\config\plugins\seko\seko_mcp_bridge.py" --login`，并在 Plugins 页重启 `seko` 服务。
- **提示 `dreamina-canvas` 找不到**：确认 `dreamina-canvas` 已加入系统 `PATH`，或设置 `DREAMINA_CANVAS_BIN` 指向可执行文件。
- **Seko 授权报错 `invalid_redirect_uri`**：必须使用本仓库内置的 `seko_mcp_bridge.py` 登录，不要直接把远程 URL 填进 `mcp_config.json`。
- **拉取海报不想带水印**：请始终通过本插件的 `run_seko_poster` 下载，它走的是 `node.result.items[0].url` 原始无水印 PNG 直链。

## 安全说明

仓库 `.gitignore` 已默认排除 `seko_token.json`、`state.json` 与 `.env*`。任何本地授权令牌都不会被提交到 GitHub。

## 许可证

本项目基于 [MIT License](LICENSE) 开源，允许自由使用、修改和分发（包括商业用途），前提是保留原始版权声明与许可声明。完整条款请参阅 [LICENSE](LICENSE) 文件。

Copyright © 2026 FS Design
