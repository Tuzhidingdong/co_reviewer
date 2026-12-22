"""Wave 2 regression coverage for fail-closed format conflicts in Preflight."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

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
        make_styled_docx(self.source, [[("alpha ", {}), ("beta", {"i": True}), (" tail", {})]])
        return compile_revision_plan({
            "documents":{"Manuscript":{"input_file":str(self.source),"output_file":str(self.output)}},
            "intents":[{"id":"REV-ITALIC-MAP","doc_role":"Manuscript",
                        "find":"alpha beta","replace":"gamma delta",
                        "intent":"Replace a neutral source phrase."}]
        })

    def test_linked_two_pass_and_mixed_script_formats_match_apply_verify(self):
        plan = self._plan()
        primary = plan["revision_items"][0]["targets"][0]
        primary["replacement_format_map"] = [
            {"replacement_start":0,"replacement_end":6,"source_offset":0},
            {"replacement_start":6,"replacement_end":8,"source_offset":6},
            {"replacement_start":8,"replacement_end":9,"source_offset":0},
            {"replacement_start":9,"replacement_end":11,"source_offset":8},
        ]
        primary["two_pass"] = True
        primary["format_authorization"] = {
            "intent":"Preserve an explicitly approved italic emphasis.",
            "semantic_profile_sha256":"a" * 64,
            "format_zone":"body",
        }
        primary["format_operations"] = [{
            "find":"gamma",
            "properties":{"i":True},
            "scope_find":"gamma delta",
            "scope_offset":0,
        }]

        format_target = dict(primary)
        format_target.pop("replacement_format_map", None)
        format_target.update({
            "target_id":"REV-ITALIC-MAP:linked-format",
            "find":"gamma delta",
            "replace":"gamma delta",
            "two_pass":False,
            "format_authorization":{"intent":"Apply superscript to the exact terminal token."},
            "format_operations":[{
                "find":"delta",
                "properties":{"vertAlign":"superscript"},
                "scope_find":"gamma delta",
                "scope_offset":6,
            }],
            "applies_to_target_index":0,
        })
        primary["target_id"] = "REV-ITALIC-MAP:prose"
        plan["revision_items"][0]["targets"].append(format_target)

        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)
        plan_path = self.root / "linked-format-plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        self.assertEqual(cli.cmd_approve_plan(SimpleNamespace(
            plan=str(plan_path),
            ids=["REV-ITALIC-MAP"],
            revision_ledger=None,
            actor="Wave2 linked-format test",
        )), 0)
        approved = json.loads(plan_path.read_text(encoding="utf-8"))
        reports = cli.apply_plan(approved, "Wave2 linked-format test")
        for item in approved["revision_items"]:
            item["status"] = "applied"
        verification = cli.verify_apply_report(approved, reports)
        self.assertTrue(verification["passed"], verification)
        self.assertTrue(all(row["status"] == "verified" for row in verification["results"]))

    def test_preflight_rejects_prepared_character_format_loss(self):
        plan = self._plan()
        target = plan["revision_items"][0]["targets"][0]
        target["replacement_format_map"] = [
            {"replacement_start":0,"replacement_end":6,"source_offset":0},
            {"replacement_start":6,"replacement_end":8,"source_offset":6},
            {"replacement_start":8,"replacement_end":9,"source_offset":0},
            {"replacement_start":9,"replacement_end":11,"source_offset":8},
        ]
        original_prepare = cli.prepare_document

        def prepare_with_lost_italic(*args, **kwargs):
            prepared = original_prepare(*args, **kwargs)
            members = {}
            with zipfile.ZipFile(io.BytesIO(prepared["payload"]), "r") as source:
                members = {name:source.read(name) for name in source.namelist()}
            root = cli.parse_xml(members["word/document.xml"])
            changed = False
            for inserted in root.findall(".//w:ins", cli.NS):
                for run in inserted.findall(".//w:r", cli.NS):
                    text = "".join(node.text or "" for node in run.findall(".//w:t", cli.NS))
                    if text not in {"de", "d", "e"}:
                        continue
                    rpr = run.find("w:rPr", cli.NS)
                    italic = rpr.find("w:i", cli.NS) if rpr is not None else None
                    if italic is not None:
                        rpr.remove(italic)
                        changed = True
                        break
                if changed:
                    break
            self.assertTrue(changed, "test fixture did not find an inserted italic Run")
            members["word/document.xml"] = cli.ET.tostring(
                root, encoding="utf-8", xml_declaration=True,
            )
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as output:
                for name, data in members.items():
                    output.writestr(name, data)
            prepared["payload"] = buffer.getvalue()
            return prepared

        with patch.object(cli, "prepare_document", side_effect=prepare_with_lost_italic):
            with self.assertRaisesRegex(ValueError, "PREFLIGHT_FORMAT_INTEGRITY_BLOCKED"):
                cli.preflight_plan(plan)

    def test_preflight_zip_reads_are_bounded_for_45_targets_in_one_docx(self):
        count = 45
        make_styled_docx(
            self.source,
            [[(f"old token {index}", {})] for index in range(count)],
        )
        intents = [{
            "id":f"REV-PREFLIGHT-CACHE-{index:02d}",
            "doc_role":"Manuscript",
            "p_idx":index,
            "find":f"old token {index}",
            "replace":f"new token {index}",
            "intent":"Replace one neutral token.",
        } for index in range(count)]
        plan = compile_revision_plan({
            "documents":{
                "Manuscript":{
                    "input_file":str(self.source),
                    "output_file":str(self.output),
                },
            },
            "intents":intents,
        })
        for item in plan["revision_items"]:
            target = item["targets"][0]
            replacement = target["replace"]
            target["replacement_format_map"] = [{
                "replacement_start":0,
                "replacement_end":len(replacement),
                "source_offset":0,
            }]

        original_zip = cli.zipfile.ZipFile
        counts = {"source_path":0,"memory":0}

        def counted_zip(file, *args, **kwargs):
            if isinstance(file, (str, Path)) and Path(file).expanduser().resolve() == self.source.resolve():
                counts["source_path"] += 1
            elif isinstance(file, io.BytesIO):
                counts["memory"] += 1
            return original_zip(file, *args, **kwargs)

        with patch.object(cli.zipfile, "ZipFile", side_effect=counted_zip):
            result = cli.preflight_plan(plan)
        self.assertTrue(result["passed"], result)
        self.assertLessEqual(counts["source_path"], 3, counts)
        # Three Source/Marked/Clean parses are cached by Preflight; the remaining
        # six package opens are fixed prepare/location bookkeeping, not per-target
        # format-preview parsing. Keep the whole-command bound constant at 9.
        self.assertLessEqual(counts["memory"], 9, counts)

    def test_source_run_italic_conflict_is_rejected_during_preflight_then_fixed_chain_passes(self):
        plan = self._plan()
        target = plan["revision_items"][0]["targets"][0]
        # Deliberately map newly inserted replacement text onto the local italic
        # source Run. Preflight must catch the unauthorized italic inheritance.
        target["replacement_format_map"] = [
            {"replacement_start":0,"replacement_end":len("gamma delta"),"source_offset":6},
        ]
        with self.assertRaisesRegex(ValueError, "PREFLIGHT_FORMAT_CONFLICT.*revision_item_id=REV-ITALIC-MAP.*italic"):
            cli.preflight_plan(plan)
        # Map the replacement to the baseline source Run instead; the full
        # Preflight -> Apply -> independent Verify chain must now pass.
        # Keep exact character correspondence: "de" and "ta" remain italic
        # from "beta", while the inserted "l" remains baseline.
        target["replacement_format_map"] = [
            {"replacement_start":0,"replacement_end":6,"source_offset":0},
            {"replacement_start":6,"replacement_end":8,"source_offset":6},
            {"replacement_start":8,"replacement_end":9,"source_offset":0},
            {"replacement_start":9,"replacement_end":11,"source_offset":8},
        ]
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
