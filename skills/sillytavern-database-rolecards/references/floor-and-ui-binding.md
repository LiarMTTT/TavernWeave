# Floor and UI binding contract

## Runtime surface

Normal multi-floor support stores structured state under a message-floor MVU or
variable root. Exact APIs are version-sensitive; verify the installed declarations.
Pinned evidence includes:

- `Mvu.getMvuData({ type: "message", message_id })` for a message floor;
- `Mvu.replaceMvuData` for an explicitly authorized full replacement;
- `getVariables({ type: "message", message_id })` for general variables;
- updater functions for partial mutation;
- message edit, swipe, update, delete, and MVU update events for refresh.

Prefer updater functions or MVU event hooks. Do not directly mutate a stale snapshot
and assume it persisted.

## Consumer and writer ownership

Document field reads and writes directly alongside the card's schema, helper
scripts, and UI design (without creating a separate non-SillyTavern
`bindings.json` paperwork file). Cover four surfaces:

- **`status-bar`** and **`control-center`**: UI surfaces reading latest-floor
  `stat_data` (or triggering explicitly authorized actions through their
  declared handler) and refreshing on host events such as `MESSAGE_UPDATED`,
  `MESSAGE_SWIPED`, `MESSAGE_EDITED`, `MESSAGE_DELETED`, or MVU update events;
- **`script`**: deterministic Tavern Helper scripts with a clear read/write
  scope and teardown lifecycle;
- **`prompt`**: `@D2` variable projection and strictly read-only worldbook EJS
  consumers.

Ownership rules across every surface:

- Record each field's access role (`read`, `write`, or `read-write`), its single
  owner, and the refresh events that keep consumers synchronized.
- For `write` and `read-write` paths, the default write phase is `runtime`; a
  field may have multiple entry points only when they share the same owner.
  Different owners writing the same field in the same phase are a contract error.
- `initialization` and `migration` writes require an explicit activation and
  stop condition (such as a new-chat gate or an exact version transition before
  runtime resumes). A condition never exempts two runtime writers from the
  single-owner rule.
- Read-only consumers (`status-bar`, worldbook EJS, prompt projection) must
  never mutate stored state. These ownership notes must agree with the
  [shared variable lifecycle](../../tavern-card-builder/references/variable-systems.md);
  static review never proves real-host mutual exclusion.

## Acceptance matrix

Require real SillyTavern evidence for:

1. new-chat initialization;
2. normal assistant update on a later floor;
3. edit and re-render;
4. swipe selection and isolation;
5. chat switch and return;
6. reload and persistence;
7. status-bar and control-center agreement;
8. migration from a prior saved fixture.

Do not add same-floor compatibility to this matrix until a separate C8 contract and
real-host proof exist.
