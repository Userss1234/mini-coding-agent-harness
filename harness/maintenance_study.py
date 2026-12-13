"""Offline paired measurements; no provider requests or execution of corpus code."""
from __future__ import annotations

import argparse
import ast
import json
import statistics
import time
from pathlib import Path

from .context_window import ContextConfig, ContextWindow
from .hybrid_retrieval import DEFAULT_EMBEDDING_MODEL, get_sentence_transformer_embedder
from .search_snapshot import SearchSnapshot


def replay(suite: Path):
    rows = []
    for task in json.loads(suite.read_text())["tasks"]:
        root = suite.parent / "workspaces" / task["id"]
        text = (root / "more_itertools/more.py").read_text(encoding="utf-8")
        row = {"task": task["id"]}
        for enabled in (False, True):
            window = ContextWindow(ContextConfig(max_input_tokens=12000, keep_recent_turns=1, enabled=enabled))
            messages = [{"role": "user", "content": task["prompt"]}]
            total = 0
            for i in range(10):
                excerpt = text[i * 2600:(i + 1) * 2600]
                messages.extend([
                    {"role": "assistant", "content": [{"type": "tool_use", "id": str(i),
                     "name": "read_file", "input": {"path": "more_itertools/more.py"}}]},
                    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": str(i),
                     "content": excerpt}]},
                ])
                messages, metrics = window.prepare("", [], messages, [])
                total += metrics["after_estimated_tokens"]
            row["compact_bytes" if enabled else "raw_bytes"] = total
        rows.append(row)
    return rows


def measure(root: Path, cases: list[dict], snapshot: SearchSnapshot):
    scores = {}
    for mode in ("bm25", "dense", "rrf", "rerank"):
        ranks = []
        times = []
        for case in cases:
            start = time.perf_counter()
            hits = snapshot.search(case["query"], mode)
            times.append((time.perf_counter() - start) * 1000)
            ranks.append(next((1 / i for i, h in enumerate(hits, 1)
                               if h["path"] in case["relevant_paths"] and
                               ("line" not in case or h["start"] <= case["line"] <= h["end"])), 0))
        scores[mode] = {"mrr5": statistics.mean(ranks), "hit5": sum(bool(r) for r in ranks) / len(ranks),
                        "median_ms": statistics.median(times)}
    return {"corpus": root.name, "queries": len(cases), "scores": scores}


def symbols(snapshot: SearchSnapshot):
    cases = {}
    for chunk, _, _ in snapshot.rows:
        if not chunk.path.endswith(".py"):
            continue
        try:
            tree = ast.parse(chunk.text)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                cases[node.name] = {"query": node.name, "relevant_paths": [chunk.path],
                                    "line": chunk.start_line + node.lineno - 1}
    return [cases[key] for key in sorted(cases)[:40]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", type=Path)
    parser.add_argument("--symbols", nargs="*", type=Path, default=[])
    parser.add_argument("--judgments", type=Path)
    args = parser.parse_args()
    print(json.dumps({"kind": "synthetic_read_replay", "rows": replay(args.suite)}), flush=True)
    provider = get_sentence_transformer_embedder(DEFAULT_EMBEDDING_MODEL)
    if args.judgments:
        spec = json.loads(args.judgments.read_text(encoding="utf-8"))
        root = args.judgments.parent / spec["corpus_root"]
        snapshot = SearchSnapshot(root, provider)
        snapshot.sync()
        print(json.dumps({"judged": measure(root, spec["cases"], snapshot)}), flush=True)
    for root in args.symbols:
        snapshot = SearchSnapshot(root, provider)
        snapshot.sync()
        cases = symbols(snapshot)
        if cases:
            print(json.dumps({"weak_symbol_labels": measure(root, cases, snapshot)}), flush=True)


if __name__ == "__main__":
    main()
