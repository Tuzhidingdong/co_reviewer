"""Verify per-call cache regressions: identical results, one package read per file."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import co_reviewer_cli as cli
from co_reviewer.plan_compiler import compile_revision_plan
from test_format_preservation import make_styled_docx


class VerifyReadonlyCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source, self.output = self.root / "source.docx", self.root / "marked.docx"
        paragraphs = [[(f"old token {i}", {})] for i in range(15)]
        make_styled_docx(self.source, paragraphs)
        intents = [{
            "id":f"REV-CACHE-{i:02d}","doc_role":"Manuscript",
            "p_idx":i,"find":f"old token {i}","replace":f"new token {i}",
            "intent":"Replace one neutral token.",
        } for i in range(15)]
        self.plan = compile_revision_plan({
            "documents":{"Manuscript":{"input_file":str(self.source),"output_file":str(self.output)}},
            "intents":intents,
        })
        self.assertTrue(cli.preflight_plan(self.plan)["passed"])
        self.plan_path = self.root / "plan.json"
        self.plan_path.write_text(json.dumps(self.plan), encoding="utf-8")
        self.assertEqual(cli.cmd_approve_plan(SimpleNamespace(
            plan=str(self.plan_path),ids=[x["id"] for x in self.plan["revision_items"]],
            revision_ledger=None,actor="Cache test",
        )),0)
        self.approved = json.loads(self.plan_path.read_text(encoding="utf-8"))
        self.reports = cli.apply_plan(self.approved,"Cache test")
        for item in self.approved["revision_items"]:
            item["status"] = "applied"

    def tearDown(self):
        self.tmp.cleanup()

    def test_cache_matches_uncached_report_and_builds_clean_once(self):
        original = cli.accepted_view_docx_bytes
        calls = []
        def counted(payload):
            calls.append(1)
            return original(payload)
        with patch.object(cli,"accepted_view_docx_bytes",side_effect=counted):
            cached = cli.verify_apply_report(self.approved,self.reports,_use_readonly_cache=True)
        self.assertEqual(len(calls),1)
        uncached = cli.verify_apply_report(self.approved,self.reports,_use_readonly_cache=False)
        self.assertEqual(json.dumps(cached,sort_keys=True),json.dumps(uncached,sort_keys=True))
        self.assertTrue(cached["passed"],cached)


if __name__ == "__main__":
    unittest.main()
