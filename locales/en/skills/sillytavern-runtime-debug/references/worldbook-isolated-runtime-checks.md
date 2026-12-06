# E07: Minimal Isolated Worldbook Checks and Observation Records

This section follows the same live-host verification boundaries as [Runtime Debugging](../SKILL.md) and does not establish a separate acceptance process. Start with the plain-text bridge turn in the [Shared Baseline](../../consult-tavernweave-library/references/sillytavern-runtime-foundations.md), then select cases from the table below based on the capabilities the project actually uses. For a native-only project, do not install templates or MVU. A plain-text project does not need to run the entire matrix.

## Runtime Prerequisites and Current Status

- First complete the version, configuration, source, and contract details required for the cases in [E03](../../sillytavern-api-reference/references/worldbook-version-verification.md). Obtain authorization for the specific environment, the scope of imports and writes, and any necessary call costs.
- Use a newly created isolated chat and test worldbook with short text you wrote yourself. Record distinct identities for the baseline and the candidate. Enable only the selected dependencies and turn off native recursion. Do not treat the six EJS scenarios as the only possible implementation or impose a fixed order, a brand-specific depth, or a keyword quota.
- Run only authorized, self-authored isolation materials. Do not execute external full cards, preset scripts, or unpinned remote dependencies, and do not modify real saves to induce errors. An isolated fixture does not grant permission to install anything, run a full card, or make paid calls.
- **The environment has not been verified, execution in a live SillyTavern host remains pending, and no model calls have been made.** The bundled [Static Fixture](../tests/fixtures/worldbook-isolated-contract.json) is newly written JSON data with no EJS, host scripts, or remote imports. The repository test establishes only that the stated design rules are internally consistent. It does not verify template execution.

## Minimal Set of Test Cases

| Case | Isolated Input or Variation | Required Observations |
| --- | --- | --- |
| Native hit/miss | Reliable water-level fact + bridge rule, with one matching keyword and one nonmatching keyword | The native entry and the corresponding excerpt of the final request. Do not record a condition as evaluated when there was no hit. |
| Condition true/false/missing | Use the same reachable entry with rising, normal, and missing water levels | Record the condition value and output separately. Do not automatically treat a missing value as false or as a normal water level. |
| Unreachable entry | The condition is true given the input, but the entry is not selected | The condition does not run and there is no output. Do not diagnose the issue by changing only the condition expression. |
| Explicit read | Three targets: one confirmed to exist, one disabled, and one missing | The actual worldbook and UID, return value or failure, output, and final request. If reading a disabled target is unsupported, record that limitation. |
| State/chat conflict | State points to the current era while the message discusses only a different era | Explain the selection using the chosen precedence. Do not treat a mention as a state transition. |
| Initialization and consistency | Missing value, not started or awaiting initialization, and a chapter node that disagrees with the era | Record an explicit block or an approved fallback. No meaningless dynamic targets. |
| Write failure | Make a write fail or be rejected within the isolated scope | The original state is preserved, the failure is visible, and generation that depends on the write stops. The start of generation does not prove that the write succeeded. |
| Duplicate content across boundaries | Synonymous aliases, two controllers, or native and template paths both nominating the same content | After resolving identity across all sources, the actual final request contains only the single intended copy. |
| Budget | Optional items exceed the budget. Required content alone exceeds the budget. | Record priorities, reasons for omissions, the complete rules, and the final tokenization. Report an explicit failure if the required content cannot fit. |
| Read-only projection | Valid 0, false, a missing value, and modules to collapse | The projection preserves field semantics and required markers. The complete stored state is unchanged before and after. |

You can first verify request assembly without sending the request to a model. If the host cannot safely capture the actual outgoing request, record that capture was blocked. Do not use an ordinary page preview as evidence of that request or trigger billable generation without authorization.

When using MVU, also verify successful initialization and schema setup. Check how existing state is read, how valid and invalid patches are handled, the results at each stage of parsing, validation, and writing back, and how the UI and the next turn use the state. A schema rejection must not be recorded as “已经更新” (“already updated”). When using a UI, only check whether each button switches pages, writes data, or sends a message, and trace the data path for that action. Do not add test cases for UI copy.

