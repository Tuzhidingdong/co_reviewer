"""Wave 2 regression coverage for fail-closed format conflicts in Preflight."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import co_reviewer_cli as cli
from co_reviewer.plan_compiler import _format_segments_from_ops, compile_revision_plan
from test_format_preservation import make_styled_docx


class PreflightFormatConflictTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source, self.output = self.root / "source.docx", self.root / "marked.docx"

    def tearDown(self):
        self.tmp.cleanup()

    def test_overlapping_conflicting_operations_fail_with_offsets_and_indices(self):
        ops = [
            {"find":"bc","properties":{"vertAlign":"subscript"},"scope_offset":1},
            {"find":"c","properties":{"vertAlign":"superscript"},"scope_offset":2},
        ]
        with self.assertRaisesRegex(ValueError, "character_offset=2.*operation_index=0.*operation_index=1"):
            _format_segments_from_ops(ops, "abcd")

    def _plan(self):
        make_styled_docx(self.source, [[("left ", {}), ("marker", {"i": True}), (" right", {})]])
        return compile_revision_plan({
            "documents":{"Manuscript":{"input_file":str(self.source),"output_file":str(self.output)}},
            "intents":[{"id":"REV-ITALIC-MAP","doc_role":"Manuscript",
                        "find":"marker","replace":"update",
                        "replacement_format_map":[
                            {"replacement_start":0,"replacement_end":6,"source_offset":5}],
                        "format_intent":None,"intent":"Replace a neutral source token."}]
        })

    def test_source_run_italic_conflict_is_rejected_during_preflight_then_fixed_chain_passes(self):
        plan = self._plan()
        target = plan["revision_items"][0]["targets"][0]
        target["format_operations"] = [{
            "find":"update","properties":{"i":False},
            "scope_find":"update","scope_offset":0,
        }]
        with self.assertRaisesRegex(ValueError, "PREFLIGHT_FORMAT_CONFLICT.*revision_item_id=REV-ITALIC-MAP"):
            cli.preflight_plan(plan)
        target["format_operations"] = [{
            "find":"update","properties":{"i":True},
            "scope_find":"update","scope_offset":0,
        }]
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"])
        plan_path = self.root / "plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        self.assertEqual(cli.cmd_approve_plan(SimpleNamespace(
            plan=str(plan_path), ids=["REV-ITALIC-MAP"], revision_ledger=None, actor="Wave2 test",
        )), 0)
        approved = json.loads(plan_path.read_text(encoding="utf-8"))
        reports = cli.apply_plan(approved, "Wave2 test")
        for item in approved["revision_items"]:
            item["status"] = "applied"
        verification = cli.verify_apply_report(approved, reports)
        self.assertTrue(verification["passed"], verification)


if __name__ == "__main__":
    unittest.main()
