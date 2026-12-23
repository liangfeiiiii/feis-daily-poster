---
name: daily-poster
description: 每日海报自动化工作流：扫描本地图片文件夹或单图（零视觉 Token），按顺序执行 Prompt Card 排版、Seko G2 1K 海报生成（low 思考强度，固定提示词）、即梦双档 2K 高清放大（完成后自动删除 1K 原海报），输出到 ~/Downloads/YYYYMMDD，并归档自媒体文案到【语录】自媒体网感.md。
---

# 每日海报工坊

## 默认固定参数
- **Seko 海报模型**：`gimage-2`（全能图片 G2）
- **思考强度**：`low`（`image_quality: 1`）
- **Seko 分辨率**：`1K`（`resolution_type: 2`）
- **默认画幅比例**：`3:4`（`vision_ratio_id: 4`）
- **固定提示词**：`Create an award-winning movie poster based on @image1`
- **即梦放大档位**：双档智能高清放大 `2K`（`dreamina-canvas node upscale image --mode pro --resolution 2K --detail 50`）
- **清理规则**：即梦 2K 放大成功落盘后，立即删除临时的 Seko 1K 海报
- **输出目录**：`/Users/macbook/Downloads/YYYYMMDD/`（只保留 Prompt Card 与 2K 海报）
- **文案归档**：`/Users/macbook/Documents/wiki/Inbox/【语录】自媒体网感.md`（按 `### YYYYMMDD` 追加）
- **执行策略**：所有步骤默认直接执行，无需二次确认；全程不读取图片内容（零视觉 Token）。
