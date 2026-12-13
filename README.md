# Mini Coding Agent Harness

[Issue-to-patch demo and architecture](docs/MAINTENANCE_WORKFLOW.md) |
[Historical repair and retrieval measurements](reports/MAINTENANCE_20261212.md)

A lightweight coding-agent harness for repository maintenance experiments.

[DeepSeek Flash replay](reports/TERMINATION_REPLAY_20261213.md): normal completion
with Docker acceptance rose from 10/15 to 15/15, and patch acceptance from 13/15
to 15/15. Reported tokens increased 6.9%. One run per version on public
more-itertools package regressions, not blind repository tasks.

This project is not a chatbot and not a thin LLM wrapper. It is a small agent infrastructure project: the model decides what to do, while the harness provides tools, permissions, execution traces, context summaries, memory, recovery guidance, and evaluation reports.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md)

License: [MIT](LICENSE)

Educational origins and adapted-material notices: [source attribution](THIRD_PARTY_NOTICES.md).

Core capabilities now include JSON-Schema-validated tool dispatch, opt-in safe parallel reads,
operator-configured external MCP stdio/HTTP tools, and source-grounded Python symbol RAG with
content-invalidated chunk caching. See [core stack usage](docs/CORE_AGENT_STACK.md) and the
[integrated verification](reports/CORE_AGENT_STACK_20261029.md).
An [optional Qdrant backend](docs/QDRANT_RETRIEVAL.md) now adds persistent code vectors,
incremental synchronization and repository-scoped retrieval; local backends remain available.
Optional [reliable maintenance controls](docs/RELIABLE_MAINTENANCE.md) add completion checks with
bounded repair, Python repository maps/LSP navigation and durable run budgets/cancellation.
See [local P0-P3 evidence](reports/RELIABLE_MAINTENANCE_20261103.md) for 391 passing tests,
actual Docker/LSP validation and the distinction between deterministic checks and model accuracy.

## Quick Start

```powershell
python -m pip install -r requirements.txt
python -m pytest
python main.py eval --mode scripted
python main.py retrieval-benchmark
python main.py demo --task python_bugfix
```

The repository keeps separately compiled runtime and development lock files. Before opening a
pull request, run the same quality gates used by the Python 3.10-3.12 CI matrix:

```powershell
python -m pip install -r requirements-dev.lock
python -m ruff check main.py harness tests
python -m mypy
python -m pytest --cov=harness --cov-report=term-missing
```

Regenerate the lock files after changing dependency ranges:

```powershell
python -m pip install "pip-tools>=7.4,<8"
python -m piptools compile requirements.txt --output-file requirements.lock --strip-extras
python -m piptools compile pyproject.toml --extra dev --output-file requirements-dev.lock --strip-extras
```

The lexical backend has no optional model dependency. To run the local hybrid benchmark, install the retrieval extra and select the backend explicitly:

```powershell
python -m pip install -e ".[retrieval]"
python main.py retrieval-benchmark --backend hybrid
```

For a model-backed smoke run, copy `.env.example` to `.env`, set a DeepSeek/OpenAI-compatible or Anthropic-compatible API key, then run:

```powershell
python main.py eval --mode agent --task python_bugfix --task python_add_tests --task multi_file_service_fix
```

## Project Snapshot

- **Durable runs:** `ask` stores checkpoints and tool-call state in SQLite; `resume` reuses completed results and blocks unknown interrupted outcomes for operator reconciliation. See [run recovery](docs/RUN_RECOVERY.md).
- **Context windows:** before each new model request, a configurable input budget can replace old complete history with a structured summary while preserving the original task and recent tool-use/result batches. Compacted state survives resume. See [context management](docs/CONTEXT_WINDOW.md) for estimation limits and local evidence.
- **Reviewed workspaces:** `ask --isolate SESSION` edits a bounded copy, then `workspace-review` exports an exact review and `workspace-apply` requires terminal approval and source-conflict checks. Shared redaction covers traces, durable state and HTML. See [workspace isolation](docs/WORKSPACE_ISOLATION.md) for commands and security limits.
- **Evaluation boundaries:** the 40-task compatibility suite is separate from three public behavioral challenges with external acceptance. Optional Python AST chunks and a 28-query/24-file fixture are documented in [evaluation credibility](docs/EVALUATION_CREDIBILITY.md). [Local Docker/MCP/hybrid evidence](reports/LIVE_VALIDATION_20261028.md) and all historical results are retained. The [latest 12-attempt follow-up](reports/SCOPE_SAFE_VERIFICATION_20261029.md) still scores 9/12, with no context/scope failures but an unspecified exception-class requirement in acceptance. Neither 9/12 nor backend differences establish normal autonomous completion, blind generalization or stable hybrid superiority.

