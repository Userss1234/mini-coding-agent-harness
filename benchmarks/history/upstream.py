"""Build the public more-itertools regression suite from a local bare clone."""
import argparse
import json
import subprocess
from pathlib import Path

HEADER = """import pytest
import more_itertools as m

class FalseCallable:
    def __bool__(self): return False
    def __call__(self, x): return False

class Custom(Exception):
    def __bool__(self): return False

class Forward:
    __reversed__ = None
    def __init__(self, values): self.values = values
    def __iter__(self): return iter(self.values)

def test_contract():
    assert list(m.chunked([1,2,3],2)) == [[1,2],[3]]
    """


def prepare(repo: Path, output: Path) -> None:
    def git(*args):
        return subprocess.check_output(["git", "--git-dir", str(repo), *args])

    acceptance = output / "acceptance"
    acceptance.mkdir(parents=True, exist_ok=False)
    (acceptance / "pytest.ini").write_text("[pytest]\naddopts = -q\n")
    tasks = []
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    files = ["more_itertools/" + f for f in ("__init__.py", "more.py", "recipes.py")]
    for fix, name, prompt, check in cases:
        base = git("rev-parse", fix + "^").decode().strip()
        for group, sha in (("reference", fix), ("workspaces", base)):
            root = output / group / name
            (root / "more_itertools").mkdir(parents=True)
            for file in files:
                (root / file).write_bytes(git("show", sha + ":" + file))
        (acceptance / (name + ".py")).write_text(HEADER + check.replace("@", "\n    ") + "\n")
        tasks.append(dict(id=name, prompt=prompt, editable=files, expected_tests=1, base=base, fix=fix))
    spec = dict(schema_version=1, split="public_more_itertools_v2", tasks=tasks)
    (output / "suite.json").write_text(json.dumps(spec, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.repo, args.output)
