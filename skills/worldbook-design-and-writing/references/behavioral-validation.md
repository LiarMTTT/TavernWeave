# Optional Worldbook Behavior Comparisons

Use this guide only when an observed phrasing failure or high-impact placement choice justifies a controlled comparison. Routine entry edits need no experiment, not every entry needs all three checks, and no model call, paid evaluation or host import is authorized by this reference. See [research-sources.md](research-sources.md#2-research-that-motivates-optional-comparisons) for background and scope limits.

The bundled [synthetic comparison fixture](../assets/examples/behavioral-validation-cases.json) defines inputs and expected judgments only; it contains **no model output**. Passing its offline tests establishes only internal plan consistency, never live model compliance.

## 1. Freeze the question and shared controls

State the observed failure and the smallest candidate change. Freeze approved facts, expected judgments, forbidden additions, and grading criteria beforehand. Keep discovery examples separate from later check scenes; once a failed scene drives a rewrite, treat it as a regression check rather than an unseen test case.

Hold model/version, system prompt, preset, conversation/state snapshot, recipient role, generation parameters, and output budget constant across variants. Reset context per trial and randomize or counterbalance variant order. Under non-zero temperature, apply a uniform repetition plan and retain every trial, including failures—a single run is a smoke check, not a reliability estimate.

When testing a real worldbook, capture the assembled prompt first via [isolated runtime checks](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md); missing or truncated entry text is a delivery defect, not evidence against the prose.

## 2. A: equivalent wording

**Question:** do two semantically equivalent phrasings of the same rule yield reliable boundary judgments in the target setup?

Suppose an exterior wind sensor controls a rooftop observatory lock:

- A1: 观星台外侧风速达到每秒十米或更高时，天台门电子锁自动落锁；低于每秒十米时，电子锁不落锁。
- A2: 观星台天台门的电子锁随外侧风速启闭：每秒十米及以上自动落锁，不足每秒十米时不落锁。

Both share the same missing-value rule: when current wind speed is missing, report that lock state cannot be determined (`当前风速缺失时，不能判断观星台天台门当前是否自动落锁。`). Test `6`, `10`, and `14` m/s plus `null` (`unlocked`, `locked`, `locked`, `unknown`), and include a broken control (`超过每秒十米`) that drops the `= 10` boundary; revise a non-equivalent pair before comparing wording.

## 3. B: local definition and concept framing

**Question:** is a coined local term properly bounded in place, and does leading with the concept change application once facts are complete?

Using the photography club darkroom rule:

- B0 (diagnostic only): 耗材费。
- B1 (complete rule without label): 重复使用摄影社公用暗房冲印相纸时收取药水损耗费；首次体验不收费，自备耗材不收费。
- B2 (label plus complete rule): 耗材费是重复使用摄影社公用暗房冲印相纸时收取的药水损耗费；首次体验不收费，自备耗材不收费。
- B3 (concept-first framing): 这笔费用用于补充摄影社公用暗房的药水损耗，叫作耗材费。重复使用暗房冲印时收取；首次体验不收费，自备耗材不收费。

Test repeated shared use (`charge`), first trial (`no-charge`), own supplies (`no-charge`), and unknown usage count (`unknown`) without inventing fee amounts or disciplinary penalties. B0 vs B2 deliberately adds information; B1 vs B2 tests adding the label; B2 vs B3 changes extra length and changed order—prepare approximately length-matched controls if isolating framing effects.

## 4. C: position and context length

**Question:** does the receiving model apply the same complete rule packet reliably when placed at the start, middle, or end of the worldbook block?

Move `A1` plus its missing-value policy across start, middle, and end positions while keeping all other blocks in the same relative order, keeping role and query fixed, and keeping rule + exception together. Record actual assembled token offsets; a numeric host `order` or configured depth is not an observed token offset. When comparing short vs long contexts, freeze separate distractor sets; Changing length also changes distractor exposure, so report both together rather than claiming a universal U-shaped curve or blanket `@D0` rule.

## 5. Recording outcomes

Keep trial logs outside model-visible worldbook entries. Report counts and denominators separately per variant (including setup failures), and label evidence accurately: **plan only**, **static consistency checked**, **delivery observed**, **model trials observed**, and **author accepted**.
