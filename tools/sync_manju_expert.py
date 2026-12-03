#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare the repository expert with the actual DSH expert, read-only by default.

--apply requires valid existing identities and no target-only payload files. It
backs up the complete target (including ignored caches), verifies every backup
hash, then copies changed/missing source payload files and verifies the result.
No runtime configuration, network, deletion of target extras, or auto-rollback.
A verified disk copy does not prove that a running agent reloaded those files.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout

force_utf8_stdout()
ROOT = Path(__file__).resolve().parent.parent
NAME = "manju-storyboard-studio"
IDENTITY = Path(".codebuddy-plugin/plugin.json")


class Invalid(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Invalid(message)


def absolute(path):
    return Path(os.path.abspath(Path(path).expanduser()))


def inside(path, parent):
    """Check physical ancestry too: Windows aliases need not share path spelling."""
    path, parent = absolute(path), absolute(parent)
    if path == parent or parent in path.parents:
        return True
    for ancestor in (path, *path.parents):
        try:
            if os.path.samefile(ancestor, parent):
                return True
        except FileNotFoundError:
            # A proposed backup may not exist yet; its existing ancestors still
            # identify a physical source/target directory through an alias.
            continue
    return False


def safe_path(path):
    """Reject symlinks, junctions and other Windows reparse points, including ancestors."""
    path = absolute(path)
    for part in (path, *path.parents):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        need(not stat.S_ISLNK(info.st_mode)
             and not getattr(info, "st_file_attributes", 0) & 0x400,
             f"UNSAFE-LINK {part}")
    return path


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def ignored(relative):
    return "__pycache__" in relative.parts or relative.suffix.lower() == ".pyc"


def snapshot(directory, include_ignored=False):
    """Hash all regular files; even ignored subtrees must contain no links/devices."""
    directory = safe_path(directory)
    need(directory.is_dir(), f"NOT-DIRECTORY {directory}")
    files = {}
    def fail(error):
        raise error
    for current, dirs, names in os.walk(directory, followlinks=False, onerror=fail):
        base = Path(current)
        for name in dirs:
            safe_path(base / name)
        for name in names:
            path = safe_path(base / name)
            need(stat.S_ISREG(path.lstat().st_mode), f"NOT-REGULAR-FILE {path}")
            rel = path.relative_to(directory)
            if include_ignored or not ignored(rel):
                files[rel.as_posix()] = digest(path)
    return dict(sorted(files.items()))


def identity(directory):
    path = safe_path(directory / IDENTITY)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    need(isinstance(data, dict) and data.get("name") == NAME,
         f"WRONG-IDENTITY {path}")
    need(data.get("plugin", NAME) == NAME, f"WRONG-PLUGIN {path}")
    return data


def source_structure(source):
    for rel in ("README.md", "HANDOFF.md"):
        path = source / rel
        need(path.is_file() and path.stat().st_size > 0, f"INCOMPLETE-SOURCE {rel}")
    need((source / "agents").is_dir() and any(
        p.is_file() and p.stat().st_size > 0 for p in (source / "agents").glob("*.md")),
        "INCOMPLETE-SOURCE agents/*.md")
    need((source / "skills").is_dir() and any(
        p.is_file() and p.stat().st_size > 0 for p in (source / "skills").glob("*/SKILL.md")),
        "INCOMPLETE-SOURCE skills/*/SKILL.md")


def validate_pair(source, target):
    source, target = safe_path(source), safe_path(target)
    need(source.is_dir() and target.is_dir(), "SOURCE-AND-TARGET-MUST-ALREADY-EXIST")
    need(not inside(source, target) and not inside(target, source), "OVERLAPPING-PATHS")
    # The full walk rejects links before structure/identity traversal can follow them.
    snapshot(source)
    snapshot(target)
    identity(source)
    identity(target)
    source_structure(source)
    return source, target


def compare(source_files, target_files):
    shared = source_files.keys() & target_files.keys()
    return {"missing": sorted(source_files.keys() - target_files.keys()),
            "changed": sorted(p for p in shared if source_files[p] != target_files[p]),
            "extras": sorted(target_files.keys() - source_files.keys()),
            "same": sum(source_files[p] == target_files[p] for p in shared)}


def unique_backup(root, source, target):
    root = safe_path(root)
    need(not inside(root, source) and not inside(root, target), "BACKUP-INSIDE-EXPERT")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    dest = root / f"{NAME}-{stamp}-{uuid.uuid4().hex[:10]}"
    safe_path(dest)
    need(not dest.exists(), f"BACKUP-ALREADY-EXISTS {dest}")
    dest.mkdir(parents=True)
    return dest


def backup_target(source, target, backup_root, before, source_files):
    backup = unique_backup(backup_root, source, target)
    saved = backup / "target"
    # Preserve any raced-in link as a link so verification rejects it, never follows it.
    shutil.copytree(target, saved, symlinks=True, copy_function=shutil.copy2)
    need(snapshot(saved, include_ignored=True) == before, "BACKUP-VERIFY-FAILED")
    manifest = {"schema": 1, "expert": NAME, "source": str(source), "target": str(target),
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "target_files": before, "source_payload_files": source_files}
    path = backup / "manifest.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    return {"directory": str(backup), "target_copy": str(saved),
            "manifest": str(path), "manifest_sha256": digest(path), "file_count": len(before)}


