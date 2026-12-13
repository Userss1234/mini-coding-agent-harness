"""Prepare a known historical regression, not a blind repository benchmark."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

BASE = "a6723bd3a09b0f84717ecf3fa578a19011045fdd"
ROOT = Path(__file__).resolve().parents[2]
MODULE = "harness/model_clients.py"
TASK = "provider_termination"


def prepare(output: Path) -> None:
    original = subprocess.check_output(["git", "show", f"{BASE}:{MODULE}"], cwd=ROOT)
    output.mkdir(parents=True, exist_ok=False)
    for group in ("workspaces", "reference"):
        module = output / group / TASK / MODULE
        module.parent.mkdir(parents=True)
        module.with_name("__init__.py").touch()
        if group == "workspaces":
            module.write_bytes(original)
        else:
            shutil.copyfile(ROOT / MODULE, module)
    acceptance = output / "acceptance"
    acceptance.mkdir()
    shutil.copyfile(Path(__file__).with_name(TASK + ".py"), acceptance / (TASK + ".py"))
    (acceptance / "pytest.ini").write_text("[pytest]\naddopts = -q\n", encoding="utf-8")
    suite = {"schema_version": 1, "split": "author_known_module", "base_commit": BASE,
             "tasks": [{"id": TASK, "expected_tests": 6,
                        "editable": [MODULE, "harness/__init__.py"],
                        "prompt": "Fix _parse_openai_response. Map stop with nonempty text to end_turn, "
                                  "tool_calls with valid function calls to tool_use, length to max_tokens, "
                                  "content_filter to content_filter, and missing choices or missing finish "
                                  "reason to invalid_response. Never expose partial calls on abnormal stops."}]}
    (output / "suite.json").write_text(json.dumps(suite, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    prepare(parser.parse_args().output)
