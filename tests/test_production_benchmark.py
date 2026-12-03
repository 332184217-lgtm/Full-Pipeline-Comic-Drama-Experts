# -*- coding: utf-8 -*-
"""Production benchmark boundary tests. Fixtures are synthetic, not film evidence."""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[1] / "tools" / "production_benchmark.py"
SPEC = importlib.util.spec_from_file_location("production_benchmark", TOOL)
PB = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PB)
REAL_PROBE = PB.probe_media_duration


class ProductionBenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="production-benchmark-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.serial = 0
        # Unit fixtures are not films; real ffprobe rejection is tested separately.
        self.probe_patch = patch.object(PB, "probe_media_duration", return_value=12.0)
        self.probe_patch.start()
        self.addCleanup(self.probe_patch.stop)
        self.suite = {"suite_id": "local-v1", "cases": [
            {"id": cid, "split": split, "input_files": [self.file("source-" + cid)],
             "checks": ["story", "continuity"], "max_usable_seconds": 12}
            for cid, split in (("a", "regression"), ("b", "holdout"))]}
        self.save("suite.json", self.suite)
        self.baseline = self.run_manifest("old", 2)
        self.candidate = self.run_manifest("new", 1)

    def file(self, content, suffix=".txt"):
        self.serial += 1
        path = f"evidence/{self.serial}{suffix}"
        dest = self.root / path
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        return {"path": path, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()}

    def attempt(self, status="ok", seconds=10, cost=1, checks=None):
        return {"status": status, "artifact": self.file(f"{status} observation {self.serial}",
                                                       ".mp4" if status == "ok" else ".txt"),
                "cost": cost, "usable_seconds": seconds, "usable_range": [0, seconds],
                "checks": {"story": True, "continuity": True} if checks is None else checks,
                "evidence": "Synthetic reviewed output, or recorded failure; no API was called."}

    def run_manifest(self, revision, cost):
        return {"suite_id": self.suite["suite_id"],
                "suite_sha256": hashlib.sha256((self.root / "suite.json").read_bytes()).hexdigest(),
                "revision": revision,
                "environment": {"provider": "offline", "model": "fixture", "mode": "test",
                                "settings": {"seed": 7, "currency": "CNY", "attempt_budget_per_case": 3}},
                "cases": [{"id": cid, "attempts": [self.attempt(cost=cost)], "user_corrections": 0}
                          for cid in ("a", "b")]}

    def save(self, path, value):
        (self.root / path).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def evaluate(self, paired=True):
        self.save("baseline.json", self.baseline)
        self.save("candidate.json", self.candidate)
        return PB.evaluate("suite.json", "baseline.json" if paired else None,
                           "candidate.json" if paired else None, root=self.root)

    def expect(self, code, status, reason=None):
        actual, report = self.evaluate()
        self.assertEqual(actual, code, report)
        self.assertEqual(report["status"], status)
        if reason:
            self.assertIn(reason, " ".join(report["reasons"]))
        return report

    def test_casebook_is_not_quality_pass(self):
        code, report = self.evaluate(paired=False)
        self.assertEqual((code, report["status"]), (0, "CASEBOOK_OK"))
        self.assertFalse(report["quality_assessed"])
        self.assertNotIn("baseline", report)

    def test_oracle_snapshot_hash_is_checked(self):
        ref = self.file("Frozen independent review instructions")
        self.suite["cases"][0].update(oracle=ref["path"], oracle_sha256=ref["sha256"])
        self.save("suite.json", self.suite)
        code, report = self.evaluate(paired=False)
        self.assertEqual(code, 0, report)
        (self.root / ref["path"]).write_bytes(b"altered review criteria")
        code, report = self.evaluate(paired=False)
        self.assertEqual((code, report["status"]), (2, "NOT_PROVEN"))
        self.assertIn("HASH-MISMATCH", report["reasons"][0])

    def test_budget_and_cost_unit_are_required(self):
        settings = self.candidate["environment"]["settings"]
        settings["attempt_budget_per_case"] = 0
        self.expect(2, "NOT_PROVEN", "ATTEMPT-BUDGET-REQUIRED")
        settings["attempt_budget_per_case"] = 3
        settings["currency"] = ""
        self.expect(2, "NOT_PROVEN", "COST-CURRENCY-REQUIRED")

    def test_attempts_cannot_exceed_declared_budget(self):
        for _ in range(3):
            self.candidate["cases"][0]["attempts"].append(self.attempt())
        self.expect(2, "NOT_PROVEN", "ATTEMPT-BUDGET-EXCEEDED")

    def test_review_oracle_cannot_be_a_video_artifact(self):
        ref = self.file("Review instructions, not a produced film")
        self.suite["cases"][0].update(oracle=ref["path"], oracle_sha256=ref["sha256"])
        self.save("suite.json", self.suite)
        suite_hash = hashlib.sha256((self.root / "suite.json").read_bytes()).hexdigest()
        for run in (self.baseline, self.candidate):
            run["suite_sha256"] = suite_hash
        self.candidate["cases"][0]["attempts"][0]["artifact"] = ref
        self.expect(2, "NOT_PROVEN")

    def test_reported_seconds_cannot_dilute_real_cost(self):
        self.candidate["cases"][0]["attempts"][0].update(usable_seconds=1000000, cost=10000)
        self.expect(2, "NOT_PROVEN")

    def test_frozen_seconds_limit_is_required_and_enforced(self):
        attempt = self.candidate["cases"][0]["attempts"][0]
        attempt.update(usable_seconds=1000000, usable_range=[0, 1000000], cost=10000)
        self.expect(2, "NOT_PROVEN", "FROZEN-DURATION-LIMIT-EXCEEDED")
        attempt.update(usable_seconds=10, usable_range=[0, 10], cost=1)
        self.suite["cases"][0].pop("max_usable_seconds")
        self.save("suite.json", self.suite)
        for run in (self.baseline, self.candidate):
            run["suite_sha256"] = hashlib.sha256((self.root / "suite.json").read_bytes()).hexdigest()
        self.expect(2, "NOT_PROVEN", "CASE-DURATION-LIMIT-REQUIRED")

    def test_interval_cannot_exceed_independently_measured_video(self):
        with patch.object(PB, "probe_media_duration", return_value=9.0):
            self.expect(2, "NOT_PROVEN", "MEDIA-DURATION-EXCEEDED")

    def test_renaming_text_to_mp4_does_not_bypass_real_probe(self):
        with patch.object(PB, "probe_media_duration", side_effect=REAL_PROBE):
            self.expect(2, "NOT_PROVEN")

    def test_same_conditions_cost_improvement_is_local(self):
        report = self.expect(0, "IMPROVED_LOCAL")
        self.assertEqual(report["baseline"]["metrics"]["cost_per_usable_second"], .2)
        self.assertEqual(report["candidate"]["metrics"]["cost_per_usable_second"], .1)
        self.assertIn("no generalization", report["scope"])

    def test_no_measured_improvement_is_not_pass(self):
        for case in self.candidate["cases"]:
            case["attempts"][0]["cost"] = 2
        self.expect(2, "NOT_PROVEN", "NO-MEASURED-IMPROVEMENT")

    def test_one_missing_run_is_not_casebook_success(self):
        self.save("baseline.json", self.baseline)
        code, report = PB.evaluate("suite.json", "baseline.json", root=self.root)
        self.assertEqual((code, report["status"]), (2, "NOT_PROVEN"))

    def test_invalid_suite_boundaries(self):
        for label, mutate in (
            ("empty cases", lambda s: s.update(cases=[])),
            ("duplicate case", lambda s: s["cases"].append(copy.deepcopy(s["cases"][0]))),
            ("empty inputs", lambda s: s["cases"][0].update(input_files=[])),
            ("empty checks", lambda s: s["cases"][0].update(checks=[])),
            ("duplicate checks", lambda s: s["cases"][0].update(checks=["story", "story"])),
            ("unknown split", lambda s: s["cases"][0].update(split="training")),
        ):
            with self.subTest(label=label):
                suite = copy.deepcopy(self.suite)
                mutate(suite)
                self.save("suite.json", suite)
                code, report = self.evaluate(paired=False)
                self.assertEqual((code, report["status"]), (2, "NOT_PROVEN"))
        self.save("suite.json", self.suite)

    def test_empty_or_tampered_input_rejected(self):
        path = self.root / self.suite["cases"][0]["input_files"][0]["path"]
        for content in (b"", b"changed"):
            with self.subTest(content=content):
                path.write_bytes(content)
                code, report = self.evaluate(paired=False)
                self.assertEqual((code, report["status"]), (2, "NOT_PROVEN"))

    def test_missing_duplicate_extra_cases_rejected(self):
        original = copy.deepcopy(self.candidate["cases"])
        for rows in (original[:1], original + [copy.deepcopy(original[0])],
                     original + [dict(original[0], id="unknown")]):
            with self.subTest(rows=len(rows)):
                self.candidate["cases"] = rows
                self.expect(2, "NOT_PROVEN")

    def test_environment_and_frozen_suite_must_match(self):
        for key, value in (("suite_id", "other"), ("suite_sha256", "0" * 64),
                           ("environment", {"provider": "offline", "model": "other", "mode": "test",
                                            "settings": {}})):
            with self.subTest(key=key):
                old = self.candidate[key]
                self.candidate[key] = value
                self.expect(2, "NOT_PROVEN")
                self.candidate[key] = old
        self.candidate["environment"]["settings"]["seed"] = 8
        self.expect(2, "NOT_PROVEN", "ENVIRONMENT-MISMATCH")

    def test_unknown_missing_and_nonboolean_checks_rejected(self):
        attempt = self.candidate["cases"][0]["attempts"][0]
        for observed in ({"story": True}, {"story": True, "continuity": True, "extra": True},
                         {"story": 1, "continuity": True}):
            with self.subTest(observed=observed):
                attempt["checks"] = observed
                self.expect(2, "NOT_PROVEN")

    def test_unobserved_ok_check_cannot_be_green(self):
        self.candidate["cases"][0]["attempts"][0]["checks"]["story"] = None
        code, report = self.evaluate()
        # A known baseline pass becoming unobserved is a hard regression, never success.
        self.assertIn(code, (1, 2))
        self.assertNotEqual(report["status"], "IMPROVED_LOCAL")

    def test_hard_regression_not_averaged_away_by_cheaper_outputs(self):
        self.candidate["cases"][0]["attempts"][0]["checks"]["continuity"] = False
        self.expect(1, "REJECT", "checks/continuity")

    def test_first_attempt_regression_not_hidden_by_retry_success(self):
        self.candidate["cases"][0]["attempts"].insert(0, self.attempt(
            "failed", seconds=0, cost=.01, checks={"story": None, "continuity": None}))
        report = self.expect(1, "REJECT")
        self.assertEqual(report["candidate"]["metrics"]["failed_attempts"], 1)
        self.assertEqual(report["candidate"]["metrics"]["first_pass_rate"], .5)

    def test_failed_attempts_in_denominator_and_error_evidence(self):
        self.baseline["cases"][0]["attempts"] = [self.attempt(
            "failed", seconds=0, cost=2, checks={"story": None, "continuity": None})]
        report = self.expect(0, "IMPROVED_LOCAL")
        metrics = report["baseline"]["metrics"]
        self.assertEqual(metrics["cases"], 2)
        self.assertEqual(metrics["failed_attempts"], 1)
        self.assertEqual(metrics["first_pass_rate"], .5)
        self.assertEqual(metrics["required_check_rate"], .5)
        del self.baseline["cases"][0]["attempts"][0]["artifact"]
        self.expect(2, "NOT_PROVEN", "FILE-REF-REQUIRED")

    def test_retry_seconds_not_added_and_all_costs_counted(self):
        self.candidate["cases"][0]["attempts"].append(self.attempt(seconds=12, cost=1))
        report = self.expect(0, "IMPROVED_LOCAL")
        row = report["candidate"]["cases"]["a"]
        self.assertEqual((row["attempts"], row["effective_seconds"], row["total_cost"]), (2, 12, 2))
        self.assertEqual(row["selected_attempt"], 2)
        self.assertEqual(report["candidate"]["metrics"]["effective_seconds"], 22)

    def test_unknown_cost_is_not_zero_or_cost_improvement(self):
        self.candidate["cases"][0]["attempts"][0]["cost"] = None
        report = self.expect(2, "NOT_PROVEN", "UNKNOWN-COST")
        metrics = report["candidate"]["metrics"]
        self.assertIsNone(metrics["total_cost"])
        self.assertIsNone(metrics["cost_per_usable_second"])
        self.assertEqual(metrics["unknown_cost_attempts"], 1)

    def test_unknown_corrections_prevents_improvement_claim(self):
        self.candidate["cases"][0]["user_corrections"] = None
        report = self.expect(2, "NOT_PROVEN", "UNKNOWN-CORRECTIONS")
        self.assertIsNone(report["candidate"]["metrics"]["user_corrections"])

    def test_user_correction_regression_rejected(self):
        self.candidate["cases"][0]["user_corrections"] = 1
        self.expect(1, "REJECT", "user_corrections")

    def test_no_attempts_or_evidence_rejected(self):
        self.candidate["cases"][0]["attempts"] = []
        self.expect(2, "NOT_PROVEN", "NO-OBSERVATIONS")
        self.candidate["cases"][0]["attempts"] = [self.attempt()]
        self.candidate["cases"][0]["attempts"][0]["evidence"] = " "
        self.expect(2, "NOT_PROVEN", "NO-EVIDENCE")

    def test_bad_numeric_values_rejected(self):
        row = self.candidate["cases"][0]
        for key, value in (("usable_seconds", True), ("usable_seconds", -1), ("cost", -1),
                           ("cost", float("nan"))):
            with self.subTest(key=key, value=value):
                old = row["attempts"][0][key]
                row["attempts"][0][key] = value
                self.expect(2, "NOT_PROVEN")
                row["attempts"][0][key] = old
        row["user_corrections"] = True
        self.expect(2, "NOT_PROVEN", "BAD-CORRECTIONS")

    def test_failed_positive_seconds_and_tampered_artifact_rejected(self):
        attempt = self.candidate["cases"][0]["attempts"][0]
        attempt["status"] = "failed"
        self.expect(2, "NOT_PROVEN", "FAILED-HAS-SECONDS")
        attempt["status"] = "ok"
        (self.root / attempt["artifact"]["path"]).write_bytes(b"tampered")
        self.expect(2, "NOT_PROVEN", "HASH-MISMATCH")

    def test_input_or_old_output_cannot_be_replayed_as_new_production(self):
        attempt = self.candidate["cases"][0]["attempts"][0]
        attempt["artifact"] = copy.deepcopy(self.suite["cases"][0]["input_files"][0])
        self.expect(2, "NOT_PROVEN", "INPUT-REUSED-AS-ARTIFACT")
        attempt["artifact"] = copy.deepcopy(self.baseline["cases"][0]["attempts"][0]["artifact"])
        self.expect(2, "NOT_PROVEN", "SHARED-OK-ARTIFACT")

    def test_duplicate_json_keys_rejected(self):
        (self.root / "suite.json").write_text('{"suite_id":"a","suite_id":"b"}', encoding="utf-8")
        code, report = self.evaluate(paired=False)
        self.assertEqual((code, report["status"]), (2, "NOT_PROVEN"))
        self.assertIn("DUPLICATE-KEY", report["reasons"][0])

    def test_all_failed_and_cheaper_is_not_improved_quality(self):
        for run in (self.baseline, self.candidate):
            for row in run["cases"]:
                row["attempts"] = [self.attempt("failed", 0, cost=2 if run is self.baseline else 1,
                                                checks={"story": None, "continuity": None})]
        self.expect(2, "NOT_PROVEN", "NO-USABLE-OUTPUT")

    def test_validator_does_not_modify_inputs(self):
        self.save("baseline.json", self.baseline)
        self.save("candidate.json", self.candidate)
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        PB.evaluate("suite.json", "baseline.json", "candidate.json", root=self.root)
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_cli_json_casebook_status(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(PB, "ROOT", self.root):
            code = PB.main(["--suite", str(self.root / "suite.json"), "--json"])
        report = json.loads(out.getvalue())
        self.assertEqual((code, report["status"]), (0, "CASEBOOK_OK"))
        self.assertFalse(report["quality_assessed"])


if __name__ == "__main__":
    unittest.main()
