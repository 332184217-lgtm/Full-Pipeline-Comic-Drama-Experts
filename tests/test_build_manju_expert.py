# -*- coding: utf-8 -*-
"""Exercise the builder through build/CLI, using disposable library checkouts."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "build_manju_expert.py"
PACKAGE = Path("专家团/manju-storyboard-studio")
SPEC = importlib.util.spec_from_file_location("builder_under_test", TOOL)
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class BuildManjuExpertTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="build-manju-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "checkout"
        self.package = self.source / PACKAGE
        self.output = self.root / "standalone"
        self.recipe = json.loads((ROOT / PACKAGE / "package-sources.json").read_bytes())
        self.expected = {}
        for name in self.recipe["source_paths"]:
            if name == "package-sources.json":
                payload = json.dumps(self.recipe, ensure_ascii=False, indent=2).encode("utf-8")
                relative = name
            elif name in (".codebuddy-plugin", "agents", "avatars", "scripts"):
                relative = name + "/nested/owned.txt"
                payload = ("包维护源: " + relative + "\r\n").encode("utf-8")
            else:
                relative = name
                payload = ("# " + name + "\r\n保持原始换行\r\n").encode("utf-8")
            self.put(self.package, relative, payload)
            self.expected[relative] = payload
        for name in self.recipe["skills"]:
            for relative, payload in (("SKILL.md", ("# " + name + "\r\n").encode()),
                                      ("references/rules.bin", b"\x00\xff\r\nrule\n")):
                self.put(self.source / "skills" / name, relative, payload)
                self.expected["skills/" + name + "/" + relative] = payload
        for name in self.recipe["root_docs"]:
            payload = ("权威文档 " + name + "\r\n").encode("utf-8")
            self.put(self.source / "skills/self-iteration/references", name, payload)
            self.expected[name] = payload

    @staticmethod
    def put(root, relative, payload):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    @staticmethod
    def contents(root):
        return {p.relative_to(root).as_posix(): p.read_bytes()
                for p in root.rglob("*") if p.is_file()}

    def build(self, apply=False, output=None):
        return BUILDER.build(self.source, self.output if output is None else output, apply)

    def save_recipe(self):
        (self.package / "package-sources.json").write_text(json.dumps(self.recipe), encoding="utf-8")

    def symlink(self, target, link, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except OSError as exc:
            self.skipTest(f"symlink unavailable: {exc}")

    def test_read_only_plan_does_not_create_output(self):
        before = self.contents(self.source)
        code, report = self.build()
        self.assertEqual(code, 1, report)
        self.assertEqual(report["status"], "DRIFT")
        self.assertTrue(report["read_only"])
        self.assertEqual(report["source"], str(self.source))
        self.assertEqual(report["output"], str(self.output))
        self.assertEqual(report["file_count"], len(self.expected))
        self.assertEqual(set(report["missing"]), set(self.expected))
        self.assertEqual(report["changed"], [])
        self.assertEqual(report["extras"], [])
        self.assertFalse(self.output.exists())
        self.assertEqual(before, self.contents(self.source))

    def test_clean_skeleton_rebuilds_every_byte_to_independent_output(self):
        self.assertFalse((self.package / "skills").exists())
        self.assertFalse(any((self.package / name).exists() for name in self.recipe["root_docs"]))
        before = self.contents(self.source)
        code, report = self.build(apply=True)
        self.assertEqual((code, report["status"]), (0, "BUILT"), report)
        self.assertFalse(report["read_only"])
        self.assertEqual(self.contents(self.output), self.expected)
        self.assertEqual(self.contents(self.source), before)
        # The result remains a complete payload after the checkout is moved away.
        self.source.rename(self.root / "checkout-moved")
        self.assertEqual(self.contents(self.output), self.expected)

    def test_second_build_is_idempotent_and_matching_files_are_untouched(self):
        self.assertEqual(self.build(apply=True)[0], 0)
        for path in self.output.rglob("*"):
            if path.is_file():
                os.utime(path, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
        before = {p: p.stat().st_mtime_ns for p in self.output.rglob("*") if p.is_file()}
        for apply in (False, True):
            code, report = self.build(apply=apply)
            self.assertEqual((code, report["status"]), (0, "MATCH"), report)
            self.assertEqual(report["missing"] + report["changed"] + report["extras"], [])
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})

    def test_existing_output_updates_only_declared_missing_or_changed_files(self):
        self.assertEqual(self.build(apply=True)[0], 0)
        untouched = self.output / "HANDOFF.md"
        os.utime(untouched, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
        stamp = untouched.stat().st_mtime_ns
        (self.output / "README.md").write_bytes(b"stale")
        (self.output / "PROJECTS.md").unlink()
        code, report = self.build()
        self.assertEqual(code, 1, report)
        self.assertEqual(report["missing"], ["PROJECTS.md"])
        self.assertEqual(report["changed"], ["README.md"])
        self.assertEqual((self.output / "README.md").read_bytes(), b"stale")
        self.assertFalse((self.output / "PROJECTS.md").exists())
        self.assertEqual(self.build(apply=True)[0], 0)
        self.assertEqual(untouched.stat().st_mtime_ns, stamp)
        self.assertEqual(self.contents(self.output), self.expected)

    def test_default_output_rebuilds_in_the_source_package(self):
        code, report = BUILDER.build(self.source, apply=True)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["output"], str(self.package))
        self.assertEqual(self.contents(self.package), self.expected)

    def test_missing_authoritative_input_is_exit2_before_any_write(self):
        missing = self.source / "skills/self-iteration/references" / self.recipe["root_docs"][0]
        missing.unlink()
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertIn(str(missing), " ".join(report["errors"]))
        self.assertFalse(self.output.exists())

    def test_missing_package_owned_input_or_recipe_is_exit2(self):
        for relative in ("README.md", "package-sources.json"):
            with self.subTest(relative=relative):
                path = self.package / relative
                old = path.read_bytes()
                path.unlink()
                code, report = self.build(apply=True)
                self.assertEqual(code, 2, report)
                self.assertIn(relative, " ".join(report["errors"]))
                self.assertFalse(self.output.exists())
                path.write_bytes(old)

    def test_target_extra_refuses_all_writes_and_preserves_extra(self):
        self.put(self.output, "local-only.md", b"keep this")
        self.put(self.output, "README.md", b"retain stale until extra resolved")
        before = self.contents(self.output)
        for apply in (False, True):
            code, report = self.build(apply=apply)
            self.assertEqual((code, report["status"]), (1, "EXTRAS_REFUSED"), report)
            self.assertEqual(report["extras"], ["local-only.md"])
            self.assertEqual(self.contents(self.output), before)

    def test_caches_are_not_copied_or_counted_as_extras(self):
        self.put(self.package, "scripts/__pycache__/cached.pyc", b"cache")
        self.put(self.package, "scripts/loose.PYC", b"cache")
        self.put(self.package, "scripts/.pytest_cache/state", b"cache")
        self.put(self.output, "__pycache__/old.pyc", b"retain cache")
        code, report = self.build(apply=True)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["file_count"], len(self.expected))
        self.assertEqual(self.contents(self.output), {**self.expected, "__pycache__/old.pyc": b"retain cache"})

    def test_recipe_rejects_paths_that_escape_or_alias_their_root(self):
        for value in ("../escape", "/absolute", "C:/absolute", "scripts/../escape", "scripts\\escape",
                      "scripts/.. /escape", "scripts./nested", "NUL"):
            with self.subTest(value=value):
                self.recipe["source_paths"][-2] = value
                self.save_recipe()
                code, report = self.build(apply=True)
                self.assertEqual(code, 2, report)
                self.assertFalse(self.output.exists())

    def test_recipe_cannot_reclassify_a_snapshot_as_package_owned_source(self):
        self.recipe["source_paths"].append("skills")
        self.save_recipe()
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertIn("DERIVED-PATH", " ".join(report["errors"]))

    def test_recipe_keeps_six_skill_and_six_document_guards(self):
        for field in ("skills", "root_docs"):
            with self.subTest(field=field):
                saved = self.recipe[field]
                self.recipe[field] = saved[:-1]
                self.save_recipe()
                code, report = self.build(apply=True)
                self.assertEqual(code, 2, report)
                self.assertIn("six entries", " ".join(report["errors"]))
                self.recipe[field] = saved

    def test_recipe_is_the_authority_for_skill_and_document_names(self):
        old_skill = self.recipe["skills"][0]
        (self.source / "skills" / old_skill).rename(self.source / "skills/replacement-skill")
        self.recipe["skills"][0] = "replacement-skill"
        old_doc = self.recipe["root_docs"][0]
        reference = self.source / "skills/self-iteration/references"
        (reference / old_doc).rename(reference / "replacement.md")
        self.recipe["root_docs"][0] = "replacement.md"
        self.save_recipe()
        code, report = self.build(apply=True)
        self.assertEqual(code, 0, report)
        self.assertTrue((self.output / "skills/replacement-skill/SKILL.md").is_file())
        self.assertTrue((self.output / "replacement.md").is_file())
        self.assertFalse((self.output / "skills" / old_skill).exists())
        self.assertFalse((self.output / old_doc).exists())

    def test_output_cannot_overlap_a_source_input(self):
        for output in (self.source, self.package / "nested", self.source / "skills/overwrite"):
            with self.subTest(output=output):
                before = self.contents(self.source)
                code, report = self.build(apply=True, output=output)
                self.assertEqual(code, 2, report)
                self.assertEqual(self.contents(self.source), before)

    def test_source_symlink_is_rejected_without_following(self):
        outside = self.put(self.root, "outside.txt", b"outside")
        self.symlink(outside, self.package / "scripts/linked.txt")
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertIn("UNSAFE-LINK", " ".join(report["errors"]))
        self.assertFalse(self.output.exists())
        self.assertEqual(outside.read_bytes(), b"outside")

    def test_symlink_inside_ignored_cache_is_still_rejected(self):
        outside = self.put(self.root, "outside.txt", b"outside")
        (self.package / "scripts/__pycache__").mkdir()
        self.symlink(outside, self.package / "scripts/__pycache__/linked.pyc")
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertFalse(self.output.exists())

    def test_target_symlink_or_linked_parent_is_never_overwritten(self):
        outside = self.put(self.root, "outside.txt", b"outside")
        self.output.mkdir()
        self.symlink(outside, self.output / "README.md")
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertEqual(outside.read_bytes(), b"outside")
        self.assertTrue((self.output / "README.md").is_symlink())
        linked = self.root / "linked-parent"
        self.symlink(self.output, linked, directory=True)
        code, report = self.build(apply=True, output=linked / "new-output")
        self.assertEqual(code, 2, report)
        self.assertFalse((self.output / "new-output").exists())

    @unittest.skipUnless(os.name == "nt", "Windows junction case")
    def test_windows_source_target_and_ancestor_junctions_are_rejected(self):
        outside = self.root / "outside-dir"
        outside.mkdir()
        cases = ((self.package / "scripts/junction", self.output),
                 (self.output, self.output),
                 (self.root / "linked-parent", self.root / "linked-parent/new-output"))
        for link, output in cases:
            with self.subTest(link=link):
                result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                                        capture_output=True)
                if result.returncode:
                    self.skipTest("junction unavailable: " + result.stderr.decode(errors="replace"))
                try:
                    code, report = self.build(apply=True, output=output)
                    self.assertEqual(code, 2, report)
                    self.assertIn("UNSAFE-LINK", " ".join(report["errors"]))
                    self.assertEqual(list(outside.iterdir()), [])
                finally:
                    os.rmdir(link)
        self.assertFalse(self.output.exists())

    def test_output_file_directory_conflict_is_rejected_before_any_copy(self):
        (self.output / "README.md").mkdir(parents=True)
        code, report = self.build(apply=True)
        self.assertEqual(code, 2, report)
        self.assertIn("OUTPUT-FILE-CONFLICT", " ".join(report["errors"]))
        self.assertEqual(self.contents(self.output), {})

    def test_cli_reports_json_and_real_three_state_exit_codes(self):
        command = [sys.executable, str(TOOL), "--source", str(self.source),
                   "--output", str(self.output), "--json"]
        for extra, expected in (([], 1), (["--apply"], 0), ([], 0)):
            result = subprocess.run(command + extra, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(report["read_only"], "--apply" not in extra)
        (self.package / "README.md").unlink()
        result = subprocess.run(command, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
        self.assertIn("README.md", " ".join(json.loads(result.stdout)["errors"]))


class DriftRecipeTest(unittest.TestCase):
    def test_import_is_quiet_and_legacy_constants_read_the_shared_recipe(self):
        path = ROOT / "tools/check_drift.py"
        spec = importlib.util.spec_from_file_location("drift_recipe_under_test", path)
        module = importlib.util.module_from_spec(spec)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            spec.loader.exec_module(module)
        self.assertEqual(output.getvalue(), "")
        recipe = json.loads((ROOT / PACKAGE / "package-sources.json").read_bytes())
        self.assertEqual(module.SKILLS, recipe["skills"])
        self.assertEqual(module.ROOT_DOCS, recipe["root_docs"])
        self.assertEqual(len(module.SKILLS), 6)
        self.assertEqual(len(module.ROOT_DOCS), 6)

    def test_missing_recipe_is_exit2_with_clear_message_and_no_false_ok(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("check_drift.py", "build_manju_expert.py", "_console.py"):
                target = root / "tools" / name
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(ROOT / "tools" / name, target)
            result = subprocess.run([sys.executable, str(root / "tools/check_drift.py")],
                                    capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
            self.assertIn("没查成", result.stdout)
            self.assertIn("package-sources.json", result.stdout)
            self.assertNotIn("drift=0", result.stdout)


if __name__ == "__main__":
    unittest.main()
