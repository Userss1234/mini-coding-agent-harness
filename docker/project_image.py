"""Build a cached project layer from operator-approved wheel hashes only."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path


def recipe(base: str, lock: str) -> tuple[str, str]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9./_-]*@sha256:[a-f0-9]{64}", base):
        raise ValueError("Pin the trusted verification base by digest")
    lines = lock.splitlines()
    if not lines or not all(re.fullmatch(
        r"[A-Za-z0-9_.-]+==[A-Za-z0-9.+!_-]+(?: --hash=sha256:[a-f0-9]{64})+", line
    ) for line in lines):
        raise ValueError("Use exact pins with wheel hashes, one per line")
    dockerfile = (f"FROM {base}\nUSER root\nCOPY project.lock /tmp/project.lock\n"
                  "RUN python -m pip install --only-binary=:all: --require-hashes "
                  "--no-deps -r /tmp/project.lock && python -m pip check\nUSER 10001:10001\n")
    tag = "mini-project:" + hashlib.sha256((dockerfile + lock).encode()).hexdigest()[:24]
    return dockerfile, tag


def build(base: str, lock: Path):
    content = lock.read_text(encoding="utf-8")
    dockerfile, tag = recipe(base, content)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "Dockerfile").write_bytes(dockerfile.encode())
        (root / "project.lock").write_bytes(content.encode())
        timings = []
        for _ in range(2):
            start = time.monotonic()
            subprocess.run(["docker", "build", "-t", tag, folder], check=True, timeout=600)
            timings.append(time.monotonic() - start)
        print(json.dumps({"image": tag, "first_seconds": timings[0], "repeat_seconds": timings[1]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("lock", type=Path)
    args = parser.parse_args()
    build(args.base, args.lock)
