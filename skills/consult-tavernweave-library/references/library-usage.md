# Library routing and receipts

## Routing semantics

`route-map.json` is the route authority. Each route names a TavernWeave skill, intent terms, stable ST guide IDs, optional knowledge domains, and exclusions.

The router combines three signals:

1. explicit `--skill`, when supplied;
2. normalized intent-term matches;
3. `--write`, which prepends the standing A0 record.

The script returns paths, never full document bodies. The agent reads those paths progressively. A route hit does not authorize a write or make experimental guidance stable. `snapshotVersion` remains the dated source/catalog snapshot; `routeMapVersion` dates the routing rules independently.

The [review index](engineering-review.json) tracks dated, topic-specific source checks. The receipt includes only the returned formal guides. A0 remains standing and C8 remains experimental. `engineeringReview` is null when no formal guide matches or the source snapshot differs. Relative evidence paths start at the Library Skill root. Recheck each claim against the target runtime when the version or provider differs.

## Receipt

```json
{
  "schemaVersion": 2,
  "snapshotVersion": "2026-08-18",
  "routeMapVersion": "2026-12-15",
  "engineeringReview": {
    "reviewedAt": "2026-12-15",
    "scope": "targeted-source-review",
    "hostVerified": false,
    "guides": [
      {
        "id": "ST-C5",
        "check": "酒馆助手 4.13.0 与 4.8.19 的 getChatMessages(0) 默认读当前开场页。获取其他候选开场需 include_swipes。",
        "sources": [
          "https://github.com/N0VI028/JS-Slash-Runner/blob/9ae1ea4f1f9800ed559fe16b03b9d5045d9d4070/src/function/chat_message.ts",
          "https://github.com/N0VI028/JS-Slash-Runner/blob/36d8889a99f1cf09d3d1f8aabd0eba33975dc64d/@types/function/chat_message.d.ts"
        ]
      }
    ]
  },
  "routeIds": ["sillytavern-embedded-ui"],
  "standing": [],
  "documents": [{"id": "ST-C5", "path": "references/st-guides/C5_同层前端.md", "status": "formal"}],
  "workflowReferences": ["../orchestrate-project-blueprint/references/frontend-fit.md", "references/frontend-design-quality.md"],
  "domains": ["design", "motion"],
  "catalogSummary": {"design": 462, "motion": 194, "wiki": 86, "ledger": 1609},
  "candidates": [],
  "experimentalIncluded": false,
  "selectionState": "proposed",
  "unresolved": []
}
```

This is the read-only `--skill sillytavern-embedded-ui --intent "同层前端" --limit 0` receipt. For write work, omission of `ST-A0` is a routing failure. For read-only exact API lookup, A0 is not mandatory unless the task becomes a change.

The precise same-floor terms route to C5 and the embedded UI skill. Precise independent-front-end terms route to C6 and the existing project-blueprint skill for the front-end fit decision; that is a design decision entry, not a claim that the blueprint skill implements the standalone application. Both receipts point to the existing front-end fit and design-quality references. General status bars and ordinary rolecard tasks keep their previous routes. Database-compatible same-floor work stays with the database skill, and experimental C8 still requires `--include-experimental`.

## Candidate selection

A picker export has this shape:

```json
{
  "schemaVersion": 1,
  "kind": "tavernweave-library-selection",
  "state": "proposed",
  "snapshotVersion": "2026-08-18",
  "items": ["design:wiki-visual", "motion:css-vt"]
}
```

An implementation authority must separately promote a candidate. Selection cannot install a dependency, approve a license, alter a card, or close an acceptance item.

The full catalog is an asset, not a prompt payload. Query it deterministically with a narrow intent and bounded result count:

```powershell
node <skill-root>/scripts/query-library.mjs --skill consult-tavernweave-library --intent "玻璃 HUD 移动端" --domain design,ledger --limit 6
```

The 243 AFV screening receipts are source-side audit inputs. TavernWeave stores only their aggregate counts and the resulting public catalogs; it does not distribute the inbox JSON files.

## Creative pieces and technical events

Match explicit in-card creative phrases to the builder. A plot event is different
from an API event listener; a bare ambiguous "事件" does not choose the API route.
Conjunctions in a mixed request may legitimately return several specialist route IDs.
The result is a matched-route list, not a claim that every task has one primary owner.
Explicit `--skill` and existing work-library and sandbox exceptions retain priority.
The newbie-guide JSON is a generated mirror of this route map, not a second matcher.