- **Scripted benchmark:** 40 deterministic repository-maintenance tasks, 40/40 passing in the committed snapshot, including nested-package, cross-file, plugin-registry, and dependency/config fixtures.
- **Real-agent eval:** DeepSeek `deepseek-chat` passed 40/40 in the second complete expanded-suite run after transient request retries were increased from 2 to 4. The first run remains 39/40 because of one provider HTTP 503 before verification; 39/40 -> 40/40 stability evidence is committed without rewriting the original result.
- **Recovery fix:** tightened the `error_recovery` agent prompt after the second run; targeted and full-suite post-fix DeepSeek validations now pass with the expected `edit_match_failed` recovery path.
- **Ablations:** Memory/context comparison over 2 tasks plus paired 8-task retrieval experiments. Two prompt-aligned, order-varied auto/off runs kept all four configuration rows at 8/8; auto activated retrieval on 4/8 tasks, halved average model-facing retrieval schemas, reduced tool calls by 7.41%-17.73% and direct reads by 14.29%-15.38%, while input-token and cost direction remained variable.
- **Retrieval quality:** a committed 10-query relevance-judged corpus measures ranking independently from the agent loop. The offline lexical baseline reaches 0.8000 MRR and 0.70/0.80/0.80 Recall@1/3/5. The optional local MiniLM hybrid backend reaches 0.9000 MRR and 0.70/1.00/1.00 Recall@1/3/5, recovering both retained semantic cases at rank 2 without a model API.
- **Backend agent evidence:** a lexical-first 8-task DeepSeek comparison preserved task-level pairs and cache metrics. The original report was lexical 8/8 versus hybrid 7/8 because one verifier hardcoded lexical metadata even though hybrid ranked the target first. After fixing the backend-biased verifier, a targeted rerun passed 1/1 on both sides. Hybrid still used more tools/tokens in these runs, so no agent-efficiency claim is made.
- **Docker execution:** pluggable host/Docker command backends route shell, pytest, and compilation through one execution boundary. Docker mode is non-root, network-disabled, capability-dropped, resource-limited, timeout-cleaned, and fail-closed unless host fallback is explicitly enabled.
- **CI:** `.github/workflows/ci.yml` runs tests, syntax checks, scripted and retrieval-quality benchmarks, trace rendering, MCP smoke validation, plus a real Docker image build and sandbox smoke. The focused Docker + authenticated SDK HTTP + hybrid RAG workflow passed on commit `9da0a8b` in [run 34760601827](https://github.com/Userss1234/mini-coding-agent-harness/actions/runs/34760601827).
- **Reports:** Start with [`reports/AGENT_EVAL_40_TASKS_RUN2.md`](reports/AGENT_EVAL_40_TASKS_RUN2.md), [`reports/EVAL_STABILITY_40_TASKS.md`](reports/EVAL_STABILITY_40_TASKS.md), [`reports/RETRIEVAL_QUALITY_HYBRID.md`](reports/RETRIEVAL_QUALITY_HYBRID.md), [`reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md`](reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md), and [`reports/DOCKER_SANDBOX_SMOKE.md`](reports/DOCKER_SANDBOX_SMOKE.md).

## Portfolio Walkthrough

Durable agent commands (provider credentials are required to start a real model run):

```powershell
python main.py --workspace . --trace artifacts/task_trace.jsonl --allow-write ask "Fix the failing test"
python main.py runs
python main.py --workspace . --allow-write resume RUN_ID
python main.py runs --run-id RUN_ID --export artifacts/run-export.jsonl
```

Use `ask --no-persist` for the earlier in-memory behavior. Recovery preserves the saved tool
permissions and execution policy; it does not silently retry a tool with an unknown outcome.

Use this route when demonstrating the project in an interview:

```powershell
python main.py demo --task python_bugfix
python main.py eval --mode scripted
python main.py eval-history --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
python main.py eval-stability --run full-36-v1=reports/AGENT_EVAL_36_TASKS.json --run full-36-v2=reports/AGENT_EVAL_36_TASKS_RUN2.json --run full-36-v3-postfix=reports/AGENT_EVAL_36_TASKS_RUN3.json --output reports/EVAL_STABILITY.md
python main.py eval-stability --run full-40-v1=reports/AGENT_EVAL_40_TASKS.json --run full-40-v2-hardened=reports/AGENT_EVAL_40_TASKS_RUN2.json --output reports/EVAL_STABILITY_40_TASKS.md
python main.py retrieval-stability --run selected-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.json --run off-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS_OFF_FIRST.json --output reports/RETRIEVAL_GATING_STABILITY.md
python main.py retrieval-benchmark
python main.py retrieval-benchmark --backend hybrid
python main.py eval --mode agent --retrieval on --compare-retrieval-backends --task rag_symbol_retrieval
python main.py --workspace . --trace artifacts/mcp_trace.jsonl mcp-server
```

Show these committed artifacts while explaining the system:

- [`reports/PORTFOLIO_WALKTHROUGH.md`](reports/PORTFOLIO_WALKTHROUGH.md): 2-3 minute interview talk track.
- [`reports/RESUME_BULLETS.md`](reports/RESUME_BULLETS.md): evidence-backed resume bullet options.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): architecture diagrams and module boundaries.
- [`docs/INTERVIEW_QA.md`](docs/INTERVIEW_QA.md): source-backed interview questions and answers.
- [`reports/DEMO_python_bugfix.md`](reports/DEMO_python_bugfix.md): tool loop evidence for a deterministic local bugfix.
- [`reports/AGENT_EVAL_40_TASKS_RUN2.md`](reports/AGENT_EVAL_40_TASKS_RUN2.md): second complete expanded-suite run, 40/40 with hardened transient request retries.
- [`reports/EVAL_STABILITY_40_TASKS.md`](reports/EVAL_STABILITY_40_TASKS.md): two-run 40-task stability analysis, including the original provider interruption and the hardened full pass.
- [`reports/AGENT_EVAL_40_TASKS.md`](reports/AGENT_EVAL_40_TASKS.md): preserved first expanded full-suite run, 39/40 with one terminal provider HTTP 503 before verification.
- [`reports/AGENT_EVAL_40_TASKS_PROVIDER_RECOVERY.md`](reports/AGENT_EVAL_40_TASKS_PROVIDER_RECOVERY.md): retry hardening analysis and the failed task's targeted 1/1 recovery evidence.
- [`reports/AGENT_EVAL_36_TASKS.md`](reports/AGENT_EVAL_36_TASKS.md): full 36-task model-backed coding-agent evaluation result.
- [`reports/AGENT_EVAL_36_TASKS_RUN2.md`](reports/AGENT_EVAL_36_TASKS_RUN2.md): second same-model 36-task run that exposed `error_recovery` variance.
- [`reports/AGENT_EVAL_36_TASKS_RUN3.md`](reports/AGENT_EVAL_36_TASKS_RUN3.md): post-fix same-model 36-task run showing the suite back at 36/36.
- [`reports/ERROR_RECOVERY_AGENT_FIX.md`](reports/ERROR_RECOVERY_AGENT_FIX.md): targeted model-backed validation for the recovered `error_recovery` task.
- [`reports/AGENT_EVAL_20_TASKS.md`](reports/AGENT_EVAL_20_TASKS.md): earlier 20-task model-backed coding-agent evaluation result.
- [`reports/EVAL_HISTORY.md`](reports/EVAL_HISTORY.md): trend view showing 18/20 to 20/20 to 36/36.
- [`reports/FAILURE_MODES.md`](reports/FAILURE_MODES.md): failure-mode dashboard showing resolved agent failure patterns.
- [`reports/EVAL_STABILITY.md`](reports/EVAL_STABILITY.md): repeated-run stability report comparing three same-model 36-task runs.
- [`reports/RETRIEVAL_PREFLIGHT_BUDGET_OPTIMIZATION.md`](reports/RETRIEVAL_PREFLIGHT_BUDGET_OPTIMIZATION.md): before/after evidence-budget analysis with an offline replay and a new paired 8-task real-agent run.
- [`reports/RETRIEVAL_GATING_8_TASKS_ANALYSIS.md`](reports/RETRIEVAL_GATING_8_TASKS_ANALYSIS.md): conditional retrieval gate design, prompt-alignment finding, and paired auto/off validation.
- [`reports/RETRIEVAL_GATING_STABILITY.md`](reports/RETRIEVAL_GATING_STABILITY.md): two order-varied real-agent pairs showing stable aggregate outcomes/exploration reductions and mixed token/cost direction; the report explicitly marks their historical JSON as pre-task-detail.
- [`reports/RETRIEVAL_QUALITY_BASELINE.md`](reports/RETRIEVAL_QUALITY_BASELINE.md): judged lexical ranking baseline with MRR, Recall@K, per-query paths, and retained semantic misses.
- [`reports/RETRIEVAL_QUALITY_HYBRID.md`](reports/RETRIEVAL_QUALITY_HYBRID.md): judged local hybrid result with fusion weights, embedding-cache metrics, and semantic-case rankings.
- [`reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md`](reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md): focused agent-level lexical/hybrid evidence, the verifier-bias finding, targeted fix validation, and claim boundaries.
- [`docs/HYBRID_RETRIEVAL.md`](docs/HYBRID_RETRIEVAL.md): optional dependency, backend configuration, cache design, measured evidence, and honest limits.
- [`reports/DOCKER_SANDBOX_SMOKE.md`](reports/DOCKER_SANDBOX_SMOKE.md): GitHub Actions runtime evidence for non-root execution, the workspace mount, and disabled outbound networking.
- [`reports/MCP_SMOKE.md`](reports/MCP_SMOKE.md): MCP protocol transcript exposing tools, resources, and prompts.
- [`reports/MCP_HTTP_SMOKE.md`](reports/MCP_HTTP_SMOKE.md): official SDK v2 Streamable HTTP authentication, Origin, dual-protocol, and session-lifecycle evidence.
- [`reports/MCP_SDK_V2_MIGRATION.md`](reports/MCP_SDK_V2_MIGRATION.md): completed official SDK v2 stdio/HTTP migration, compatibility retirement, and dual-protocol evidence.
- [`reports/CROSS_FEATURE_VALIDATION.md`](reports/CROSS_FEATURE_VALIDATION.md): passing Docker runtime markers plus a live cached MiniLM retrieval call through authenticated MCP HTTP.

