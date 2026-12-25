---
name: daily-poster
description: 每日海报自动化工作流：扫描本地图片文件夹、单图或 Markdown 文档（零视觉 Token），按顺序执行 Prompt Card 排版、Seko G2 1K 海报生成（low 思考强度，固定提示词）、即梦双档 2K 高清放大（支持直接放大原图或放大 Seko 海报，仅自动删除临时 1K 原海报），输出到 ~/Downloads/YYYYMMDD，并支持无素材独立撰写与归档自媒体文案到【语录】自媒体网感.md。
---

# 每日海报工坊

## 默认固定参数
- **Seko 海报模型**：`gimage-2`（全能图片 G2）
- **思考强度**：`low`（`image_quality: 1`）
- **Seko 分辨率**：`1K`（`resolution_type: 2`）
- **默认画幅比例**：`3:4`（`vision_ratio_id: 4`）
- **固定提示词**：`Create an award-winning movie poster based on @image1`
- **即梦放大档位**：双档智能高清放大 `2K`（`dreamina-canvas node upscale image --mode pro --resolution 2K --detail 50`）
- **清理规则**：即梦 2K 放大成功落盘后，仅自动删除系统临时目录中的 Seko 1K 海报，放大用户目录原图时绝不删除原文件
- **输出目录**：`/Users/macbook/Downloads/YYYYMMDD/`（可通过 `DAILY_POSTER_OUTPUT_ROOT` 覆盖，只保留 Prompt Card 与高清成品）
- **文案归档**：`/Users/macbook/Documents/wiki/Inbox/【语录】自媒体网感.md`（可通过 `DAILY_POSTER_ARCHIVE_MD` 覆盖，按 `### YYYYMMDD` 往后追加）
- **执行策略**：所有步骤默认直接执行，无需二次确认；全程不读取图片内容（零视觉 Token）。

## 步骤校验与独立运行规则
- **前置校验**：未提供图片目录、图片文件或 `.md` 文档前，第 01 步（Prompt Card 排版）、第 02 步（Seko 海报）与第 03 步（即梦放大）均不执行。
- **Prompt Card 排版（第 01 步）**：每张待排版图片必须具备非空提示词；如果目录里只有纯图片没有提示词，应提示补填提示词或改走第 02、03 步，不填充假提示词。
- **Seko 海报生成（第 02 步）**：只要目录或文档内有可用图片即可直接运行。
- **即梦高清放大（第 03 步）**：既可以放大 Seko 刚生成的临时海报（`suffix="海报"`），也可以跳过 Seko 直接放大任意目录中的用户原图（`suffix="高清"`，`delete_source=False`）。
- **自媒体文案归档（第 04 步）**：支持完全脱离图片素材单独运行；只要提供日期以及抖音任务标签或写作要求，即可撰稿并调用 `archive_copywriting` 按 `### YYYYMMDD` 往后追加到归档文档。
