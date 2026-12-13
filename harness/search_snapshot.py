"""Explicit sync followed by local, read-only searches."""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .hybrid_retrieval import EmbeddingProvider
from .retrieval import build_workspace_index, tokenize_query


class SearchSnapshot:
    def __init__(self, root: Path, provider: EmbeddingProvider | None = None):
        self.root = root.resolve()
        self.provider = provider
        self.vectors: dict[str, list[float]] = {}
        self.rows: list[Any] = []

    def sync(self) -> dict[str, int]:
        index = build_workspace_index(self.root, chunk_strategy="python")
        docs = dict.fromkeys(c.path + "\n" + c.text for c in index.chunks)
        missing = [d for d in docs if d not in self.vectors] if self.provider else []
        vectors = {d: self.vectors[d] for d in docs if d in self.vectors}
        if self.provider and missing:
            encoded = self.provider.encode_documents(missing)
            vectors.update(zip(missing, map(list, encoded), strict=True))
        rows = [(c, Counter(tokenize_query(c.path + " " + c.text)),
                 vectors.get(c.path + "\n" + c.text)) for c in index.chunks]
        df = Counter(term for _, counts, _ in rows for term in counts)
        self.avg = sum(counts.total() for _, counts, _ in rows) / max(1, len(rows)) or 1
        self.idf = {term: math.log(1 + (len(rows) - n + .5) / (n + .5)) for term, n in df.items()}
        self.vectors, self.rows = vectors, rows
        return {"chunks": len(rows), "encoded": len(missing), "files": index.files_indexed}

    def search(self, query: str, mode: str = "bm25", limit: int = 5) -> list[dict[str, Any]]:
        if mode not in {"bm25", "dense", "rrf", "rerank"} or not 1 <= limit <= 20:
            raise ValueError("Invalid ranking or result limit")
        if mode != "bm25" and not self.provider:
            raise ValueError("Dense ranking requires an embedding provider")
        terms = set(tokenize_query(query))
        if not terms or not self.rows:
            return []
        vector = self.provider.encode_query(query) if self.provider and mode != "bm25" else None
        lexical, dense = {}, {}
        for i, (_, counts, embedding) in enumerate(self.rows):
            k = 1.2 * (.25 + .75 * counts.total() / self.avg)
            score = sum(self.idf.get(t, 0) * counts[t] * 2.2 / (counts[t] + k) for t in terms)
            if score:
                lexical[i] = score
            if vector is not None:
                dense[i] = sum(x * y for x, y in zip(vector, embedding, strict=True))
        scores: dict[int, float] = lexical if mode == "bm25" else dense
        if mode in {"rrf", "rerank"}:
            scores = {}
            for source in (lexical, dense):
                for rank, idx in enumerate(sorted(source, key=source.__getitem__, reverse=True)[:60], 1):
                    scores[idx] = scores.get(idx, 0.0) + 1 / (60 + rank)
            if mode == "rerank":
                for idx in scores:
                    c = self.rows[idx][0]
                    header = set(tokenize_query(c.path + " " + c.text[:160]))
                    scores[idx] += .01 * len(header & terms) / len(terms)
        hits = []
        checked: dict[str, str] = {}
        for idx in sorted(scores, key=scores.__getitem__, reverse=True):
            c = self.rows[idx][0]
            if c.path not in checked:
                path = self.root / c.path
                try:
                    if path.resolve() != path or not path.is_file():
                        continue
                    with path.open(encoding="utf-8", errors="replace") as f:
                        checked[c.path] = hashlib.sha256(f.read(200000).encode()).hexdigest()
                except OSError:
                    continue
            if checked[c.path] == c.source_sha256:
                hits.append(dict(path=c.path, start=c.start_line, end=c.end_line,
                                 sha256=c.source_sha256, score=scores[idx]))
                if len(hits) == limit:
                    break
        return hits

    def explore(self, queries: list[str]) -> list[list[dict[str, Any]]]:
        if not 1 <= len(queries) <= 4 or any(not q.strip() or len(q) > 512 for q in queries):
            raise ValueError("Expected one to four short exploration queries")
        with ThreadPoolExecutor(max_workers=len(queries)) as pool:
            return list(pool.map(self.search, queries))
