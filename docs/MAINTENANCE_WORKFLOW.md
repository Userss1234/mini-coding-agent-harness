# Issue-to-patch workflow

```mermaid
flowchart LR
  A[Read-only MCP issue] --> B[Operator review]
  B --> C[Isolated candidate]
  C --> D[Tools and code evidence]
  D --> E[Docker checks]
  E -->|failure| F[Classify and replan]
  F -->|bounded retry| D
  E -->|pass| G[Review patch and draft]
  G --> H[Separate human approval]
```

## Offline demo

Run from the project root. The test starts a real stdio SDK fixture, stages
a synthetic issue, deliberately writes the wrong arithmetic, creates a fresh
candidate and exports the corrected diff. File edits are scripted, not an LLM
score. The verification test separately exercises the repair controller.

    python -m pytest tests/test_maintenance.py tests/test_verification_controller.py -q
    python main.py --workspace harness explore "resume ledger" "tool dispatch"

Set HARNESS_EXPLORATION=on before building the registry to expose explore_sources.
It accepts 1-4 queries, returns ordered BM25 locations, and does not call a model.
Use refresh=true after edits; stale hits are rejected but new files require sync.
SearchSnapshot is a single-writer in-memory experimental alternative, not a
replacement for [Qdrant batch snapshots](QDRANT_RETRIEVAL.md). Sync enumerates files and reuses unchanged
document embeddings. Dense scoring assumes unit vectors. Reranking adds header overlap
to reciprocal rank fusion; no learned reranker is implied.

## Public package replay

    git clone --bare https://github.com/more-itertools/more-itertools.git artifacts/upstream-more.git
    python benchmarks/history/upstream.py artifacts/upstream-more.git artifacts/more
    python main.py challenge-eval --suite artifacts/more/suite.json --backend docker --output-dir artifacts/more-reference
    python -m harness.maintenance_study artifacts/more/suite.json --judgments benchmarks/retrieval-v2/judgments.json --symbols harness artifacts/more/workspaces/large_range ../agents

Use fresh output directories. Review pinned upstream code before running; host
validation is only for trusted inputs. Keep generated sources local. See the upstream
[license](https://github.com/more-itertools/more-itertools/blob/master/LICENSE).
Use cached MiniLM with HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1.
The offline replay simulates ten consecutive 2600-character reads per task.
It is not a billing measurement. For approved real-model comparisons use
--mode agent --backend docker twice with identical settings and separate output
directories, once with --no-compaction and once without. No-compaction disables
the local input guard; use bounded trials. Compare normal_and_accepted separately
from raw patch acceptance. first_file_edit_passed is the first successful file tool
snapshot, not the first complete solution. Differences outside upstream fix paths
are review signals only.

The December single-run configuration (PowerShell, paid API, fresh output):

    $env:DEEPSEEK_MODEL = "deepseek-flash"
    $env:HARNESS_VERIFICATION_GUIDANCE = "on"
    python main.py challenge-eval --mode agent --backend docker --suite artifacts/more/suite.json --output-dir artifacts/more-flash --max-turns 12 --context-budget 64000 --json-output artifacts/more-flash.json

## Operator-only live workflow

Use a trusted MCP config outside the project, one server with only
`"tools":{"issue_read":"read"}`, supporting method=get, owner, repo, issue_number.
Use a read-only credential through an environment reference. Inspect issue.json
before calling a model. Issue text is untrusted; do not grant a write-capable
MCP connection. Use external session directories and operator-controlled configs.

    python main.py --workspace ../source issue-stage OWNER/REPO 123 --config ../github.json --session ../trial
    python main.py --allow-write ask "Repair the reviewed defect only" --issue-session ../trial --verification-config examples/verification.example.json
    python main.py issue-draft ../trial

Select a Docker verification image with HARNESS_DOCKER_IMAGE beforehand.
On failure, inspect trace.jsonl. Repair advice distinguishes syntax, undefined
symbols, tests and lint, then calls for replanning. Identical reports stop early.
To abandon a regressed copy without deleting work, run
`python main.py retry-copy ../trial ../retry`. Review the fresh session before
starting another run. This is an operator restart, not an automatic rollback.
Draft creation is not approval or proof of tests. Inspect review.patch, compare its
review ID and use the existing interactive workspace-apply only for reviewed changes.
Nothing publishes a PR.

For the public example, review examples/github_public_mcp.py and
examples/github-public.json first. The small custom stdio server reads GitHub
HTML structured data without authentication; it is not GitHub's official server.
It fails if that markup changes. Remove the env mapping in a trusted copy of
the config when no HTTPS_PROXY is required. Use a fresh session path:

    python main.py --workspace artifacts/more/workspaces/validator issue-stage more-itertools/more-itertools 1308 --config examples/github-public.json --session artifacts/issue1308

Inspect issue.json before the following paid step. The syntax config does not
check semantics. Independently check the candidate against the frozen fixture:

    python main.py --allow-write ask "Fix the reviewed issue in the existing package only. Do not create files. Use grep and small reads. Finish after applying the fix." --issue-session artifacts/issue1308 --verification-config examples/issue-syntax.json --max-turns 8 --retrieval off --context-budget 64000
    python -c "from pathlib import Path; from harness.challenge_eval import load_suite, verify_submission; root=Path('artifacts/more').resolve(); task=next(t for t in load_suite(root/'suite.json')['tasks'] if t['id']=='validator'); print(verify_submission(root,task,Path('artifacts/issue1308/workspace').resolve(),backend='docker'))"
    python main.py issue-draft artifacts/issue1308

For a trusted pinned verification base and an operator-owned fully hashed wheel lock:

    python docker/project_image.py registry/image@sha256:DIGEST ../project.lock

Use one package==version --hash=sha256:HEX per line, including dependencies.
See examples/project.lock for the single-wheel build smoke test.
Only the recipe and lock enter the build context. Build needs package access;
execution retains the existing Docker limits. First/repeat timings include existing
Docker cache state; first is not necessarily cold.

Separate opt-in model delegation (may incur charges):

    python main.py --workspace ../source delegate "Locate pricing" "Locate refunds" --output ../branches --allow-model-calls

Each of up to four branches has a separate client, trace, conversation, four turns,
three dispatches and just the locate tool. Only paths, hashes and ranges are returned
by the tool. No recursive delegation, mutation, shell, or publication. Treat generated
answers as untrusted leads. The branches have no shared hard billing limit.
