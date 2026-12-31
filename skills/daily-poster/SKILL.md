---
name: daily-poster
description: 每日海报与 Seko 一体化创作工作台（macOS / Windows 跨平台 Sidecar + CLI 2 轮低耗版，不依赖 MCP）。当用户给出含图片和提示词的 Markdown 文档、图片目录或单图，或说做每日海报、打开每日海报工坊、用 Seko 查画布/生图/生视频时触发。全程零视觉 Token，单次 run_daily_batch 自动完成 Prompt Card、Seko 分批生图与即梦并发 2K 放大清理，同轮并行归档去 AI 味文案。
---

# 每日海报工坊（2 轮低耗版）

所有脚本与令牌集中在 `daily-poster` 单插件目录，采用 **本地 Sidecar 面板 + Python CLI** 运行，不依赖 MCP。打开面板链接：[每日海报工坊](sidecar://daily-poster/panel/)

## 一、省 Token 铁律（2 轮收工）

1. **零视觉 Token**：严禁对任何大图调用 `read_file`。
2. **禁止读取无关长文档**：只读本技能与目标 `.md`（或跑 `scan_images`），**严禁**再额外读取 `feis-wx-svg/SKILL.md`、`dreamina-canvas-cli/SKILL.md`、`social-media-copywriting/SKILL.md`、`prompt-card-maker/SKILL.md` 或历史归档文档 `【语录】自媒体网感.md`（归档工具自动追加）。
3. **2 轮极简流程（过程静默，最终只给极简回执）**：
   - **第 1 轮**：读目标 `.md` + 调 `scan_images` 拿绝对路径与尺寸（已有 3:4 成品图的项设 `skip_seko: true, poster_path: "<路径>"`）。
   - **第 2 轮**：一次性完成全部中文命名、忠实中文翻译（`--` 参数串逐字符保留英文原文，不含违禁词）与文案撰写，同轮并行调用 `run_daily_batch` 与 `archive_copywriting`。
   - **极简交付**：只输出成品链接表、5 到 6 个 ≤ 20 字纯标题（不写长理由）、正文与一行质检分数。

## 二、命令行调用（macOS / Windows）

* **macOS / Linux**：`python3 ~/.gemini/config/plugins/daily-poster/server.py --tool <工具名> --stdin`（或 `--args-file "<参数.json>"`）
* **Windows（PowerShell）**：`$env:PYTHONUTF8 = "1"; & "$env:USERPROFILE\.local\bin\python3.12.exe" "$env:USERPROFILE\.gemini\config\plugins\daily-poster\server.py" --tool <工具名> --args-file "<参数.json>"`

核心工具：
- **`run_daily_batch`（推荐主力）**：单次调用自动串跑 Prompt Card → Seko 唯一画布分批生图（防重扣+无水印直链）→ 即梦唯一画布并发 2K 放大并删临时 1K 图：
  ```json
  {
    "date": "20261231",
    "items": [{"path": "/abs/img.png", "name": "中文主题名", "prompt": "en --ar 16:9", "zh": "中文译文 --ar 16:9"}],
    "seko": {"model": "gimage-2", "quality": "low", "resolution": "1K", "ratio": "3:4", "prompt": "Create an award-winning movie poster based on @image1"},
    "upscale": {"mode": "pro", "resolution": "2K", "detail": 50, "delete_source": true},
    "seko_batch_size": 2,
    "upscale_workers": 3
  }
  ```
  单项支持 `skip_card`、`skip_seko`、`skip_upscale`、`poster_path`；全局支持 `skip_cards`、`skip_seko`、`skip_upscale`。
- **单步与辅助工具**：`scan_images`、`get_state`、`run_prompt_cards`、`run_seko_poster`、`run_dreamina_upscale`、`archive_copywriting`、`list_outputs`、`open_output_folder`。
- **内置 Seko 独立 CLI**：`python3 ~/.gemini/config/plugins/daily-poster/seko_cli.py <status|login|list-tools|call>`（Windows 用 `$env:USERPROFILE\.local\bin\python3.12.exe`）。

## 三、内嵌自媒体文案与去 AI 味速查表

1. **短标题（5 到 6 个，严控 ≤ 20 字符）**：普通观众视角说人话，少即是多，融合 CMPP 8 法（数字/对比/热词/疑问/对话/好奇/俗语/台词）且至少覆盖 3 类人性切角（踩坑自曝、算时间/积分代价账、反常识拆穿、困境共鸣/资产复用）；禁日志汇报体与自嗨黑话。第 1 条作归档主标题。
2. **干货正文（200 到 350 纯中文字，不含标签）**：自然四层实料（不加序号）：主观判断 → 真实踩坑（严格基于 `.md` 事实，不编造没看见的画面）→ 讲透因果的实操与参数取舍 → 可复用落点，讲完即收。正文品牌词 ≤ 1 次（其余放 `#标签`）；禁报菜名、禁“今天用/这次拿/核心架子/画面层次/茶白提示词卡片/均由 AI 生成/虚构概念海报/适合拿来做/评论区聊聊”。
3. **违禁词与 23 项去 AI 味硬门槛（≤ 2.0 分且零 S 级）**：
   - **零容忍违禁词**（标题+正文+标签逐字清零）：单字**“最”**、极致、顶级、天花板、第一、唯一、全网、绝对、100%、封神、无敌、神器、必看、闭眼抄、跨平台名与导流词；禁破折号、少用冒号/分号/引号；禁黑话（锁死、克制、赋能、打造、助力、开启、深度、全方位、系统性、重塑）。
   - **清零 S 级信号**：`F01` 翻案腔（禁用“不是…而是…”与虚空立靶）、`F02` 抽象占位句、`F03` 预告冒号腔、`F04` 导师陪伴腔、`F05` 装酷短促断句腔；严防 `F06` 翻译腔、`F11` 骨架重复、`F16` 单句三顿号。
   - AI 生成标识走各平台发布页官方开关，不写进正文。

## 四、首次使用前置检查

1. Seko 登录：`python3 ~/.gemini/config/plugins/daily-poster/seko_cli.py login`
2. 即梦 CLI：确保终端可执行 `dreamina-canvas --help`。
