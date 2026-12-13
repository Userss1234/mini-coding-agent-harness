# Local maintenance experiments, 2026-12-12

[Reproduction and commands](../docs/MAINTENANCE_WORKFLOW.md)

## Historical acceptance

Public more-itertools package snapshots, 15 distinct pinned upstream commits,
three Python files per task. [Manifest](../benchmarks/history/cases.json).
Version 2 host reference validation: all 15 parents failed, all 15 upstream fixes
passed, protected inputs unchanged. One targeted test per case including a common
sanity assertion. Not full upstream suites, blind tasks or model outcomes.
The initial last() fixture incorrectly used a list subclass and was corrected
to a forward iterator. Version 1 passed 14/15 references: locate does not produce
an extra partial window after a full-width input. Version 2 uses shorter input
to check the actual sentinel contract. No historical model score was revised.

## DeepSeek historical replay

[Per-task results](DEEPSEEK_MORE_20261212.json), started December 12 and
finished December 13, 2026 (Asia/Shanghai). One deepseek-flash run per
task, lexical retrieval, Docker, 12 turns, context budget 64000, compaction
and verification guidance enabled. All protected inputs stayed unchanged.

| Outcome | Tasks | Rate |
|---|---:|---:|
| Normal end and external acceptance | 10/15 | 66.7% |
| External acceptance regardless of stop | 13/15 | 86.7% |
| First successful file edit already passed | 11/15 | 73.3% |

These are overlapping metrics. The first edit is not a complete attempt.
Two tasks had no successful file edit. No edits outside reference paths
were observed. There were 268 tool calls, 1,014,815 reported input plus
output tokens and 595.764 s summed agent time (excludes external acceptance).
The all-pass CLI gate failed. No selective retries were substituted.

- large_range, padding, slice_size: accepted at the turn cap, not completed.
- reverse_slice and predicate: model output truncated before a successful
  edit; neither passed. Preserve the stop signal and avoid executing incomplete
  tool calls. Evaluate shorter responses and bounded retries separately.
- The run predates the challenge diff fix. Package copies lacked Git history,
  so git_diff failed even on valid edits. New runs compare with an isolated
  initial copy. The improvement in completion rate has not been measured.

## Offline ranking

Local cached MiniLM, Python chunks, default 80 lines and overlap 10.
Each cell is MRR@5 / Hit@5. Warm index, one pass, no latency guarantee.

| Source | Labels | BM25 | Dense | RRF | Header rerank |
|---|---:|---:|---:|---:|---:|
| retrieval-v2 judged file paths | 28 | .875/.893 | .976/1 | .964/.964 | .964/.964 |
| harness symbols | 40 | .679/.850 | .529/.725 | .627/.875 | .690/.925 |
| more-itertools large_range symbols | 40 | .971/1 | .877/.975 | .946/1 | .971/1 |
| local parent agents symbols | 17 | .500/.647 | .624/.882 | .618/.765 | .639/.824 |

Median query milliseconds on the judged corpus: 1.95 / 16.09 / 16.55 / 17.15.
The last 97 queries use automatic symbol names and line ranges, not human
judgments. Snapshots are local development samples; results may change with
working trees. Keep defaults unchanged. No claim of Qdrant speedup.

## Context and workflows

15 paired synthetic ten-read histories: estimated cumulative inputs per task
161704-162259 bytes without compaction vs 75472-75922 with compaction.
No model or cost measurement. SDK stdio fixture, operator retry, patch/draft,
injected parallel child restrictions and stale-hit suppression tested locally.
With live Docker and Qdrant: 410 passed and one Windows symlink privilege skip.
After the challenge diff fix, 84 targeted tests passed (overlapping coverage);
all 15 freshly isolated copies matched source hashes with empty initial diffs.

## Live infrastructure

- Docker Engine 29.10.1. [Docker reference run](MORE_REFERENCE_DOCKER_20261212.json):
  15/15 failing parents and 15/15 passing references. Acceptance inputs unchanged.
  Verification image digest `sha256:1a264aeb63854205cea049fe413c13ff43c27dc769f5a24e5491c3efcbe6be63`.
  [Hashed wheel lock](../examples/project.lock): first build 7.719 s, repeat
  0.765 s with cached install. The base was already local. Imported six 1.17.0
  under UID 10001 with read-only root and networking disabled.
- [Qdrant batch](QDRANT_BATCH_20261212.json): one sync, 24 upserts, 28 queries,
  MiniLM 384 dimensions, line chunks 20/3, MRR 0.9762, Hit@5 and Recall@5 1.0.
  [Ranked paths](QDRANT_BATCH_20261212.md). No speed claim; defaults for live
  agent tools still refresh on each search.
- [GitHub issue 1308](https://github.com/more-itertools/more-itertools/issues/1308)
  read via the custom read-only MCP stdio adapter. The issue suggests the fix;
  this is an integration demonstration, not an additional independent task.
  The initial run hit context limits after a Windows newline conversion inflated
  the diff. After preserving line endings and bounding diff previews, a fresh copy
  with deepseek-flash produced a one-line change in more_itertools/more.py.
  The agent stopped at 8 turns; external Docker acceptance passed 1/1 with
  unchanged test inputs. Local review ID:
  `622a517eec7de609633f7bdf4fe4eed7e8a2e7c0372df56d245c3ead73cca9c5`.
  A draft was exported locally, not published.

## Remaining evidence

No measured autonomous recovery gain or subagent speedup. Independent
multi-repository judgments and paired model trials remain open.