## What It Does

The harness supports repository-maintenance workflows such as:

```text
task -> todo plan -> tool calls -> file/test/git operations -> trace.jsonl -> REVIEW.md / EVAL.md
```

Current capabilities:

- Tool registry for file, shell, Git, test, memory, and report tools
- Permission checks for writes plus allowlisted Shell/Git operations executed with `shell=False`
- Confirmed file deletion with audit metadata
- Targeted file edits with exact-once replacement
- Pytest execution with return code, duration, target, and timeout metadata
- Git diff inspection with clear non-Git-repository handling
- Todo planning and basic todo quality checks
- Injectable model client for deterministic agent-loop tests
- JSONL execution tracing for every tool call
- Retry/backoff for transient model requests and non-write tool handler failures
- Semantic retry planning from failed trace events
- Automatic retry-plan context injected into the model loop after failed tools
- Context compaction from long traces and max-turn stops
- Query-ranked repository context retrieval with file snippets and line ranges
- Budgeted agent-loop retrieval preflight that merges overlapping reads and caps injected evidence before the first model turn
- Conditional retrieval gating that suppresses preflight and all enabled built-in retrieval schemas for simple tasks
- Query-ranked workflow memory stored in `skills/*.md`
- Error recovery suggestions for failed tool calls
- Evidence-backed repository review generation
- Static HTML trace report generation
- MCP stdio and Streamable HTTP transports exposing the same permission-checked tool registry, selected resources, and prompt templates
- Deterministic Markdown/JSON evaluation reports with per-task traces
- GitHub Actions CI for tests, compilation, benchmark, trace-report artifacts, and MCP protocol smoke checks
- Machine-readable permission policy reports for workspace, shell, Git, and sandbox boundaries
- Pluggable host/Docker execution for shell, pytest, and Python compilation with traceable isolation metadata

