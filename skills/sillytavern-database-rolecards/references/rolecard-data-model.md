# Rolecard data model

## Single-source Zod modeling

Keep `scripts/schema.js` (`export function createSchema(z)`), `[InitVar]`
(the sole source of initial business values), and `state-cases.json` as the
single authoritative data contract. Do not force authors to duplicate schemas
into proprietary non-SillyTavern `model.json` or `bindings.json` files.

Apply the shared [variable design contract](../../tavern-card-builder/references/variable-systems.md),
including top-down domain grouping, lifecycle boundaries, and initialization
evidence:

- **Fixed tables (`z.object`)**: use for known top-level containers and fixed
  record shapes; reject undeclared keys where strict structure is intended, or
  preserve unknown extension keys intentionally when migrating legacy cards.
- **Dynamic tables (`z.record` or keyed arrays)**: key dynamic entity tables by
  a stable, required `string` or `number` primary key (never by volatile display
  labels or map coordinates).
- **Complete collection shapes**: declare full nested element and value schemas
  in `scripts/schema.js` even when `[InitVar]` begins with `{}` or `[]`—empty
  initial collections never document child structure on their own, and you must
  not invent defaults or infer future item shapes from an empty list.
- **Cross-field invariants**: enforce multi-table or cross-field rules using
  root-level `.refine(...)` / `.superRefine(...)` and exercise legal, boundary,
  and invalid states in `state-cases.json` against real Zod.
- **Legacy non-Zod inventory**: when inspecting older cards that lack a complete
  Zod schema, report incomplete coverage honestly (for example, marking the
  inventory as structurally incomplete) instead of pretending static review
  passes schema acceptance.

## Storage route

Standard first-batch storage uses:

- `scope: "message"` (MVU message-floor `stat_data`);
- A clear structured root inside `stat_data` (such as domain top-level blocks
  or `stat_data.database`);
- `strategy: "multi-floor"`.

Keep experimental `same-floor` routes marked `DBR-C8-UNVERIFIED` until a
separate C8 contract and real-host evidence exist; never silently downgrade or
switch storage scope.

## Idempotent migrations

When upgrading an existing card's multi-table state across versions:

- Preserve unknown tables, records, and fields unless an explicit destructive
  migration names them.
- Keep migrations deterministic and idempotent (`migrate(migrate(x))` yields the
  exact same state as `migrate(x)`).
- Cover `add-field`, `rename-field`, and `delete-field` transitions explicitly
  with before/after state fixtures in `state-cases.json` or targeted tests.
- Any destructive change (such as removing fields/tables or narrowing types with
  data loss) requires explicit author confirmation, an itemized deletion list,
  and a documented backup/rollback surface before writing migration code.

## Ownership

Name one writer per field. Derived values may have multiple readers but must not have
competing writers. Trace every field through initialization, update, prompt
projection, runtime read, UI render, persistence, and migration.

Writes default to the `runtime` write phase. `initialization` and `migration` are
separate, explicitly bounded phases with a clear activation/stop condition (such as
a new-chat gate or an exact version transition before runtime resumes); they cannot
run as alternate runtime writers. Within each field/phase only one owner is allowed.
Multiple entry points owned by that same writer are not competing ownership. Verify
phase exclusion in the real SillyTavern host.
