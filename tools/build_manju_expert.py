#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the manju expert from its recipe; compare only unless --apply is given.

Package-owned files stay at their declared relative paths. Skill and root-document
snapshots are copied byte for byte from the library. No deployment or deletion.
Exit codes: 0 match/built, 1 drift or target-only files, 2 invalid/missing input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "manju-storyboard-studio"
PACKAGE = Path("专家团") / NAME
RECIPE = "package-sources.json"
_CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache"}


class Invalid(ValueError):
    """The requested build cannot be checked safely."""


def _need(condition, message):
    if not condition:
        raise Invalid(message)


def _absolute(path):
    return Path(os.path.abspath(Path(path).expanduser()))


def _safe_path(path):
    """Do not resolve/follow links, including Windows junctions and ancestors."""
    path = _absolute(path)
    for part in (path, *path.parents):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        _need(not stat.S_ISLNK(info.st_mode)
              and not getattr(info, "st_file_attributes", 0) & 0x400,
              f"UNSAFE-LINK {part}")
    return path


def _inside(path, parent):
    if path == parent or parent in path.parents:
        return True
    for ancestor in (path, *path.parents):
        try:
            if os.path.samefile(ancestor, parent):
                return True
        except FileNotFoundError:
            continue
    return False


def _relative(value):
    _need(isinstance(value, str) and value and "\\" not in value and ":" not in value,
          f"INVALID-RELATIVE-PATH {value!r}")
    path = PurePosixPath(value)
    _need(not path.is_absolute() and all(p not in ("", ".", "..") for p in value.split("/")),
          f"INVALID-RELATIVE-PATH {value!r}")
    # Windows trims trailing dots/spaces and treats device names specially.
    devices = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
               *(f"LPT{i}" for i in range(1, 10))}
    _need(all(part == part.rstrip(" .") and not any(c in '<>:"|?*' or ord(c) < 32 for c in part)
              and part.split(".", 1)[0].upper() not in devices for part in path.parts),
          f"INVALID-RELATIVE-PATH {value!r}")
    return path


def load_recipe(path):
    """Read the shared six-skill/six-document recipe without output or writes."""
    path = _safe_path(path)
    _need(path.is_file(), f"MISSING-INPUT {path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    _need(isinstance(data, dict) and type(data.get("schema_version")) is int
          and data["schema_version"] == 1 and data.get("name") == NAME,
          f"INVALID-RECIPE {path}: expected schema_version=1 and name={NAME}")
    for key in ("skills", "root_docs", "source_paths"):
        names = data.get(key)
        _need(isinstance(names, list) and names, f"INVALID-RECIPE {key}: nonempty list required")
        for name in names:
            relative = _relative(name)
            if key != "source_paths":
                _need(len(relative.parts) == 1, f"INVALID-RECIPE {key}: {name}")
            if key == "root_docs":
                _need(name.endswith(".md"), f"INVALID-RECIPE root_docs: {name}")
        _need(len({n.casefold() for n in names}) == len(names), f"DUPLICATE-RECIPE {key}")
        if key != "source_paths":
            _need(len(names) == 6, f"INVALID-RECIPE {key}: six entries required")
    _need(RECIPE in data["source_paths"], "INVALID-RECIPE source_paths: recipe must ship with package")
    derived = {"skills", *(n.casefold() for n in data["root_docs"])}
    for name in data["source_paths"]:
        _need(_relative(name).parts[0].casefold() not in derived,
              f"DERIVED-PATH-IN-SOURCES {name}")
    return data


def _ignored(relative):
    return any(part.casefold() in _CACHE_DIRS for part in relative.parts) or relative.suffix.lower() == ".pyc"


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _files(path):
    """Enumerate actual files, inspecting ignored subtrees for unsafe links too."""
    path = _safe_path(path)
    _need(path.exists(), f"MISSING-INPUT {path}")
    found = []

    def walk(current):
        current = _safe_path(current)
        mode = current.lstat().st_mode
        if stat.S_ISREG(mode):
            found.append(current)
        elif stat.S_ISDIR(mode):
            for child in sorted(current.iterdir()):
                walk(child)
        else:
            raise Invalid(f"NOT-REGULAR-FILE {current}")

    walk(path)
    return found


def _inputs(repository, package, recipe):
    inputs = {}
    folded = set()

    def add(path, relative):
        key = relative.as_posix()
        if _ignored(relative):
            return
        _need(key.casefold() not in folded, f"DUPLICATE-OUTPUT {key}")
        folded.add(key.casefold())
        inputs[key] = (path, _digest(path))

    for name in recipe["source_paths"]:
        source = package / name
        for path in _files(source):
            add(path, path.relative_to(package))
    for name in recipe["skills"]:
        source = repository / "skills" / name
        _safe_path(source)
        _need(source.is_dir(), f"MISSING-INPUT skill directory {source}")
        _need(_safe_path(source / "SKILL.md").is_file(), f"MISSING-INPUT {source / 'SKILL.md'}")
        for path in _files(source):
            add(path, Path("skills") / name / path.relative_to(source))
    for name in recipe["root_docs"]:
        source = _safe_path(repository / "skills" / "self-iteration" / "references" / name)
        _need(source.is_file(), f"MISSING-INPUT {source}")
        add(source, Path(name))
    return dict(sorted(inputs.items()))


