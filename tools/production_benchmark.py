#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only frozen production benchmark; paths resolve from the repository root.

--suite PATH [--baseline PATH --candidate PATH] [--json]
Suite-only CASEBOOK_OK validates fixtures, never quality. Paired comparisons are
conservative local Pareto checks, not causal or population claims. Every frozen
check is hard. Failed attempts need hashed error records and count as failures;
null checks on failed attempts are not unobserved successful outputs. Unknown
cost/corrections or null checks on ok attempts prevent IMPROVED_LOCAL.
Successful attempts require local video measured by ffprobe, a frozen case duration
limit and an in-bounds usable_range matching usable_seconds. Text replay casebooks
can be integrity-checked but are not generated-media comparisons.
Manifests cannot prove that omitted attempts/history do not exist, that a held-out
case stayed unseen, or that human judgments and declared costs are truthful.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout

force_utf8_stdout()
ROOT = Path(__file__).resolve().parent.parent
LIMIT = "Local measured media and declared review only; no generalization or hidden-history verification."


class Invalid(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Invalid(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"DUPLICATE-KEY {key}")
        result[key] = value
    return result


def nonfinite(value):
    raise Invalid(f"NONFINITE {value}")


def resolve(root, path):
    need(text(path), "EMPTY-PATH")
    return (root / path).resolve()


def load(root, path):
    raw = resolve(root, path).read_bytes()
    need(bool(raw), f"EMPTY-FILE {path}")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=nonfinite)
    need(isinstance(data, dict), f"NOT-OBJECT {path}")
    return data, hashlib.sha256(raw).hexdigest()


def verified_file(root, ref):
    need(isinstance(ref, dict), "FILE-REF-REQUIRED")
    sha = ref.get("sha256")
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{64}", sha), "BAD-SHA256")
    path = resolve(root, ref.get("path"))
    raw = path.read_bytes()
    need(bool(raw), f"EMPTY-FILE {path}")
    actual = hashlib.sha256(raw).hexdigest()
    need(actual == sha.lower(), f"HASH-MISMATCH {path}")
    return actual


def probe_media_duration(path):
    """Measure local video, never infer duration from a manifest or filename."""
    executable = shutil.which("ffprobe")
    need(executable is not None, "FFPROBE-UNAVAILABLE (media comparison not performed)")
    try:
        proc = subprocess.run(
            [executable, "-v", "error", "-protocol_whitelist", "file", "-show_entries",
             "format=duration:stream=codec_type,duration", "-of", "json", str(path)],
            capture_output=True, encoding="utf-8", errors="strict", timeout=15)
        need(proc.returncode == 0, f"MEDIA-PROBE-FAILED {path.name}")
        data = json.loads(proc.stdout)
        videos = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
        need(bool(videos), f"NO-VIDEO-STREAM {path.name}")
        durations = []
        for value in [data.get("format", {}).get("duration")] + [s.get("duration") for s in videos]:
            if value not in (None, "N/A"):
                seconds = float(value)
                if number(seconds) and seconds > 0:
                    durations.append(seconds)
        need(bool(durations), f"NO-MEASURED-DURATION {path.name}")
        return min(durations)
    except subprocess.TimeoutExpired as exc:
        raise Invalid(f"MEDIA-PROBE-TIMEOUT {path.name}") from exc


def casebook(root, suite):
    need(text(suite.get("suite_id")), "EMPTY-SUITE-ID")
    cases = suite.get("cases")
    need(isinstance(cases, list) and bool(cases), "EMPTY-CASES")
    frozen, input_hashes = {}, set()
    for case in cases:
        need(isinstance(case, dict) and text(case.get("id")), "EMPTY-CASE-ID")
        cid = case["id"]
        need(cid not in frozen, f"DUPLICATE-CASE {cid}")
        need(case.get("split") in ("regression", "holdout"), f"BAD-SPLIT {cid}")
        checks, inputs = case.get("checks"), case.get("input_files")
        need(isinstance(checks, list) and bool(checks) and all(map(text, checks)),
             f"EMPTY-CHECKS {cid}")
        need(len(set(checks)) == len(checks), f"DUPLICATE-CHECK {cid}")
        need(isinstance(inputs, list) and bool(inputs), f"EMPTY-INPUTS {cid}")
        for ref in inputs:
            input_hashes.add(verified_file(root, ref))
        if "oracle" in case:
            input_hashes.add(verified_file(root, {"path": case["oracle"], "sha256": case.get("oracle_sha256")}))
        frozen[cid] = case
    return frozen, input_hashes


