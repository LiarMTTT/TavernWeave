---
name: sillytavern-media-live2d-runtime
description: "规划并审查 SillyTavern 角色卡的音频、图像、视频、多模态及 Live2D 接入方案，明确来源溯源、按需懒加载、事件绑定、运行能力探测、静态立绘降级与销毁清理规则。适用于接入酒馆助手音频通道、划定 Live2D 适配边界及制定真机验收计划，静态阶段不下载或执行远程媒体。"
---

# SillyTavern 媒体与 Live2D 运行时设计

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

直接在卡片脚本与内嵌界面中管理音频、立绘、视频与 Live2D 生命周期，无需额外手写酒馆不消费的私有 JSON 清单台账。静态阶段保持零联网拉取，真实解码播放与 WebGL 渲染留到酒馆真机验证。

## 1. 媒体预加载、酒馆助手音频与 Live2D 清理规范

动手前按需查阅[媒体资产字段参考](references/media-manifest-contract.md)与[音频及 Live2D 生命周期规范](references/audio-and-live2d-lifecycle.md)：

1. **来源与懒加载节制**：远程链接统一使用 HTTPS；压缩首屏立即预加载项，非首屏音视频与大图一律按需懒加载，不把体积未知的远程文件设为阻塞式预加载。
2. **Tavern Helper 音频接入**：仅操作受支持的 `bgm` 与 `ambient` 双通道并做局部增量更新，未经作者要求不清空玩家既有歌单与音量设置。
3. **Live2D 探测与销毁配对**：不假定酒馆存在统一的内置 Live2D 全局对象，先做宿主扩展能力探测并提供无扩展时的静态立绘降级兜底；每一次音频播放或 Live2D 挂载均须绑定 `pagehide` 与切聊天销毁清理，防止切卡后串音或 WebGL 内存泄漏。

## 2. 真机待验边界与参考资料

静态检查无法证实真实 MIME/CORS 响应头、浏览器自动播放放行、音轨切换、WebGL 上下文或手机端内存表现：真机运行验证交 `$sillytavern-runtime-debug`，整卡体积审计交 `$sillytavern-rolecard-performance`，单独导出媒体控制脚本热测交 `$sillytavern-component-update`。

- [媒体资产字段参考](references/media-manifest-contract.md)：资产来源、音频通道与 Live2D 字段说明。
- [音频及 Live2D 生命周期规范](references/audio-and-live2d-lifecycle.md)：事件绑定、销毁清理与静态降级细则。
