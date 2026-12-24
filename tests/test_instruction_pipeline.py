import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import co_reviewer_cli as cli
import co_reviewer.instruction_pipeline as pipeline
from co_reviewer.instruction_analysis import analysis_sha256
from co_reviewer.instruction_coverage import instruction_coverage_sha256


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def q(local):
    return f"{{{W}}}{local}"


def make_docx(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root = ET.Element(q("document"))
    body = ET.SubElement(root, q("body"))
    paragraph = ET.SubElement(body, q("p"))
    run = ET.SubElement(paragraph, q("r"))
    ET.SubElement(run, q("t")).text = text
    ET.SubElement(body, q("sectPr"))
    members = {
        "[Content_Types].xml": (
            b'<?xml version="1.0"?>'
            b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>'
        ),
        "word/document.xml": ET.tostring(root, encoding="utf-8", xml_declaration=True),
        "word/_rels/document.xml.rels": (
            b'<?xml version="1.0"?>'
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>'
        ),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in members.items():
            archive.writestr(name, value)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class InstructionPipelineFixture:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.round_root = self.root / "round"
        self.input_dir = self.round_root / "input"
        self.plan_dir = self.round_root / "plan"
        self.reports_dir = self.round_root / "reports"
        self.input_dir.mkdir(parents=True)
        self.plan_dir.mkdir()
        self.reports_dir.mkdir()
        self.batch_dir = self.root / "batches" / "instruction-001"

        self.instruction_original = self.root / "author-instructions.txt"
        self.instruction_copy = self.input_dir / "author-instructions.txt"
        instruction_text = (
            "T-MAN: replace old phrase with *new phrase* in Manuscript.\n"
            "T-SI: replace alpha with *beta* in SI.\n"
        )
        self.instruction_original.write_text(instruction_text, encoding="utf-8")
        self.instruction_copy.write_text(instruction_text, encoding="utf-8")
        self.manuscript = self.input_dir / "Manuscript.docx"
        self.si = self.input_dir / "SI.docx"
        make_docx(self.manuscript, "The old phrase remains in this manuscript.")
        make_docx(self.si, "The alpha compound is described here.")

        self.analysis_path = self.round_root / "instruction_analysis.json"
        self.intents_path = self.round_root / "intents.json"
        self.coverage_path = self.round_root / "instruction_coverage.json"
        self.assessment_path = self.round_root / "instruction_authorization_assessment.json"
        self._write_source_artifacts()

    def _write_source_artifacts(self):
        instruction_sha = sha(self.instruction_copy)
        rows = [
            {
                "requirement_id": "REQ-T-MAN-EDIT",
                "instruction_action": "replace",
                "instruction_polarity": "affirmative",
                "instruction_object": "the exact Manuscript phrase",
                "source_line_start": 1,
                "source_line_end": 1,
                "source_locator": "L1–L1",
                "instruction_excerpt": "T-MAN: replace old phrase with *new phrase* in Manuscript.",
            },
            {
                "requirement_id": "REQ-T-SI-EDIT",
                "instruction_action": "replace",
                "instruction_polarity": "affirmative",
                "instruction_object": "the exact SI phrase",
                "source_line_start": 2,
                "source_line_end": 2,
                "source_locator": "L2–L2",
                "instruction_excerpt": "T-SI: replace alpha with *beta* in SI.",
            },
        ]
        analysis = {
            "schema_version": "1.0",
            "source_instruction": {
                "file": str(self.instruction_copy.resolve()),
                "sha256": instruction_sha,
            },
            "analyses": rows,
        }
        analysis["analysis_sha256"] = analysis_sha256(analysis)
        self.analysis_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")

        coverage = {
            "schema_version": "1.1",
            "source_instruction": {
                "file": str(self.instruction_copy.resolve()),
                "sha256": instruction_sha,
            },
            "requirements": [
                {
                    **rows[0],
                    "task_id": "T-MAN",
                    "status": "planned",
                    "revision_targets": [
                        {"revision_item_id": "T-MAN", "target_index": 0},
                        {"revision_item_id": "T-MAN", "target_index": 1},
                    ],
                },
                {
                    **rows[1],
                    "task_id": "T-SI",
                    "status": "planned",
                    "revision_targets": [
                        {"revision_item_id": "T-SI", "target_index": 0},
                        {"revision_item_id": "T-SI", "target_index": 1},
                    ],
                },
            ],
        }
        coverage["coverage_sha256"] = instruction_coverage_sha256(coverage)
        self.coverage_path.write_text(json.dumps(coverage, ensure_ascii=False, indent=2), encoding="utf-8")

        assessment = {
            "schema_version": "1.0",
            "status": "eligible",
            "preflight_plan_sha256": None,
            "source_instruction_sha256": instruction_sha,
            "coverage_sha256": coverage["coverage_sha256"],
            "reviewed_requirement_ids": ["REQ-T-MAN-EDIT", "REQ-T-SI-EDIT"],
            "reviewed_target_refs": [
                {"revision_item_id": "T-MAN", "target_index": 0},
                {"revision_item_id": "T-MAN", "target_index": 1},
                {"revision_item_id": "T-SI", "target_index": 0},
                {"revision_item_id": "T-SI", "target_index": 1},
            ],
            "unresolved_conflicts": [],
            "uncovered_requirements": [],
            "out_of_scope_targets": [],
            "unresolved_questions": [],
        }
        self.assessment_path.write_text(json.dumps(assessment, ensure_ascii=False, indent=2), encoding="utf-8")

        intents = {
            "documents": {
                "Manuscript": {
                    "input_file": str(self.manuscript.resolve()),
                    "output_file": str((self.batch_dir / "output" / "Manuscript.marked.docx").resolve()),
                },
                "SI": {
                    "input_file": str(self.si.resolve()),
                    "output_file": str((self.batch_dir / "output" / "SI.marked.docx").resolve()),
                },
            },
            "intents": [
                {
                    "id": "T-MAN",
                    "doc_role": "Manuscript",
                    "reviewer": "Author Instruction",
                    "find": "old phrase",
                    "replace": "*new phrase*",
                    "intent": "Replace only the exact Manuscript phrase requested by the author.",
                    "instruction_requirement_ids": ["REQ-T-MAN-EDIT"],
                },
                {
                    "id": "T-SI",
                    "doc_role": "SI",
                    "reviewer": "Author Instruction",
                    "find": "alpha",
                    "replace": "*beta*",
                    "intent": "Replace only the exact SI phrase requested by the author.",
                    "instruction_requirement_ids": ["REQ-T-SI-EDIT"],
                },
            ],
        }
        self.intents_path.write_text(json.dumps(intents, ensure_ascii=False, indent=2), encoding="utf-8")

        round_manifest = {
            "schema_version": "1.0",
            "review_round_id": "instruction-pipeline-test",
            "mode": "instruction_only",
            "workspace": str(self.round_root.resolve()),
            "source_instruction": {
                "path": str(self.instruction_original.resolve()),
                "sha256": instruction_sha,
                "file": str(self.instruction_copy.resolve()),
                "file_sha256": instruction_sha,
            },
            "directories": {
                "input": str(self.input_dir.resolve()),
                "plan": str(self.plan_dir.resolve()),
                "reports": str(self.reports_dir.resolve()),
            },
            "source_files": [
                {
                    "role": "Manuscript",
                    "original_file": str(self.manuscript.resolve()),
                    "original_sha256": sha(self.manuscript),
                    "file": str(self.manuscript.resolve()),
                    "sha256": sha(self.manuscript),
                },
                {
                    "role": "SI",
                    "original_file": str(self.si.resolve()),
                    "original_sha256": sha(self.si),
                    "file": str(self.si.resolve()),
                    "sha256": sha(self.si),
                },
            ],
            "artifacts": {},
        }
        (self.round_root / "round_manifest.json").write_text(
            json.dumps(round_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def prepare(self):
        return cli.main([
            "prepare-instruction-batch",
            "--round-root", str(self.round_root),
            "--instruction-analysis", str(self.analysis_path),
            "--intents", str(self.intents_path),
            "--batch-dir", str(self.batch_dir),
        ])

    def execute(self):
        return cli.main(["execute-instruction-batch", "--batch-dir", str(self.batch_dir)])

    def classify_candidates(self):
        path = self.batch_dir / "reports" / "final_markup_audit.candidates.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        for item in payload.get("candidates", []):
            token = item.get("exact_token", "")
            visible = item.get("payload") or token.strip("*^~")
            item["classification"] = "formatting_syntax"
            item["expected_visible_text"] = visible
            item["expected_format"] = {"italic": True}
            if item.get("scope") == "instruction":
                item["target_ref"] = {
                    "revision_item_id": "T-MAN" if "new phrase" in token else "T-SI",
                    "target_index": 0,
                }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload

    def close(self):
        self.temp.cleanup()


class InstructionPipelineTests(unittest.TestCase):
    def setUp(self):
        self.fixture = InstructionPipelineFixture()

    def tearDown(self):
        self.fixture.close()

    def test_three_step_multi_document_lifecycle_reaches_ready(self):
        fixture = self.fixture
        self.assertEqual(fixture.prepare(), 0)
        prepared = json.loads((fixture.batch_dir / "batch_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(prepared["status"], "prepared")
        self.assertTrue((fixture.batch_dir / "instruction_based_authorization.json").is_file())

        self.assertEqual(fixture.execute(), 0)
        executed = json.loads((fixture.batch_dir / "batch_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(executed["status"], "executed")
        self.assertEqual(len(executed["document_deliveries"]), 4)
        self.assertGreaterEqual(executed["candidate_count"], 2)
        fixture.classify_candidates()

        from co_reviewer import final_gate as final_gate_module
        official_evaluate = final_gate_module.evaluate_final_gate

        def test_only_word_com_isolation(**kwargs):
            kwargs["skip_word_com"] = True
            return official_evaluate(**kwargs)

        with patch.object(final_gate_module, "evaluate_final_gate", side_effect=test_only_word_com_isolation):
            self.assertEqual(
                cli.main(["deliver-instruction-batch", "--batch-dir", str(fixture.batch_dir)]),
                0,
            )

        final_audit = json.loads(
            (fixture.batch_dir / "reports" / "final_markup_audit.json").read_text(encoding="utf-8")
        )
        final_gate = json.loads(
            (fixture.batch_dir / "reports" / "final_gate_report.json").read_text(encoding="utf-8")
        )
        self.assertTrue(final_audit["gate_passed"], final_audit)
        self.assertEqual(final_audit["failed"], 0)
        self.assertEqual(final_audit["unresolved"], 0)
        self.assertEqual(final_gate["verdict"], "READY", final_gate.get("blockers"))
        self.assertEqual(final_gate["gates"]["markup_audit"], "PASS")

        manifest = json.loads((fixture.batch_dir / "batch_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "delivered")
        for record in manifest["document_deliveries"]:
            docx = Path(record["path"])
            with zipfile.ZipFile(docx) as archive:
                xml = ET.fromstring(archive.read("word/document.xml"))
            if record["kind"] == "marked":
                inserts = xml.findall(".//" + q("ins"))
                deletes = xml.findall(".//" + q("del"))
                self.assertTrue(inserts, docx)
                self.assertTrue(deletes, docx)
                authors = {
                    node.get(q("author"))
                    for node in inserts + deletes
                }
                self.assertEqual(authors, {"Wang Chunli"})
            else:
                bookmark_names = [
                    node.get(q("name"), "")
                    for node in xml.findall(".//" + q("bookmarkStart"))
                ]
                self.assertFalse(
                    any(name.startswith("_CR_OP_") for name in bookmark_names),
                    f"Internal _CR_OP_* bookmark leaked into Clean: {docx}",
                )

    def test_preflight_failure_stops_before_authorization_and_keeps_diagnostic(self):
        fixture = self.fixture
        original = pipeline._run_cli
        called = []

        def fail_preflight(command):
            called.append(command[0])
            if command[0] == "preflight-plan":
                return 17
            return original(command)

        with patch.object(pipeline, "_run_cli", side_effect=fail_preflight):
            result = fixture.prepare()
        self.assertNotEqual(result, 0)
        self.assertIn("preflight-plan", called)
        self.assertNotIn("authorize-instruction-plan", called)
        self.assertFalse((fixture.batch_dir / "instruction_based_authorization.json").exists())
        manifest = json.loads((fixture.batch_dir / "batch_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "failed")
        self.assertEqual(manifest["failure"]["step"], "preflight-plan")
        self.assertTrue(Path(manifest["failure"]["diagnostic"]).is_file())

    def test_unresolved_candidate_blocks_delivery_before_final_gate(self):
        fixture = self.fixture
        self.assertEqual(fixture.prepare(), 0)
        self.assertEqual(fixture.execute(), 0)
        called = []
        original = pipeline._run_cli

        def track_final_gate(command):
            called.append(command[0])
            return original(command)

        with patch.object(pipeline, "_run_cli", side_effect=track_final_gate):
            result = cli.main(["deliver-instruction-batch", "--batch-dir", str(fixture.batch_dir)])
        self.assertNotEqual(result, 0)
        self.assertIn("finalize-markup-audit", called)
        self.assertNotIn("final-gate", called)
        audit = json.loads(
            (fixture.batch_dir / "reports" / "final_markup_audit.json").read_text(encoding="utf-8")
        )
        self.assertGreater(audit["unresolved"], 0)
        manifest = json.loads((fixture.batch_dir / "batch_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "failed")


if __name__ == "__main__":
    unittest.main()
