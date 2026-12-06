# Blueprint Scale and Chain of Authority

## Choosing the Blueprint Scale

This choice determines how the project documentation is organized. It does not reflect how new the user is and does not change their guidance level (Newcomer / Beginner / Proficient / Veteran). Explain to the user what documentation and maintenance each scale adds, then choose based on the project’s actual needs.

| Tier | Criteria | Limits |
|---|---|---|
| `single-blueprint` | A single host, a single main loop, and a few components that can be tracked clearly in one implementation document | Depth 1, no sub-blueprints |
| `blueprint-set` | One product spanning multiple domains, with independent deliverables and acceptance gates | Depth 2, up to 5 direct domain blueprints |
| `program-blueprint-set` | A long-term migration project spanning multiple hosts and phases, such as the RPN reset edition | Depth 3, up to 9 direct blueprints |

File count is not a reason to move up a tier. Extract a sub-blueprint only when a domain has its own boundary, its own deliverables, and its own verification gate, and the main blueprint can no longer cover it clearly.

## Authority Hierarchy

1. Overall design — goals, non-goals, project type, value to users, system boundaries, and four-state decisions.
2. Blueprint or blueprint index — phase order, dependencies, exit conditions, and evidence.
3. Domain blueprint — describes only the execution contract for delivering the work of a single domain.
4. `NEXT.md` — current facts, the active phase, the latest evidence, and the next gate.

The overall design answers “What are we doing and why?” The blueprint answers “What boundaries govern the work, and what evidence must it produce?” `NEXT.md` answers “Where do we pick up now?” Do not duplicate their contents across three versions of the same large document.

## Progressive Extraction

When initializing a blueprint set, create only the index. Do not create blank BP-01…BP-09 files. Once the driver confirmation gate is reached, extract sub-blueprints as needed. Once a sub-blueprint ID is assigned, do not change what it refers to by reordering the blueprints. When retiring a sub-blueprint, retain its status and its replacement.
