"""Capture final read-only verification. This is a report helper, not a gate."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("work/r101-evidence")
OUT.mkdir(exist_ok=True)
COMMANDS = [
    ("V1", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"]),
    ("G6", [sys.executable, "tools/check_iteration_table.py"]),
    ("G5", [sys.executable, "tools/check_g5.py"]),
    ("V2", [sys.executable, "skills/cinematic-storyboard-prompt/scripts/gen_rule_index.py", "--check"]),
    ("V3", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_lint_golden.py", "-q"]),
    ("V4", [sys.executable, "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py", "--batch", "照雪行40集分镜", "--era", "古装"]),
    ("V5", [sys.executable, "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py", "照雪行40集分镜/生成稿/第31集_单元稿.md", "--era", "古装"]),
    ("V6", [sys.executable, "tools/check_drift.py"]),
    ("V7", [sys.executable, "tools/check_structure.py"]),
    ("G7", [sys.executable, "tools/clean_corpus.py", "--check"]),
    ("G8", [sys.executable, "tools/check_scores.py"]),
    ("ANCH", [sys.executable, "tools/check_anchors.py"]),
    ("PACK", [sys.executable, "专家团/manju-storyboard-studio/scripts/pack_check.py"]),
    ("CASEBOOK", [sys.executable, "tools/production_benchmark.py", "--suite", "tests/fixtures/production_cases/suite.json", "--json"]),
    ("NO_OBSERVATIONS", [sys.executable, "tools/production_benchmark.py", "--suite", "tests/fixtures/production_cases/suite.json", "--baseline", "tests/fixtures/production_cases/run.template.json", "--candidate", "tests/fixtures/production_cases/run.template.json", "--json"]),
    ("DEPLOY_default_read_only", [sys.executable, "tools/sync_manju_expert.py", "--json"]),
]

rows = []
for name, command in COMMANDS:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}  # child pipes are UTF-8; parents stay unchanged
    proc = subprocess.run(command, capture_output=True, encoding="utf-8", errors="strict", timeout=180, env=env)
    raw = proc.stdout + proc.stderr
    changed = "\ufffd" in raw
    (OUT / (name + ".txt")).write_text("EXIT=" + str(proc.returncode) + "\nREPLACEMENT_CHARS=" + str(changed) + "\n" + raw, encoding="utf-8")
    tail = " | ".join(line.strip() for line in raw.splitlines() if line.strip())[-200:].encode("ascii", "backslashreplace").decode()
    rows.append({"check": name, "exit_code": proc.returncode, "replacement_chars": changed, "tail": tail})
    print(name, "exit=" + str(proc.returncode), "replacement_chars=" + str(changed), tail, flush=True)

data = {"captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Exit codes are scope evidence, not storyboard or production approval.",
        "results": rows}
(OUT / "verification.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
