# -*- coding: utf-8 -*-
"""Exercise the package checker as an isolated distribution CLI."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "专家团" / "manju-storyboard-studio"


def copy_isolated_package(destination: Path) -> Path:
    """Copy the distributable package outside the library auto-discovery tree."""
    package = destination / "isolated" / "experts" / "manju-storyboard-studio"
    package.parent.mkdir(parents=True)
    shutil.copytree(
        PACKAGE,
        package,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return package


def run_pack_check(package: Path) -> tuple[subprocess.CompletedProcess[str], dict]:
    command = [sys.executable, str(package / "scripts" / "pack_check.py"), "--json"]
    result = subprocess.run(
        command,
        cwd=package,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"pack_check did not emit JSON; rc={result.returncode}; "
            f"stdout={result.stdout!r}; stderr={result.stderr!r}"
        ) from exc
    return result, payload


class StandalonePackCheckCliTest(unittest.TestCase):
    def test_real_package_passes_standalone_cli_without_library(self):
        with tempfile.TemporaryDirectory(prefix="standalone-pack-check-") as temp:
            package = copy_isolated_package(Path(temp))
            result, payload = run_pack_check(package)

        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual(0, payload["exit_code"], payload)
        self.assertEqual([], payload["problems"], payload)
        self.assertTrue(
            any("library_not_checked" in note for note in payload["notes"]), payload
        )
        self.assertTrue(
            any("actual_installation_not_checked" in note for note in payload["notes"]),
            payload,
        )

    def test_isolated_cli_reports_missing_package_and_out_of_bounds_references(self):
        with tempfile.TemporaryDirectory(prefix="standalone-pack-check-") as temp:
            package = copy_isolated_package(Path(temp))
            skill = package / "skills" / "story-craft" / "SKILL.md"
            with skill.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(
                    "\n\n"
                    "[missing sibling](references/__missing_sibling__.md)\n"
                    "[outside package](../../../__outside_package__.md)\n"
                )
            result, payload = run_pack_check(package)

        self.assertEqual(1, result.returncode, result.stderr + result.stdout)
        self.assertEqual(1, payload["exit_code"], payload)
        problems = "\n".join(payload["problems"])
        missing = [
            reference
            for reference in (
                "__missing_sibling__.md",
                "__outside_package__.md",
            )
            if reference not in problems
        ]
        self.assertEqual([], missing, payload)
        self.assertTrue(
            any("library_not_checked" in note for note in payload["notes"]), payload
        )


if __name__ == "__main__":
    unittest.main()
