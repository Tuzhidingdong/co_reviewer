import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import co_reviewer_cli as cli
from co_reviewer.markup_audit import finalize_markup_audit, scan_markup_audit


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def q(local):
    return f"{{{W}}}{local}"


def make_docx(path: Path, text: str, *, italic: bool = False) -> None:
    root = ET.Element(q("document"))
    body = ET.SubElement(root, q("body"))
    paragraph = ET.SubElement(body, q("p"))
    run = ET.SubElement(paragraph, q("r"))
    if italic:
        rpr = ET.SubElement(run, q("rPr"))
        ET.SubElement(rpr, q("i"))
    text_node = ET.SubElement(run, q("t"))
    text_node.text = text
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


class MarkupAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.instruction = self.root / "instructions.txt"
        self.instruction.write_text(
            "Please render *omega* in italics.\n", encoding="utf-8"
        )
        self.marked = self.root / "manuscript_marked.docx"
        self.clean = self.root / "manuscript_clean.docx"
        make_docx(self.marked, "omega", italic=True)
        make_docx(self.clean, "omega", italic=True)
        self.plan_file = self.root / "revision_plan.applied.json"
        self.plan = {
            "revision_items": [{
                "id": "REV-OMEGA",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "find": "old-token",
                    "replace": "*omega*",
                    "paragraph_anchor": "p000001",
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        self.documents = [
            {"role": "marked-manuscript", "path": str(self.marked)},
            {"role": "clean-manuscript", "path": str(self.clean)},
        ]

    def tearDown(self):
        self.temp.cleanup()

    def _classified_candidates(self, manifest):
        for item in manifest["candidates"]:
            item["classification"] = "formatting_syntax"
            item["expected_visible_text"] = "omega"
            item["expected_format"] = {"italic": True}
        return manifest

    def test_scan_detects_markup_candidates_without_rejecting_raw_characters(self):
        self.instruction.write_text(
            "Use *x*, **y**, ^z^, ~q~, and a trailing ~~; caret in prose: x^2.\n",
            encoding="utf-8",
        )
        manifest = scan_markup_audit(
            self.instruction, self.plan_file, self.documents
        )
        tokens = {item["exact_token"] for item in manifest["candidates"]}
        self.assertTrue({"*x*", "**y**", "^z^", "~q~", "~~", "^"}.issubset(tokens))
        self.assertTrue(all(item["classification"] == "unresolved" for item in manifest["candidates"]))
        self.assertFalse(manifest["gate_passed"])

    def test_finalize_verifies_native_run_format_in_both_marked_and_clean(self):
        manifest = self._classified_candidates(
            scan_markup_audit(self.instruction, self.plan_file, self.documents)
        )
        plan_replace = next(
            item for item in manifest["candidates"] if item["scope"] == "plan_replace"
        )
        self.assertEqual(len(plan_replace["observed_outputs"]), 2)
        self.assertTrue(all(
            segment["properties"]["italic"]
            for row in plan_replace["observed_outputs"]
            for segment in row["observed_format"]
        ))
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"])
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["unresolved"], 0)
        self.assertEqual(report["passed"], 2)
        self.assertEqual(
            {item["document_role"] for item in report["candidates"][1]["observed_outputs"]},
            {"marked-manuscript", "clean-manuscript"},
        )

    def test_finalize_fails_when_delivered_docx_changes_after_scan(self):
        manifest = self._classified_candidates(
            scan_markup_audit(self.instruction, self.plan_file, self.documents)
        )
        make_docx(self.clean, "omega", italic=False)
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertFalse(report["gate_passed"])
        self.assertGreater(report["failed"], 0)
        self.assertTrue(any("changed after pre-scan" in item for item in report["audit_errors"]))

    def test_residual_formatting_markup_in_docx_fails_closed(self):
        make_docx(self.marked, "*omega*", italic=False)
        make_docx(self.clean, "*omega*", italic=False)
        manifest = scan_markup_audit(
            self.instruction, self.plan_file, self.documents
        )
        for item in manifest["candidates"]:
            item["classification"] = "formatting_syntax"
            item["expected_visible_text"] = "omega"
            item["expected_format"] = {"italic": True}
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertFalse(report["gate_passed"])
        self.assertGreater(report["failed"], 0)
        self.assertTrue(any(
            item["scope"] == "docx" and item["result"] == "failed"
            for item in report["candidates"]
        ))

    def test_literal_marker_must_be_preserved_unformatted(self):
        self.instruction.write_text("Print the literal ^3^ exactly.\n", encoding="utf-8")
        make_docx(self.marked, "Print the literal ^3^ exactly.", italic=False)
        make_docx(self.clean, "Print the literal ^3^ exactly.", italic=False)
        self.plan["revision_items"][0]["targets"][0]["replace"] = "^3^"
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(
            self.instruction, self.plan_file, self.documents
        )
        for item in manifest["candidates"]:
            if item["exact_token"] == "^3^":
                item["classification"] = "literal"
                item["expected_visible_text"] = "^3^"
                item["expected_format"] = {}
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"])

    def test_cli_scan_and_finalize_commands_are_registered(self):
        scan_args = cli.build_parser().parse_args([
            "scan-markup-audit",
            "--instructions", str(self.instruction),
            "--plan", str(self.plan_file),
            "--document", f"marked-manuscript={self.marked}",
            "--document", f"clean-manuscript={self.clean}",
            "--out", str(self.root / "candidates.json"),
        ])
        self.assertEqual(scan_args.cmd, "scan-markup-audit")
        finalize_args = cli.build_parser().parse_args([
            "finalize-markup-audit",
            "--candidates", str(self.root / "candidates.json"),
            "--instructions", str(self.instruction),
            "--plan", str(self.plan_file),
            "--out", str(self.root / "final.json"),
        ])
        self.assertEqual(finalize_args.cmd, "finalize-markup-audit")


if __name__ == "__main__":
    unittest.main()
