# -*- coding: utf-8 -*-
"""Regression coverage for standalone package-local references."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
PACK_CHECK = ROOT / "专家团" / "manju-storyboard-studio" / "scripts" / "pack_check.py"
PACKAGE_BUILDER = ROOT / "tools" / "build_manju_expert.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("pack_check_under_test", PACK_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load_checker()


class PackageReferenceTest(unittest.TestCase):
    def make_package(self, base: Path) -> Path:
        pkg = base / "manju-storyboard-studio"
        (pkg / ".codebuddy-plugin").mkdir(parents=True)
        (pkg / "agents").mkdir()
        (pkg / "avatars").mkdir()
        (pkg / "skills" / "demo" / "references").mkdir(parents=True)
        recipe = {
            "schema_version": 1,
            "name": "manju-storyboard-studio",
            "skills": ["demo"],
            "root_docs": [],
            "source_paths": [".codebuddy-plugin", "agents", "avatars", "package-sources.json"],
        }
        (pkg / "package-sources.json").write_text(json.dumps(recipe), encoding="utf-8")
        plugin = {
            "name": "manju-storyboard-studio",
            "agents": ["./agents/lead.md"],
            "skills": ["./skills/demo"],
            "agentName": "lead",
            "teamInfo": {"leadAgent": "lead", "memberAgents": []},
            "members": [{"id": "lead"}],
        }
        (pkg / ".codebuddy-plugin" / "plugin.json").write_text(
            json.dumps(plugin), encoding="utf-8"
        )
        (pkg / "agents" / "lead.md").write_text(
            "---\nname: lead\n---\n", encoding="utf-8"
        )
        (pkg / "skills" / "demo" / "SKILL.md").write_text(
            "---\nname: demo\n---\n", encoding="utf-8"
        )
        for name in ("README.md", "HANDOFF.md", "LESSONS.md", "PROJECTS.md"):
            (pkg / name).write_text("package docs\n", encoding="utf-8")
        return pkg

    def test_broken_markdown_link_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "See [missing](references/not-there.md).\n", encoding="utf-8"
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertTrue(any("not-there.md" in problem for problem in problems), problems)

    def test_missing_backtick_document_target_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "Read `references/missing-guide.md` before proceeding.\n", encoding="utf-8"
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertTrue(any("missing-guide.md" in problem for problem in problems), problems)

    def test_parent_escape_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "See [outside](../../../outside.md).\n", encoding="utf-8"
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertTrue(any("escapes package" in problem for problem in problems), problems)

    def test_fenced_examples_are_not_references(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "```markdown\n[example](references/missing.md)\n"
                "`references/also-missing.md`\n```\n",
                encoding="utf-8",
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertEqual([], problems)

    def test_repository_maintenance_paths_are_not_package_references(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "仓库维护时查看 `tools/check_drift.py` 和 `docs/adr/ADR-001.md`。\n"
                "运行命令：`python tools/check_drift.py --check`。\n",
                encoding="utf-8",
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertEqual([], problems)

    def test_real_standalone_reference_resolves(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            target = pkg / "skills" / "demo" / "references" / "guide.md"
            target.write_text("guide\n", encoding="utf-8")
            (pkg / "skills" / "demo" / "SKILL.md").write_text(
                "Read [the guide](references/guide.md) and `references/guide.md`.\n",
                encoding="utf-8",
            )
            problems, _ = checker.check_package_references(pkg)
        self.assertEqual([], problems)

    def test_manifest_avatar_assets_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            plugin_path = pkg / ".codebuddy-plugin" / "plugin.json"
            plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
            plugin["avatar"] = "avatars/missing.png"
            plugin_path.write_text(json.dumps(plugin), encoding="utf-8")
            code, problems, _ = checker.check(pkg)
        self.assertEqual(1, code)
        self.assertTrue(any("avatar" in problem and "missing.png" in problem
                            for problem in problems), problems)

    def test_no_library_still_completes_standalone_check_with_explicit_scope_notes(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp))
            code, problems, notes = checker.check(pkg)
        self.assertEqual((0, []), (code, problems))
        self.assertTrue(any("library_not_checked" in note for note in notes), notes)
        self.assertTrue(any("actual_installation_not_checked" in note for note in notes), notes)

    def test_real_builder_output_runs_standalone_without_library(self):
        spec = importlib.util.spec_from_file_location("build_manju_expert_under_test", PACKAGE_BUILDER)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "detached" / "experts" / "manju-storyboard-studio"
            build_code, report = builder.build(source=ROOT, output=output, apply=True)
            self.assertEqual(0, build_code, report)
            self.assertEqual("BUILT", report["status"])
            code, problems, notes = checker.check(output)
            library_code, library_problems, library_notes = checker.check(output, ROOT)
        self.assertEqual((0, []), (code, problems))
        self.assertTrue(any("library_not_checked" in note for note in notes), notes)
        self.assertTrue(any("actual_installation_not_checked" in note for note in notes), notes)
        self.assertEqual((0, []), (library_code, library_problems))
        self.assertTrue(any("library_checked" in note for note in library_notes), library_notes)

    def test_explicit_missing_library_keeps_exit_two(self):
        with tempfile.TemporaryDirectory() as temp:
            pkg = self.make_package(Path(temp) / "pkg-root")
            missing_library = Path(temp) / "not-a-library"
            code, problems, _ = checker.check(pkg, missing_library)
        self.assertEqual(2, code)
        self.assertTrue(any("library" in problem.lower() for problem in problems), problems)


if __name__ == "__main__":
    unittest.main()
