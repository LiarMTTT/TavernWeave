# 卡片工程工具与固化套件指南（`tw_card.py`）

在 Python 3.9+ 环境下使用仅依赖标准库的 `tw_card.py`（兼容 `starter.py` 入口）管理角色卡工程，兼容 Windows OneDrive 同步桌面/文档目录、macOS `/tmp` 与常规工作区。

## 1. 常用命令

```sh
# 1. 只读查看任意 PNG 或 JSON 卡片内部结构（全程零磁盘写入）
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" inspect ./incoming-card.png

# 2. 新建纯文字卡或 MVU 变量卡工程（可选加装 mvu-fold 极简折叠框，或 mvu-hide 前端静默隐藏）
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-card --type text
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-mvu-card --type mvu --with mvu-fold
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-quiet-card --type mvu --with mvu-hide

# 3. 日常增删快捷命令：加世界书条目、加备选开场白、挂自制正则/状态栏脚本、加装或卸载套件
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" entry add ./my-card --title "雪之下雪乃" --group "02_角色档案" --keyword --key "雪之下" --key "雪乃"
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" greeting add ./my-card --id "branch-rain" --kind alternate
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" regex add ./my-mvu-card regex/statusbar.json --order 40 --role display
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" script add ./my-mvu-card scripts/hud.js --name "状态栏面板"
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" add-kit ./my-card mvu-runtime mvu-regex mvu-fold
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" remove-kit ./my-mvu-card mvu-fold

# 4. 拆解旧卡（默认保真模式）及一键解锁完整编辑权限
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" unpack ./incoming-card.png ./unpacked-card
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" unlock ./unpacked-card --type text

# 5. 联调期单件热导出（单导世界书/正则/脚本 JSON 拖入酒馆覆盖）与整卡导出回读校验
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-mvu-card --worldbook --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export ./my-mvu-card
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" check ./my-mvu-card ./my-mvu-card/dist/archive/<PNG-SHA-256>
```

## 2. 工程结构、灵活排序与回读保障

- **正文分离与宽松字段**：`greetings/*.md` 与 `worldbook/<分组>/*.md` 存放无头纯 Markdown 正文（新建卡默认将六个传统字段留空，单角色小卡或需工坊简介预览时仍可在 `card.json.metadata` 按需填写 `description`、`mes_example` 等字段）；目录内若提前放好 `cover.png` 则自动沿用，且打包时会自动剥离旧卡封面内残留的 `chara / ccv3` 载荷块。
- **MVU 单一初值与四操作契约**：`mvu` 工程包含默认关闭的 `[InitVar]`（唯一业务初值源）、`变量列表`（默认 `@D2`，支持 `{{format_message_variable::stat_data}}` 宏或只读 EJS 折叠模板）、`[mvu_update]变量更新规则`（默认 `@D1`）、`[mvu_update]变量输出格式`（默认 `@D0`，限定 `replace / delta / insert / remove` 四操作）与独立作用域包裹的 `scripts/schema.js`。
- **套件固化与正则自由调序**：必备套件 `mvu-runtime`（宿主已装兼容 `Mvu` / `registerMvuSchema` 时支持零请求离线复用，未装时按国内 `testingcf.jsdelivr.net` 优先、国外 `cdn.jsdelivr.net` 自动回退的方式从云端拉取最新版 `MagVarUpdate` 与 `mvu_zod.js`，并提供 15 秒超时重试提示）与 `mvu-regex`（`过滤历史变量块` `order: 10`、`过滤截断历史变量块` `order: 11`、`隐藏状态占位符` `order: 90`），及按需选装的 `mvu-fold`（`order: 80..82`）或 `mvu-hide`（`order: 80`）均固化于 `kits/`。作者自制正则默认 `order: 50`（自动排在 `隐藏状态占位符` 之前，确保自制状态栏优先捕获 `<StatusPlaceHolderImpl/>`），且可通过 `card.json` 的 `order` 或 `componentOverrides` 自由调整任意内置或自制组件的先后顺序与启用开关，无需改动 `kits/` 锁定文件。
- **双端独立回读与旧包保护**：`export` 先暂存生成 JSON 与 PNG 并逐项回读核验（含 `chara / ccv3` 一致性、世界书绑定、启用态 MVU 运行时脚本完备性及正则状态），全部通过才更新 `dist/<安全卡名>.{png,json}` 与 `dist/archive/<PNG-SHA-256>/`，失败时完整保留上一份合格成品。

## 3. 酒馆首次导入与同主版本更新提示

分别记录源码检查、离线成品对、真实酒馆运行表现与玩家验收结果：

1. **卡包内部漏件或开关异常** — 由 `tw_card.py export` / `check` 在离线阶段直接拦截。
2. **首次导入放行弹窗与同主版本世界书覆盖**：
   - 内嵌世界书提示框（`Import World Info`）：`<卡名> v<主版本>` 可隔离不同大版本（如 `v1` 与 `v2`）；若在同一大版本内高频调卡（如 `1.0` 升 `1.1`，酒馆内已有同名 `<卡名> v1`），宿主可能跳过自动导入提示继续沿用旧书，此时直接用 `tw_card.py export-item <project> --worldbook` 导出独立世界书 JSON 在酒馆世界书面板覆盖导入（或先删同名旧书再导 PNG）即可立即生效。
   - 局部正则与酒馆助手角色脚本确认框：首次进入角色聊天时点确认放行，折叠/隐藏美化、`mvu-runtime` 及自制状态栏脚本即正常启动。
3. **远程运行时加载超时** — 宿主未预装兼容 `Mvu` 且国内/国外双 jsDelivr 镜像在 15 秒内均不可达时，`mvu-runtime` 弹出可点击重试横幅，不会静默吞错。