def inspect_run(root, run, suite, suite_hash, frozen, input_hashes):
    need(run.get("suite_id") == suite["suite_id"], "SUITE-ID-MISMATCH")
    need(run.get("suite_sha256") == suite_hash, "SUITE-HASH-MISMATCH")
    need(text(run.get("revision")), "EMPTY-REVISION")
    env = run.get("environment")
    need(isinstance(env, dict) and all(text(env.get(k)) for k in ("provider", "model", "mode"))
         and isinstance(env.get("settings"), dict), "INCOMPLETE-ENVIRONMENT")
    budget = env["settings"].get("attempt_budget_per_case")
    need(type(budget) is int and budget > 0, "ATTEMPT-BUDGET-REQUIRED")
    need(text(env["settings"].get("currency")), "COST-CURRENCY-REQUIRED")
    rows = run.get("cases")
    need(isinstance(rows, list), "MISSING-RUN-CASES")
    indexed = {}
    for row in rows:
        need(isinstance(row, dict) and text(row.get("id")), "EMPTY-RUN-CASE-ID")
        cid = row["id"]
        need(cid not in indexed, f"DUPLICATE-RUN-CASE {cid}")
        indexed[cid] = row
    need(set(indexed) == set(frozen), "CASE-SET-MISMATCH (missing or extra case)")
    results, missing, ok_hashes = {}, [], set()
    for cid, spec in frozen.items():
        row, checks = indexed[cid], set(spec["checks"])
        attempts, corrections = row.get("attempts"), row.get("user_corrections")
        need("user_corrections" in row, f"MISSING-CORRECTIONS {cid}")
        need(corrections is None or type(corrections) is int and corrections >= 0,
             f"BAD-CORRECTIONS {cid}")
        need(isinstance(attempts, list) and bool(attempts), f"NO-OBSERVATIONS {cid}")
        need(len(attempts) <= budget, f"ATTEMPT-BUDGET-EXCEEDED {cid}")
        max_seconds = spec.get("max_usable_seconds")
        need(number(max_seconds) and max_seconds > 0, f"CASE-DURATION-LIMIT-REQUIRED {cid}")
        if corrections is None:
            missing.append(f"UNKNOWN-CORRECTIONS {cid}")
        observations, costs = [], []
        for i, attempt in enumerate(attempts):
            label = f"{cid}/{i + 1}"
            need(isinstance(attempt, dict), f"BAD-ATTEMPT {label}")
            status, seconds, observed = (attempt.get(k) for k in ("status", "usable_seconds", "checks"))
            need(status in ("ok", "failed"), f"BAD-STATUS {label}")
            need(number(seconds), f"BAD-SECONDS {label}")
            need(status != "failed" or seconds == 0, f"FAILED-HAS-SECONDS {label}")
            need(isinstance(observed, dict) and set(observed) == checks,
                 f"CHECK-SET-MISMATCH {label}")
            need(all(v is None or type(v) is bool for v in observed.values()), f"BAD-CHECK {label}")
            need(text(attempt.get("evidence")), f"NO-EVIDENCE {label}")
            sha = verified_file(root, attempt.get("artifact"))
            need(sha not in input_hashes, f"INPUT-REUSED-AS-ARTIFACT {label}")
            if status == "ok":
                path = resolve(root, attempt["artifact"]["path"])
                need(path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"),
                     f"VIDEO-ARTIFACT-REQUIRED {label}")
                interval = attempt.get("usable_range")
                need(isinstance(interval, list) and len(interval) == 2
                     and all(number(v) for v in interval) and interval[1] >= interval[0],
                     f"USABLE-RANGE-REQUIRED {label}")
                need(abs(interval[1] - interval[0] - seconds) <= 1e-6,
                     f"USABLE-RANGE-MISMATCH {label}")
                measured = probe_media_duration(path)
                need(seconds <= max_seconds + 1e-6, f"FROZEN-DURATION-LIMIT-EXCEEDED {label}")
                need(interval[1] <= measured + 1e-6, f"MEDIA-DURATION-EXCEEDED {label}")
                need(sha not in ok_hashes, f"REUSED-OK-ARTIFACT {label}")
                ok_hashes.add(sha)
                if None in observed.values():
                    missing.append(f"UNOBSERVED-CHECK {label}")
            need("cost" in attempt and (attempt["cost"] is None or number(attempt["cost"])),
                 f"BAD-OR-MISSING-COST {label}")
            costs.append(attempt["cost"])
            if attempt["cost"] is None:
                missing.append(f"UNKNOWN-COST {label}")
            passed = {k: status == "ok" and v is True for k, v in observed.items()}
            good = all(passed.values())
            observations.append({"checks": passed, "seconds": seconds if good else 0,
                                 "good": good, "status": status, "attempt": i + 1})
        usable = [a for a in observations if a["good"]]
        selected = max(usable, key=lambda a: a["seconds"]) if usable else observations[-1]
        first = observations[0]
        total_cost = sum(costs) if all(v is not None for v in costs) else None
        effective = selected["seconds"]
        results[cid] = {"split": spec["split"], "attempts": len(attempts),
                        "failed_attempts": sum(a["status"] == "failed" for a in observations),
                        "selected_attempt": selected["attempt"], "checks": selected["checks"],
                        "first_checks": first["checks"],
                        "first_pass": first["good"] and first["seconds"] > 0,
                        "effective_seconds": effective, "total_cost": total_cost,
                        "known_cost": sum(v for v in costs if v is not None),
                        "unknown_cost_attempts": sum(v is None for v in costs),
                        "cost_per_usable_second": total_cost / effective
                        if total_cost is not None and effective > 0 else None,
                        "user_corrections": corrections}
    return results, missing, ok_hashes


