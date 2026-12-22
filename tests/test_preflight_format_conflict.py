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
        # Delivery Marked normalization adds two fixed in-memory ZIP opens
        # (comment stripping plus its output validation); retain a constant
        # whole-command bound rather than a per-target allowance.
        self.assertLessEqual(counts["memory"], 11, counts)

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


    def _script_fixture_plan(self, *, linked_format_target, include_italic_conflict=False):
        old_text = (
            "Detailed source prose begins with H2 and continues through the long "
            "scientific paragraph describing P3 before the concluding reference "
            "Q4 with a final explanatory sentence."
        )
        new_text = (
            "Updated and substantially expanded prose begins with H2 and continues "
            "through a longer scientific paragraph carefully describing P3 before "
            "the concluding reference Q4 with a final explanatory sentence."
        )
        script_chunks = [
            ("Detailed source prose begins with ", {}),
            ("H2", {"vertAlign": "subscript"}),
            (" and continues through the long scientific paragraph describing ", {}),
            ("P3", {"vertAlign": "superscript"}),
            (" before the concluding reference ", {}),
            ("Q4", {}),
            (" with a final explanatory sentence.", {}),
        ]
        paragraphs = [script_chunks]
        intents = [{
            "id": "REV-PREFLIGHT-SCRIPT",
            "doc_role": "Manuscript",
            "p_idx": 0,
            "find": old_text,
            "replace": new_text,
            "intent": "Revise long technical prose while retaining exact native script formatting.",
        }]
        if include_italic_conflict:
            paragraphs.append([
                ("alpha ", {}),
                ("beta", {"i": True}),
                (" tail", {}),
            ])
            intents.append({
                "id": "REV-PREFLIGHT-ITALIC-CONFLICT",
                "doc_role": "Manuscript",
                "p_idx": 1,
                "find": "alpha beta",
                "replace": "gamma delta",
                "intent": "Replace a neutral source phrase.",
            })
        make_styled_docx(self.source, paragraphs)
        plan = compile_revision_plan({
            "documents": {
                "Manuscript": {
                    "input_file": str(self.source),
                    "output_file": str(self.output),
                },
            },
            "intents": intents,
        })
        first_item = plan["revision_items"][0]
        primary = first_item["targets"][0]

        h2_out, p3_out, q4_out = (
            new_text.index("H2"),
            new_text.index("P3"),
            new_text.index("Q4"),
        )
        h2_src, p3_src, q4_src = (
            old_text.index("H2"),
            old_text.index("P3"),
            old_text.index("Q4"),
        )
        primary["replacement_format_map"] = [
            {"replacement_start": 0, "replacement_end": h2_out, "source_offset": 0},
            {"replacement_start": h2_out, "replacement_end": h2_out + 2, "source_offset": h2_src},
            {
                "replacement_start": h2_out + 2,
                "replacement_end": p3_out,
                "source_offset": old_text.index(" and continues"),
            },
            {"replacement_start": p3_out, "replacement_end": p3_out + 2, "source_offset": p3_src},
            {
                "replacement_start": p3_out + 2,
                "replacement_end": q4_out,
                "source_offset": old_text.index(" before the concluding"),
            },
            {"replacement_start": q4_out, "replacement_end": q4_out + 2, "source_offset": q4_src},
            {
                "replacement_start": q4_out + 2,
                "replacement_end": len(new_text),
                "source_offset": old_text.index(" with a final"),
            },
        ]
        primary["two_pass"] = True
        primary["format_authorization"] = {
            "intent": "Authorize the exact inline and script formatting operations.",
            "semantic_profile_sha256": "b" * 64,
            "format_zone": "body",
        }
        primary["format_operations"] = [{
            "find": "carefully",
            "properties": {"i": True},
            "scope_find": new_text,
            "scope_offset": new_text.index("carefully"),
        }]

        if linked_format_target:
            linked = dict(primary)
            linked.pop("replacement_format_map", None)
            linked.update({
                "target_id": "REV-PREFLIGHT-SCRIPT:linked-format",
                "find": new_text,
                "replace": new_text,
                "two_pass": False,
                "format_authorization": {
                    "intent": "Apply subscript to the exact terminal scientific token."
                },
                "format_operations": [{
                    "find": "Q4",
                    "properties": {"vertAlign": "subscript"},
                    "scope_find": new_text,
                    "scope_offset": q4_out,
                }],
                "applies_to_target_index": 0,
            })
            primary["target_id"] = "REV-PREFLIGHT-SCRIPT:prose"
            first_item["targets"].append(linked)
        else:
            primary["format_operations"].append({
                "find": "Q4",
                "properties": {"vertAlign": "subscript"},
                "scope_find": new_text,
                "scope_offset": q4_out,
            })

        if include_italic_conflict:
            conflicting_item = plan["revision_items"][1]
            conflicting_target = conflicting_item["targets"][0]
            conflicting_target["replacement_format_map"] = [{
                "replacement_start": 0,
                "replacement_end": len("gamma delta"),
                "source_offset": len("alpha "),
            }]
            # This regression is intentionally one RevisionItem with two ordered
            # targets: a legal script-preserving target followed by a real italic
            # inheritance conflict.
            first_item["targets"].append(conflicting_target)
            plan["revision_items"] = [first_item]
        return plan, new_text

    @staticmethod
    def _paragraph_script_profile(payload, paragraph_index=0):
        with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
            root = cli.parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(".//w:body//w:p", cli.NS)
        paragraph = paragraphs[paragraph_index]
        profile = []
        for run in paragraph.findall(".//w:r", cli.NS):
            run_text = "".join(node.text or "" for node in run.findall(".//w:t", cli.NS))
            if not run_text:
                continue
            vertical = run.find("w:rPr/w:vertAlign", cli.NS)
            alignment = vertical.get(cli.qn("val")) if vertical is not None else None
            alignment = alignment or "baseline"
            profile.extend((character, alignment) for character in run_text)
        return profile

    def test_linked_pass2_script_preview_matches_apply_clean_with_rpr_change(self):
        plan, new_text = self._script_fixture_plan(linked_format_target=True)
        prepared_payloads = []
        delivered_marked_payloads = []
        original_prepare = cli.prepare_document
        original_strip_comments = cli.strip_docx_comments_bytes

        def capture_prepared(*args, **kwargs):
            prepared = original_prepare(*args, **kwargs)
            prepared_payloads.append(prepared["payload"])
            return prepared

        def capture_delivery_marked(payload):
            cleaned, hygiene = original_strip_comments(payload)
            delivered_marked_payloads.append(cleaned)
            return cleaned, hygiene

        with patch.object(cli, "prepare_document", side_effect=capture_prepared), patch.object(
            cli, "strip_docx_comments_bytes", side_effect=capture_delivery_marked
        ):
            preflight = cli.preflight_plan(plan)

        self.assertTrue(preflight["passed"], preflight)
        self.assertEqual(len(prepared_payloads), 1)
        self.assertEqual(len(delivered_marked_payloads), 1)
        preview_clean = cli.accepted_view_docx_bytes(delivered_marked_payloads[0])

        plan_path = self.root / "linked-script-plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        self.assertEqual(cli.cmd_approve_plan(SimpleNamespace(
            plan=str(plan_path),
            ids=["REV-PREFLIGHT-SCRIPT"],
            revision_ledger=None,
            actor="Wave2.3 linked script test",
        )), 0)
        approved = json.loads(plan_path.read_text(encoding="utf-8"))
        reports = cli.apply_plan(approved, "Wave2.3 linked script test")
        for item in approved["revision_items"]:
            item["status"] = "applied"
        verification = cli.verify_apply_report(approved, reports)
        self.assertTrue(verification["passed"], verification)
        self.assertTrue(all(row["status"] == "verified" for row in verification["results"]))

        actual_marked = self.output.read_bytes()
        actual_clean = cli.accepted_view_docx_bytes(actual_marked)
        preview_profile = self._paragraph_script_profile(preview_clean)
        actual_profile = self._paragraph_script_profile(actual_clean)
        self.assertEqual("".join(character for character, _alignment in preview_profile), new_text)
        self.assertEqual(preview_profile, actual_profile)

        for token, expected in (
            ("H2", "subscript"),
            ("P3", "superscript"),
            ("Q4", "subscript"),
        ):
            with self.subTest(token=token):
                actual_text = "".join(character for character, _alignment in actual_profile)
                token_start = actual_text.index(token)
                token_alignments = [
                    alignment
                    for _character, alignment in actual_profile[token_start:token_start + len(token)]
                ]
                self.assertEqual(token_alignments, [expected, expected])

        # The Pass-2 edit is made inside w:ins and must retain its native
        # formatting history snapshot; accepted-view projection then removes it.
        with zipfile.ZipFile(io.BytesIO(actual_marked), "r") as archive:
            marked_root = cli.parse_xml(archive.read("word/document.xml"))
        q4_runs = [
            run
            for inserted in marked_root.findall(".//w:ins", cli.NS)
            for run in inserted.findall(".//w:r", cli.NS)
            if "".join(node.text or "" for node in run.findall(".//w:t", cli.NS)) == "Q4"
        ]
        self.assertEqual(len(q4_runs), 1)
        q4_rpr = q4_runs[0].find("w:rPr", cli.NS)
        self.assertIsNotNone(q4_rpr)
        self.assertIsNotNone(q4_rpr.find("w:rPrChange", cli.NS))

    def test_two_target_preflight_allows_script_target_then_reports_later_italic_conflict(self):
        plan, _new_text = self._script_fixture_plan(
            linked_format_target=False,
            include_italic_conflict=True,
        )
        item = plan["revision_items"][0]
        self.assertEqual(len(item["targets"]), 2)
        later_conflict = item["targets"].pop()

        first_only = cli.preflight_plan(plan)
        self.assertTrue(first_only["passed"], first_only)

        item["targets"].append(later_conflict)
        with self.assertRaisesRegex(
            ValueError,
            r"PREFLIGHT_FORMAT_CONFLICT: revision_item_id=REV-PREFLIGHT-SCRIPT "
            r"target_index=1.*italic",
        ):
            cli.preflight_plan(plan)


if __name__ == "__main__":
    unittest.main()