## Architecture

```text
main.py
  -> harness.agent.run_agent()        model-driven tool loop
  -> harness.review.inspect_repo()    deterministic repository inspection
  -> harness.evaluation.run_evaluation() benchmark runner

harness.tools.ToolRegistry
  -> permission checks
  -> tool dispatch
  -> trace logging

harness.trace.TraceLogger
  -> append-only JSONL events
```

The model-facing tools are registered in `harness/tools.py`. Each tool returns a `ToolResult` with `ok`, `output`, and optional metadata. `ToolRegistry.call(...)` applies permission policy before dispatching the tool and records the result in trace JSONL.

When retrieval tools are enabled, `harness.agent.run_agent()` performs a retrieval preflight before the first model call. It calls `retrieve_then_read` with the task prompt, merges overlapping or adjacent line ranges, removes exact duplicate reads, and injects a bounded evidence pack into the initial model message. The JSONL trace records matched chunks, planned and merged reads, raw and injected evidence characters, omissions, truncation, and the active budget.

## Tools

| Tool | Purpose |
|---|---|
| `todo_write` | Create/update a task plan and record todo quality metadata. |
| `list_python_files` | List Python files while ignoring caches and evaluation workspaces. |
| `read_file` | Read workspace files with optional line ranges, line/character limits, and read-cache metadata. |
| `index_workspace` | Build a safe local retrieval index summary for workspace text chunks. |
| `rag_search` | Search code and docs with lexical, local hybrid, or operator-enabled Qdrant retrieval, returning source hashes, paths and line metadata. |
| `rag_explain` | Convert RAG matches into a concrete `read_file` path and line-range plan. |
| `rag_symbols` | Find Python definitions and possible syntactic callers/callees with source ranges and hashes. |
| `mcp__SERVER__TOOL` | Operator-allowlisted external stdio/HTTP tools, imported for `ask`/`resume` with `--mcp-config`. |
| `retrieve_then_read` | Run RAG, build a read plan, and return the loaded line-range evidence pack. |
| `context_pack` | Retrieve task-relevant workspace snippets using the same local retrieval layer. |
| `write_file` | Write files and record diff metadata. |
| `edit_file` | Replace an exact text block that appears exactly once. |
| `delete_file` | Delete one file only with explicit confirmation; directories are refused. |
| `grep` | Search files by substring. |
| `permission_policy` | Report write, shell, Git, and sandbox permission boundaries. |
| `audit_permissions` | Summarize trace permission decisions, blocked calls, risk classes, and failed allowed calls. |
| `shell` | Run allowlisted commands with `shell=False`, blocking operators, force flags, and mutating Git commands. |
| `run_py_compile` | Check Python syntax. |
| `run_tests` | Run pytest, defaulting to `tests/` only when it contains pytest files, otherwise the workspace root. |
| `git_diff` | Run `git diff -- .` inside a Git worktree. |
| `compact_context` | Summarize trace state into goal, files, errors, and next step. |
| `recover_errors` | Classify failed tool calls and suggest recovery steps. |
| `retry_plan` | Convert failed trace events into an ordered next-step plan with suggested tools. |
| `save_memory` | Save reusable workflows into `skills/*.md`. |
| `list_memories` | List saved workflow memories, optionally ranked by query relevance. |
| `read_memory` | Read a saved workflow memory. |
| `cache_stats` | Report read-cache hit/miss metrics. |

## Run

From this directory:

Optional editable install:

```powershell
python -m pip install -e ".[dev]"
mini-agent tools
```

```powershell
python main.py tools
python main.py manual
python main.py demo --task python_bugfix
python main.py --workspace . --trace artifacts/mcp_trace.jsonl mcp-server
python main.py --allow-write --fresh-trace inspect
python main.py trace-report --input trace.jsonl --output TRACE.html
python main.py eval --mode scripted
python main.py eval --mode scripted --json-output EVAL.json
python main.py eval --mode scripted --compare --task syntax_check
python main.py eval --mode scripted --compare-retrieval --task syntax_check
python main.py --execution-backend docker eval --mode scripted --task syntax_check --task pytest_suite
python main.py docker-smoke --output artifacts/DOCKER_SANDBOX_SMOKE.md
python main.py eval --mode agent --retrieval off --task python_bugfix
python main.py eval --mode agent --retrieval auto --compare-retrieval --task python_bugfix --task multi_file_service_fix
python main.py eval --mode agent --retrieval auto --compare-retrieval --retrieval-compare-order off-first --task python_bugfix --task multi_file_service_fix
python main.py eval --mode agent --retrieval on --compare-retrieval-backends --retrieval-backend-compare-order lexical-first --task rag_symbol_retrieval --task multi_file_service_fix
python main.py retrieval-stability --run selected-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.json --run off-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS_OFF_FIRST.json --output reports/RETRIEVAL_GATING_STABILITY.md
python main.py eval --mode scripted --category multi_file
python main.py analyze-eval --before artifacts/AGENT_EVAL_BEFORE.json --after reports/AGENT_EVAL_20_TASKS.json --output artifacts/AGENT_EVAL_ANALYSIS.md --trace-root .
python main.py eval-history --run baseline=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run baseline=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
python main.py eval-stability --run full-36-v1=reports/AGENT_EVAL_36_TASKS.json --run full-36-v2=reports/AGENT_EVAL_36_TASKS_RUN2.json --run full-36-v3-postfix=reports/AGENT_EVAL_36_TASKS_RUN3.json --output reports/EVAL_STABILITY.md
```