def metrics(cases):
    rows = list(cases.values())
    effective = sum(r["effective_seconds"] for r in rows)
    cost = sum(r["total_cost"] for r in rows) if all(r["total_cost"] is not None for r in rows) else None
    corrections = (sum(r["user_corrections"] for r in rows)
                   if all(r["user_corrections"] is not None for r in rows) else None)
    return {"cases": len(rows), "attempts": sum(r["attempts"] for r in rows),
            "failed_attempts": sum(r["failed_attempts"] for r in rows),
            "first_pass_rate": sum(r["first_pass"] for r in rows) / len(rows),
            "usable_case_rate": sum(r["effective_seconds"] > 0 for r in rows) / len(rows),
            "required_check_rate": sum(sum(r["checks"].values()) for r in rows)
            / sum(len(r["checks"]) for r in rows), "effective_seconds": effective,
            "total_cost": cost, "known_cost": sum(r["known_cost"] for r in rows),
            "unknown_cost_attempts": sum(r["unknown_cost_attempts"] for r in rows),
            "cost_per_usable_second": cost / effective if cost is not None and effective > 0 else None,
            "user_corrections": corrections}


def compare(baseline, candidate):
    regressions, improvements = [], []
    def measure(cid, key, old, new, lower=False):
        if old is None or new is None:
            return
        delta = new - old
        if abs(delta) <= 1e-9:
            return
        (improvements if (delta < 0 if lower else delta > 0) else regressions).append(f"{cid}:{key}")
    for cid, old in baseline.items():
        new = candidate[cid]
        for key in ("checks", "first_checks"):
            for check in old[key]:
                measure(cid, f"{key}/{check}", int(old[key][check]), int(new[key][check]))
        for key in ("first_pass", "effective_seconds"):
            measure(cid, key, old[key], new[key])
        for key in ("cost_per_usable_second", "user_corrections"):
            measure(cid, key, old[key], new[key], lower=True)
        # A cheaper all-failed run is not a quality improvement (see evaluate gate).
    # A cheaper all-failed run or fewer claimed corrections alone is not quality evidence.
    return regressions, improvements


def evaluate(suite_path, baseline_path=None, candidate_path=None, root=None):
    root = Path(root or ROOT).resolve()
    report = {"status": "NOT_PROVEN", "scope": LIMIT, "reasons": []}
    try:
        suite, suite_hash = load(root, suite_path)
        frozen, inputs = casebook(root, suite)
        inputs.add(suite_hash)
        report.update(suite_id=suite["suite_id"], suite_sha256=suite_hash, case_count=len(frozen))
        need(bool(baseline_path) == bool(candidate_path), "BOTH-RUNS-REQUIRED")
        if baseline_path is None:
            report.update(status="CASEBOOK_OK", quality_assessed=False)
            return 0, report
        b, _ = load(root, baseline_path)
        c, _ = load(root, candidate_path)
        br, bm, bh = inspect_run(root, b, suite, suite_hash, frozen, inputs)
        cr, cm, ch = inspect_run(root, c, suite, suite_hash, frozen, inputs)
        report.update(baseline={"revision": b["revision"], "metrics": metrics(br), "cases": br},
                      candidate={"revision": c["revision"], "metrics": metrics(cr), "cases": cr})
        need(b["environment"] == c["environment"], "ENVIRONMENT-MISMATCH")
        need(b["revision"] != c["revision"], "SAME-REVISION")
        need(not bh.intersection(ch), "SHARED-OK-ARTIFACT-BETWEEN-RUNS")
        regressions, improvements = compare(br, cr)
        report.update(regressions=regressions, improvements=improvements)
        if regressions:
            report.update(status="REJECT", reasons=["OBSERVED-REGRESSION"] + regressions)
            return 1, report
        need(not bm + cm, "; ".join(bm + cm))
        need(any(r["effective_seconds"] > 0 for r in cr.values()), "NO-USABLE-OUTPUT")
        need(bool(improvements), "NO-MEASURED-IMPROVEMENT")
        report.update(status="IMPROVED_LOCAL", quality_assessed=False,
                      declared_reviews_compared=True, media_durations_measured=True)
        return 0, report
    except (Invalid, OSError, UnicodeError, ValueError, TypeError, OverflowError) as exc:
        report["reasons"].append(str(exc))
        return 2, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suite", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--candidate")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    code, report = evaluate(args.suite, args.baseline, args.candidate)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    else:
        print(report["status"])
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
