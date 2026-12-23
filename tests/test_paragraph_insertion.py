from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from docx import Document
from docx.enum.style import WD_STYLE_TYPE

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import co_reviewer_cli as cli
from co_reviewer.plan_compiler import compile_revision_plan


class ParagraphInsertionTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.docx"
        self.output = self.root / "marked.docx"
        self.plan_path = self.root / "revision_plan.json"
        document = Document()
        anchor = document.add_paragraph("Anchor paragraph used for insertion.")
        anchor.style = "Heading 2"
        anchor.runs[0].bold = True
        document.add_paragraph("Unchanged trailing paragraph.")
        document.save(self.source)

    def tearDown(self):
        self.temp.cleanup()

    def _compile(self, position: str):
        return compile_revision_plan({
            "documents": {
                "Manuscript": {
                    "input_file": str(self.source),
                    "output_file": str(self.output),
                }
            },
            "intents": [{
                "id": "INS-001",
                "document": "Manuscript",
                "action": "insert_paragraph",
                "anchor_text": "Anchor paragraph used for insertion.",
                "position": position,
                "inserted_text": "New approved paragraph content.",
                "p_idx": 0,
                "intent": "Insert one approved paragraph adjacent to the exact anchor.",
            }],
        })

    def test_insert_paragraph_runs_through_preflight_approval_apply_and_verify(self):
        plan = self._compile("after")
        target = plan["revision_items"][0]["targets"][0]
        self.assertEqual(target["action"], "insert_paragraph")
        self.assertEqual(target["target_identity_mode"], "legacy_p_idx_explicit")

        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"])
        self.assertTrue(plan["revision_items"][0]["preflight_fingerprint"])
        self.assertTrue(target["location_phrase"])

        self.plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(self.plan_path),
            ids=["INS-001"],
            revision_ledger=None,
            actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))

        apply_reports = cli.apply_plan(plan, "Unit Test Author")
        self.assertEqual(len(apply_reports), 1)
        self.assertEqual(apply_reports[0]["results"][0]["action"], "insert_paragraph")
        self.assertEqual(apply_reports[0]["results"][0]["inserted_text"], "New approved paragraph content.")
        plan["revision_items"][0]["status"] = "applied"

        verification = cli.verify_apply_report(plan, apply_reports)
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(verification["targets_verified"], 1)

        import zipfile
        from co_reviewer.document_engine import NS, parse_xml, qn, visible_text

        with zipfile.ZipFile(self.output) as archive:
            root = parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(".//w:body//w:p", NS)
        visible = [visible_text(paragraph) for paragraph in paragraphs]
        self.assertEqual(visible, [
            "Anchor paragraph used for insertion.",
            "New approved paragraph content.",
            "Unchanged trailing paragraph.",
        ])
        inserted = paragraphs[1]
        style = inserted.find("w:pPr/w:pStyle", NS)
        self.assertIsNotNone(style)
        self.assertEqual(style.get(qn("val")), "Heading2")
        insertion = inserted.find("w:ins", NS)
        self.assertIsNotNone(insertion)
        inserted_run = insertion.find("w:r", NS)
        bold = inserted_run.find("w:rPr/w:b", NS)
        self.assertIsNotNone(bold)

    def test_before_insertion_is_ordered_before_anchor(self):
        from co_reviewer.document_engine import apply_document, parse_xml, qn, visible_text
        import hashlib
        import zipfile

        output = self.root / "before.docx"
        apply_document(
            str(self.source),
            str(output),
            [{
                "action": "insert_paragraph",
                "operation_id": "INS-BEFORE-001",
                "find": "Anchor paragraph used for insertion.",
                "replace": "Before anchor.",
                "anchor_text": "Anchor paragraph used for insertion.",
                "inserted_text": "Before anchor.",
                "position": "before",
                "p_idx": 0,
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
                "authorized_change": {"intent": "Insert a paragraph before the exact anchor."},
            }],
            "Unit Test Author",
        )
        with zipfile.ZipFile(output) as archive:
            root = parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(".//w:body//w:p", {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})
        self.assertEqual(visible_text(paragraphs[0]), "Before anchor.")
        self.assertEqual(visible_text(paragraphs[1]), "Anchor paragraph used for insertion.")
        marker = [
            node for node in root.findall(".//w:bookmarkStart", {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})
            if (node.get(qn("name")) or "").startswith("_CR_OP_")
        ]
        self.assertEqual(len(marker), 1)

    def test_operation_marker_prevents_reapplying_the_same_operation(self):
        import hashlib
        from co_reviewer.document_engine import apply_document

        first = self.root / "first_marked.docx"
        second = self.root / "second_marked.docx"
        edit = {
            "action": "insert_paragraph",
            "operation_id": "INS-IDEMPOTENT-001",
            "find": "Anchor paragraph used for insertion.",
            "replace": "One inserted paragraph.",
            "anchor_text": "Anchor paragraph used for insertion.",
            "inserted_text": "One inserted paragraph.",
            "position": "after",
            "p_idx": 0,
            "target_identity_mode": "legacy_p_idx_explicit",
            "source_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
            "authorized_change": {"intent": "Insert once.", "explicitly_authorized_insertions": []},
        }
        apply_document(str(self.source), str(first), [edit], "Unit Test Author")
        replay = dict(edit)
        replay["source_sha256"] = hashlib.sha256(first.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "IDEMPOTENT_INSERTION_BLOCKED"):
            apply_document(str(first), str(second), [replay], "Unit Test Author")

    def test_replacement_after_inserted_paragraph_is_verified_at_shifted_output_index(self):
        plan = compile_revision_plan({
            "documents": {
                "Manuscript": {
                    "input_file": str(self.source),
                    "output_file": str(self.output),
                }
            },
            "intents": [
                {
                    "id": "INS-SHIFT-001",
                    "document": "Manuscript",
                    "action": "insert_paragraph",
                    "anchor_text": "Anchor paragraph used for insertion.",
                    "position": "after",
                    "inserted_text": "Inserted before the original trailing paragraph.",
                    "p_idx": 0,
                    "intent": "Insert a new paragraph after the first source paragraph.",
                },
                {
                    "id": "REP-SHIFT-001",
                    "document": "Manuscript",
                    "find": "Unchanged trailing paragraph.",
                    "replace": "Revised trailing paragraph.",
                    "p_idx": 1,
                    "intent": "Revise the original trailing paragraph after insertion.",
                },
            ],
        })
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)

        self.plan_path.write_text(
            json.dumps(plan, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(self.plan_path),
            ids=["INS-SHIFT-001", "REP-SHIFT-001"],
            revision_ledger=None,
            actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))

        apply_reports = cli.apply_plan(plan, "Unit Test Author")
        self.assertEqual(len(apply_reports), 1)
        for item in plan["revision_items"]:
            item["status"] = "applied"

        verification = cli.verify_apply_report(plan, apply_reports)
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(verification["targets_verified"], 2)

        replacement_result = next(
            row for row in verification["results"]
            if row.get("action") == "replace"
        )
        self.assertEqual(replacement_result["source_p_idx"], 1)
        self.assertEqual(replacement_result["p_idx"], 2)

    def test_patch_operation_insertion_fields_round_trip(self):
        from co_reviewer.revision_models import PatchOperation

        operation = PatchOperation.from_mapping({
            "operation_id": "INS-MODEL-001",
            "document": "Manuscript",
            "input_file": str(self.source),
            "output_file": str(self.root / "model_marked.docx"),
            "part": "word/document.xml",
            "find": "Anchor paragraph used for insertion.",
            "replace": "Model-level inserted paragraph.",
            "p_idx": 0,
            "target_identity_mode": "legacy_p_idx_explicit",
            "action": "insert_paragraph",
            "anchor_text": "Anchor paragraph used for insertion.",
            "position": "before",
            "inserted_text": "Model-level inserted paragraph.",
            "inserted_format_map": [
                {"inserted_start": 0, "inserted_end": len("Model-level inserted paragraph."), "source_offset": 0},
            ],
            "source_comment_ids": ["C-INSERT-1"],
            "authorized_change": {"intent": "Insert one paragraph."},
        })
        restored = PatchOperation.from_mapping(operation.to_dict())
        self.assertEqual(restored.action, "insert_paragraph")
        self.assertEqual(restored.anchor_text, operation.anchor_text)
        self.assertEqual(restored.position, "before")
        self.assertEqual(restored.inserted_text, operation.inserted_text)
        self.assertEqual([dict(row) for row in restored.inserted_format_map], [
            {"inserted_start": 0, "inserted_end": len("Model-level inserted paragraph."), "source_offset": 0},
        ])
        legacy = restored.to_legacy_target()
        self.assertEqual(legacy["action"], "insert_paragraph")
        self.assertEqual(legacy["inserted_format_map"], [
            {"inserted_start": 0, "inserted_end": len("Model-level inserted paragraph."), "source_offset": 0},
        ])
        self.assertEqual(legacy["operation_id"], "INS-MODEL-001")

    def test_duplicate_operation_ids_are_rejected_before_any_write(self):
        import hashlib
        from co_reviewer.document_engine import apply_document

        output = self.root / "duplicate_ids.docx"
        edit = {
            "action": "insert_paragraph",
            "operation_id": "INS-DUPLICATE-001",
            "find": "Anchor paragraph used for insertion.",
            "replace": "Duplicate operation.",
            "anchor_text": "Anchor paragraph used for insertion.",
            "inserted_text": "Duplicate operation.",
            "position": "after",
            "p_idx": 0,
            "target_identity_mode": "legacy_p_idx_explicit",
            "source_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
            "authorized_change": {"intent": "Insert exactly once."},
        }
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OPERATION_ID"):
            apply_document(
                str(self.source), str(output), [dict(edit), dict(edit)], "Unit Test Author"
            )
        self.assertFalse(output.exists())

    def test_mixed_direct_run_format_anchor_fails_closed(self):
        import hashlib
        from co_reviewer.document_engine import apply_document

        source = self.root / "mixed_format.docx"
        output = self.root / "mixed_format_marked.docx"
        document = Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("Mixed ")
        bold = paragraph.add_run("format")
        bold.bold = True
        document.save(source)
        edit = {
            "action": "insert_paragraph",
            "operation_id": "INS-MIXED-FORMAT-001",
            "find": "Mixed format",
            "replace": "Inserted text.",
            "anchor_text": "Mixed format",
            "inserted_text": "Inserted text.",
            "position": "after",
            "p_idx": 0,
            "target_identity_mode": "legacy_p_idx_explicit",
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "authorized_change": {"intent": "Insert with an explicit format source."},
        }
        with self.assertRaisesRegex(ValueError, "PARAGRAPH_INSERTION_AMBIGUOUS_CHARACTER_FORMAT"):
            apply_document(str(source), str(output), [edit], "Unit Test Author")
        self.assertFalse(output.exists())

    def test_mixed_format_anchor_insertion_uses_explicit_source_run_map_through_verify(self):
        import zipfile
        from co_reviewer.document_engine import NS, parse_xml, visible_text

        source = self.root / "mapped_mixed_source.docx"
        output = self.root / "mapped_mixed_marked.docx"
        plan_path = self.root / "mapped_mixed_plan.json"
        document = Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("Author ")
        italic = paragraph.add_run("Journal Name")
        italic.italic = True
        paragraph.add_run(" ")
        bold = paragraph.add_run("1998")
        bold.bold = True
        paragraph.add_run(".").bold = True
        document.add_paragraph("Next paragraph.")
        document.save(source)

        anchor_text = "Author Journal Name 1998."
        inserted_text = "New Author: New Journal, 2024."
        spans = [
            {"inserted_start": 0, "inserted_end": 12, "source_offset": 0},
            {"inserted_start": 12, "inserted_end": 24, "source_offset": 7},
            {"inserted_start": 24, "inserted_end": len(inserted_text), "source_offset": 20},
        ]
        instruction = self.root / "insert_instruction.txt"
        instruction.write_text(
            "[T-01] Insert paragraph.\n- 修改为：\n  `" + inserted_text + "`\n",
            encoding="utf-8",
        )
        excerpt = "\n".join(instruction.read_text(encoding="utf-8").splitlines()[0:3])
        coverage = {
            "schema_version": "1.1",
            "source_instruction": {
                "file": str(instruction),
                "sha256": hashlib.sha256(instruction.read_bytes()).hexdigest(),
            },
            "requirements": [{
                "requirement_id": "REQ-T-01-INS", "task_id": "T-01",
                "source_line_start": 1, "source_line_end": 3,
                "source_locator": "L1–L3", "instruction_excerpt": excerpt,
                "status": "planned",
                "instruction_action": "insert", "instruction_polarity": "affirmative",
                "revision_targets": [{"revision_item_id": "INS-MAPPED-MIXED-001", "target_index": 0}],
            }],
        }
        plan = compile_revision_plan({
            "documents": {"Manuscript": {"input_file": str(source), "output_file": str(output)}},
            "intents": [{
                "id": "INS-MAPPED-MIXED-001", "document": "Manuscript",
                "action": "insert_paragraph", "anchor_text": anchor_text,
                "position": "after", "inserted_text": inserted_text,
                "inserted_format_map": spans, "p_idx": 0,
                "instruction_requirement_ids": ["REQ-T-01-INS"],
                "intent": "Insert a paragraph using explicitly selected source Run formatting.",
            }],
        }, instruction_coverage=coverage)
        self.assertEqual(plan["revision_items"][0]["targets"][0]["inserted_format_map"], spans)
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(plan_path), ids=["INS-MAPPED-MIXED-001"],
            revision_ledger=None, actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        apply_reports = cli.apply_plan(plan, "Unit Test Author")
        self.assertEqual(apply_reports[0]["results"][0]["inserted_format_map"], spans)
        plan["revision_items"][0]["status"] = "applied"
        verification = cli.verify_apply_report(plan, apply_reports)
        self.assertTrue(verification["passed"], verification)
        checks = verification["results"][0]["checks"]
        self.assertTrue(checks["inserted_format_map_source_resolved"])
        self.assertTrue(checks["inserted_format_map_matches_approved_plan"])
        self.assertTrue(checks["inserted_run_format_preserved"])

        with zipfile.ZipFile(output) as archive:
            root = parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(".//w:body//w:p", NS)
        runs = paragraphs[1].findall(".//w:ins/w:r", NS)
        self.assertEqual(
            "".join(node.text or "" for run in runs for node in run.findall("w:t", NS)),
            inserted_text,
        )
        self.assertTrue(any(run.find("w:rPr/w:i", NS) is not None for run in runs))
        self.assertTrue(any(run.find("w:rPr/w:b", NS) is not None for run in runs))
        self.assertEqual(visible_text(paragraphs[1]), inserted_text)

    def test_inserted_format_map_rejects_incomplete_or_out_of_anchor_offsets(self):
        import hashlib
        from co_reviewer.document_engine import apply_document

        source = self.root / "mapped_invalid_source.docx"
        document = Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("Regular ")
        italic = paragraph.add_run("italic")
        italic.italic = True
        document.save(source)
        for suffix, mapping in (
            ("incomplete", [{"inserted_start": 0, "inserted_end": 4, "source_offset": 0}]),
            ("out-of-range", [{"inserted_start": 0, "inserted_end": len("Inserted"), "source_offset": 99}]),
        ):
            output = self.root / f"invalid_{suffix}.docx"
            edit = {
                "action": "insert_paragraph", "operation_id": f"INS-MAP-{suffix}",
                "find": "Regular italic", "replace": "Inserted",
                "anchor_text": "Regular italic", "inserted_text": "Inserted",
                "inserted_format_map": mapping, "position": "after", "p_idx": 0,
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "authorized_change": {"intent": "Test strict insertion format-map validation."},
            }
            with self.assertRaises(ValueError):
                apply_document(str(source), str(output), [edit], "Unit Test Author")
            self.assertFalse(output.exists())

    def test_inserted_native_subscript_text_is_normalized_and_tracked(self):
        import hashlib
        import zipfile
        from co_reviewer.document_engine import NS, apply_document, parse_xml, qn, visible_text

        output = self.root / "native_subscript_marked.docx"
        inserted = "Na₂SO₄"
        apply_document(
            str(self.source),
            str(output),
            [{
                "action": "insert_paragraph",
                "operation_id": "INS-NATIVE-SCRIPT-001",
                "find": "Anchor paragraph used for insertion.",
                "replace": inserted,
                "anchor_text": "Anchor paragraph used for insertion.",
                "inserted_text": inserted,
                "position": "after",
                "p_idx": 0,
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
                "authorized_change": {
                    "intent": "Insert a formula with exact native subscript tokens.",
                    "explicitly_authorized_insertions": [
                        {"kind": "formula", "text": inserted},
                    ],
                },
            }],
            "Unit Test Author",
        )
        with zipfile.ZipFile(output) as archive:
            root = parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(".//w:body//w:p", NS)
        self.assertEqual(visible_text(paragraphs[1]), "Na2SO4")
        insertion = paragraphs[1].find("w:ins", NS)
        self.assertIsNotNone(insertion)
        subscript_runs = [
            run for run in insertion.findall(".//w:r", NS)
            if (
                (alignment := run.find("w:rPr/w:vertAlign", NS)) is not None
                and alignment.get(qn("val")) == "subscript"
            )
        ]
        self.assertEqual(
            ["".join(node.text or "" for node in run.findall("w:t", NS)) for run in subscript_runs],
            ["2", "4"],
        )


    def test_page_break_before_runs_through_full_lifecycle_and_clean_compile(self):
        import zipfile
        from co_reviewer.document_engine import NS, parse_xml, qn

        plan = compile_revision_plan({
            "documents": {"Manuscript": {"input_file": str(self.source), "output_file": str(self.output)}},
            "intents": [{
                "id": "INS-PAGE-BREAK",
                "document": "Manuscript",
                "action": "insert_paragraph",
                "anchor_text": "Anchor paragraph used for insertion.",
                "position": "after",
                "inserted_text": "New section starts here.",
                "page_break_before": True,
                "p_idx": 0,
                "intent": "Insert the approved paragraph at a new page.",
            }],
        })
        target = plan["revision_items"][0]["targets"][0]
        self.assertIs(target["page_break_before"], True)
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)

        self.plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(self.plan_path), ids=["INS-PAGE-BREAK"],
            revision_ledger=None, actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        apply_reports = cli.apply_plan(plan, "Unit Test Author")
        plan["revision_items"][0]["status"] = "applied"
        verification = cli.verify_apply_report(plan, apply_reports)
        self.assertTrue(verification["passed"], verification)

        with zipfile.ZipFile(self.output) as archive:
            marked_root = parse_xml(archive.read("word/document.xml"))
        marked_paragraphs = marked_root.findall(".//w:body//w:p", NS)
        marked_page_break = marked_paragraphs[1].find("w:pPr/w:pageBreakBefore", NS)
        self.assertIsNotNone(marked_page_break)
        self.assertNotIn(marked_page_break.get(qn("val"), "1").casefold(), {"0", "false", "off"})

        apply_report_path = self.root / "apply-report.json"
        apply_report_path.write_text(json.dumps(apply_reports, ensure_ascii=False, indent=2), encoding="utf-8")
        clean_path = self.root / "clean.docx"
        clean_report_path = self.root / "clean-report.json"
        clean_rc = cli.cmd_compile_clean_from_marked(SimpleNamespace(
            marked=str(self.output), out=str(clean_path), report=str(clean_report_path),
            revision_ledger=None, apply_report=str(apply_report_path), revision_ids=None,
        ))
        self.assertEqual(clean_rc, 0)
        with zipfile.ZipFile(clean_path) as archive:
            clean_root = parse_xml(archive.read("word/document.xml"))
        clean_paragraphs = clean_root.findall(".//w:body//w:p", NS)
        self.assertIsNotNone(clean_paragraphs[1].find("w:pPr/w:pageBreakBefore", NS))
        remaining_internal = [
            node for node in clean_root.findall(".//w:bookmarkStart", NS)
            if (node.get(qn("name")) or "").startswith("_CR_OP_")
        ]
        self.assertEqual(remaining_internal, [])

    def test_page_break_before_is_rejected_for_non_insert_action(self):
        with self.assertRaisesRegex(ValueError, "page_break_before"):
            compile_revision_plan({
                "documents": {"Manuscript": {"input_file": str(self.source), "output_file": str(self.output)}},
                "intents": [{
                    "id": "REPLACE-INVALID-PAGE-BREAK",
                    "document": "Manuscript",
                    "action": "replace",
                    "find": "Anchor paragraph",
                    "replace": "Updated anchor",
                    "p_idx": 0,
                    "page_break_before": True,
                    "intent": "This field is invalid for a replacement.",
                }],
            })

    def _run_formatting_lifecycle(self, source: Path, intent: dict, label: str):
        output = self.root / f"{label}-marked.docx"
        clean = self.root / f"{label}-clean.docx"
        plan_path = self.root / f"{label}-plan.json"
        apply_report_path = self.root / f"{label}-apply-report.json"
        clean_report_path = self.root / f"{label}-clean-report.json"
        plan = compile_revision_plan({
            "documents": {"Manuscript": {"input_file": str(source), "output_file": str(output)}},
            "intents": [dict(intent, document="Manuscript")],
        })
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(plan_path), ids=[intent["id"]], revision_ledger=None,
            actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        apply_reports = cli.apply_plan(plan, "Unit Test Author")
        self.assertEqual(len(apply_reports), 1)
        plan["revision_items"][0]["status"] = "applied"
        verification = cli.verify_apply_report(plan, apply_reports)
        self.assertTrue(verification["passed"], verification)
        apply_report_path.write_text(json.dumps(apply_reports, ensure_ascii=False, indent=2), encoding="utf-8")
        clean_rc = cli.cmd_compile_clean_from_marked(SimpleNamespace(
            marked=str(output), out=str(clean), report=str(clean_report_path),
            revision_ledger=None, apply_report=str(apply_report_path), revision_ids=None,
        ))
        self.assertEqual(clean_rc, 0)
        return output, clean, plan, apply_reports, verification

    def _paragraphs_from_docx(self, path: Path):
        import zipfile
        from co_reviewer.document_engine import NS, parse_xml
        with zipfile.ZipFile(path) as archive:
            root = parse_xml(archive.read("word/document.xml"))
        return root.findall(".//w:body//w:p", NS)

    def test_body_template_after_bold_heading_inherits_non_bold_body_format_in_full_lifecycle(self):
        from docx import Document
        from co_reviewer.document_engine import NS, qn, visible_text

        source = self.root / "format-source-body.docx"
        document = Document()
        heading = document.add_paragraph("Bold heading")
        heading.style = "Heading 2"
        heading.runs[0].bold = True
        template = document.add_paragraph("Ordinary body template.")
        # Normal is the implicit default style and python-docx emits an empty w:pPr.
        # Use a non-default body style so this test exercises a real copied w:pStyle.
        template.style = "Body Text"
        document.add_paragraph("Unchanged trailing paragraph.")
        document.save(source)

        output, clean, _plan, _reports, verification = self._run_formatting_lifecycle(
            source,
            {
                "id": "INS-BODY-TEMPLATE",
                "action": "insert_paragraph",
                "anchor_text": "Bold heading",
                "position": "after",
                "inserted_text": "Inserted ordinary body paragraph.",
                "p_idx": 0,
                "format_source_p_idx": 1,
                "intent": "Insert a non-bold body paragraph after a bold heading using a body template.",
            },
            "body-template",
        )
        self.assertTrue(verification["passed"])
        source_paragraphs = self._paragraphs_from_docx(source)
        for docx_path in (output, clean):
            paragraphs = self._paragraphs_from_docx(docx_path)
            inserted = paragraphs[1]
            self.assertEqual(visible_text(inserted), "Inserted ordinary body paragraph.")
            self.assertEqual(
                inserted.find("w:pPr", NS) is not None,
                source_paragraphs[1].find("w:pPr", NS) is not None,
            )
            self.assertEqual(
                inserted.find("w:pPr", NS).find("w:pStyle", NS).get(qn("val")),
                source_paragraphs[1].find("w:pPr/w:pStyle", NS).get(qn("val")),
            )
            runs = inserted.findall(".//w:r", NS)
            self.assertTrue(runs)
            self.assertTrue(all(run.find("w:rPr/w:b", NS) is None for run in runs))
            self.assertTrue(all(run.find("w:rPr/w:bCs", NS) is None for run in runs))

    def test_explicit_bold_false_after_heading_writes_direct_off_state_in_full_lifecycle(self):
        from co_reviewer.document_engine import NS, qn

        output, clean, _plan, _reports, verification = self._run_formatting_lifecycle(
            self.source,
            {
                "id": "INS-BOLD-OFF",
                "action": "insert_paragraph",
                "anchor_text": "Anchor paragraph used for insertion.",
                "position": "after",
                "inserted_text": "Ordinary text with explicit bold off.",
                "p_idx": 0,
                "inserted_run_properties": {"bold": False},
                "intent": "Insert ordinary text and explicitly disable inherited bold.",
            },
            "bold-off",
        )
        self.assertTrue(verification["passed"])
        for docx_path in (output, clean):
            inserted = self._paragraphs_from_docx(docx_path)[1]
            runs = inserted.findall(".//w:r", NS)
            self.assertTrue(runs)
            for run in runs:
                bold = run.find("w:rPr/w:b", NS)
                bold_cs = run.find("w:rPr/w:bCs", NS)
                self.assertIsNotNone(bold)
                self.assertIsNotNone(bold_cs)
                self.assertEqual(bold.get(qn("val")), "0")
                self.assertEqual(bold_cs.get(qn("val")), "0")

    def test_bold_black_heading_after_body_writes_exact_run_overrides_in_full_lifecycle(self):
        from docx import Document
        from co_reviewer.document_engine import NS, qn, visible_text

        source = self.root / "format-source-heading.docx"
        document = Document()
        body = document.add_paragraph("Ordinary body paragraph.")
        body.style = "Normal"
        document.add_paragraph("Following body paragraph.")
        document.save(source)

        output, clean, _plan, _reports, verification = self._run_formatting_lifecycle(
            source,
            {
                "id": "INS-BOLD-BLACK",
                "action": "insert_paragraph",
                "anchor_text": "Ordinary body paragraph.",
                "position": "after",
                "inserted_text": "New bold black heading.",
                "p_idx": 0,
                "inserted_run_properties": {"bold": True, "color": "000000"},
                "intent": "Insert a heading with explicit bold and black direct Run properties.",
            },
            "bold-black",
        )
        self.assertTrue(verification["passed"])
        for docx_path in (output, clean):
            inserted = self._paragraphs_from_docx(docx_path)[1]
            self.assertEqual(visible_text(inserted), "New bold black heading.")
            runs = inserted.findall(".//w:r", NS)
            self.assertTrue(runs)
            for run in runs:
                self.assertEqual(len(run.findall("w:rPr/w:b", NS)), 1)
                self.assertEqual(len(run.findall("w:rPr/w:bCs", NS)), 1)
                self.assertIsNone(run.find("w:rPr/w:b", NS).get(qn("val")))
                self.assertIsNone(run.find("w:rPr/w:bCs", NS).get(qn("val")))
                self.assertEqual(run.find("w:rPr/w:color", NS).get(qn("val")), "000000")

    def test_inserted_format_map_offsets_are_resolved_against_explicit_format_source_paragraph(self):
        from docx import Document
        from co_reviewer.document_engine import NS, visible_text

        source = self.root / "format-map-source.docx"
        document = Document()
        document.add_paragraph("Title")
        template = document.add_paragraph()
        template.add_run("Normal prefix ")
        template.add_run("Italic tail").italic = True
        document.add_paragraph("Trailing paragraph.")
        document.save(source)
        inserted_text = "ITALIC regular"
        mapping = [
            {"inserted_start": 0, "inserted_end": 6, "source_offset": 14},
            {"inserted_start": 6, "inserted_end": len(inserted_text), "source_offset": 0},
        ]
        output, clean, plan, _reports, verification = self._run_formatting_lifecycle(
            source,
            {
                "id": "INS-FORMAT-MAP-SOURCE",
                "action": "insert_paragraph",
                "anchor_text": "Title",
                "position": "after",
                "inserted_text": inserted_text,
                "format_source_p_idx": 1,
                "inserted_format_map": mapping,
                "p_idx": 0,
                "intent": "Resolve insertion Run offsets in the separate mixed-format body template.",
            },
            "format-map-source",
        )
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(plan["revision_items"][0]["targets"][0]["inserted_format_map"], mapping)
        for docx_path in (output, clean):
            inserted = self._paragraphs_from_docx(docx_path)[1]
            runs = inserted.findall(".//w:r", NS)
            self.assertEqual("".join("".join(node.text or "" for node in run.findall("w:t", NS)) for run in runs), inserted_text)
            self.assertTrue(runs[0].find("w:rPr/w:i", NS) is not None)
            self.assertIsNone(runs[-1].find("w:rPr/w:i", NS))

    def test_new_insertion_fields_and_run_properties_fail_closed_when_invalid(self):
        def compile_with(intent):
            return compile_revision_plan({
                "documents": {"Manuscript": {"input_file": str(self.source), "output_file": str(self.output)}},
                "intents": [dict(intent, document="Manuscript")],
            })

        replace_base = {
            "id": "REPLACE-INVALID-INSERTION-FIELD",
            "action": "replace",
            "find": "Anchor paragraph used for insertion.",
            "replace": "Updated paragraph.",
            "p_idx": 0,
            "intent": "Invalid field must not pass through an ordinary replacement.",
        }
        for field, value in (
            ("format_source_p_idx", 0),
            ("inserted_run_properties", {"bold": False}),
        ):
            with self.subTest(non_insert_field=field):
                with self.assertRaisesRegex(ValueError, field):
                    compile_with(dict(replace_base, **{field: value}))

        insert_base = {
            "id": "INSERT-INVALID-RUN-PROPS",
            "action": "insert_paragraph",
            "anchor_text": "Anchor paragraph used for insertion.",
            "position": "after",
            "inserted_text": "Inserted paragraph.",
            "p_idx": 0,
            "intent": "Invalid property values must fail closed.",
        }
        invalid_insertions = (
            ({"inserted_run_properties": {"color": "#000000"}}, "color"),
            ({"inserted_run_properties": {"font_name": "Arial"}}, "unsupported"),
            ({"inserted_run_properties": {"bold": 1}}, "bold"),
            ({"format_source_p_idx": True}, "format_source_p_idx"),
            ({"format_source_p_idx": 99}, "outside"),
        )
        for extra, message in invalid_insertions:
            with self.subTest(invalid_fields=extra):
                with self.assertRaisesRegex(ValueError, message):
                    compile_with(dict(insert_base, **extra))


if __name__ == "__main__":
    unittest.main()
