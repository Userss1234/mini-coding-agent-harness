# Guided completion replay, 2026-12-13

One run per task before and after the changes. [Previous run](DEEPSEEK_MORE_20261212.json)
and [new run](DEEPSEEK_MORE_20261213.json) use the same ordered list of 15 public
more-itertools package regressions, lexical retrieval, deepseek-flash, Docker,
verification guidance, compaction, 12 turns, 4,000 output tokens per request
and a 64,000 context budget. No selective reruns. Rebuilding from the
[pinned cases](../benchmarks/history/cases.json) reproduced the complete
[Docker reference report](MORE_REFERENCE_DOCKER_20261212.json): all original
versions failed, all references passed. Protected inputs remained unchanged.

| Metric | Before | After | Change |
|---|---:|---:|---:|
| Normal end and accepted | 10/15 | 15/15 | +33.3 pp |
| Accepted regardless of stop | 13/15 | 15/15 | +13.3 pp |
| First file edit already accepted | 11/15 | 12/15 | +6.7 pp |
| Stopped at turn cap | 3 | 0 | -3 |
| Stopped due to truncation | 2 | 0 | -2 |
| Tool calls | 268 | 245 | -8.6% |
| Reported input plus output tokens | 1,014,815 | 1,084,799 | +6.9% |
| Summed agent seconds, excluding external tests | 595.764 | 592.252 | -0.6% |

The first-edit denominator includes two baseline tasks without an edit.
Neither run changed paths outside upstream fix paths. The replay recorded 145
model responses including the discarded response. These token counts are
not billing amounts. Wall time depends on provider, machine and concurrent work.

## Previously incomplete tasks

| Task | Previous stop | New turns | Outcome |
|---|---|---:|---|
| large_range | max_turns | 12 | Final report only on turn 12; accepted |
| padding | max_turns | 9 | Finished early; accepted |
| slice_size | max_turns | 8 | Finished early; accepted |
| reverse_slice | model_truncated | 12 | Turn 6 truncated at 4,000 tokens, fresh turn 7 returned tools, final report on turn 12; accepted |
| predicate | model_truncated | 12 | No truncation this time; final report on turn 12; accepted |

Only reverse_slice exercised the new truncation retry. A normal final response
does not establish correctness; each candidate separately passed its targeted
external test. See [runtime rules](../docs/VERIFICATION_GUIDANCE.md) and
[reproduction](../docs/MAINTENANCE_WORKFLOW.md). Use new output paths for each run.

The earlier run predates the isolated git_diff fix. This comparison combines
that change, shorter response guidance, one bounded retry and final-turn tool
suppression. It cannot isolate their individual effects. This is a small,
author-known suite, not a blind benchmark or a full upstream test run.
Repeat on independent cases before drawing reliability conclusions.
