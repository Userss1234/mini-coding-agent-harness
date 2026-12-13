# Mini Coding Agent Harness

[从 Issue 到补丁：架构与复现](docs/MAINTENANCE_WORKFLOW.md) |
[历史修复回放与检索实验](reports/MAINTENANCE_20261212.md)

一个用于代码仓库维护实验的轻量级 Coding Agent Harness。

[DeepSeek Flash 两轮评测对比](reports/TERMINATION_REPLAY_20261213.md)：正常结束且通过 Docker 验收的任务从 10/15 增至 15/15，补丁通过数从 13/15 增至 15/15，API 报告的 Token 总量增加 6.9%。两个版本各运行一次，样本来自 more-itertools 公开的包级历史缺陷，不是跨仓库盲测。

这个项目不是聊天机器人，也不是简单套一层 LLM API。它的定位是一个小型 agent 基础设施项目：模型负责决定下一步做什么，harness 负责提供工具、权限、执行 trace、上下文压缩、长期记忆、错误恢复建议和评估报告。

英文文档：[README.md](README.md)

开源许可证：[MIT](LICENSE)

教学来源与改编材料说明：[来源声明](THIRD_PARTY_NOTICES.md)，不将教学项目等同于官方泄露源码。

核心能力已补齐：工具参数契约与安全只读并行、外部 MCP stdio/HTTP 工具接入、源码符号关系证据与按内容失效的分块缓存。
使用方法见[核心能力说明](docs/CORE_AGENT_STACK.md)，实测与边界见[整体验证报告](reports/CORE_AGENT_STACK_20261029.md)。
现已新增[可选 Qdrant 向量检索后端](docs/QDRANT_RETRIEVAL.md)，支持持久化向量、增量更新、删除同步和仓库级索引隔离；默认仍为本地词法检索，SQLite 继续负责运行状态持久化。
新增[可靠维护控制](docs/RELIABLE_MAINTENANCE.md)：结束前诊断与有界修复、Python 仓库地图与语言服务器导航，以及可持久化的运行预算和取消信号。均保留明确的启用条件和验证边界。

## 快速开始

`ask` 现在默认将运行状态、消息和工具执行检查点保存到 SQLite。`resume` 可恢复中断任务，
复用已完成的工具结果；无法确定执行结果的调用会停止，待人工核对后再继续。
`runs` 用于查看和导出记录，`ask --no-persist` 可关闭持久化。
命令示例和恢复边界见 [运行恢复说明](docs/RUN_RECOVERY.md)。

模型请求前会按可配置预算检查上下文，超限时用结构化摘要替换旧历史，并保留原始任务与最近完整工具交互。
压缩状态可随 SQLite 检查点恢复；估算方式、配置和本地验证见 [上下文管理](docs/CONTEXT_WINDOW.md)。

`ask --isolate SESSION` 可在独立副本中修改和测试，再通过 `workspace-review` 导出补丁。
`workspace-apply` 要求终端人工确认完整摘要，并检查原文件冲突；JSONL、SQLite 和 HTML 共用脱敏逻辑。
副本并非操作系统沙箱，不可信代码仍应使用 Docker。命令和边界见 [工作区隔离](docs/WORKSPACE_ISOLATION.md)。

40-task 兼容性回归之外，新增三个行为描述型公开挑战及外置验收；参考实现通过不等于模型通过。
检索补充可选 Python AST 分块、24 文件/28 查询语料、冷暖观测与证据路径跟进统计。
本机真实 Docker 与 MCP/hybrid 联调已通过，[首轮运行](reports/LIVE_VALIDATION_20261028.md)及历史结果均保留。[最新 12 次复验](reports/SCOPE_SAFE_VERIFICATION_20261029.md)原始验收仍为 9/12，本轮无上下文或文件范围失败，但暴露了题目未明确的异常类型要求。不能表述为 9 次正常自主完成、盲测泛化或 hybrid 稳定更强；评测分层见[说明](docs/EVALUATION_CREDIBILITY.md)。

```powershell
python -m pip install -r requirements.txt
python -m pytest
python main.py eval --mode scripted
python main.py retrieval-benchmark
python main.py demo --task python_bugfix
```

仓库分别维护固定版本的运行时和开发依赖锁文件。提交前可以运行与 Python 3.10-3.12 CI
矩阵相同的质量门槛：

```powershell
python -m pip install -r requirements-dev.lock
python -m ruff check main.py harness tests
python -m mypy
python -m pytest --cov=harness --cov-report=term-missing
```

依赖范围变化后重新生成锁文件：

```powershell
python -m pip install "pip-tools>=7.4,<8"
python -m piptools compile requirements.txt --output-file requirements.lock --strip-extras
python -m piptools compile pyproject.toml --extra dev --output-file requirements-dev.lock --strip-extras
```

lexical backend 不需要额外模型依赖。若要运行本地 hybrid benchmark，安装 retrieval 可选依赖并显式选择 backend：

```powershell
python -m pip install -e ".[retrieval]"
python main.py retrieval-benchmark --backend hybrid
```

如果要跑真实模型 smoke eval，先把 `.env.example` 复制成 `.env`，填入 DeepSeek/OpenAI-compatible 或 Anthropic-compatible API key，然后运行：

```powershell
python main.py eval --mode agent --task python_bugfix --task python_add_tests --task multi_file_service_fix
```

## 项目快照