def copy_verified(source, target, relative, expected, previous):
    src, dest = safe_path(source / relative), safe_path(target / relative)
    need(src.is_file() and digest(src) == expected, f"SOURCE-CHANGED {relative}")
    if previous is None:
        need(not dest.exists(), f"TARGET-CHANGED {relative}")
    else:
        need(dest.is_file() and digest(dest) == previous, f"TARGET-CHANGED {relative}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    safe_path(dest.parent)
    # Atomic replacement avoids publishing a half-written file; backup precedes this.
    with tempfile.NamedTemporaryFile(prefix=".manju-sync-", dir=dest.parent, delete=False) as f:
        temporary = Path(f.name)
    try:
        shutil.copy2(src, temporary)
        need(digest(temporary) == expected, f"COPY-HASH-MISMATCH {relative}")
        safe_path(dest)
        if previous is None:
            need(not dest.exists(), f"TARGET-CHANGED {relative}")
        else:
            need(dest.is_file() and digest(dest) == previous, f"TARGET-CHANGED {relative}")
        os.replace(temporary, dest)
        need(digest(dest) == expected, f"VERIFY-FAILED {relative}")
    finally:
        if temporary.exists():
            safe_path(temporary).unlink()


def deploy(source, target, backup_root=None, apply=False):
    report = {"status": "NOT_CHECKED", "applied": False, "reasons": [],
              "limitations": "Disk hashes only; running-agent reload is not verified."}
    try:
        source, target = validate_pair(source, target)
        report.update(source=str(source), target=str(target))
        source_files = snapshot(source)
        target_files = snapshot(target)
        delta = compare(source_files, target_files)
        report.update(delta, source_file_count=len(source_files), target_file_count=len(target_files))
        if delta["extras"]:
            report.update(status="EXTRAS_REFUSED", reasons=["Target-only payload files require explicit disposition."])
            return 1, report
        if not delta["missing"] and not delta["changed"]:
            report["status"] = "MATCH"
            return 0, report
        if not apply:
            report["status"] = "DRIFT"
            return 1, report
        full_before = snapshot(target, include_ignored=True)
        report["backup"] = backup_target(source, target, backup_root or ROOT / "work/_deploy-backups",
                                         full_before, source_files)
        report["rollback"] = {"automatic": False, "new_payload_files": delta["missing"],
            "instruction": "Verify the backup manifest hash and target_copy hashes first. Restore the saved "
            "target manually; review new_payload_files separately before removing additions. Do not overwrite "
            "later edits blindly. The backup is retained permanently until an explicit cleanup decision."}
        validate_pair(source, target)
        need(snapshot(source) == source_files, "SOURCE-CHANGED-DURING-BACKUP")
        need(snapshot(target, include_ignored=True) == full_before, "TARGET-CHANGED-DURING-BACKUP")
        for rel in sorted(delta["missing"] + delta["changed"]):
            copy_verified(source, target, rel, source_files[rel], target_files.get(rel))
        need(snapshot(source) == source_files, "SOURCE-CHANGED-DURING-DEPLOY")
        actual = snapshot(target)
        need(actual == source_files, "FINAL-VERIFY-FAILED")
        identity(target)
        report.update(status="SYNCED", applied=True, verified_files=len(actual))
        return 0, report
    except (Invalid, OSError, ValueError, TypeError, shutil.Error) as exc:
        report.update(status="NOT_CHECKED", reasons=[str(exc)])
        if "backup" in report:
            report["reasons"].append("Backup retained; the target may be partially updated. Review before retrying.")
        return 2, report


def main(argv=None):
    home = Path(os.environ.get("DSH_HOME") or Path.home() / ".dsh").expanduser()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default=str(ROOT / "专家团" / NAME))
    ap.add_argument("--target", default=str(home / "experts" / NAME))
    ap.add_argument("--backup-root", default=str(ROOT / "work/_deploy-backups"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    code, report = deploy(ROOT / args.source, ROOT / args.target, ROOT / args.backup_root, args.apply)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(report["status"])
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
