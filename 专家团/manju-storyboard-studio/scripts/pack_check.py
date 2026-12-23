#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only expert structure, package references and optional library snapshot check; 0/1/2 exit codes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.parse

# Public compatibility constants: the package recipe is authoritative at runtime.
ROOT_DOCS = (
    "candidate-discovery", "vetting-protocol", "scoring-rubric",
    "domain-baselines", "knowledge-decay", "rejection-register",
)
SKILLS = (
    "cinematic-storyboard-prompt", "b-roll-prompt", "ai-video-preproduction",
    "combat-storyboard", "script-continuity", "story-craft",
)
RECIPE_NAME = "manju-storyboard-studio"

_MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]+>|[^\s)]+)(?:\s+[^)]*)?\)")
_REFERENCE_DEFINITION = re.compile(r"(?m)^\s{0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)")
_INLINE_CODE = re.compile(r"(?<!`)`+[^`\n]+`+(?!`)")
_INLINE_PATH = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")


def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()
            and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def local_path(pkg, value):
    if not isinstance(value, str) or not value:
        raise ValueError("empty package path")
    path = (pkg / value).resolve()
    if pkg != path and pkg not in path.parents:
        raise ValueError(f"path escapes package: {value}")
    return path


def _read_recipe(pkg):
    recipe_path = pkg / "package-sources.json"
    recipe = json.loads(recipe_path.read_text(encoding="utf-8-sig"))
    if not isinstance(recipe, dict) or recipe.get("schema_version") != 1:
        raise ValueError("invalid package-sources.json schema_version (expected 1)")
    if recipe.get("name") != RECIPE_NAME:
        raise ValueError("unexpected package recipe identity")
    for field in ("skills", "root_docs", "source_paths"):
        values = recipe.get(field)
        if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
            raise ValueError(f"invalid package-sources.json {field}")
    skills = recipe["skills"]
    if not skills or len(set(skills)) != len(skills):
        raise ValueError("package recipe skills must be non-empty and unique")
    root_docs = [name[:-3] if name.endswith(".md") else name for name in recipe["root_docs"]]
    if len(set(root_docs)) != len(root_docs):
        raise ValueError("package recipe root_docs must be unique")
    return recipe, skills, root_docs


def _without_fenced_blocks(text):
    """Blank fenced code while retaining line layout for link scanning."""
    out = []
    fence_char = None
    fence_size = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip(" \t")
        match = re.match(r"(`{3,}|~{3,})", stripped)
        if fence_char is None and match:
            fence_char, fence_size = match[1][0], len(match[1])
            newline = "\n" if line.endswith("\n") else ""
            out.append(" " * (len(line) - len(newline)) + newline)
            continue
        if fence_char is not None:
            closing = re.match(r"([`~]+)\s*$", stripped.rstrip("\r\n"))
            if closing and closing[1][0] == fence_char and len(closing[1]) >= fence_size:
                fence_char, fence_size = None, 0
            newline = "\n" if line.endswith("\n") else ""
            out.append(" " * (len(line) - len(newline)) + newline)
            continue
        out.append(line)
    return "".join(out)


def _outside_code_for_links(text):
    text = _without_fenced_blocks(text)
    return _INLINE_CODE.sub(lambda m: " " * len(m[0]), text)