Local demo flow:

```text
1. todo_write creates a repair plan.
2. run_tests reproduces the failing calculator test.
3. read_file inspects calculator.py.
4. edit_file fixes the bug.
5. run_tests verifies the fix.
6. git_diff shows the final change.
7. trace-report renders the JSONL trace as HTML.
```

The demo writes generated output under `artifacts/demo/python_bugfix/`. Committed demo samples are available in `reports/DEMO_python_bugfix.md` and `reports/DEMO_python_bugfix_TRACE.html`.

Docker execution setup and trust boundaries are documented in [`docs/DOCKER_SANDBOX.md`](docs/DOCKER_SANDBOX.md).

Optional model-driven loop:

```powershell
python main.py --fresh-trace ask "List Python files, run tests, and summarize with sources."
python main.py eval --mode agent --memory on --context on --task python_bugfix
```

The model loop and `eval --mode agent` read these variables from `.env` when available. Use `.env.example` as the template. Anthropic-compatible and DeepSeek/OpenAI-compatible chat-completions clients are supported. Agent evaluation can call the model many times, so use `--task <task_id>` while tuning a single fixture.

```text
MODEL_PROVIDER=deepseek
DEEPSEEK_API_KEY=...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
AGENT_EVAL_MAX_TURNS=12
AGENT_RETRIEVAL_GATE_THRESHOLD=2
AGENT_RETRIEVAL_PREFLIGHT_LIMIT=2
AGENT_RETRIEVAL_PREFLIGHT_CHUNK_LINES=48
AGENT_RETRIEVAL_PREFLIGHT_READ_WINDOW=8
AGENT_RETRIEVAL_PREFLIGHT_MAX_CHARS_PER_READ=1400
AGENT_RETRIEVAL_PREFLIGHT_MAX_CHARS=2400

# Or Anthropic-compatible:
ANTHROPIC_API_KEY
ANTHROPIC_BASE_URL
MODEL_ID
```

Suggested first real-agent smoke run:

```powershell
python main.py eval --mode agent --output artifacts/AGENT_EVAL.md --json-output artifacts/AGENT_EVAL.json --trace-dir artifacts/agent_eval_runs --task python_bugfix --task python_add_tests --task python_import_fix --task config_default_fix --task multi_file_service_fix
python main.py trace-report --input artifacts/agent_eval_runs/agent/python_bugfix.jsonl --output artifacts/AGENT_TRACE_python_bugfix.html
```

Example memory/context ablation run:

```powershell
python main.py eval --mode agent --compare --output artifacts/AGENT_COMPARE_2_TASKS.md --json-output artifacts/AGENT_COMPARE_2_TASKS.json --trace-dir artifacts/agent_compare_runs --task python_bugfix --task multi_file_service_fix
```

Context retrieval ablation example:

```powershell
python main.py eval --mode agent --compare-retrieval --output artifacts/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.md --json-output artifacts/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.json --trace-dir artifacts/agent_retrieval_context_task_runs --task context_pack_retrieval
python main.py eval --mode agent --retrieval on --output artifacts/AGENT_RETRIEVAL_ON.md --json-output artifacts/AGENT_RETRIEVAL_ON.json --trace-dir artifacts/agent_retrieval_on_runs --task python_bugfix
python main.py eval --mode agent --retrieval off --output artifacts/AGENT_RETRIEVAL_OFF.md --json-output artifacts/AGENT_RETRIEVAL_OFF.json --trace-dir artifacts/agent_retrieval_off_runs --task python_bugfix
```

Eval analysis example:

```powershell
python main.py analyze-eval --before artifacts/AGENT_EVAL_BEFORE.json --after reports/AGENT_EVAL_20_TASKS.json --output artifacts/AGENT_EVAL_ANALYSIS.md --trace-root .
python main.py eval-history --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --run full-36-task=reports/AGENT_EVAL_36_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
python main.py eval-stability --run full-36-v1=reports/AGENT_EVAL_36_TASKS.json --run full-36-v2=reports/AGENT_EVAL_36_TASKS_RUN2.json --run full-36-v3-postfix=reports/AGENT_EVAL_36_TASKS_RUN3.json --output reports/EVAL_STABILITY.md
```

## Reports

