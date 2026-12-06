---
name: shadcn-tailwind-ui
description: "在 React、Vite 或 Next.js 项目中构建、调优或审查基于 shadcn/ui、Radix UI 基础原语与 Tailwind CSS 的无障碍响应式界面。涵盖组件组合、语义化设计令牌、深色模式、表单、对话框、表格、键盘交互及安全的 Tailwind 配置生成；不用于画布艺术、海报、字体包、非 React 框架或纯品牌设计。"
---

# shadcn/ui + Tailwind CSS 无障碍界面开发

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

修改界面文件前，通过 `$consult-tavernweave-library` 的 `shadcn-tailwind-ui` 路线加载 A0、响应式与 CSS 指南及候选设计参考（选定参考方向不代表获准擅自安装新依赖或覆盖既有配置）。默认遵循共享[前端设计质量标准](../consult-tavernweave-library/references/frontend-design-quality.md)：主动调研契合案例，提炼连贯单一的视觉方案，剔除空洞微文案与冗余英文装饰标注，尊重项目既有框架、包管理器、设计令牌与已装组件。

## 1. 适用边界与五步实施流程

适用于 React / Vite / Next.js 应用中的 Radix UI + shadcn/ui 组件组合、Tailwind 语义令牌、深浅色主题、`prefers-reduced-motion` 及表单/弹窗/表格/仪表盘/空态/错态/加载态实现（不分发第三方字体、图片或画布海报；再分发边界见[来源与许可说明](references/provenance.md)）：

1. **先盘点现有工程**：读取 `package.json`、锁文件、`components.json`、CSS 入口与现有组件，确认框架、Tailwind 主版本、路径别名、图标库与表单栈，保留用户本地定制，不盲目覆盖生成件。
2. **优先复用既有原语**：优先组合已安装的 shadcn 组件与语义颜色/间距/圆角/字号令牌；仅在高频变体或特定交互确有需要时才在项目内扩展封装。
3. **先搭语义结构再调样式**：使用合理标题层级、可见标签与错误关联，基于 Radix 原语实现对话框、菜单、标签页与浮层焦点管理，不手搓脆弱的自定义焦点陷阱。
4. **移动优先与自适应约束**：从最小支持视口写起，按少量断点增量覆盖；为收缩容器补齐 `min-w-0`、长文本换行与溢出滚动，兼顾深浅色、`200%` 缩放与触控热区。
5. **实盘检查与交互核验**：在最小必要范围内跑通类型检查、Lint、测试与构建，并实测纯键盘操作、焦点归还、表单报错、响应式断点与减动效表现（构建通过不等于交互正常）。

## 2. 组件交互与无障碍规范

- **语义元素与可访问名**：触发操作用 `Button`，页面跳转用链接，严禁给裸 `div` 绑点击事件；所有输入控件与纯图标按钮均须提供无障碍名称及清晰焦点环，报错信息精确关联到对应字段。
- **对话框与高危确认**：模态对话框须带标题、锁定内部焦点、支持 `Escape` 关闭并在关闭后归还焦点至触发按钮；破坏性操作写明后果并提供匹配风险等级的确认步骤。
- **令牌与静态类名**：优先使用 `bg-background`、`text-foreground`、`text-muted-foreground` 等语义令牌，不在组件内到处硬编码色值；避免运行时动态拼接 Tailwind 无法静态扫描的类名；状态表达不单靠颜色或动画。

## 3. Tailwind 配置安全生成与 shadcn 组件安装

不同 Tailwind 主版本配置方式不同（JS/TS 配置文件或 CSS `@theme`），动手前先对照已装版本官方文档。确需生成配置文件时，使用带预演保护的脚本（默认干跑零写入，仅 `--write` 新建、`--force` 显式覆盖，按模块制式匹配 `typescript` -> `.ts`、`esm` -> `.js`、`commonjs` -> `.cjs`，保留项目原有扫描路径、插件与令牌，不为迁就脚本擅改 `package.json`）：

```powershell
# 默认预演 TypeScript 配置，仅打印不写盘
python <skill-root>/scripts/generate_tailwind_config.py --framework react --format typescript --colors brand:#2563eb

# 写入 ESM 格式 tailwind.config.js
python <skill-root>/scripts/generate_tailwind_config.py --framework nextjs --format esm --write

# 显式覆盖 CommonJS 格式 tailwind.config.cjs
python <skill-root>/scripts/generate_tailwind_config.py --framework nextjs --format commonjs --force
```

调用 shadcn CLI 新增组件时：确认 `components.json` 与包管理器 → 检查目标组件是否已存在或含本地修改（**未经明确授权严禁覆盖含本地改动的组件**）→ 锁定匹配 CLI 版本 → 执行最小单组件 `add`（禁用默认 `--all`）→ 审查 diff 并跑通项目检查。

- 实施与验收速查单：[React 界面检查清单](references/react-ui-checklist.md)
- 衍生来源与许可边界：[来源与许可说明](references/provenance.md)
