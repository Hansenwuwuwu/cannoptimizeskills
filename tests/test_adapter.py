import json
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import gate


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/gate.json").read_text(encoding="utf-8"))
        self.req = self.data["request"]
        self.record = self.data["events"][0]

    def check(self):
        return gate.evaluate(**self.data)

    def test_offline(self):
        self.assertEqual(self.check(), "eligible_for_review")
        self.req["authorized"] = False
        self.assertEqual(self.check(), "no_authorization")

    def test_identity(self):
        self.req["observed_account"] = "someone-else"
        self.assertEqual(self.check(), "wrong_account")

    def test_scopes(self):
        self.record["sha256"] = self.req["sha256"]
        self.assertEqual(self.check(), "already_accepted")
        self.record["account"] = "else"
        self.record["project"] = "else"
        self.assertEqual(self.check(), "eligible_for_review")

    def test_unknown_and_reject(self):
        self.record.pop("id")
        self.record.update(state="unknown", sha256=self.req["sha256"])
        self.assertEqual(self.check(), "reconcile")
        self.record.update(state="rejected", retry_at="2026-01-02T14:10:00+08:00")
        self.assertEqual(self.check(), "cooldown")
        self.record["retry_at"] = "2026-01-02T14:02:00+08:00"
        self.assertEqual(self.check(), "eligible_for_review")

    def test_shared_budget(self):
        self.record["project"] = "second"
        self.req["limit"] = 1
        self.assertEqual(self.check(), "quota")
        self.record["account"] = "other"
        self.assertEqual(self.check(), "eligible_for_review")

    def test_duplicate_receipt(self):
        self.data["events"].append(dict(self.record))
        with self.assertRaises(ValueError):
            self.check()

    def test_rejected_without_retry_time(self):
        self.record.update(state="rejected", sha256=self.req["sha256"])
        self.record.pop("id")
        self.assertEqual(self.check(), "check_rejection")

    def test_time(self):
        self.req["now"] = "2026-01-02T14:00:01+08:00"
        self.assertEqual(self.check(), "cooldown")
        for t in ("2026-01-02T29:99:00+08:00", "14:00", "2026-01-02T14:00:00"):
            self.req["now"] = t
            with self.assertRaises(ValueError):
                self.check()
        self.req["now"] = "2026-01-02T22:10:00+08:00"
        self.assertEqual(self.check(), "expired")
        self.req["now"] = "2026-01-03T13:00:00+08:00"
        self.assertEqual(self.check(), "expired")

    def test_no_implicit_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.assertEqual(gate.project({"CANNJUDGE_REPO": tmp}), root)
            for env in ({}, {"CANNJUDGE_REPO": str(root / "missing")},
                        {"CANNJUDGE_REPO": tmp, "CANJUDGE_REPO": "other"}):
                with self.assertRaises(ValueError):
                    gate.project(env)
            for bad in ("../outside", "a/../b", "/abs", r"C:\foo", r"\\host\file", "x;run"):
                with self.assertRaises(ValueError):
                    gate.child(root, bad)
            self.assertEqual(gate.child(root, "v2/src"), root / "v2/src")