## Carry the Same Observation Record Through the Next Turn

Save records in the project's existing evidence location using the fields in the [Blank Record](../tests/fixtures/worldbook-runtime-observation.pending.json) or an equivalent format. Keep a separate record for each case and each retest, and preserve both the baseline and candidate records.

| Field | What to Record |
| --- | --- |
| `caseId / artifact / baselineArtifact` | The test case, exact candidate and baseline versions or hashes, and the entry point the record came from |
| `environment / authorization` | Host, participating extension versions, browser, configuration, and authorized operations and allowance. Do not store credentials. |
| `input` | State snapshot, actual message window and message roles, and chat, message, and candidate identities. Use isolated data. |
| expected | Contract requirements, kept strictly separate from actual observations. For example, a missing value blocks execution instead of prompting a guess about the water level. |
| `observed.entry / condition / target / read` | Whether the entry point was reached, whether the condition was true, false, missing, or not evaluated, the target worldbook name, UID, and entry name, and the actual return value or error |
| `observed.output / finalRequest` | Output character count and markers. Evidence reference for the actual final request, the receiving model, and the excerpt or reason capture was unavailable. For token counts, include the tokenizer and counting scope. |
| `observed.stateBefore / stateAfter / nextRequest` | State before and after the write within the same scope, evidence that projection leaves storage unchanged, and relevant inputs to the next turn |
| `observed.selectionBefore / selectionAfter / ui` | Current chat, message, and swipe, the identity the UI reads, and the type of action it performs. If this does not apply, record why. |
| `runtimeStatus / runtimeBlockers` | The `not-run`, `blocked`, `pass`, and `fail` for runtime assembly, plus any gaps on the runtime side |
| `modelStatus / modelBlockers` | The separate model behavior status and any gaps on the model side, such as pending call authorization. Do not mix these into the runtime record. |

Leave observed fields as null for steps that did not run. Do not copy `expected` values into them as observations. An empty string is a concrete read result and must be distinguished from a read that did not occur. If execution fails, retain the earliest point of failure and mark the downstream steps that did not run. Do not label all downstream steps as “不命中” (“no hit”).

Validate each of the two layers independently. A layer marked `pass` must have no blockers of its own. A layer marked `blocked` or `fail` must retain its own reason. If runtime assembly has been verified and passed while the model call still awaits authorization, record `runtimeStatus=pass`, `runtimeBlockers=[]`, `modelStatus=blocked`, and the corresponding `modelBlockers`. Retain the actual model blocker and keep the verified runtime result as a pass. Split any existing undifferentiated `blockers` by cause. A model result for a call that did not run remains null.

For each supported operation, including regeneration, swiping, editing, and rollback, save the selected candidate before and after, the number of times the patch was applied, the persisted state, what the UI read, and the next-turn request. State which component restores or recalculates the state. If an operation is unsupported, record the limitation and do not assume that the extension rolls back automatically. For a plain-text turn, only the input, request, output, message save, and next-turn evidence are required.

## Keep Static Checks Separate from Live Results

The repository-level test below is available only in a complete TavernWeave source checkout. Run it from the repository root.

```sh
node --test tests/worldbook-runtime-contracts.test.mjs
```

This test checks only the target mapping, conditions and conflicts, deduplication and budgeting, read-only projection, and record boundaries. Its internal illustrative functions neither implement nor simulate SillyTavern, EJS, or MVU, and it does not import external full cards. Structural consistency **does not count as a runtime pass** and cannot verify that cited evidence is genuine; it does not collect logs, connect to SillyTavern, or trigger model calls.

Live acceptance still requires the author or project driver to inspect the evidence from entry point → condition → target → output → final request, and from state write → use by the next turn. A lit UI indicator, lack of template errors, passing Node tests, and a plausible model response cannot substitute for those checks. If model behavior needs to be compared, record it separately using the same authorized model and parameters. Request assembly results do not establish guarantees about model behavior.