def _snapshot(output):
    if not output.exists():
        return {}
    _need(output.is_dir(), f"NOT-DIRECTORY {output}")
    return {path.relative_to(output).as_posix(): _digest(path)
            for path in _files(output) if not _ignored(path.relative_to(output))}


def _copy(source, destination, expected, previous):
    source, destination = _safe_path(source), _safe_path(destination)
    _need(source.is_file() and _digest(source) == expected, f"SOURCE-CHANGED {source}")

    def unchanged():
        _safe_path(destination)
        if previous is None:
            _need(not destination.exists(), f"TARGET-CHANGED {destination}")
        else:
            _need(destination.is_file() and _digest(destination) == previous,
                  f"TARGET-CHANGED {destination}")

    unchanged()
    destination.parent.mkdir(parents=True, exist_ok=True)
    _safe_path(destination.parent)
    with tempfile.NamedTemporaryFile(prefix=".manju-build-", dir=destination.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        shutil.copyfile(source, temporary, follow_symlinks=False)
        _safe_path(temporary)
        _need(_digest(temporary) == expected, f"COPY-HASH-MISMATCH {source}")
        unchanged()
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            _safe_path(temporary).unlink()


def build(source=ROOT, output=None, apply=False):
    """Return (exit_code, JSON report); source is a library checkout, not a snapshot.

    An existing output may contain caches, but any other undeclared file refuses
    the whole write. Matching files are untouched. An absent output is created
    only by apply=True, after every source and destination has been checked.
    """
    repository = _absolute(source)
    package = repository / PACKAGE
    output = _absolute(output) if output is not None else package
    report = {"source": str(repository), "output": str(output), "file_count": 0,
              "missing": [], "changed": [], "extras": [], "read_only": not apply,
              "status": "NOT_CHECKED", "errors": []}
    try:
        _safe_path(repository)
        _safe_path(package)
        _safe_path(output)
        if output != package:
            _need(not _inside(output, package) and not _inside(package, output)
                  and not _inside(output, repository / "skills")
                  and not _inside(repository / "skills", output), "OVERLAPPING-PATHS")
        recipe = load_recipe(package / RECIPE)
        inputs = _inputs(repository, package, recipe)
        expected = {name: value[1] for name, value in inputs.items()}
        for name in expected:
            destination = _safe_path(output / name)
            _need(not destination.exists() or destination.is_file(),
                  f"OUTPUT-FILE-CONFLICT {destination}")
        existing = _snapshot(output)
        report.update(file_count=len(inputs),
                      missing=sorted(expected.keys() - existing.keys()),
                      changed=sorted(name for name in expected.keys() & existing.keys()
                                     if expected[name] != existing[name]),
                      extras=sorted(existing.keys() - expected.keys()))
        if report["extras"]:
            report["status"] = "EXTRAS_REFUSED"
            return 1, report
        if not report["missing"] and not report["changed"]:
            report["status"] = "MATCH"
            return 0, report
        if not apply:
            report["status"] = "DRIFT"
            return 1, report
        # Recheck before the first mutation, then guard each replacement as well.
        _need(_snapshot(_safe_path(output)) == existing, "TARGET-CHANGED")
        for name in report["missing"] + report["changed"]:
            path, expected_hash = inputs[name]
            _copy(path, output / name, expected_hash, existing.get(name))
        _need(_snapshot(_safe_path(output)) == expected, "FINAL-VERIFY-FAILED")
        _need(_inputs(repository, package, recipe) == inputs, "SOURCE-CHANGED-DURING-BUILD")
        report["status"] = "BUILT"
        return 0, report
    except (OSError, ValueError, TypeError, shutil.Error) as exc:
        report["errors"] = [str(exc)]
        return 2, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT), help="library checkout (default: this repository)")
    parser.add_argument("--output", help="package output directory (default: source expert package)")
    parser.add_argument("--apply", action="store_true", help="copy declared missing/changed files")
    parser.add_argument("--json", action="store_true", help="emit compact JSON")
    args = parser.parse_args(argv)
    code, report = build(args.source, args.output, args.apply)
    print(json.dumps(report, ensure_ascii=False, indent=None if args.json else 2))
    return code


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _console import force_utf8_stdout
    force_utf8_stdout()
    sys.exit(main())
