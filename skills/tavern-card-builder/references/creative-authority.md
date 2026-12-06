# Project Continuation and Lightweight Handoff (`NEXT.md`)

Keep rolecard project state simple and single-sourced: `card.json` and `worldbook/manifest.json` own machine-compiled card configuration, while one concise `NEXT.md` in the project root records human decisions, current progress, and the next concrete step across sessions—without requiring rigid English boilerplate headings or duplicate JSON validation blocks.

## 1. What to record in `NEXT.md`

Keep `NEXT.md` short and readable in plain language:
- **Confirmed scope & card type**: target card type (`text`, `mvu_zod` configured as `mvu` in `card.json`, or `hybrid`), core premise, and explicit exclusions;
- **Open or proposed choices**: 1–2 unresolved creative or UI questions awaiting author confirmation (only the author confirms creative direction or marks `driver-accepted`);
- **Source & compatibility notes**: for inherited cards, note original source files ([material-provenance.md](material-provenance.md)), continuation vs derivative boundaries, and whether existing chat saves must remain compatible;
- **Verification status & next step**: separate offline export checks (`tw_card.py export` / `check`, see [acceptance-ledger.md](../../sillytavern-card-pipeline/references/acceptance-ledger.md)) from live SillyTavern playtesting, and end with one clear resumable next action.

## 2. Resuming across sessions

When the user says “继续 / 续接” or returns in a new session:
1. Read `card.json`, `worldbook/manifest.json`, and `NEXT.md` (if present), and check actual files on disk rather than relying on stale chat summaries;
2. Briefly restate what is already built and what comes next in 1–2 sentences;
3. Reuse confirmed decisions without re-interviewing the author, asking only if actual files conflict with `NEXT.md` or a material choice remains open;
4. Park late-stage wish-list ideas under follow-up notes so the current playable version finishes cleanly.
