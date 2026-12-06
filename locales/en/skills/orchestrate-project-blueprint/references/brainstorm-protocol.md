# Brainstorming Protocol

## Advance Only One Adjacent Direction per Round

Start by recapping the known facts and identifying what to discuss this round and what information is still missing. Then follow the shared [Proactive Requirements Clarification](../../consult-tavernweave-library/references/communication-and-guidance.md#主动厘清需求) guidance to decide whether to ask questions or proceed. Record the outcome in the existing four-state ledger and check whether the current direction has reached its discussion limit. Proceed directly when you have enough information. If questions are needed, prioritize one or two decisions that must be made. Ask fewer if that is all you need. When the user is unsure, recommend an option and explain why. Give detailed explanations one small step at a time for 新人 (Newcomer) and one small phase at a time for 入门 (Beginner). Keep all necessary explanations for 熟练 (Proficient) and 老手 (Veteran) as well.

Four-state ledger:

- `confirmed`: Explicitly confirmed by the user and eligible for inclusion in the overall design.
- `proposed`: Proposed by the agent and awaiting authorization.
- `pending`: A decision or evidence is missing.
- `rejected`: Rejected. Keep the reason on record so the proposal does not keep resurfacing.

Use the same statuses and source tracking for goals, hard constraints, and candidate approaches. Record reasonable but unconfirmed assumptions as `proposed` and key facts that still lack evidence as `pending`. When the user makes a correction, update the affected decisions and downstream specifications in the existing ledger. Carry confirmed choices forward without asking the user to make them again when switching modules.

Do not present requests for explanation, equivalent choices, or purely technical details as multiple decisions. In a three-seat session, share one set of questions across all three seats. Prioritize one or two questions, with a maximum of four total when genuinely necessary.

## Dynamic Discussion Limits

| Direction Level | Default Rounds | Scope |
|---|---:|---|
| peripheral | 1 | Easter eggs, decorative elements, non-core copy |
| standard | 2 | Routine features, standalone pages, secondary systems |
| core | 3 | Core loop, state architecture, key interactions |
| foundational | 4 | Project positioning, host environment, authoritative source, migration strategy |

Every direction has a hard limit of five rounds. At the limit, the only options are to freeze the best current proposal, move the direction to the Parking Lot, switch directions, or have the user explicitly approve `+1`. Never add rounds automatically.

Each direction’s record must include at least `id`, `topic`, `level`, `roundLimit`, `roundsUsed`, `status`, and `decisionIds`. Show how many rounds remain before starting the next round.

## Stay on Track

- Allow only one new direction per round, and it must be directly adjacent to the current direction. Put any others in the Parking Lot.
- If two consecutive rounds produce no newly confirmed items, stop exploring further options and ask the user to narrow the choices.
- If the project’s scale, host environment, or goal changes, write a change proposal first. Do not silently rewrite the confirmed design.
- When praising a design, name a specific strength that can be reused. When criticizing it, point to a risk, an alternative, or a way to check whether it meets the acceptance criteria.
