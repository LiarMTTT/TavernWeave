---
name: tw-25d-map-builder
description: "设计、生成与检验 2.5D 交互大地图、正俯视多层室内平面图和昼夜或装修差分。适用于角色卡地图、分块拼接、建筑拆层、楼梯对齐、黑雾探索、近远视野、队友共享、路径记忆与头像坐标。用宿主实际可用的生图能力制作样张，正式制卡交给现有制卡管线。"
---

# 交互地图与楼层平面图

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)。术语首次出现时要解释，沿用用户选定的新人/入门/熟练/老手挡位，并在每个挡位都讲清必要的改动和故障。Soul 和文本精修模式都不会关闭这些基本规则。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，并在执行特定宿主的命令前，完成其中要求的宿主、工具和持久化检查。继续遵守本技能的范围、授权和验收要求。
<!-- tw-plugin-runtime-entry:end -->

## 先确认出图来源和额度

大地图、时段差分、遮挡重绘和室内默认优先用 [Gemini Nano Banana 3](https://aistudio.google.com/docs/models/gemini-nano-banana-3)（`gemini-nano-banana-3`）。先看当前客户端实际能否调用和参考原图编辑。缺少入口就交付原图、遮罩和提示词，不自动切到 GPT Image。用户明确指定 GPT 试画时只对该轮生效，叫停试画后立即停止生成。不得自动付费调用。

按[全天光照与建筑拆层](references/lighting-and-layers.md)执行。写实、二次元手绘分别定样。先锁定接近正俯视的平行投影和地面比例，从同一张白天母图做完 24 小时变化，再抠出建筑，重绘被遮挡的部分。检查浮起轮廓和移走后的地面，最后逐栋制作室内差分。默认沿用原图分辨率。

## 从玩家能做什么开始

1. 接手项目先读现有设计、素材和坐标约定。新项目先明确玩法、原创场景或获准使用的参考、目标设备与交付位置。写入前按[$consult-tavernweave-library](../consult-tavernweave-library/SKILL.md)和 A0 核对范围，分开保留原件、确认的修改与测试产物。
2. 只做本次需要的阶段。先定一张真实母图、地标编号、视角、可探索边界和世界尺寸。批量生产前先对齐一个小样，例如一张户外图、一张不同光照图、一栋能进入的建筑和一处楼层变化。沿用用户已确认的决定。
3. 核对宿主实际能否生图和参考原图编辑。用户要看效果且选定的出图来源可用，就出图、验图并留存提示词。能力缺失时提供[提示词和返修办法](references/prompts.md)及参考图清单。仅凭提示词不能声称已画好或精确对齐。不得自动下载、安装、付费调用、发送局域网日志或修改宿主偏好。
4. 按[制图和工具说明](references/production.md)检查视角、对位、通行、内存、图层、命令和可选的离线编译器。先量实图尺寸和地标偏移，再判断差分能否使用。即使图像检查通过，家具堵门也要返修。
5. 按[探索与坐标](references/exploration.md)处理黑雾、近远视野、发现、队友共享、移动与头像。文中有长方形大图和室内局部坐标示例。[港镇清单示例](assets/examples/harbor.json)只说明输入结构，不代表实际跑过。

## GPT 出图去噪，Gemini 原样保留

**GPT Image 去噪工具**用 [hehee9/gpt-image-restore](https://github.com/hehee9/gpt-image-restore)，实测版本为 [bc9a9091](https://github.com/hehee9/gpt-image-restore/tree/bc9a90916a2213b14024b57e79be4773aa60c3ca)。大地图和室内都先保留原图，逐张用本机 CPU 的 `safe` 轻档处理副本，再对齐。轻档保留亮点。按原尺寸检查屋瓦、楼梯线、窗灯和树冠，伤到细节就退回原图。这个外部工具单独提供，TW 不自动下载、安装或上传图片。

**Gemini 出图直接跳过去噪**，保留原文件字节。来源未知或已处理的图先用 `original`，不要按客户端名称或画风猜出图来源。

把下方三个占位符换成技能目录、可信的本地去噪工具目录和测试目录。每套图片使用新输出目录。

```sh
python -B "<skill-root>/scripts/prepare_map_art.py" --source gpt --script "<restore-root>/restore_gpt_image.py" --preset safe --input "<work>/day.png" "<work>/dusk.png" "<work>/night.png" "<work>/moon.png" --out "<work>/prepared"
python -B "<skill-root>/scripts/prepare_map_art.py" --source gemini --input "<work>/day.png" --out "<work>/originals"
```

## 接入原有工程

- 做沙盒或嵌入界面时交给[$sillytavern-embedded-ui](../sillytavern-embedded-ui/SKILL.md)。从[生命周期模块](templates/tw_map_lifecycle_and_bridge_template.mjs)和[探索模块](templates/tw_map_exploration.mjs)开始，界面自己负责重绘和清理。已确认的玩法变化统一交给项目现有的状态写入方。
- 接手旧卡要保留原有编号、素材来源、历史和存档约定。整卡结构用[$tavern-card-builder](../tavern-card-builder/SKILL.md)，正式构建和回读用[$sillytavern-card-pipeline](../sillytavern-card-pipeline/SKILL.md)。独立地图预览不能替代正式制卡。真实宿主故障由[$sillytavern-runtime-debug](../sillytavern-runtime-debug/SKILL.md)拿对应成品核对。

## 交付要能复查

列出原图与返修结果、地标偏移、失败项和实际覆盖范围。用户需要且条件允许时提供可操作的本地预览。分开报告素材检查、模拟交互、真实宿主与设备表现及作者验收。标明缺失素材或未验证接口。其他作品的图片数、地图比例、楼层数、供电机制和通信方式不能套成通用限制。
