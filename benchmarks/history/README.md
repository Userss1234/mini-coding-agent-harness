# Provider termination regression

This is one author-known module from this repository, not an external repository
or a model score. The baseline comes from Git commit a6723bd; the reference is
the current working copy. Run from the repository root with fresh output paths:

    python benchmarks/history/prepare.py artifacts/history-1212
    python main.py challenge-eval --suite artifacts/history-1212/suite.json --output-dir artifacts/history-run-1212 --mode validate

Host validation is for trusted local code only. The 2026-12-12 replay had four
failures and two passes before the fix, then six passes. No model calls.
The external test file stays outside the candidate directory. Do not count this
as one of the 15-20 unfamiliar repository tasks.

Compatible providers must now send an explicit finish_reason: stop with a
nonblank answer or tool_calls with function calls. Missing or conflicting
signals fail closed. By default truncation, filtering and invalid replies pause the run
without appending incomplete history or executing partial tools. With
[verification guidance](../../docs/VERIFICATION_GUIDANCE.md), only truncation
can trigger one fresh request within the original turn allowance. Inspect the
trace before resuming: resume requests another response, not a text continuation.

In agent mode passed remains raw patch acceptance. normal_and_accepted additionally
requires a completed SQLite run; missing state is not success. The challenge CLI
requires both for a zero exit. Old reports are not rewritten.

Next gate: pin independent repository revisions and task contracts, keep context
files immutable, validate failing bases and passing references under Docker,
then freeze task IDs before measuring model performance.
