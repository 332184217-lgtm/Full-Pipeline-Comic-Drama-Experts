# -*- coding: utf-8 -*-
"""Only temporary expert trees are ever deployed by these tests."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[1] / "tools" / "sync_manju_expert.py"
SPEC = importlib.util.spec_from_file_location("sync_manju_expert", TOOL)
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class SyncManjuExpertTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="sync-manju-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.target = self.root / "target"
        self.backups = self.root / "backups"
        for tree in (self.source, self.target):
            self.put(tree, ".codebuddy-plugin/plugin.json", json.dumps({"name": SYNC.NAME, "plugin": SYNC.NAME}))
            self.put(tree, "README.md", "Read me\n")
            self.put(tree, "HANDOFF.md", "Handoff\n")
            self.put(tree, "agents/lead.md", "Team lead\n")
            self.put(tree, "skills/story/SKILL.md", "Skill\n")
        self.put(self.source, "README.md", "New source README\n")

    @staticmethod
    def put(tree, relative, text):
        path = tree / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def deploy(self, apply=False):
        return SYNC.deploy(self.source, self.target, self.backups, apply)

    def assert_status(self, code, status, apply=False, reason=None):
        actual, report = self.deploy(apply)
        self.assertEqual((actual, report["status"]), (code, status), report)
        if reason:
            self.assertIn(reason, " ".join(report["reasons"]))
        return report

    def test_default_reports_drift_without_writes_or_backup(self):
        before = SYNC.snapshot(self.target, include_ignored=True)
        report = self.assert_status(1, "DRIFT")
        self.assertEqual(report["changed"], ["README.md"])
        self.assertFalse(report["applied"])
        self.assertEqual(SYNC.snapshot(self.target, include_ignored=True), before)
        self.assertFalse(self.backups.exists())

    def test_identical_tree_matches_without_backup_even_with_apply(self):
        shutil.copy2(self.source / "README.md", self.target / "README.md")
        self.assert_status(0, "MATCH")
        self.assert_status(0, "MATCH", apply=True)
        self.assertFalse(self.backups.exists())

    def test_extras_are_preserved_and_apply_refused_before_backup(self):
        self.put(self.target, "local-only.txt", "Retain this\n")
        before = SYNC.snapshot(self.target, include_ignored=True)
        for apply in (False, True):
            with self.subTest(apply=apply):
                report = self.assert_status(1, "EXTRAS_REFUSED", apply)
                self.assertEqual(report["extras"], ["local-only.txt"])
                self.assertEqual(SYNC.snapshot(self.target, include_ignored=True), before)
                self.assertFalse(self.backups.exists())

    def test_apply_backs_up_complete_target_then_hash_verifies(self):
        self.put(self.target, "__pycache__/old.pyc", "old cache")
        self.put(self.target, "loose.pyc", "another cache")
        (self.target / "empty-folder").mkdir()
        self.put(self.source, "skills/story/references/rules.md", "New rule\n")
        before = SYNC.snapshot(self.target, include_ignored=True)
        report = self.assert_status(0, "SYNCED", apply=True)
        backup = report["backup"]
        manifest = json.loads(Path(backup["manifest"]).read_text(encoding="utf-8"))
        self.assertEqual(manifest["target_files"], before)
        self.assertEqual(SYNC.snapshot(backup["target_copy"], include_ignored=True), before)
        self.assertEqual(SYNC.digest(Path(backup["manifest"])), backup["manifest_sha256"])
        self.assertTrue((Path(backup["target_copy"]) / "empty-folder").is_dir())
        self.assertTrue((self.target / "__pycache__/old.pyc").exists())
        self.assertEqual(SYNC.snapshot(self.source), SYNC.snapshot(self.target))
        self.assertEqual(report["rollback"]["new_payload_files"], ["skills/story/references/rules.md"])
        self.assertFalse(report["rollback"]["automatic"])
        self.assertTrue(Path(backup["directory"]).is_dir())

    def test_backup_is_complete_before_first_target_write(self):
        before = SYNC.snapshot(self.target, include_ignored=True)
        original = SYNC.copy_verified
        def inspect_first(*args, **kwargs):
            manifests = list(self.backups.glob("*/manifest.json"))
            self.assertEqual(len(manifests), 1)
            meta = json.loads(manifests[0].read_text(encoding="utf-8"))
            self.assertEqual(meta["target_files"], before)
            self.assertEqual(SYNC.snapshot(manifests[0].parent / "target", True), before)
            return original(*args, **kwargs)
        with patch.object(SYNC, "copy_verified", side_effect=inspect_first):
            self.assert_status(0, "SYNCED", apply=True)

    def test_cache_payload_is_ignored_for_comparison_but_not_links(self):
        self.put(self.target, "__pycache__/extra.pyc", "ignored")
        self.put(self.source, "__pycache__/source.pyc", "also ignored")
        self.put(self.target, "loose.PYC", "ignored too")
        report = self.assert_status(1, "DRIFT")
        self.assertEqual(report["extras"], [])
        self.assertEqual(report["missing"], [])

    def test_backup_failures_leave_target_untouched(self):
        before = SYNC.snapshot(self.target, True)
        with patch.object(SYNC.shutil, "copytree", side_effect=OSError("backup disk full")):
            self.assert_status(2, "NOT_CHECKED", apply=True, reason="backup disk full")
        self.assertEqual(SYNC.snapshot(self.target, True), before)

    def test_backup_copy_corruption_is_detected_before_target_write(self):
        before = SYNC.snapshot(self.target, True)
        original = SYNC.shutil.copytree
        def corrupt(src, dst, *args, **kwargs):
            result = original(src, dst, *args, **kwargs)
            if Path(dst).name == "target":
                self.put(Path(dst), "README.md", "corrupted backup")
            return result
        with patch.object(SYNC.shutil, "copytree", side_effect=corrupt):
            self.assert_status(2, "NOT_CHECKED", apply=True, reason="BACKUP-VERIFY-FAILED")
        self.assertEqual(SYNC.snapshot(self.target, True), before)

    def test_changed_target_during_backup_is_not_overwritten(self):
        original = SYNC.backup_target
        def race(*args, **kwargs):
            result = original(*args, **kwargs)
            self.put(self.target, "README.md", "Concurrent human edit")
            return result
        with patch.object(SYNC, "backup_target", side_effect=race):
            report = self.assert_status(2, "NOT_CHECKED", apply=True, reason="TARGET-CHANGED-DURING-BACKUP")
        self.assertIn("backup", report)
        self.assertEqual((self.target / "README.md").read_text(encoding="utf-8"), "Concurrent human edit")

    def test_changed_source_during_backup_is_not_copied(self):
        before = SYNC.snapshot(self.target, True)
        original = SYNC.backup_target
        def race(*args, **kwargs):
            result = original(*args, **kwargs)
            self.put(self.source, "README.md", "Concurrent source edit")
            return result
        with patch.object(SYNC, "backup_target", side_effect=race):
            self.assert_status(2, "NOT_CHECKED", apply=True, reason="SOURCE-CHANGED-DURING-BACKUP")
        self.assertEqual(SYNC.snapshot(self.target, True), before)

    def test_corrupted_payload_copy_never_reports_success(self):
        original = SYNC.shutil.copy2
        def corrupt(src, dst, **kwargs):
            result = original(src, dst, **kwargs)
            if Path(dst).name.startswith(".manju-sync-"):
                Path(dst).write_bytes(b"corrupted")
            return result
        with patch.object(SYNC.shutil, "copy2", side_effect=corrupt):
            report = self.assert_status(2, "NOT_CHECKED", apply=True, reason="COPY-HASH-MISMATCH")
        self.assertIn("backup", report)
        self.assertEqual((self.target / "README.md").read_text(encoding="utf-8"), "Read me\n")
        self.assertEqual(list(self.target.rglob(".manju-sync-*")), [])

    def test_identity_required_on_existing_source_and_target(self):
        for tree in (self.source, self.target):
            with self.subTest(tree=tree.name):
                path = tree / SYNC.IDENTITY
                old = path.read_bytes()
                path.unlink()
                self.assert_status(2, "NOT_CHECKED", apply=True)
                path.write_bytes(old)
                self.put(tree, SYNC.IDENTITY, '{"name":"unrelated-expert"}')
                self.assert_status(2, "NOT_CHECKED", apply=True, reason="WRONG-IDENTITY")
                path.write_bytes(old)
        self.assertFalse(self.backups.exists())

    def test_empty_or_incomplete_source_cannot_write_target(self):
        for relative in ("README.md", "HANDOFF.md", "agents/lead.md", "skills/story/SKILL.md"):
            with self.subTest(relative=relative):
                path = self.source / relative
                old = path.read_bytes()
                path.write_bytes(b"")
                self.assert_status(2, "NOT_CHECKED", apply=True, reason="INCOMPLETE-SOURCE")
                path.write_bytes(old)
        self.assertFalse(self.backups.exists())

    def test_overlapping_or_identical_roots_rejected(self):
        for source, target in ((self.source, self.source), (self.source, self.source / "skills"),
                               (self.target / "skills", self.target)):
            with self.subTest(source=source, target=target):
                code, report = SYNC.deploy(source, target, self.backups, True)
                self.assertEqual((code, report["status"]), (2, "NOT_CHECKED"))
                self.assertIn("OVERLAPPING-PATHS", report["reasons"][0])

    @unittest.skipUnless(os.name == "nt", "Windows extended paths are platform-specific")
    def test_physical_alias_overlap_and_backup_roots_rejected(self):
        extended = lambda path: Path("\\\\?\\" + str(path))
        self.assertTrue(os.path.samefile(self.source, extended(self.source)))
        scenarios = (
            (self.source, extended(self.source), self.backups, "OVERLAPPING-PATHS"),
            (self.source, extended(self.source / "skills"), self.backups, "OVERLAPPING-PATHS"),
            (extended(self.source / "skills"), self.source, self.backups, "OVERLAPPING-PATHS"),
            (self.source, self.target, extended(self.source) / "never-create" / "nested", "BACKUP-INSIDE-EXPERT"),
            (self.source, self.target, extended(self.target) / "never-create" / "nested", "BACKUP-INSIDE-EXPERT"),
        )
        for source, target, backup, reason in scenarios:
            with self.subTest(source=source, target=target, backup=backup):
                # An unsafe backup must be rejected before any directory creation;
                # intercept the filesystem boundary so the red test cannot recurse.
                with patch.object(Path, "mkdir", side_effect=AssertionError("unsafe directory creation reached")):
                    code, report = SYNC.deploy(source, target, backup, True)
                self.assertEqual((code, report["status"]), (2, "NOT_CHECKED"), report)
                self.assertIn(reason, " ".join(report["reasons"]))
        self.assertFalse((self.source / "never-create").exists())
        self.assertFalse((self.target / "never-create").exists())
        self.assertFalse(self.backups.exists())

    def test_missing_target_is_not_implicitly_installed(self):
        missing = self.root / "missing-target"
        code, report = SYNC.deploy(self.source, missing, self.backups, True)
        self.assertEqual((code, report["status"]), (2, "NOT_CHECKED"))
        self.assertFalse(missing.exists())

    def test_backup_cannot_be_inside_either_expert(self):
        for backup in (self.source / "backups", self.target / "backups"):
            with self.subTest(backup=backup):
                code, report = SYNC.deploy(self.source, self.target, backup, True)
                self.assertEqual((code, report["status"]), (2, "NOT_CHECKED"))
                self.assertIn("BACKUP-INSIDE-EXPERT", report["reasons"][0])
                self.assertFalse(backup.exists())

    def symlink(self, path, target, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as exc:
            if directory and os.name == "nt":
                result = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(path), str(target)],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if result.returncode == 0:
                    return
            self.skipTest(f"OS cannot create a test symlink: {exc}")

    def test_reparse_attribute_in_target_file_or_ignored_cache_rejected(self):
        cache = self.put(self.target, "__pycache__/old.pyc", "cache")
        original = Path.lstat
        for marked in (self.target / "README.md", cache):
            with self.subTest(marked=marked):
                def reparse(path, *args, **kwargs):
                    info = original(path, *args, **kwargs)
                    if SYNC.absolute(path) == marked:
                        return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
                    return info
                with patch.object(Path, "lstat", new=reparse):
                    self.assert_status(2, "NOT_CHECKED", apply=True, reason="UNSAFE-LINK")
        self.assertFalse(self.backups.exists())

    def test_source_and_ancestor_reparse_attribute_rejected(self):
        original = Path.lstat
        for marked in (self.source / "agents", self.root):
            with self.subTest(marked=marked):
                def reparse(path, *args, **kwargs):
                    info = original(path, *args, **kwargs)
                    if SYNC.absolute(path) == marked:
                        return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
                    return info
                with patch.object(Path, "lstat", new=reparse):
                    self.assert_status(2, "NOT_CHECKED", apply=True, reason="UNSAFE-LINK")
        self.assertFalse(self.backups.exists())

    def test_target_file_symlink_rejected(self):
        outside = self.put(self.root, "outside.txt", "untouched")
        self.symlink(self.target / "link.txt", outside)
        self.assert_status(2, "NOT_CHECKED", apply=True, reason="UNSAFE-LINK")
        self.assertEqual(outside.read_text(encoding="utf-8"), "untouched")
        self.assertFalse(self.backups.exists())

    def test_target_root_symlink_rejected_before_resolving(self):
        link = self.root / "target-link"
        self.symlink(link, self.target, directory=True)
        code, report = SYNC.deploy(self.source, link, self.backups, True)
        self.assertEqual((code, report["status"]), (2, "NOT_CHECKED"))
        self.assertIn("UNSAFE-LINK", report["reasons"][0])

    def test_symlink_in_ignored_cache_or_source_is_rejected(self):
        outside = self.put(self.root, "outside.txt", "do not follow")
        (self.target / "__pycache__").mkdir()
        self.symlink(self.target / "__pycache__/link.pyc", outside)
        self.assert_status(2, "NOT_CHECKED", reason="UNSAFE-LINK")
        (self.target / "__pycache__/link.pyc").unlink()
        self.symlink(self.source / "source-link.txt", outside)
        self.assert_status(2, "NOT_CHECKED", apply=True, reason="UNSAFE-LINK")

    def test_backup_names_are_unique_and_old_backups_retained(self):
        first = self.assert_status(0, "SYNCED", apply=True)["backup"]["directory"]
        self.put(self.source, "README.md", "Newer README")
        second = self.assert_status(0, "SYNCED", apply=True)["backup"]["directory"]
        self.assertNotEqual(first, second)
        self.assertTrue(Path(first).is_dir())
        self.assertTrue(Path(second).is_dir())

    def test_cli_uses_dsh_home_experts_path_and_is_read_only(self):
        home = self.root / "dsh-home"
        expected = home / "experts" / SYNC.NAME
        expected.parent.mkdir(parents=True)
        shutil.copytree(self.target, expected)
        out = io.StringIO()
        with patch.dict(os.environ, {"DSH_HOME": str(home)}), contextlib.redirect_stdout(out):
            code = SYNC.main(["--source", str(self.source), "--backup-root", str(self.backups), "--json"])
        report = json.loads(out.getvalue())
        self.assertEqual((code, report["status"]), (1, "DRIFT"))
        self.assertEqual(report["target"], str(expected))
        self.assertFalse(report["applied"])
        self.assertFalse(self.backups.exists())


if __name__ == "__main__":
    unittest.main()