def _repository_maintenance_context(text, start, end):
    """Suppress only the referenced token's own clearly external/contextual line."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end < 0:
        line_end = len(text)
    line = text[line_start:line_end]
    markers = (
        "库维护", "仓库维护", "仅库维护", "仅仓库", "维护时", "维护用途",
        "指令库", "仓库路径", "仓库工具", "本仓库", "库内权威源",
        "历史溯源", "历史文档", "不随生产技能分发", "不作为生产前置",
        "仓库专用", "维护源", "来源：", "来源:", "上游", "源自",
        "改编自", "候选", "旧稿", "项目路径", "项目目录", "示例路径",
        "人工基线", "原件", "旧项目样本", "吸收", "溯源", "判据来源",
    )
    return any(marker in line for marker in markers)


def _is_package_locator(pkg, source, value, kind):
    if kind != "backtick document path":
        return True
    normalized = value.replace("\\", "/")
    first = normalized.split("/", 1)[0]
    if first in {"skills", "agents", "avatars", ".codebuddy-plugin", "references", "scripts", "tests", "fixtures"}:
        return True
    if (pkg / "skills" / first).is_dir():
        return True
    # A backtick filename is a reference only when it can be found as a real
    # package file. Unresolved bare names are usually cited upstream artifacts.
    return any(path.exists() for path in _candidate_paths(pkg, source, normalized))


def _check_one_reference(pkg, source, raw, text, start, end, kind):
    value = raw.strip().strip("<>")
    if (_looks_external_or_example(value) or _repository_maintenance_path(value)
            or _repository_maintenance_context(text, start, end)):
        return None, None
    value = urllib.parse.unquote(value)
    value = value.split("#", 1)[0].split("?", 1)[0]
    if not value or not _is_package_locator(pkg, source, value, kind):
        return None, None
    candidates = _candidate_paths(pkg, source, value)
    inside = []
    for candidate in candidates:
        if candidate == pkg or pkg in candidate.parents:
            inside.append(candidate)
        else:
            return None, f"{source.relative_to(pkg).as_posix()}: {kind} escapes package: {raw}"
    for candidate in inside:
        if candidate.exists():
            return candidate, None
    return None, f"{source.relative_to(pkg).as_posix()}: broken package reference ({kind}): {raw}"


def _looks_external_or_example(value):
    value = value.strip()
    low = value.lower()
    if not value or value.startswith(("#", "//", "\\\\", "/", "~/", "~\\")):
        return True
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", value):
        return True
    if re.match(r"^[A-Za-z]:[/\\]", value):
        return True
    if any(char in value for char in ("*", "?", "[", "]", "{", "}", "<", ">", "$")):
        return True
    if " " in value or "\t" in value or "\n" in value:
        return True
    if low in {"...", "path/to/file.md", "<path>", "your-file.md"}:
        return True
    return False


def _repository_maintenance_path(value):
    first = value.replace("\\", "/").split("/", 1)[0].casefold()
    return first in {
        "docs", "work", "tools", "tests", "corpus", "archive", "资料", "输出", "项目",
        "漫剧", "剧本写作", "技能", "视频拆解", "_规范", ".agent", ".workbuddy",
    }


def _candidate_paths(pkg, source, target):
    """Resolve package-root, skill-local, and cross-skill document spellings."""
    target = target.replace("\\", "/")
    rel = Path(target)
    candidates = []
    first = rel.parts[0] if rel.parts else ""
    source_rel = source.relative_to(pkg)
    in_skill = len(source_rel.parts) >= 2 and source_rel.parts[0] == "skills"
    skill_root = pkg / source_rel.parts[0] / source_rel.parts[1] if in_skill else None

    if first == "skills":
        candidates.append(pkg / rel)
    elif first in {"agents", "avatars", ".codebuddy-plugin"}:
        candidates.append(pkg / rel)
    elif (pkg / "skills" / first).is_dir():
        candidates.append(pkg / "skills" / rel)
        if len(rel.parts) == 2:
            target_skill = pkg / "skills" / first
            direct_reference = target_skill / "references" / rel.parts[1]
            if direct_reference.is_file():
                candidates.append(direct_reference)
    elif in_skill:
        candidates.extend((skill_root / rel, source.parent / rel))
        if first == "references":
            suffix = Path(*rel.parts[1:])
            matches = sorted((pkg / "skills").glob(f"*/references/{suffix}"))
            if not matches and suffix.name:
                matches = sorted(path for path in (pkg / "skills").glob(f"*/references/{suffix.name}")
                                 if path.is_file())
            if len(matches) == 1:
                candidates.append(matches[0])
    elif first in {"references", "scripts", "tests", "fixtures"}:
        candidates.extend((source.parent / rel, pkg / rel))
        if first == "references":
            matches = sorted((pkg / "skills").glob(f"*/references/{Path(*rel.parts[1:])}"))
            if len(matches) == 1:
                candidates.append(matches[0])

    unique = []
    seen = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        key = str(resolved).casefold()
        if key not in seen:
            seen.add(key)
            unique.append(resolved)
    return unique


def check_package_references(pkg):
    """Check references reachable from package entrypoints and their local docs.

    The scope is README/HANDOFF, agent definitions, skill entrypoints and Markdown
    documents they explicitly route to. Historical package-root governance files
    are not recursively treated as production prerequisites.
    """
    pkg = Path(pkg).resolve()
    starts = [pkg / "README.md", pkg / "HANDOFF.md"]
    starts.extend(sorted((pkg / "agents").glob("*.md")))
    starts.extend(sorted((pkg / "skills").glob("*/SKILL.md")))
    pending = [path.resolve() for path in starts if path.is_file()]
    checked = set()
    problems = []
    seen_problems = set()

    while pending:
        source = pending.pop(0)
        if source in checked:
            continue
        if source != pkg and pkg not in source.parents:
            message = f"reference scan path escapes package: {source}"
            if message not in seen_problems:
                problems.append(message)
                seen_problems.add(message)
            continue
        checked.add(source)
        try:
            text = source.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            problems.append(f"cannot read reference source {source.relative_to(pkg)}: {exc}")
            continue
        visible = _without_fenced_blocks(text)
        link_text = _outside_code_for_links(text)
        refs = []
        for match in _MARKDOWN_LINK.finditer(link_text):
            refs.append((match[1], match.start(1), match.end(1), "markdown link"))
        for match in _REFERENCE_DEFINITION.finditer(link_text):
            refs.append((match[1], match.start(1), match.end(1), "markdown reference"))
        for match in _INLINE_PATH.finditer(visible):
            raw = match[1].strip().rstrip(".,;:")
            if Path(raw.replace("\\", "/")).suffix.lower() == ".md":
                refs.append((raw, match.start(1), match.end(1), "backtick document path"))

        for raw, start, end, kind in refs:
            resolved, problem = _check_one_reference(pkg, source, raw, text, start, end, kind)
            if problem:
                if problem not in seen_problems:
                    problems.append(problem)
                    seen_problems.add(problem)
            elif resolved is not None and resolved.is_file() and resolved.suffix.lower() == ".md":
                if resolved not in checked:
                    pending.append(resolved)

    return problems, len(checked)


def _manifest_avatar_problems(pkg, plugin):
    problems = []
    stack = [(plugin, "plugin.json")]
    while stack:
        value, location = stack.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                child_location = f"{location}.{key}"
                if key == "avatar":
                    if not isinstance(child, str) or not child:
                        problems.append(f"invalid manifest avatar reference: {child_location}")
                        continue
                    try:
                        target = local_path(pkg, child)
                    except ValueError:
                        problems.append(f"manifest avatar escapes package: {child}")
                        continue
                    if not target.is_file():
                        problems.append(f"missing manifest avatar asset: {child}")
                elif isinstance(child, (dict, list)):
                    stack.append((child, child_location))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                if isinstance(child, (dict, list)):
                    stack.append((child, f"{location}[{index}]"))
    return problems


def check(pkg, library=None):
    pkg = Path(pkg).resolve()
    if not pkg.is_dir():
        return 2, [f"package missing: {pkg}"], []
    errors, notes = [], []
    explicit_library = library is not None
    try:
        plugin = json.loads((pkg / ".codebuddy-plugin/plugin.json").read_text(encoding="utf-8-sig"))
        if plugin.get("name") != RECIPE_NAME:
            raise ValueError("unexpected expert identity")

        recipe, skills, root_docs = _read_recipe(pkg)
        for name in recipe["source_paths"]:
            target = local_path(pkg, name)
            if not target.exists():
                errors.append(f"missing package source path: {name}")

        errors.extend(_manifest_avatar_problems(pkg, plugin))

        agents = {p.stem: p for p in (pkg / "agents").glob("*.md")}
        listed = {local_path(pkg, s).stem for s in plugin.get("agents", [])}
        if not agents or set(agents) != listed:
            errors.append("agent files and plugin.agents differ or are empty")
        for name, path in agents.items():
            text = path.read_text(encoding="utf-8-sig")
            front = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
            found = re.search(r"^name:\s*(\S+)\s*$", front[1], re.M) if front else None
            if not found or found[1] != name:
                errors.append(f"invalid agent frontmatter: {name}")
        lead = plugin.get("agentName")
        team = plugin.get("teamInfo", {})
        if lead not in agents or team.get("leadAgent") != lead:
            errors.append("lead identity mismatch")
        if set(team.get("memberAgents", [])) != set(agents) - {lead}:
            errors.append("team member list mismatch")
        if {m.get("id") for m in plugin.get("members", [])} != set(agents):
            errors.append("display members mismatch")

        skill_paths = [local_path(pkg, s) for s in plugin.get("skills", [])]
        if {p.name for p in skill_paths} != set(skills) or len(skill_paths) != len(skills):
            errors.append("production skill roster differs from package-sources.json")
        for name in skills:
            path = local_path(pkg, f"skills/{name}")
            if not path.is_dir():
                errors.append(f"missing skill directory: {name}")
                continue
            skill_file = path / "SKILL.md"
            if not skill_file.is_file():
                errors.append(f"missing skill entrypoint: {name}/SKILL.md")
                continue
            text = skill_file.read_text(encoding="utf-8-sig")
            found = re.search(r"^name:\s*(\S+)\s*$", text, re.M)
            if not found or found[1] != path.name:
                errors.append(f"invalid skill identity: {path.name}")

        for name in ("README.md", "HANDOFF.md", "LESSONS.md", "PROJECTS.md"):
            if not (pkg / name).is_file():
                errors.append(f"missing {name}")
        for name in root_docs:
            if not (pkg / f"{name}.md").is_file():
                errors.append(f"missing package root document: {name}.md")

        settings = pkg / "settings.json"
        if settings.exists() and json.loads(settings.read_text(encoding="utf-8-sig")).get("agent") != lead:
            errors.append("legacy settings agent mismatch")
        ref_problems, ref_count = check_package_references(pkg)
        errors.extend(ref_problems)
        notes.append(f"structure checked; optional legacy settings never created or changed; package references checked: {ref_count} reachable Markdown files")

        if library is None:
            candidate = pkg.parent.parent
            if (candidate / "AGENTS.md").is_file() and (candidate / "tools/check_drift.py").is_file():
                library = candidate
        if library is None:
            notes.append("library_not_checked: no library supplied or auto-discovered; standalone structure and references were checked")
        else:
            lib = Path(library).resolve() / "skills"
            if not lib.is_dir():
                if explicit_library:
                    raise OSError(f"explicit library missing: {lib}")
                notes.append(f"library_not_checked: auto-discovered library unavailable: {lib}")
            else:
                for name in skills:
                    a, b = lib / name, pkg / "skills" / name
                    if not a.is_dir() or not b.is_dir():
                        raise OSError(f"skill directory missing for library comparison: {name}")
                    sa, sb = snapshot(a), snapshot(b)
                    if sa != sb:
                        errors.append(f"skill drift: {name}")
                for name in root_docs:
                    a = lib / "self-iteration/references" / (name + ".md")
                    b = pkg / (name + ".md")
                    if not a.is_file():
                        raise OSError(f"library root document missing: {a}")
                    if not b.is_file():
                        errors.append(f"root document missing from package: {name}.md")
                    elif a.read_bytes() != b.read_bytes():
                        errors.append(f"root document drift: {name}")
                notes.append("library_checked: SHA-256 snapshots compared; actual installation remains separate")
        notes.append("actual_installation_not_checked: installed host copy is a separate verification target")
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, AttributeError) as exc:
        return 2, errors + [str(exc)], notes
    return (1 if errors else 0), errors, notes


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("package", nargs="?", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    code, problems, notes = check(args.package, args.library)
    data = {"exit_code": code, "problems": problems, "notes": notes, "read_only": True}
    print(json.dumps(data, ensure_ascii=False, indent=None if args.json else 2))
    return code


if __name__ == "__main__":
    sys.exit(main())
