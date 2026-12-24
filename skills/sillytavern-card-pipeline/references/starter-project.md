# Card Project CLI and Vendored Kits (`tw_card.py`)

Manage SillyTavern card projects on Python 3.9+ using `tw_card.py` (backward-compatible with `starter.py`) with zero third-party Python dependencies—safe to run on Windows OneDrive Desktop/Documents folders, macOS `/tmp`, and standard workspaces alike.

## 1. Common commands

```sh
# 1. Read-only inspection of any PNG or JSON card (zero disk writes)
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" inspect ./incoming-card.png

# 2. Initialize a text or variable card project (choose mvu-fold for collapsible patch boxes or mvu-hide to hide patches on screen)
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-card --type text
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-mvu-card --type mvu --with mvu-fold
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init ./my-quiet-card --type mvu --with mvu-hide

# 3. Everyday project helpers: add entries, alternate greetings, custom regexes/scripts, or add/remove kits
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" entry add ./my-card --title "雪之下雪乃" --group "02_角色档案" --keyword --key "雪之下" --key "雪乃"
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" greeting add ./my-card --id "branch-rain" --kind alternate
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" regex add ./my-mvu-card regex/statusbar.json --order 40 --role display
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" script add ./my-mvu-card scripts/hud.js --name "状态栏面板"
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" add-kit ./my-card mvu-runtime mvu-regex mvu-fold
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" remove-kit ./my-mvu-card mvu-fold

# 4. Unpack an existing card (preserve mode) and optionally unlock full structural editing
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" unpack ./incoming-card.png ./unpacked-card
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" unlock ./unpacked-card --type text

# 5. Hot-export a single worldbook, regex, or script JSON during iteration, or export & check the full PNG/JSON pair
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-mvu-card --worldbook --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export ./my-mvu-card
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" check ./my-mvu-card ./my-mvu-card/dist/archive/<PNG-SHA-256>
```

## 2. Project layout, flexible ordering, and readback guarantees

- **Clean separation & flexible fields**: `greetings/*.md` and `worldbook/<group>/*.md` hold headerless Markdown bodies (classic fields like `description` or `mes_example` are empty by default on new cards, while optional strings in `card.json.metadata` remain supported when desired); existing `cover.png` files are preserved on `init`, and any stale `chara / ccv3` chunks inside a reused PNG cover are stripped automatically during export.
- **Single-source MVU contract**: `mvu` projects maintain disabled `[InitVar]` initialization as the sole initial-value source, `变量列表` (default `@D2`, supporting either `{{format_message_variable::stat_data}}` or read-only EJS projection), `[mvu_update]变量更新规则` (default `@D1`), `[mvu_update]变量输出格式` (default `@D0`, 4-op `replace / delta / insert / remove` patch contract), and `scripts/schema.js` (`export function createSchema(z)` in an isolated scope).
- **Vendored `kits/` & flexible regex ordering**: mandatory `mvu-runtime` (`1.0.0`, reuses compatible host `Mvu` / `registerMvuSchema` offline when present, or fetches the latest upstream `MagVarUpdate` and `mvu_zod.js` via dual CN/global jsDelivr mirrors with a 15-second retry banner) and `mvu-regex` (`1.0.0`: `过滤历史变量块` `order: 10`, `过滤截断历史变量块` `order: 11`, `隐藏状态占位符` `order: 90`), plus optional `mvu-fold` (`order: 80..82`) or `mvu-hide` (`order: 80`), live in `kits/<kitId>/`. Custom regexes default to `order: 50` (running **before** `display-placeholder` so custom status bars capture `<StatusPlaceHolderImpl/>` automatically), and any built-in or custom component's `order` or `enabled` state can be customized freely via `card.json.components` or `card.json.componentOverrides` without breaking `kits/` SHA-256 locks.
- **Staging and dual-payload parity**: `export` stages and independently verifies JSON and PNG payloads (including `ccv3` parity, worldbook binding, enabled MVU runtime script presence, and regex flags) before updating `dist/<safe-name>.{png,json}` and `dist/archive/<PNG-SHA-256>/`, preserving the previous valid pair on error.

## 3. Clean-host import and troubleshooting

Record source, offline export, live SillyTavern observation, and player acceptance separately:

1. **Package-level defects** — caught offline by `tw_card.py export` / `check`.
2. **First-import consent & worldbook updates within the same major version**:
   - Embedded worldbook prompt (`Import World Info`): `<Card Name> v<MajorVersion>` isolates different major releases (`v1` vs `v2`). When iterating within the same major version (for example `1.0` to `1.1`) where `<Card Name> v1` already exists in SillyTavern, re-import the standalone worldbook produced by `tw_card.py export-item <project> --worldbook` (or delete the stale copy in World Info) so SillyTavern does not keep binding the old `v1` book.
   - Scoped character regex & Tavern Helper script prompts: allow both prompts on first chat open so patch folding/hiding, `mvu-runtime`, and custom status bars execute.
3. **Remote runtime fetch failure** — when no compatible host `Mvu` is pre-installed, `mvu-runtime` fetches from jsDelivr and displays a clickable retry banner if unreachable after 15 seconds.