- `REVIEW.md` is generated by `python main.py --allow-write --fresh-trace inspect`.
- `TRACE.html` is generated by `python main.py trace-report`.
- `EVAL.md` is generated by `python main.py eval`.
- `EVAL.json` can be generated with `python main.py eval --json-output EVAL.json`.
- `artifacts/AGENT_EVAL.md` and `artifacts/AGENT_EVAL.json` can be generated by the selected real-agent smoke command above.
- `artifacts/AGENT_TRACE_<task>.html` can be generated from any per-task agent trace with `trace-report`.
- `reports/DEMO_python_bugfix.md` and `reports/DEMO_python_bugfix_TRACE.html` are committed local demo artifacts.
- `reports/PORTFOLIO_WALKTHROUGH.md` is a short interview talk track that ties the demo, eval, failure analysis, and MCP reports together.
- `reports/AGENT_EVAL.md` is a committed DeepSeek `deepseek-chat` report over 10 representative agent-mode tasks.
- `reports/AGENT_EVAL_PROMPT_IMPROVEMENT.md` is generated with `python main.py analyze-eval` to compare two JSON eval reports and classify failed-task patterns.
- `reports/EVAL_HISTORY.md` is generated with `python main.py eval-history` to track eval metrics and task outcome changes across runs.
- `reports/FAILURE_MODES.md` is generated with `python main.py eval-failures` to aggregate failed tasks by failure mode.
- `reports/EVAL_STABILITY.md` is generated with `python main.py eval-stability` to measure repeated-run stability for same-suite agent reports.
- `reports/AGENT_COMPARE_2_TASKS.md` is a committed memory/context ablation report over 2 representative agent-mode tasks.
- `reports/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.md` is a committed retrieval-on/off ablation report for the `context_pack_retrieval` task.
- `reports/AGENT_RETRIEVAL_COMPARE_8_TASKS.md` and `reports/AGENT_RETRIEVAL_ABLATION_8_TASKS_ANALYSIS.md` compare retrieval preflight on eight ordinary maintenance tasks and document the measured exploration-versus-cost tradeoff.
- `reports/AGENT_RETRIEVAL_COMPARE_8_TASKS_OPTIMIZED.md` and `reports/RETRIEVAL_PREFLIGHT_BUDGET_OPTIMIZATION.md` validate the bounded preflight on the same eight tasks and compare it with the original result.
- `reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.md` and `reports/RETRIEVAL_GATING_8_TASKS_ANALYSIS.md` validate prompt-aligned conditional gating against retrieval-off.
- `reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS_OFF_FIRST.md` and `reports/RETRIEVAL_GATING_STABILITY.md` repeat the same pair in reverse order and summarize repeated-run variance.
- `reports/RETRIEVAL_QUALITY_BASELINE.md` and `.json` are generated by `python main.py retrieval-benchmark` from the committed corpus and relevance judgments.
- `reports/RETRIEVAL_QUALITY_HYBRID.md` and `.json` are generated by `python main.py retrieval-benchmark --backend hybrid` against the same judgments.
- `reports/AGENT_RETRIEVAL_BACKEND_COMPARE_8_TASKS.md` and `.json` preserve the focused lexical/hybrid real-agent pair; `reports/AGENT_RETRIEVAL_BACKEND_RAG_SYMBOL_FIX.md` and `.json` preserve the targeted backend-neutral verifier validation.
- `reports/DOCKER_SANDBOX_SMOKE.md` is the committed GitHub Actions runtime report for the Docker execution boundary.
- `reports/AGENT_TRACE_python_add_tests.html` and `reports/AGENT_TRACE_multi_file_service_fix.html` are committed sample trace viewer outputs from that real-agent run.
- `reports/AGENT_TRACE_retrieval_on_context_pack.html` and `reports/AGENT_TRACE_retrieval_off_context_pack.html` show the successful and disabled-retrieval paths for the retrieval ablation.
- `reports/README.md` explains the committed demo and real-agent evaluation artifacts.
- `trace.jsonl` records the current inspect/ask run.
- `eval_runs/*.jsonl` records per-task evaluation traces.

`REVIEW.md`, `TRACE.html`, `EVAL.json`, `COMPARE.json`, `trace.jsonl`, `eval_runs/`, and `artifacts/` are generated artifacts and are ignored by Git. `EVAL.md` is kept as the latest benchmark snapshot.

## MCP Server

The harness exposes the same permission-checked `ToolRegistry` through official MCP Python SDK v2 stdio and Streamable HTTP transports. Both negotiate modern `2026-07-28` clients and legacy `2025-11-25` clients. Start stdio with:

```powershell
python main.py --workspace . --trace artifacts/mcp_trace.jsonl mcp-server
```

Use `--allow-write` before `mcp-server` when the client should be allowed to edit existing files:

```powershell
python main.py --workspace . --trace artifacts/mcp_trace.jsonl --allow-write mcp-server
```

Start the localhost HTTP endpoint with a dedicated Bearer token:

```powershell
$env:HARNESS_MCP_AUTH_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python main.py --workspace . --trace artifacts/mcp_http_trace.jsonl mcp-http
```

The default URL is `http://127.0.0.1:8000/mcp`. The server validates browser Origins, requires authentication, issues expiring `MCP-Session-Id` values for sessionful clients, supports explicit DELETE termination, and refuses non-local binding unless `--allow-remote` is supplied. POST responses use JSON; Streamable HTTP may use GET event streams without enabling the deprecated HTTP+SSE transport.

Supported MCP methods: `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`, `resources/list`, `resources/read`, `resources/templates/list`, `prompts/list`, and `prompts/get`. See `MCP.md` for message examples and boundaries.

The server also supports `resources/templates/list` for safe workspace text resources such as `harness://workspace/README.md`. Committed report resources include `harness://reports/eval-history`, `harness://reports/retrieval-quality`, `harness://reports/retrieval-hybrid`, `harness://reports/retrieval-backend-agent`, `harness://reports/retrieval-backend-analysis`, `harness://reports/mcp-http-smoke`, `harness://reports/cross-feature`, and `harness://reports/docker-sandbox`. Sensitive paths such as `.env`, `.git`, `artifacts`, and `eval_runs` are blocked. Committed protocol evidence is available in `reports/MCP_SMOKE.md`, `reports/MCP_HTTP_SMOKE.md`, and `reports/CROSS_FEATURE_VALIDATION.md`.

