<div align="center">

# 每日海报工坊 · feis-daily-poster

> **面向 Antigravity 的每日海报自动化工作流插件**
> 把「素材 / MD 文档 → Prompt Card → Seko 海报 → 即梦 2K 高清放大 → 自媒体文案归档」封装成苹果极简黑白控制台，全程零视觉 Token，支持 macOS 与 Windows 双端运行

[![Antigravity Plugin](https://img.shields.io/badge/Antigravity-Sidecar%20%2B%20CLI%20Plugin-1D1D1F)](#快速开始)
[![Platform](https://img.shields.io/badge/平台支持-macOS%20%7C%20Windows-0071E3)](#windows-安装)
[![Zero Deps](https://img.shields.io/badge/Python-零第三方依赖-30D158)](#环境要求)
[![License](https://img.shields.io/badge/License-MIT-FF8C00)](LICENSE)

<br>

**克隆这一个仓库，安装一个一体化工作台插件（内置 Seko OAuth 桥接与 CLI，不含任何本地令牌，无需单独安装 Seko 插件）。**

[核心特性](#核心特性) · [工作流程](#工作流程) · [目录结构](#目录结构) · [环境要求](#环境要求) · [Windows 安装](#windows-安装) · [macOS 安装](#macos-安装) · [常见排障](#常见排障) · [许可证](#许可证)

</div>

---

## 核心特性

- **苹果风黑白极简控制台**：基于 Antigravity 原生 Sidecar 面板（无需 MCP），单文件自包含 HTML，非衬线字体栈（`SF Pro` / `PingFang SC`），大留白与 `1px` 精细描边，自动适配深浅色模式，挂载在 Antigravity 右侧面板。
- **2 轮极简低耗批处理（`run_daily_batch`）**：单次调用自动串跑 Prompt Card、Seko 唯一画布分批生图（防重扣积分 + 无水印直链）与即梦并发 2K 放大清理；配套精简版内嵌质检技能说明，免读无关长文档与历史归档，相比逐张多轮调用可节省 70% 以上上下文 Token。
- **支持 MD 文档与文件夹直导**：直接选择 `.md` 文档、图片文件夹或单图，自动解析标准 Markdown `![alt](path)`、Obsidian `![[image.png]]` 与 `<img src="...">`，智能识别“先词后图 / 先图后词”、代码块与裸 MJ 参数段（含多图共享同条提示词），精准配对不位移。
- **全程零视觉 Token**：后端只读取文件名、字节数和图片尺寸元数据（macOS 走 `sips`，Windows 走纯 Python PNG/JPEG 头部解析），绝不把大图内容读取进模型上下文。
- **面板配参 + 会话内 AI 思考执行**：点击底部 **「交给 AI 全流程执行」**，面板把所选参数与素材路径发入对话，由 AI 自动起中文主题文件名、写忠实中文翻译（`--` 参数原样保留）、串联全流程并撰写文案。
- **Seko 全参数可调 + 原图无水印直链**：`Model` / `Quality` / `Resolution` / `Ratio` / `Prompt` 全部可调并自动记忆（默认 `gimage-2` / `low` / `1K` / `3:4`），免确认直跑，走 `node.result.items[0].url` 原始无水印 PNG 直链下载。
- **即梦高清放大参数全可调 + 自动清理**：对齐即梦原生智能超清能力（`mode` / `resolution` / `detail` 可调，默认 `pro` / `2K` / `50`），成品落盘至 `~/Downloads/YYYYMMDD/` 后自动删除临时的 Seko 原海报。
- **自媒体文案一键派单归档**：只需在面板填入可选的抖音每日任务标签与写作要求，AI 按内嵌的 CMPP 8 法（≤ 20 字短标题）、专业教程干货结构与 23 项去 AI 味速查表直接撰稿，经代码级违禁词与罐头废话前置拦截后追加到 `【语录】自媒体网感.md`。
- **随包解决 Seko Windows/macOS 授权难题**：内置 `seko_mcp_bridge.py` 与 `seko_cli.py`，直接集成在 `daily-poster` 单个插件内，通过固定 `client_id` 与本地 loopback 回调完成 OAuth 2.0 PKCE 授权与自动续期。

原创工作流与示例署名 **非叔的AIGC**。

---

## 工作流程

```mermaid
flowchart LR
    A["导入图片文件夹 / .md 文档\n(零视觉 Token)"] --> B["AI 起中文文件名与译文\n生成 Prompt Card (1536×2048)"]
    B --> C["Seko 远程 MCP\n直出无水印临时海报"]
    C --> D["即梦官方 CLI 智能超清\n2K / 4K / 8K 高清放大"]
    D --> E["落盘 ~/Downloads/YYYYMMDD/\n自动删除临时原海报"]
    E --> F["AI 撰写文案 + 去 AI 味复评\n追加至【语录】自媒体网感.md"]
```

---

## 目录结构

```text
feis-daily-poster/
├── plugin.json                 # Antigravity 一体化插件清单
├── server.py                   # 跨平台零依赖 Python CLI 后端
├── seko_mcp_bridge.py          # 内置 Seko OAuth 2.0 PKCE 授权与接口桥接
├── seko_cli.py                 # 内置 Seko 命令行入口
├── sidecars/
│   └── panel/
│       ├── sidecar.json        # Antigravity Sidecar 面板清单（无需 MCP）
│       └── main.mjs            # Sidecar HTTP 服务与前端桥接
├── assets/
│   └── logo.svg                # 插件矢量图标
├── ui/
│   └── app.html                # 苹果黑白极简单文件控制台界面
├── skills/
│   └── daily-poster/
│       └── SKILL.md            # 配套工作流与 Seko 技能说明
├── install.ps1                 # Windows 一键安装脚本
├── install.sh                  # macOS / Linux 一键安装脚本
├── README.md
└── LICENSE
```

---

## 环境要求

1. **Antigravity 桌面端** + **Node.js 20+**（用于运行 Sidecar 面板）。
2. **Python 3.10+**（Windows 安装时请勾选 `Add Python to PATH`）。本仓库全部 Python 脚本仅用标准库，**无需 `pip install`**。
3. **可选依赖 · Prompt Card 排版**：将 `prompt-card-maker` 技能放置到对应目录，并确保本机已安装 Google Chrome 或 Microsoft Edge：
   - Windows：`%USERPROFILE%\.gemini\config\skills\prompt-card-maker\`
   - macOS：`~/.gemini/config/skills/prompt-card-maker/`
4. **可选依赖 · 即梦高清放大**：安装并登录官方 **`dreamina-canvas`** CLI，确保终端可直接执行 `dreamina-canvas --help`。

---

## Windows 安装

打开 PowerShell，依次执行：

```powershell
# 1. 克隆仓库
git clone https://github.com/liangfeiiiii/feis-daily-poster.git
cd feis-daily-poster

# 2. 一键安装一体化插件（自动探测 Python 并清理旧版独立 seko 插件）
powershell -ExecutionPolicy Bypass -File .\install.ps1

# 3. 完成一次 Seko 账号 OAuth 登录（浏览器自动弹出，点击确认即可）
python "$env:USERPROFILE\.gemini\config\plugins\daily-poster\seko_cli.py" login
```

授权成功后令牌会保存在本地 `%USERPROFILE%\.gemini\config\plugins\daily-poster\seko_token.json`，后续自动通过 `refresh_token` 续期。

重启 Antigravity 桌面端，在 **Plugins** 页确认 `daily-poster` 已启用，即可在右侧面板打开 **每日海报工坊**。

---

## macOS 安装

```bash
git clone https://github.com/liangfeiiiii/feis-daily-poster.git
cd feis-daily-poster
chmod +x install.sh && ./install.sh
python3 ~/.gemini/config/plugins/daily-poster/seko_cli.py login
```

刷新或重启 Antigravity 界面后即可使用。

---

## 可选环境变量

如果另一台电脑的输出目录或 Obsidian 仓库路径与默认位置不同，可通过环境变量覆盖：

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DAILY_POSTER_OUTPUT_ROOT` | `~/Downloads` | 当日成品根目录（自动创建 `YYYYMMDD` 子目录） |
| `DAILY_POSTER_ARCHIVE_MD` | `~/Documents/wiki/Inbox/【语录】自媒体网感.md` | 自媒体文案追加归档路径 |
| `DAILY_POSTER_WIKI_ASSETS` | `~/Documents/wiki/assets` | 解析 Obsidian `![[图片]]` 时的附加搜索目录 |
| `DREAMINA_CANVAS_BIN` | 自动从 `PATH` 探测 | 显式指定 `dreamina-canvas(.exe)` 路径 |

---

## 常见排障

- **报错 `Not signed in to Seko`**：重新执行一次 `daily-poster/seko_cli.py login`。
- **Seko 授权报 `invalid_redirect_uri` 或 `Unauthorized`**：使用插件内置的 `seko_cli.py login` 完成 OAuth 授权。
- **提示找不到 `dreamina-canvas`**：确认已将其加入系统 `PATH`，或设置 `DREAMINA_CANVAS_BIN` 环境变量。
- **下载的海报带水印**：始终通过插件内的 `run_seko_poster` 拉取，它走的是 `node.result.items[0].url` 原始无水印 PNG 直链。

---

## 安全说明

仓库 `.gitignore` 已排除 `seko_token.json`、`state.json` 与 `.env*`，所有本地登录令牌与运行状态仅保存在本机，不会提交到 GitHub。

---

## 许可证

本项目基于 [MIT License](LICENSE) 开源，允许自由使用、修改和分发（包括商业用途），前提是保留原始版权声明与许可声明。完整条款请参阅 [LICENSE](LICENSE) 文件。

Copyright © 2026 FEIS DESIGN