- **Scripted benchmark：**40 个确定性代码仓库维护任务，当前提交快照 40/40 通过，并新增嵌套 package、跨文件、插件注册表和依赖/配置交互 fixture。
- **真实 Agent eval：**将瞬时请求重试从 2 次提高到 4 次后，DeepSeek `deepseek-chat` 在第二次完整扩展 suite 中一次性通过 40/40。第一次运行仍诚实保留为 39/40，原因是 verifier 前的一次 provider HTTP 503；仓库已提交 39/40 -> 40/40 的重复运行证据。
- **Recovery fix：**第二次全量运行后收紧 `error_recovery` agent prompt；定向验证和修复后 36-task 全量验证均通过，并保留预期的 `edit_match_failed` 恢复路径证据。
- **Ablation：**已提交 2 任务 memory/context 对比和多轮 8-task retrieval 配对实验。两次提示对齐、顺序相反的 auto/off 运行中，四个配置行均为 8/8；auto 都只在 4/8 任务启用 retrieval，将平均模型可见 schema 减半，工具调用减少 7.41%-17.73%，直接读取减少 14.29%-15.38%，但 input-token 和成本方向仍有波动。
- **检索质量：**提交了一套 10-query 相关性标注语料，在 agent loop 外独立评估排序。离线 lexical 基线为 MRR 0.8000，Recall@1/3/5 为 0.70/0.80/0.80；可选本地 MiniLM hybrid backend 达到 MRR 0.9000 和 Recall@1/3/5 0.70/1.00/1.00，无需模型 API，并把两个保留的语义案例都排到第 2 位。
- **Backend agent 证据：**完成一次 lexical-first 8-task DeepSeek 对比，保留逐任务 pair 和 cache 指标。原始报告为 lexical 8/8、hybrid 7/8，原因是一个 verifier 硬编码 lexical metadata，虽然 hybrid 实际把目标排第 1。修复 backend 偏置后，定向复验两侧均为 1/1；hybrid 仍使用更多工具/token，因此不声称 agent 效率提升。
- **Docker execution：**可插拔 host/Docker 后端让 Shell、pytest 和 Python 编译共用一个执行边界。Docker 模式默认非 root、关闭网络、移除 capabilities、限制资源、超时清理，并在未显式允许 host fallback 时 fail closed。
- **CI：**`.github/workflows/ci.yml` 会运行测试、语法检查、scripted 与 retrieval-quality benchmark、trace HTML、MCP smoke，以及真实 Docker 镜像构建和 sandbox smoke。commit `e4504a3` 上的 Docker + 认证 MCP HTTP + hybrid RAG 联合工作流已通过，artifact 保留在 [run 34015905902](https://github.com/Userss1234/mini-coding-agent-harness/actions/runs/34015905902)。
- **报告入口：**优先看 [`reports/AGENT_EVAL_40_TASKS_RUN2.md`](reports/AGENT_EVAL_40_TASKS_RUN2.md)、[`reports/EVAL_STABILITY_40_TASKS.md`](reports/EVAL_STABILITY_40_TASKS.md)、[`reports/RETRIEVAL_QUALITY_HYBRID.md`](reports/RETRIEVAL_QUALITY_HYBRID.md)、[`reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md`](reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md) 和 [`reports/DOCKER_SANDBOX_SMOKE.md`](reports/DOCKER_SANDBOX_SMOKE.md)。

## Portfolio Walkthrough

项目：

```powershell
python main.py demo --task python_bugfix
python main.py eval --mode scripted
python main.py eval-history --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
python main.py eval-stability --run full-36-v1=reports/AGENT_EVAL_36_TASKS.json --run full-36-v2=reports/AGENT_EVAL_36_TASKS_RUN2.json --run full-36-v3-postfix=reports/AGENT_EVAL_36_TASKS_RUN3.json --output reports/EVAL_STABILITY.md
python main.py eval-stability --run full-40-v1=reports/AGENT_EVAL_40_TASKS.json --run full-40-v2-hardened=reports/AGENT_EVAL_40_TASKS_RUN2.json --output reports/EVAL_STABILITY_40_TASKS.md
python main.py retrieval-stability --run selected-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.json --run off-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS_OFF_FIRST.json --output reports/RETRIEVAL_GATING_STABILITY.md
python main.py retrieval-benchmark
python main.py retrieval-benchmark --backend hybrid
python main.py eval --mode agent --retrieval on --compare-retrieval-backends --task rag_symbol_retrieval
python main.py --workspace . --trace artifacts/mcp_trace.jsonl mcp-server
```

已提交产物：

- [`reports/PORTFOLIO_WALKTHROUGH.md`](reports/PORTFOLIO_WALKTHROUGH.md)：2-3 分钟面试讲解稿。
- [`reports/RESUME_BULLETS.md`](reports/RESUME_BULLETS.md)：有证据对应的英文简历 bullet 选项。
- [`reports/DEMO_python_bugfix.md`](reports/DEMO_python_bugfix.md)：本地确定性 bugfix 的工具循环证据。
- [`reports/AGENT_EVAL_40_TASKS_RUN2.md`](reports/AGENT_EVAL_40_TASKS_RUN2.md)：第二次完整扩展 suite，一次性 40/40，通过加固后的瞬时请求重试策略。
- [`reports/EVAL_STABILITY_40_TASKS.md`](reports/EVAL_STABILITY_40_TASKS.md)：两次 40-task 全量运行的稳定性分析，覆盖首轮 provider 中断与第二轮完整通过。
- [`reports/AGENT_EVAL_40_TASKS.md`](reports/AGENT_EVAL_40_TASKS.md)：保留的第一次扩展全量评测，39/40，通过 verifier 前出现一次 provider HTTP 503。
- [`reports/AGENT_EVAL_40_TASKS_PROVIDER_RECOVERY.md`](reports/AGENT_EVAL_40_TASKS_PROVIDER_RECOVERY.md)：请求重试加固分析，以及失败任务定向重跑 1/1 的恢复证据。
- [`reports/AGENT_EVAL_36_TASKS.md`](reports/AGENT_EVAL_36_TASKS.md)：第一次 36-task 真实模型全量评估，36/36 通过。
- [`reports/AGENT_EVAL_36_TASKS_RUN2.md`](reports/AGENT_EVAL_36_TASKS_RUN2.md)：第二次同模型全量评估，35/36 通过并暴露 `error_recovery` 波动。
- [`reports/AGENT_EVAL_36_TASKS_RUN3.md`](reports/AGENT_EVAL_36_TASKS_RUN3.md)：修复后的第三次同模型全量评估，36/36 通过。
- [`reports/EVAL_STABILITY.md`](reports/EVAL_STABILITY.md)：三次 36-task 运行的重复运行稳定性分析。
- [`reports/RETRIEVAL_GATING_STABILITY.md`](reports/RETRIEVAL_GATING_STABILITY.md)：两次相反顺序真实 agent 配对的聚合稳定性分析，区分稳定探索下降与不稳定 token/成本方向，并明确标记历史 JSON 尚未包含逐任务字段。
- [`reports/RETRIEVAL_QUALITY_BASELINE.md`](reports/RETRIEVAL_QUALITY_BASELINE.md)：带相关性标注的 lexical 排序基线，包含 MRR、Recall@K、逐 query 路径和保留的语义漏检。
- [`reports/RETRIEVAL_QUALITY_HYBRID.md`](reports/RETRIEVAL_QUALITY_HYBRID.md)：本地 hybrid 排序结果，包含融合权重、embedding cache 指标和语义案例排名。
- [`reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md`](reports/RETRIEVAL_BACKEND_8_TASKS_ANALYSIS.md)：定向 agent-level lexical/hybrid 证据、verifier 偏置发现、修复复验和声明边界。
- [`docs/HYBRID_RETRIEVAL.md`](docs/HYBRID_RETRIEVAL.md)：可选依赖、backend 配置、cache 设计、测量证据和限制。
- [`reports/DOCKER_SANDBOX_SMOKE.md`](reports/DOCKER_SANDBOX_SMOKE.md)：GitHub Actions 中真实验证非 root、workspace mount 和默认禁网的运行报告。
- [`reports/ERROR_RECOVERY_AGENT_FIX.md`](reports/ERROR_RECOVERY_AGENT_FIX.md)：`error_recovery` prompt 修复的定向验证。
- [`reports/EVAL_HISTORY.md`](reports/EVAL_HISTORY.md)：展示 18/20 到 20/20 改进轨迹的趋势报告。
- [`reports/FAILURE_MODES.md`](reports/FAILURE_MODES.md)：展示已解决 agent 失败模式的聚合报告。
- [`reports/MCP_SMOKE.md`](reports/MCP_SMOKE.md)：展示 tools、resources 和 prompts 的 MCP 协议 transcript。
- [`reports/MCP_HTTP_SMOKE.md`](reports/MCP_HTTP_SMOKE.md)：展示 localhost Streamable HTTP 的认证、Origin、session 生命周期和 stdio 一致性证据。
- [`reports/MCP_SDK_V2_MIGRATION.md`](reports/MCP_SDK_V2_MIGRATION.md)：官方 SDK v2 的分阶段证据，覆盖现代/legacy 内存对等测试和剩余 transport 门禁。
- [`reports/CROSS_FEATURE_VALIDATION.md`](reports/CROSS_FEATURE_VALIDATION.md)：展示 Docker runtime 标记，以及通过认证 MCP HTTP 执行的真实缓存 MiniLM retrieval。

## 项目能做什么

这个 harness 支持如下代码维护流程：

```text
任务 -> todo 计划 -> 工具调用 -> 文件/测试/Git 操作 -> trace.jsonl -> REVIEW.md / EVAL.md
```

当前能力：

- 文件、Shell、Git、测试、记忆、报告工具注册系统
- 写文件权限检查，以及使用 `shell=False` 执行的 Shell/Git allowlist 权限策略
- 需要显式确认的文件删除，并记录审计元数据
- 基于精确文本匹配的局部文件编辑
- pytest 执行，并记录返回码、耗时、目标和 timeout 元数据
- Git diff 检查，并能清晰处理“当前不是 Git 仓库”的情况
- Todo planning 和基础 todo 质量检查
- 支持注入模型客户端，用于确定性测试 agent loop
- 每次工具调用都会写入 JSONL trace
- 对临时性模型请求失败和非写工具 handler 失败进行 retry/backoff
- 基于失败 trace 事件生成语义 retry plan
- 工具失败后自动把 retry-plan 上下文反馈给模型循环
- 从长 trace 和 max-turn 停止中压缩上下文摘要
- 按 query 检索仓库上下文片段，并返回文件路径和行号
- agent loop 会在第一轮模型调用前自动预加载 `retrieve_then_read` evidence pack
- 将成功工作流保存到 `skills/*.md`，并支持按 query 做相关性排序
- 对失败工具调用生成错误恢复建议
- 生成有证据来源的仓库审查报告
- 生成静态 HTML trace 报告
- 通过 MCP stdio 和 Streamable HTTP 暴露同一套带权限检查的工具注册表、部分只读资源和 prompt 模板
- 生成带每任务 trace 的确定性 Markdown/JSON 评估报告
- GitHub Actions CI 会运行测试、语法检查、benchmark、trace-report artifact 和 MCP 协议 smoke 检查
- 生成机器可读的权限策略报告，说明 workspace、Shell、Git 和 sandbox 边界
- Shell、pytest 和 Python 编译支持可插拔 host/Docker execution backend，并记录隔离策略元数据

## 架构

```text
main.py
  -> harness.agent.run_agent()        模型驱动工具循环
  -> harness.review.inspect_repo()    确定性仓库检查
  -> harness.evaluation.run_evaluation() benchmark runner

harness.tools.ToolRegistry
  -> 权限检查
  -> 工具分发
  -> trace 记录

harness.trace.TraceLogger
  -> 追加写入 JSONL 事件
```

面向模型的工具都注册在 `harness/tools.py` 中。每个工具返回 `ToolResult`，包含 `ok`、`output` 和可选 `metadata`。`ToolRegistry.call(...)` 会先执行权限策略，再调用工具，并将结果写入 JSONL trace。

当 retrieval 工具开启时，`harness.agent.run_agent()` 会在第一轮模型调用前做一次 retrieval preflight：用任务 prompt 调用 `retrieve_then_read`，合并重叠或相邻的行区间、去除完全重复的读取，并把受总字符预算约束的 evidence pack 注入初始模型消息。JSONL trace 会记录命中 chunk 数、计划/合并读取数、原始/注入字符数、省略、截断和当前预算。

## 工具列表

| 工具 | 作用 |
|---|---|
| `todo_write` | 创建/更新任务计划，并记录 todo 质量元数据。 |
| `list_python_files` | 列出 Python 文件，忽略缓存和评估工作区。 |
| `read_file` | 读取工作区文件，支持指定行区间、行数/字符数限制和读缓存元数据。 |
| `index_workspace` | 构建安全的本地检索索引摘要，统计工作区文本 chunk。 |
| `rag_search` | 使用 lexical、本地 hybrid 或操作者启用的 Qdrant 检索代码和文档，返回源码哈希、路径、行号和评分。 |
| `rag_explain` | 将 RAG 命中结果转换成具体的 `read_file` 路径和行区间计划。 |
| `rag_symbols` | 查找 Python 定义与可能的静态调用关系，返回源码路径、行号和哈希。 |
| `mcp__SERVER__TOOL` | 通过 `ask/resume --mcp-config` 导入、由本地配置授权的外部 stdio/HTTP 工具。 |
| `retrieve_then_read` | 运行 RAG、生成 read plan，并返回已读取的行区间 evidence pack。 |
| `context_pack` | 复用同一套本地检索层，按任务 query 返回相关工作区片段。 |
| `write_file` | 写文件，并记录 diff 元数据。 |
| `edit_file` | 替换只出现一次的精确文本块。 |
| `delete_file` | 只有显式确认时才删除单个文件；拒绝删除目录。 |
| `grep` | 按子串搜索文件。 |
| `permission_policy` | 报告写文件、Shell、Git 和 sandbox 权限边界。 |
| `shell` | 使用 `shell=False` 运行 allowlist 内的命令，并阻止 shell operator、force flag 和会修改状态的 Git 命令。 |
| `run_py_compile` | 检查 Python 语法。 |
| `run_tests` | 运行 pytest；当 `tests/` 下有 pytest 文件时默认跑 `tests/`，否则跑 workspace 根目录。 |
| `git_diff` | 在 Git worktree 内运行 `git diff -- .`。 |
| `compact_context` | 将 trace 压缩为目标、文件、错误和下一步。 |
| `recover_errors` | 对失败工具调用分类并给出恢复建议。 |
| `retry_plan` | 将失败 trace 事件转换成带建议工具的有序下一步计划。 |
| `save_memory` | 将可复用工作流保存到 `skills/*.md`。 |
| `list_memories` | 列出已保存的工作流记忆，可选按 query 相关性排序。 |
| `read_memory` | 读取某条工作流记忆。 |
| `cache_stats` | 报告读缓存命中/未命中指标。 |

## 运行方式

在项目目录中运行：

可选 editable 安装：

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
python main.py retrieval-stability --run selected-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.json --run off-first=reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS_OFF_FIRST.json --output reports/RETRIEVAL_GATING_STABILITY.md
python main.py eval --mode scripted --category multi_file
python main.py analyze-eval --before artifacts/AGENT_EVAL_BEFORE.json --after reports/AGENT_EVAL_20_TASKS.json --output artifacts/AGENT_EVAL_ANALYSIS.md --trace-root .
python main.py eval-history --run baseline=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run current=reports/AGENT_EVAL_20_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run baseline=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run current=reports/AGENT_EVAL_20_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
```

本地 demo 流程：

```text
1. todo_write 创建修复计划。
2. run_tests 复现失败的 calculator 测试。
3. read_file 读取 calculator.py。
4. edit_file 修复 bug。
5. run_tests 验证修复。
6. git_diff 输出最终改动。
7. trace-report 把 JSONL trace 渲染成 HTML。
```

demo 会把生成结果写到 `artifacts/demo/python_bugfix/`。已提交的 demo 示例在 `reports/DEMO_python_bugfix.md` 和 `reports/DEMO_python_bugfix_TRACE.html`。

可选的模型驱动循环：

```powershell
python main.py --fresh-trace ask "List Python files, run tests, and summarize with sources."
python main.py eval --mode agent --memory on --context on --task python_bugfix
```

模型循环和 `eval --mode agent` 会在可用时读取 `.env` 中的变量，可以用 `.env.example` 作为模板。当前支持 Anthropic-compatible 客户端，也支持 DeepSeek/OpenAI-compatible chat-completions 客户端。agent 评估可能多次调用模型，调试单个 fixture 时建议加 `--task <task_id>`。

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

# 或 Anthropic-compatible：
ANTHROPIC_API_KEY
ANTHROPIC_BASE_URL
MODEL_ID
```

建议先跑一个小规模真实 agent smoke：

```powershell
python main.py eval --mode agent --output artifacts/AGENT_EVAL.md --json-output artifacts/AGENT_EVAL.json --trace-dir artifacts/agent_eval_runs --task python_bugfix --task python_add_tests --task python_import_fix --task config_default_fix --task multi_file_service_fix
python main.py trace-report --input artifacts/agent_eval_runs/agent/python_bugfix.jsonl --output artifacts/AGENT_TRACE_python_bugfix.html
```

memory/context ablation 示例：

```powershell
python main.py eval --mode agent --compare --output artifacts/AGENT_COMPARE_2_TASKS.md --json-output artifacts/AGENT_COMPARE_2_TASKS.json --trace-dir artifacts/agent_compare_runs --task python_bugfix --task multi_file_service_fix
```

context retrieval ablation 示例：

```powershell
python main.py eval --mode agent --compare-retrieval --output artifacts/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.md --json-output artifacts/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.json --trace-dir artifacts/agent_retrieval_context_task_runs --task context_pack_retrieval
python main.py eval --mode agent --retrieval on --output artifacts/AGENT_RETRIEVAL_ON.md --json-output artifacts/AGENT_RETRIEVAL_ON.json --trace-dir artifacts/agent_retrieval_on_runs --task python_bugfix
python main.py eval --mode agent --retrieval off --output artifacts/AGENT_RETRIEVAL_OFF.md --json-output artifacts/AGENT_RETRIEVAL_OFF.json --trace-dir artifacts/agent_retrieval_off_runs --task python_bugfix
```

eval 分析示例：

```powershell
python main.py analyze-eval --before artifacts/AGENT_EVAL_BEFORE.json --after reports/AGENT_EVAL_20_TASKS.json --output artifacts/AGENT_EVAL_ANALYSIS.md --trace-root .
python main.py eval-history --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --output reports/EVAL_HISTORY.md
python main.py eval-failures --run before-prompt-contract=reports/AGENT_EVAL_20_TASKS_BEFORE.json --run after-prompt-contract=reports/AGENT_EVAL_20_TASKS.json --output reports/FAILURE_MODES.md --trace-root .
```

## 报告

- `REVIEW.md` 由 `python main.py --allow-write --fresh-trace inspect` 生成。
- `TRACE.html` 由 `python main.py trace-report` 生成。
- `EVAL.md` 由 `python main.py eval` 生成。
- `EVAL.json` 可以用 `python main.py eval --json-output EVAL.json` 生成。
- `artifacts/AGENT_EVAL.md` 和 `artifacts/AGENT_EVAL.json` 可以由上面的小规模真实 agent smoke 命令生成。
- `artifacts/AGENT_TRACE_<task>.html` 可以由任意单任务 agent trace 通过 `trace-report` 生成。
- `reports/DEMO_python_bugfix.md` 和 `reports/DEMO_python_bugfix_TRACE.html` 是已提交的本地 demo 展示文件。
- `reports/PORTFOLIO_WALKTHROUGH.md` 是一份短面试讲稿，把 demo、eval、失败分析和 MCP 报告串起来。
- `reports/AGENT_EVAL_36_TASKS.md` 是已提交的 DeepSeek `deepseek-chat` 第一次 36-task 全量真实 agent 报告，36/36 通过。
- `reports/AGENT_EVAL_36_TASKS_RUN2.md` 是第二次同模型 36-task 全量真实 agent 报告，35/36 通过，并暴露 `error_recovery` 波动。
- `reports/AGENT_EVAL_36_TASKS_RUN3.md` 是修复后的第三次同模型 36-task 全量真实 agent 报告，36/36 通过。
- `reports/ERROR_RECOVERY_AGENT_FIX.md` 是 `error_recovery` prompt 修复后的定向真实 agent 验证报告。
- `reports/EVAL_STABILITY.md` 是三次同模型 36-task 运行的重复运行稳定性报告。
- `reports/AGENT_EVAL_PROMPT_IMPROVEMENT.md` 可由 `python main.py analyze-eval` 生成，用于对比两份 JSON eval 报告并分类失败任务模式。
- `reports/EVAL_HISTORY.md` 可由 `python main.py eval-history` 生成，用于跟踪多次 eval 的指标趋势和任务结果变化。
- `reports/FAILURE_MODES.md` 可由 `python main.py eval-failures` 生成，用于按失败模式聚合失败任务。
- `reports/AGENT_COMPARE_2_TASKS.md` 是已提交的 memory/context ablation 报告，覆盖 2 个代表性 agent-mode 任务。
- `reports/AGENT_RETRIEVAL_COMPARE_CONTEXT_TASK.md` 是已提交的 retrieval-on/off ablation 报告，覆盖 `context_pack_retrieval` 任务。
- `reports/AGENT_RETRIEVAL_COMPARE_8_TASKS.md` 和 `reports/AGENT_RETRIEVAL_ABLATION_8_TASKS_ANALYSIS.md` 对比 8 个普通维护任务的 retrieval preflight，并记录工具探索与 token/成本之间的权衡。
- `reports/AGENT_RETRIEVAL_COMPARE_8_TASKS_OPTIMIZED.md` 和 `reports/RETRIEVAL_PREFLIGHT_BUDGET_OPTIMIZATION.md` 在同一组 8 个任务上验证受预算约束的 preflight，并与原始结果对比。
- `reports/AGENT_RETRIEVAL_AUTO_COMPARE_8_TASKS.md` 和 `reports/RETRIEVAL_GATING_8_TASKS_ANALYSIS.md` 验证提示对齐后的条件式 retrieval gate。
- `reports/RETRIEVAL_QUALITY_BASELINE.md` 和 `.json` 由 `python main.py retrieval-benchmark` 基于已提交语料和相关性标注生成。
- `reports/RETRIEVAL_QUALITY_HYBRID.md` 和 `.json` 由 `python main.py retrieval-benchmark --backend hybrid` 基于同一套标注生成。
- `reports/DOCKER_SANDBOX_SMOKE.md` 是 Docker execution boundary 在 GitHub Actions 中的真实运行证据。
- `reports/AGENT_TRACE_python_add_tests.html` 和 `reports/AGENT_TRACE_multi_file_service_fix.html` 是这次真实 agent 运行生成并提交的 trace viewer 示例。
- `reports/AGENT_TRACE_retrieval_on_context_pack.html` 和 `reports/AGENT_TRACE_retrieval_off_context_pack.html` 展示 retrieval ablation 中开启和关闭 `context_pack` 的两条路径。
- `reports/README.md` 说明已提交的 demo 和真实 agent evaluation 展示文件。
- `trace.jsonl` 记录当前 inspect/ask 运行。
- `eval_runs/*.jsonl` 记录每个评估任务的独立 trace。

`REVIEW.md`、`TRACE.html`、`EVAL.json`、`COMPARE.json`、`trace.jsonl`、`eval_runs/` 和 `artifacts/` 是生成产物，会被 Git 忽略。`EVAL.md` 会保留为最新 benchmark 快照。

## MCP Server

harness 现在可以通过 MCP stdio 和兼容 `2025-11-25` 的 Streamable HTTP 暴露同一套带权限检查的 `ToolRegistry`。启动 stdio：

```powershell
python main.py --workspace . --trace artifacts/mcp_trace.jsonl mcp-server
```

如果希望 MCP client 可以编辑已有文件，把 `--allow-write` 放在 `mcp-server` 前面：

```powershell
python main.py --workspace . --trace artifacts/mcp_trace.jsonl --allow-write mcp-server
```

使用独立 Bearer token 启动 localhost HTTP endpoint：

```powershell
$env:HARNESS_MCP_AUTH_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python main.py --workspace . --trace artifacts/mcp_http_trace.jsonl mcp-http
```

默认 URL 是 `http://127.0.0.1:8000/mcp`。server 会校验浏览器 Origin、要求认证、签发带过期时间的 `MCP-Session-Id`、支持 DELETE 主动结束 session，并在未显式传入 `--allow-remote` 时拒绝非本机监听。POST 返回 JSON；因为当前不实现 SSE delivery，GET 返回 405。

当前支持的 MCP 方法包括：`initialize`、`notifications/initialized`、`ping`、`tools/list`、`tools/call`、`resources/list`、`resources/read`、`resources/templates/list`、`prompts/list` 和 `prompts/get`。`MCP.md` 里有消息示例和边界说明。

server 也支持 `resources/templates/list`，用于安全读取 workspace 文本资源，例如 `harness://workspace/README.md`。已提交报告资源包括 `harness://reports/eval-history`、`harness://reports/retrieval-quality`、`harness://reports/retrieval-hybrid`、`harness://reports/retrieval-backend-agent`、`harness://reports/retrieval-backend-analysis`、`harness://reports/mcp-http-smoke`、`harness://reports/cross-feature` 和 `harness://reports/docker-sandbox`。`.env`、`.git`、`artifacts` 和 `eval_runs` 等敏感或生成路径会被阻断。已提交的协议证据在 `reports/MCP_SMOKE.md`、`reports/MCP_HTTP_SMOKE.md` 和 `reports/CROSS_FEATURE_VALIDATION.md`。

如果要接入支持 MCP 的客户端，可以复制 `examples/mcp_config.example.json`，把 `/absolute/path/to/mini-coding-agent-harness` 替换成本地项目绝对路径。

## CI

`.github/workflows/ci.yml` 会运行项目快照所需的可复现检查：

- 从 `requirements.txt` 安装依赖
- 编译 `main.py`、`harness/` 和 `tests/`
- 运行 `python -m pytest`
- 运行完整 scripted benchmark，并生成 Markdown 和 JSON artifact
- 运行带相关性标注的 lexical retrieval benchmark，并执行 MRR/Recall@5 门槛
- 将一个 sample trace 渲染成 `TRACE.html`
- 运行 MCP 协议 smoke 检查，并上传 `MCP_SMOKE.md`
- 运行 localhost MCP Streamable HTTP 安全性/一致性 smoke，并上传 `MCP_HTTP_SMOKE.md`
- 构建 Docker sandbox 镜像，并要求非 root/workspace/network runtime smoke 通过

手动触发 `workflow_dispatch` 时还会运行独立的 `cross-feature` job：安装可选 retrieval 依赖、缓存 MiniLM、重建 Docker 镜像、生成当前 Docker runtime 证据，并通过 MCP HTTP 现场调用 hybrid `rag_search`，最后上传 `CROSS_FEATURE_VALIDATION.md`。

发布就绪证据：[workflow run 34015905902](https://github.com/Userss1234/mini-coding-agent-harness/actions/runs/34015905902) 已在 commit `e4504a3` 上同时通过 `validate` 与 `cross-feature`，并上传 `validation-artifacts` 和 `cross-feature-validation`。

## 评估

当前 benchmark 有 **40 个任务**，全部是确定性任务。它包含 harness 能力检查、带 retrieval preflight 的注入式 fake client agent-loop smoke test、隔离的代码维护 fixture、行区间文件读取、query-ranked context retrieval、本地 RAG symbol retrieval、RAG read-plan generation、retrieve-then-read evidence loading、敏感路径检索过滤、MCP `rag_search` smoke validation、可交互的单文件 trace HTML 渲染、无 shell 命令执行、权限策略报告、多文件契约修复任务、语义 retry planning、memory 相关性排序、嵌套 `src/` package、插件发现和依赖/配置交互。

任务覆盖：

- Python 语法检查
- pytest 测试执行
- 带 retrieval preflight 的注入式 fake client agent-loop 模拟
- 上下文压缩
- 行区间文件读取
- query-ranked context pack 检索
- 本地 RAG symbol retrieval across distractor files
- RAG read-plan generation，输出具体 `read_file` 参数
- Retrieve-then-read evidence pack loading
- RAG indexing/search 的敏感路径过滤
- MCP `rag_search` smoke validation
- 可交互的单文件 HTML trace 报告，支持事件/工具/状态/关键词筛选，并汇总耗时、模型轮次、token、权限决策和阻断调用
- 错误恢复
- 语义 retry planning
- 工作流记忆列表
- 工作流记忆相关性排序
- Python bug 修复
- 添加缺失测试
- README 更新
- import/name mismatch 修复
- 配置默认值修复
- JSON 配置更新
- CLI 参数校验修复
- 环境变量默认值修复
- CSV 解析边界条件修复
- 日期格式修复
- 分页 off-by-one 修复
- 敏感 token 脱敏修复
- 无 shell 的 allowlist 命令执行和权限策略报告
- 路径规范化修复
- 依赖版本固定更新
- 可变默认参数修复
- 多文件 service/repository 契约修复
- 多文件 API handler/response 契约修复
- `src/` package 结构下的订单/价格跨文件修复
- 嵌套 package export 与 API payload 契约修复
- 跨模块环境变量/文件配置优先级修复
- pyproject 依赖范围与 runtime compatibility guard 对齐
- 嵌套插件注册表发现和重复 slug 处理

最新评估报告会跟踪：

- 评估模式
- memory 和 context-compaction 设置
- context retrieval 设置
- 成功率
- 平均工具调用次数
- 工具调用分布，包括 `retrieve_then_read`、`context_pack` 和 `read_file`
- 平均耗时
- input/output tokens
- 估算模型成本
- 可选的机器可读 JSON 输出
- 失败工具调用次数
- 失败分类
- 每个任务的 trace 路径

可以用 `--compare` 对同一组任务运行四种配置：

```text
memory-on_context-on
memory-off_context-on
memory-on_context-off
memory-off_context-off
```

可以用 `--retrieval on|auto|off` 始终启用、按条件启用或关闭 retrieval。`auto` 会在第一轮模型调用前根据可解释的任务复杂度信号评分，然后同时启用 bounded preflight 和 5 个 retrieval schema，或把两者全部抑制。

可以用 `--compare-retrieval` 在相同 memory/context 设置下，将选定的 `on` 或 `auto` 策略与 retrieval-off 对比。
对比报告会包含平均 `retrieve_then_read`、`context_pack` 和 `read_file` 调用次数，以及 preflight 原始/实际注入的平均字符数，方便同时观察通过率、工具结构和证据预算。
可以用 `--retrieval-compare-order selected-first|off-first` 控制配对执行顺序。comparison JSON 现在会为每个配置保留完整 `task_results`，并生成包含 selected/off 结果与指标差值的紧凑 `paired_tasks`。`retrieval-stability` 会在原有聚合相对差值之外增加 task-level 绝对配对方差；旧的 summary-only JSON 仍可读取，但会明确标记缺少逐任务数据。

可以用 `--task <task_id>` 或 `--category <category>` 运行一小部分任务，方便调试某个 fixture 或 agent 行为。当前分类包括 `agent_loop`、`code_maintenance`、`code_quality`、`configuration`、`documentation`、`memory`、`multi_file`、`recovery`、`retrieval`、`security`、`tests` 和 `trace`。

当前诚实状态：这是一个 40 任务确定性 benchmark，并且已经有 query-ranked local code retrieval、memory/context ablation、trace HTML、权限策略、CI 和真实 API agent 入口。可选本地 MiniLM fusion 在项目内 10-query 标注上把 MRR 从 0.8000 提高到 0.9000、Recall@3/5 从 0.80 提高到 1.00。但 lexical-first 8-task agent pair 没有显示 workflow 优势：原始报告 lexical 8/8、hybrid 7/8，失败来自 verifier 硬编码 lexical metadata；hybrid 工具调用多 8.09%、input token 多 13.78%、估算成本多 13.29%。修复后定向复验两侧均为 1/1，原始报告保留。40-task DeepSeek 结果仍为 39/40 和 40/40，retrieval on/auto/off 的 token/成本方向也仍然混合。

历史 8-task comparison JSON 生成于逐任务结果保留功能之前，因此已提交的真实 agent stability 报告仍是聚合分析。新的 comparison 会自动保留逐任务数据；相反顺序的 scripted CLI 验证和测试覆盖 task-level 配对链路，但不会被包装成模型效率证据。

## Git Baseline

新增可选的[需求检查映射与轮数提示](docs/VERIFICATION_GUIDANCE.md)，默认关闭。
[12 次真实复验](reports/VERIFICATION_GUIDANCE_20261029.md)仍为 9/12；正常收尾增多，
但出现计划体积导致的上下文停止和临时检查文件未清理问题，不能宣传为成功率提升。
[后续修复](reports/SCOPE_SAFE_VERIFICATION_20261029.md)在本轮 12 次尝试中消除了这两类失败，
但原始验收仍为 9/12；三次失败涉及题目未明确的异常类型要求，需要先审计评测契约，未放宽验收改分。

这个项目应该在 Git worktree 中运行。`git_diff` 使用：

```powershell
git diff -- .
```

建立初始 baseline commit 后，后续工具修改和报告修改都可以通过 `git_diff` 检查。

## 当前限制

- 两次同模型 40-task 全量运行分别为 39/40 和 40/40。39 个任务稳定通过；`shell_no_shell_execution` 因首轮 provider 中断、第二轮通过而仍归类为不稳定。若要得到更强的方差结论，还需要更多重复运行或第二个 provider/model。
- Workspace RAG 默认使用本地 lexical；本地 hybrid 在进程内计算 MiniLM 相似度，可选 Qdrant 后端提供持久化向量和候选融合。Qdrant 在现有 28 查询开发语料上取得 MRR 0.9762、Recall@5 1.0，与之前本地 hybrid 指标一致，不代表速度或泛化准确率提升。见[实现与证据边界](reports/QDRANT_RETRIEVAL_20261102.md)。
- lexical/hybrid agent 对比目前只有一次 lexical-first 8-task 运行，没有显示 agent 效率优势，并暴露一个已修复的 lexical-only verifier 契约；backend 稳定性结论仍需要 hybrid-first 复跑。
- workflow memory 可以按 query 排序并注入 agent 评估提示，但排序仍然是词法匹配，还不是 embedding 检索。
- max-turn 停止时会生成 context compaction 摘要，但还没有实现基于摘要的自动续跑。
- retry/backoff 已能以最多 4 次重试处理临时性模型/API 失败，并处理非写工具 handler 失败；retry_plan 会在工具失败后自动反馈给模型循环，但还不会自动执行修复。
- Host backend 仍只依赖 allowlist 和 `shell=False`。Docker backend 增加容器和资源隔离，但不是 VM 或绝对安全边界，且 workspace mount 仍可写。
- MCP 已支持 stdio，以及兼容 `2025-11-25` 的 Streamable HTTP JSON-response profile，包含静态 Bearer 认证、Origin 校验和过期 session；还没有实现完整 OAuth、SSE resumability/event replay、较新的 `2026-07-28` 协议 surface 或 resource subscriptions。
- 已提交的联合报告和通过的手动 CI artifact 将 Docker runtime 证据与认证 MCP HTTP 上的 live hybrid 调用组合起来，并明确不声称 MiniLM 在 Docker sandbox 内运行。
- workflow memory 不是完整 RAG：当前是本地 Markdown 工作流记忆的词法相关性排序，还没有 embedding、向量库或 rerank。

## 可选路线图

当前范围已经达到简历可用状态：核心 harness、评测证据、Docker 执行边界、hybrid retrieval、MCP stdio/HTTP 一致性和 cross-feature CI 均已闭环。后续工作是条件性深化，不是当前项目声明的必需项。

1. 在声称支持较新的 `2026-07-28` 协议 surface 前评估官方 MCP Python SDK v2；在一致性验证完成前保留当前已测试的 compatibility path。
2. 只有在改进 agent evidence consumption 或运行 hybrid-first 稳定性 pair 时再回到 retrieval；不要根据一次 agent 结果调 fusion 权重。
3. 只有需要本机 Windows 容器复现或面试演示时再安装 Docker Desktop；GitHub Actions 继续作为已验证的 Docker runtime baseline。