For client integration, copy `examples/mcp_config.example.json` and replace `/absolute/path/to/mini-coding-agent-harness` with your local checkout path.

## CI

`.github/workflows/ci.yml` runs the reproducibility checks used for the project snapshot:

- install dependencies from `requirements.txt`
- compile `main.py`, `harness/`, and `tests/`
- run `python -m pytest`
- run the full scripted benchmark into Markdown and JSON artifacts
- run the judged lexical retrieval benchmark and enforce its MRR/Recall@5 gates
- render one sample trace as `TRACE.html`
- run an MCP protocol smoke check and upload `MCP_SMOKE.md`
- run the localhost MCP Streamable HTTP security/parity smoke and upload `MCP_HTTP_SMOKE.md`
- build the Docker sandbox image and require its non-root/workspace/network smoke test to pass

`workflow_dispatch` also starts a focused `cross-feature` job. It installs the optional retrieval dependencies, caches MiniLM, rebuilds the Docker image, generates current Docker runtime evidence, and runs live hybrid `rag_search` through MCP HTTP before uploading `CROSS_FEATURE_VALIDATION.md`.

Current cross-feature evidence: [workflow run 34760601827](https://github.com/Userss1234/mini-coding-agent-harness/actions/runs/34760601827) completed both `validate` and `cross-feature` successfully on commit `9da0a8b`, including Docker runtime evidence and live hybrid retrieval through the official SDK HTTP transport.

## Evaluation

The current benchmark has **40 tasks** and is fully deterministic. It includes harness checks, an injected-client agent-loop simulation with retrieval preflight, isolated code-maintenance fixtures, line-range file reading, query-ranked context retrieval, local RAG symbol retrieval, RAG read-plan generation, retrieve-then-read evidence loading, sensitive-path retrieval filtering, MCP RAG search smoke validation, interactive self-contained trace HTML rendering, no-shell command execution, permission policy reporting, multi-file contract fixes, semantic retry planning, memory relevance ranking, nested `src/` packages, plugin discovery, and dependency/config interactions.

Task coverage:

- Python syntax check
- Pytest suite execution
- Injected-client agent-loop simulation with retrieval preflight
- Context compaction
- Line-range file reading
- Query-ranked context pack retrieval
- Local RAG symbol retrieval across distractor files
- RAG read-plan generation with concrete `read_file` arguments
- Retrieve-then-read evidence pack loading
- Sensitive-path filtering for RAG indexing/search
- MCP `rag_search` smoke validation
- Self-contained interactive HTML trace reports with event/tool/status/search filters, duration, model-turn, token, permission, and blocked-call summaries
- Error recovery
- Semantic retry planning
- Workflow memory listing
- Workflow memory relevance ranking
- Python bug fix
- Adding missing tests
- README update
- Import/name mismatch fix
- Configuration default fix
- JSON configuration update
- CLI argument validation fix
- Environment default fix
- CSV parsing edge-case fix
- Date formatting fix
- Pagination off-by-one fix
- Secret redaction fix
- No-shell allowlisted command execution and permission policy reporting
- Path normalization fix
- Dependency pin update
- Mutable default argument fix
- Multi-file service/repository contract fix
- Multi-file API handler/response contract fix
- Package-structured order/pricing fix under `src/`
- Nested package export and API payload contract fix
- Environment-over-file configuration precedence across modules
- Pyproject dependency/runtime compatibility alignment
- Nested plugin registry discovery and duplicate handling

The latest evaluation report tracks:

- Evaluation mode
- Memory and context-compaction settings
- Context retrieval setting
- Success rate
- Average tool calls
- Tool-call mix, including `retrieve_then_read`, `context_pack`, and `read_file`
- Average duration
- Input/output tokens
- Estimated model cost
- Optional machine-readable JSON output
- Failed tool calls
- Failure categories
- Per-task trace paths

Use `--compare` to run the same selected tasks across four configurations:

```text
memory-on_context-on
memory-off_context-on
memory-on_context-off
memory-off_context-off
```

Use `--retrieval on|auto|off` to always expose, conditionally gate, or hide built-in retrieval tools: `context_pack`, `rag_search`, `rag_explain`, `rag_symbols`, `retrieve_then_read`, `index_workspace`, `repo_map`, and operator-enabled `python_navigate`. In `auto` mode the gate scores explainable task-complexity signals before the first model call, then either preloads bounded evidence and exposes the enabled schemas or suppresses both. Explicitly configured external MCP tools retain their operator-defined scope.

Use `--compare-retrieval` to compare the selected `on` or `auto` strategy with retrieval-off under the same memory/context settings.
Comparison reports include average `retrieve_then_read`, `context_pack`, and `read_file` calls plus average raw/injected preflight evidence characters, so retrieval changes can be inspected beyond pass rate.
Use `--retrieval-compare-order selected-first|off-first` to control paired execution order. Comparison JSON now preserves complete `task_results` for every configuration and compact `paired_tasks` with selected/off outcomes and metric deltas. `retrieval-stability` keeps the aggregate relative-delta view and adds task-level absolute paired variance without requiring a second model provider. Legacy summary-only JSON remains readable and is labeled as lacking task detail.

Use `--retrieval-backend lexical|hybrid` to select ranking independently from `--retrieval on|auto|off`. `--compare-retrieval-backends` runs both backends on the same tasks; `--retrieval-backend-compare-order lexical-first|hybrid-first` controls order. Its JSON preserves both task sets and hybrid-minus-lexical pairs, while Markdown includes per-task outcome, tool/read, duration, and embedding-cache evidence.

Use `--task <task_id>` or `--category <category>` to run a targeted subset while tuning a fixture or agent behavior. Categories currently include `agent_loop`, `code_maintenance`, `code_quality`, `configuration`, `documentation`, `memory`, `multi_file`, `recovery`, `retrieval`, `security`, `tests`, and `trace`.

Current honest status: this is a 40-task deterministic benchmark with query-ranked local code retrieval, memory/context ablation reporting, an injected-client agent-loop smoke test, interactive self-contained trace HTML rendering, no-shell command execution, permission policy reporting, CI validation, and a DeepSeek/OpenAI-compatible client path for real API-backed `eval --mode agent`. Retrieval defaults to lexical; optional local MiniLM fusion improves the project-specific 10-query ranking fixture from 0.8000 to 0.9000 MRR and Recall@3/5 from 0.80 to 1.00. The focused lexical-first 8-task agent pair did not show workflow superiority: lexical reported 8/8 and hybrid 7/8 because a verifier hardcoded lexical metadata, while hybrid used 8.09% more tools, 13.78% more input tokens, and 13.29% more estimated cost. A targeted post-fix rerun passed 1/1 on both backends and retained the original report. The 40-task DeepSeek runs remain 39/40 and 40/40; the retrieval on/auto/off evidence also remains committed with its mixed token/cost direction.

The historical 8-task comparison JSON predates task-result retention, so its committed stability report remains an aggregate real-agent analysis. New comparison runs preserve per-task rows automatically; deterministic opposite-order CLI validation and tests cover the task-level pairing path without rewriting the historical model evidence.

## Git Baseline

Experimental [requirement/check mapping and turn guidance](docs/VERIFICATION_GUIDANCE.md) is
available but off by default. A [new 12-attempt comparison](reports/VERIFICATION_GUIDANCE_20261029.md)
retains 9/12 acceptance and exposes plan-size/helper-file cleanup limits; it is not a success-rate gain.
The [scope-safe follow-up](reports/SCOPE_SAFE_VERIFICATION_20261029.md) removes those two failure
modes in its 12 attempts, still scores 9/12, and exposes an unspecified exception-type requirement
in acceptance. Historical results are retained; no relaxed score or stable backend gain is claimed.

This project is intended to run inside a Git worktree. `git_diff` uses:

```powershell
git diff -- .
```

After the initial baseline commit, future tool changes and generated report changes can be inspected through `git_diff`.

## Current Limitations

- The two same-model 40-task full runs are 39/40 and 40/40. Thirty-nine tasks are stable passes; `shell_no_shell_execution` is still classified as unstable because its first-run provider interruption became a second-run pass. More repeats or another provider/model would be needed for a stronger variance estimate.
- Workspace RAG defaults to local lexical retrieval. Local hybrid uses in-process MiniLM scoring; optional Qdrant adds persistent vectors and candidate fusion. Its 28-query development-fixture result is MRR 0.9762 / Recall@5 1.0, matching prior hybrid metrics, not demonstrating speed or general accuracy gains. See [scope and evidence](reports/QDRANT_RETRIEVAL_20261102.md).
- The lexical/hybrid agent comparison has only one lexical-first 8-task run. It found no agent-efficiency advantage and exposed one lexical-only verifier contract, which is preserved with a targeted post-fix pair. Reverse-order repetition is required before any backend stability claim.
- Workflow memory can be ranked and injected into agent evaluation prompts, but ranking is still lexical rather than embedding-based.
- Context compaction is generated for max-turn stops, but automatic resume from that summary is not implemented yet.
- Retry/backoff handles transient model/API failures with up to 4 retries and handles non-write tool handler failures; retry_plan is injected back into the model loop after failed tools, but it does not execute repairs automatically.
- Host execution still relies on the harness allowlist and `shell=False`. Docker mode adds container isolation and resource limits, but it is not a VM or absolute security boundary, and the workspace mount remains writable.
- MCP supports stdio and a `2025-11-25`-compatible Streamable HTTP JSON-response profile with static Bearer authentication, Origin validation, and expiring sessions. It does not implement the full OAuth flow, SSE resumability/event replay, the newer `2026-07-28` protocol surface, or resource subscriptions.
- The committed cross-feature report and passing manual CI artifact join Docker runtime evidence with a live hybrid call over authenticated MCP HTTP; they explicitly do not claim that MiniLM runs inside the Docker sandbox.
- Workflow memory is not full RAG: it ranks local Markdown memories lexically rather than using embeddings or a vector database.

## Optional Roadmap

The current scope is resume-ready: the core harness, evaluation evidence, Docker execution boundary, hybrid retrieval, MCP stdio/HTTP parity, and cross-feature CI are complete. Further work is conditional rather than required for the current portfolio claim.

1. Evaluate the official MCP Python SDK v2 before claiming the newer `2026-07-28` protocol surface; preserve the current tested compatibility path until parity is proven.
2. Only revisit retrieval after improving agent evidence consumption or when running a hybrid-first stability pair; do not tune fusion weights from the agent result alone.
3. Install Docker Desktop only when local Windows container reproduction or an interview demo is needed; GitHub Actions remains the verified Docker runtime baseline.
