import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/cannjudge-opt/scripts"
sys.path.insert(0, str(SCRIPTS))
import opt


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.spec = example("score")
        self.a = example("parent")
        self.b = example("candidate")

    def test_domain(self):
        for t in (0.5, 2 / 3, 1):
            self.assertEqual(opt.score(t, 1, 1.5), 100)
        self.assertAlmostEqual(opt.score(1.5, 1, 1.5), 50)
        self.assertAlmostEqual(opt.score(2.25, 1, 1.5), 100 / 3)
        for t in (-1, 0, None, math.inf, math.nan, True, "1"):
            with self.subTest(t=t), self.assertRaises(ValueError):
                opt.score(t, 1, 1.5)
        for base in (1, 0.8, math.nan):
            with self.assertRaises(ValueError):
                opt.score(2, 1, base)

    def test_complete_snapshot_and_breakdown(self):
        out = opt.compare(self.spec, self.a, self.b)
        self.assertEqual(out["count"], 3)
        self.assertGreater(out["target_delta"], 0)
        self.assertLess(out["control_delta"], 0)
        self.assertLess(out["delta"], 0)
        self.assertAlmostEqual(out["target_delta"] + out["control_delta"], out["delta"])
        self.assertAlmostEqual(out["parent"], (50 + 100 + 50) / 3)
        self.assertEqual(opt.compare(self.spec, self.a, self.a)["delta"], 0)

    def test_missing_and_failure(self):
        self.b["points"]["tail"]["status"] = "fail"
        out = opt.compare(self.spec, self.a, self.b)
        self.assertEqual(out["candidate"], 0)
        self.assertFalse(out["all_pass"])
        self.assertIsNone(out["target_delta"])
        self.spec["failure"] = "zero_point"
        out = opt.compare(self.spec, self.a, self.b)
        self.assertEqual(out["points"]["tail"]["b"], 0)
        self.assertEqual(out["count"], 3)
        self.b["points"]["tiny"]["time_us"] = None
        with self.assertRaises(ValueError):
            opt.compare(self.spec, self.a, self.b)
        self.spec["missing_time"] = "zero_point"
        self.assertEqual(opt.compare(self.spec, self.a, self.b)["points"]["tiny"]["b"], 0)

    def test_reject_ambiguous_input(self):
        for change in (lambda x: x["points"].pop("tiny"),
                       lambda x: x.update(problem="other"),
                       lambda x: x["points"]["tiny"].update(status="running"),
                       lambda x: x.update(sha256="truncated")):
            b = copy.deepcopy(self.b)
            change(b)
            with self.assertRaises(ValueError):
                opt.compare(self.spec, self.a, b)
        for change in (dict(count=4), dict(snapshot=""), dict(failure="skip"),
                       dict(target=["absent"]), dict(formula="other"), dict(base=1)):
            with self.assertRaises(ValueError):
                opt.compare(dict(self.spec, **change), self.a, self.b)

    def test_plan_includes_tradeoffs(self):
        out = opt.plan(self.spec, self.a, example("ideas"))
        self.assertGreater(out[0]["delta"], 0)
        self.assertLess(out[-1]["delta"], 0)
        self.assertEqual(out[0]["name"], "pack-rows")
        self.assertEqual(self.a, example("parent"))

    def test_repeated_key(self):
        with self.assertRaises(ValueError):
            opt.parse('{"A":1,"A":2}')

    def test_workload(self):
        data = example("workload")
        report = opt.workload(data)
        self.assertAlmostEqual(report["saved_us"], 2.65)
        self.assertEqual(report["regressions"], ["tiny"])
        self.assertAlmostEqual(report["rows"]["tiny"]["saved_us"], -0.05)
        for k, v in (("candidate_us", 0), ("weight", -1), ("parent_us", None)):
            changed = copy.deepcopy(data)
            changed["families"]["wide"][k] = v
            with self.assertRaises(ValueError):
                opt.workload(changed)
        with self.assertRaises(ValueError):
            opt.workload(dict(data, metric="p95"))


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = example("prof-a"), example("prof-b")

    def test_pair_by_id(self):
        self.b["rows"].reverse()
        out = opt.profile(self.a, self.b)
        self.assertEqual(out["dur"]["pairs"], 4)
        self.assertLess(out["dur"]["median_delta"], 0)
        self.assertEqual(out["vec"]["pairs"], 1)
        self.assertEqual(out["vec"]["median_delta"], -1)
        self.assertEqual(out["vec"]["evidence"], "insufficient")
        self.assertEqual(out["fix"]["pairs"], 0)

    def test_pair_by_index_and_missing(self):
        for data, values in [(self.a, [None, 2, 3]), (self.b, [1, None, 2])]:
            data["rows"] = [{"dur": x} for x in values]
        out = opt.profile(self.a, self.b)["dur"]
        self.assertEqual((out["pairs"], out["median_delta"]), (1, -1))
        self.assertEqual(out["pairing"], "index")
        self.b["rows"].pop()
        with self.assertRaises(ValueError):
            opt.profile(self.a, self.b)

    def test_mismatch_or_duplicate(self):
        for key in ("problem", "environment", "case", "unit", "protocol"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                opt.profile(self.a, dict(self.b, **{key: "different"}))
        self.b["rows"].append(self.b["rows"][0])
        with self.assertRaises(ValueError):
            opt.profile(self.a, self.b)

    def test_traffic(self):
        self.assertEqual(opt.traffic(16000000, 1000), 16)
        self.assertEqual(opt.traffic(0, 1000), 0)
        with self.assertRaises(ValueError):
            opt.traffic(0, 0)

    def test_review(self):
        events = example("history")
        self.assertEqual(opt.review(events)["consecutive_negative"], 2)
        events["events"].append({"kind": "M", "outcome": "keep"})
        self.assertEqual(opt.review(events)["consecutive_negative"], 0)


class CliTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "opt.py"), *args],
                              cwd=ROOT, capture_output=True, encoding="utf-8")

    def test_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "baseline.md"
            r = self.cli("start", "sample", "examples/source", str(path))
            self.assertEqual(r.returncode, 0, r.stderr)
            original = path.read_bytes()
            self.assertIn(opt.fingerprint(ROOT / "examples/source").encode(), original)
            self.assertNotEqual(self.cli("start", "sample", "examples/source", str(path)).returncode, 0)
            self.assertEqual(original, path.read_bytes())

    def test_cli(self):
        for args in (("compare", "score", "parent", "candidate"),
                     ("plan", "score", "parent", "ideas"), ("profile", "prof-a", "prof-b"),
                     ("review", "history"), ("workload", "workload")):
            result = self.cli(args[0], *["examples/" + i + ".json" for i in args[1:]])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout))
        self.assertEqual(self.cli("compare", "examples/parent.json").returncode, 2)
        self.assertEqual(self.cli("profile", "examples/parent.json", "examples/parent.json").returncode, 2)
