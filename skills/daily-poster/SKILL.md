---
name: daily-poster
description: 每日海报与 Seko 一体化创作工作台（macOS / Windows 跨平台 Sidecar + CLI 版，不依赖 MCP）。当用户给出包含图片和提示词的 Markdown 文档、只含图片或图文的本地目录、单张图片，或说做每日海报、打开每日海报工坊、做卡片加 Seko 生成海报加即梦 2K 放大、用 Seko 查画布/生图/生视频、daily-poster 时触发。全程零视觉 Token（不读大图内容），依次完成 Prompt Card 排版、Seko 海报生成、即梦 2K 高清放大（自动删临时 1K 图）并落盘到当日目录，按需归档自媒体文案。
---

# 每日海报工坊（daily-poster）

一体化创作工作台，内置 Prompt Card 提示词卡片、Seko OAuth 授权与画布生图/视频、即梦 2K 高清放大与自媒体文案归档。所有脚本与令牌均集中在 `daily-poster` 单个插件目录下，采用 **本地 Sidecar 面板 + Python CLI** 运行，不依赖 MCP 服务。

---

## 一、打开可视化控制台面板

当用户说“打开每日海报工坊”或需要交互式面板时，在回复中直接提供 Sidecar 面板链接：

[每日海报工坊](sidecar://daily-poster/panel/)

---

## 二、命令行调用方式（零视觉 Token）

> **零视觉 Token 铁律**：全程使用本地 CLI 的 `scan_images` 读取文件名、大小、尺寸与附近提示词，**禁止**对大图调用 `read_file` 消耗视觉 Token。

* **macOS / Linux**：
  ```bash
  python3 ~/.gemini/config/plugins/daily-poster/server.py --tool <工具名> --args-file "<参数.json>"
  ```
* **Windows（PowerShell）**：
  ```powershell
  $env:PYTHONUTF8 = "1"
  & "$env:USERPROFILE\.local\bin\python3.12.exe" "$env:USERPROFILE\.gemini\config\plugins\daily-poster\server.py" --tool <工具名> --args-file "<参数.json>"
  ```

可用工具名与参数：
- `get_state`：`{"date": "YYYYMMDD"}`（读取当日配置与成品列表）
- `scan_images`：`{"folder_path": "<目录或md绝对路径>"}`（扫描图片元数据与提示词）
- `run_prompt_cards`：`{"date": "YYYYMMDD", "items": [{"path": "...", "name": "...", "prompt": "...", "zh": "..."}]}`
- `run_seko_poster`：`{"image_path": "...", "name": "...", "ratio": "3:4", "model": "gimage-2", "quality": "low", "resolution": "1K", "prompt": "Create an award-winning movie poster based on @image1", "date": "YYYYMMDD"}`
- `run_dreamina_upscale`：`{"poster_path": "...", "target_name": "...", "suffix": "海报", "mode": "pro", "resolution": "2K", "detail": 50, "date": "YYYYMMDD", "delete_source": true}`
- `archive_copywriting`：`{"date": "YYYYMMDD", "title": "...", "body": "...", "tags": "...", "save": true}`
- `open_output_folder`：`{"date": "YYYYMMDD"}`
- `list_outputs`：`{"date": "YYYYMMDD"}`

---

## 三、内置 Seko 单独调用（查画布 / 生图 / 生视频 / 登录）

工作台内置 `seko_cli.py`，可直接调用商汤 Seko 全部画布与创作接口，无需安装单独的 `seko` 插件：

* **macOS / Linux**：`python3 ~/.gemini/config/plugins/daily-poster/seko_cli.py <子命令>`
* **Windows（PowerShell）**：`& "$env:USERPROFILE\.local\bin\python3.12.exe" "$env:USERPROFILE\.gemini\config\plugins\daily-poster\seko_cli.py" <子命令>`

常用子命令：
- `status`：检查 Seko 登录状态（不输出令牌明文）
- `login`：弹出浏览器完成 Seko OAuth 登录授权（令牌保存在 `daily-poster/seko_token.json`）
- `list-tools` / `list-tools --full`：列出 Seko 支持的所有接口工具与参数结构
- `call <工具名> --args '{"key": "value"}'` 或 `--args-file "<参数.json>"`：调用任意 Seko 工具

---

## 四、默认固定参数

| 环节 | 参数 | 默认值 |
| :--- | :--- | :--- |
| **Prompt Card** | 尺寸与模板 | `1536×2048`（3:4 茶白模板，`prompt-card-maker`） |
| **Seko 海报** | 模型 | `gimage-2`（全能图片 G2） |
| **Seko 海报** | 思考强度 | `low`（`image_quality: 1`） |
| **Seko 海报** | 分辨率 | `1K`（`resolution_type: 2`） |
| **Seko 海报** | 画幅比例 | `3:4`（`vision_ratio_id: 4`） |
| **Seko 海报** | 提示词 | `Create an award-winning movie poster based on @image1` |
| **即梦放大** | 模式与档位 | `pro` / `2K` / `detail=50`（`dreamina-canvas node upscale image`） |
| **清理规则** | 删除临时图 | `delete_source=true`（即梦 2K 落盘后立即删除临时 Seko 1K 海报；放大用户原图时设 `suffix="高清"`、`delete_source=false`） |

---

## 五、执行流程

1. **解析文档或目录**：执行 `scan_images` 提取图片路径、英文提示词与日期（优先取文档内 8 位日期，否则取当天日期）。若目录里只有纯图片没有提示词，先向用户确认是要补提示词、直接生海报加放大，还是仅放大原图。
2. **准备卡片字段**：从英文提示词提炼准确中文主题词作为 `name`，忠实翻译 `--` 之前的描述部分为 `zh`，`--v`、`--ar` 等参数串逐字符保留英文原文。
3. **生成 Prompt Card**：执行 `run_prompt_cards` 输出到当日成品目录。
4. **Seko 生成 1K 临时海报**：逐张执行 `run_seko_poster`，自动下载无水印 PNG 到系统临时目录。
5. **即梦 2K 高清放大**：拿到 `poster_path` 后逐张执行 `run_dreamina_upscale`，输出 2K 海报并自动清理临时 1K 原图。
6. **可选：写自媒体文案并归档**：按全局写作规范与标题规范写好文案，执行 `archive_copywriting` 按 `### YYYYMMDD` 追加到归档文档。
7. **交付汇报**：列出成品路径，有失败项如实说明。

---

## 六、首次使用前置检查

1. **Seko 账号登录**：
   - macOS：`python3 ~/.gemini/config/plugins/daily-poster/seko_cli.py login`
   - Windows：`& "$env:USERPROFILE\.local\bin\python3.12.exe" "$env:USERPROFILE\.gemini\config\plugins\daily-poster\seko_cli.py" login`
2. **即梦官方 CLI 安装与登录**：确保终端可执行 `dreamina-canvas --help`。
