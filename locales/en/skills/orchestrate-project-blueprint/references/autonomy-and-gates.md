# Autonomy Boundaries and Evidence Gates

`按蓝图开跑第一版` authorizes only the following within the current project workspace: modifying source code and documentation in accordance with the confirmed First Playable, running safe local static checks and automated tests, and updating the chain of authoritative records.

It does not authorize:

- Modifying user-level or system-level `AGENTS.md` / `CLAUDE.md`.
- Installing, uninstalling, reinstalling, or changing the global environment.
- Reading or writing secret keys, calling paid APIs, or sending actual external POST requests.
- Making Git commits, pushing, merging, tagging, or creating Releases.
- Deploying, publishing, or sending messages to third parties.
- Deleting or overwriting historical materials.
- Marking automated results as driver acceptance or acceptance on a real device.

## Evidence Ledger

Report the four types of evidence separately:

1. automated: tests, validators, and build tools.
2. static-preview: files, renders, and offline previews.
3. real-host: actual clients, devices, and runtimes.
4. driver: explicit acceptance by the user.

Passing one gate cannot substitute for passing another. When a script uses `--automation` to verify the authoritative records, it must never write the status as `driver-accepted`.
