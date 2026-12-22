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


def make_docx_runs(path: Path, paragraphs: list[list[tuple[str, dict]]]) -> None:
    root = ET.Element(q("document"))
    body = ET.SubElement(root, q("body"))
    for paragraph_runs in paragraphs:
        paragraph = ET.SubElement(body, q("p"))
        for value, properties in paragraph_runs:
            run = ET.SubElement(paragraph, q("r"))
            if properties:
                rpr = ET.SubElement(run, q("rPr"))
                for property_name, tag in (
                    ("bold", "b"),
                    ("italic", "i"),
                    ("strike", "strike"),
                    ("dstrike", "dstrike"),
                    ("underline", "u"),
                ):
                    if properties.get(property_name):
                        ET.SubElement(rpr, q(tag))
                vertical = properties.get("vertAlign")
                if vertical:
                    ET.SubElement(rpr, q("vertAlign")).set(q("val"), vertical)
            ET.SubElement(run, q("t")).text = value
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


def make_docx(path: Path, text: str, *, italic: bool = False) -> None:
    make_docx_runs(path, [[(text, {"italic": True} if italic else {})]])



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
            item["expected_visible_text"] = item.get("payload") or "omega"
            item["expected_format"] = {"italic": True}
            if item["scope"] == "instruction":
                item["target_ref"] = {
                    "revision_item_id": "REV-OMEGA",
                    "target_index": 0,
                }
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

    def test_compiled_plan_binds_instruction_markup_after_delimiters_are_stripped(self):
        self.instruction.write_text(
            "The revision instruction requires *in situ* and H~2~O notation.",
            encoding="utf-8",
        )
        runs = [[
            ("The reaction proceeded ", {}),
            ("in situ", {"italic": True}),
            (" with H", {}),
            ("2", {"vertAlign": "subscript"}),
            ("O under the selected conditions.", {}),
        ]]
        make_docx_runs(self.marked, runs)
        make_docx_runs(self.clean, runs)
        self.plan = {
            "revision_items": [{
                "id": "REV-COMPILED",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "paragraph_anchor": "p000001",
                    "find": "The previous reaction sentence.",
                    "replace": "The reaction proceeded in situ with H2O under the selected conditions.",
                    "format_operations": [
                        {"find": "in situ", "replace": "in situ", "properties": {"italic": True}},
                        {"find": "2", "replace": "2", "properties": {"vertAlign": "subscript"}},
                    ],
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)

        instruction_candidates = [
            item for item in manifest["candidates"] if item["scope"] == "instruction"
        ]
        self.assertEqual({item["exact_token"] for item in instruction_candidates}, {"*in situ*", "~2~"})
        for item in instruction_candidates:
            item["classification"] = "formatting_syntax"
            item["expected_visible_text"] = item["payload"]
            item["target_ref"] = {"revision_item_id": "REV-COMPILED", "target_index": 0}
            item["expected_format"] = (
                {"italic": True} if item["exact_token"] == "*in situ*"
                else {"vertAlign": "subscript"}
            )

        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["unresolved"], 0)
        self.assertEqual(report["passed"], 2)

    def test_short_tokens_are_located_inside_the_explicit_target_paragraph(self):
        self.instruction.write_text(
            "Use native typography for ~2~ and *in situ* in the target paragraph.",
            encoding="utf-8",
        )
        target_runs = [
            ("At ", {}),
            ("2", {"vertAlign": "subscript"}),
            (" equivalents we tested the catalyst ", {}),
            ("in situ", {"italic": True}),
            ("; a control value of 2 was recorded.", {}),
        ]
        paragraphs = [
            [("The earlier 2-unit trial occurred in situ.", {})],
            target_runs,
            [("A later 2-unit sample also reacted in situ.", {})],
        ]
        make_docx_runs(self.marked, paragraphs)
        make_docx_runs(self.clean, paragraphs)
        self.plan = {
            "revision_items": [{
                "id": "REV-SHORT-TOKENS",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "paragraph_anchor": "p000002",
                    "find": "An earlier description.",
                    "replace": "At ~2~ equivalents we tested the catalyst *in situ*; a control value of 2 was recorded.",
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)

        for item in manifest["candidates"]:
            item["classification"] = "formatting_syntax"
            item["expected_visible_text"] = item["payload"]
            item["expected_format"] = (
                {"vertAlign": "subscript"} if item["exact_token"] == "~2~"
                else {"italic": True}
            )
            if item["scope"] == "instruction":
                item["target_ref"] = {
                    "revision_item_id": "REV-SHORT-TOKENS",
                    "target_index": 0,
                }
            if item["exact_token"] == "~2~":
                item["locator"] = {"context_before": "At "}

        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)
        self.assertEqual(report["failed"], 0)
        checked = [
            row for item in report["candidates"]
            for row in item.get("observed_outputs", [])
        ]
        self.assertTrue(checked)
        self.assertEqual({row["paragraph_anchor"] for row in checked}, {"p000002"})

    def test_instruction_only_heading_is_confirmed_but_docx_residue_fails_closed(self):
        self.instruction.write_text(
            "**Comment 1** is an instruction heading and must not enter the manuscript.",
            encoding="utf-8",
        )
        self.plan = {"revision_items": []}
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        make_docx(self.marked, "The manuscript body contains the requested revision.")
        make_docx(self.clean, "The manuscript body contains the requested revision.")

        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        instruction_candidate = next(
            item for item in manifest["candidates"] if item["scope"] == "instruction"
        )
        instruction_candidate.update({
            "classification": "instruction_only",
            "confirmation": {
                "confirmed": True,
                "by": "agent",
                "note": "Reviewer-heading text is instruction metadata, not DOCX content.",
            },
        })
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)

        make_docx(self.marked, "The manuscript still contains **Comment 1** in its body.")
        make_docx(self.clean, "The manuscript still contains **Comment 1** in its body.")
        residual_manifest = scan_markup_audit(
            self.instruction, self.plan_file, self.documents
        )
        for item in residual_manifest["candidates"]:
            if item["scope"] == "instruction":
                item.update({
                    "classification": "instruction_only",
                    "confirmation": {
                        "confirmed": True,
                        "by": "agent",
                        "note": "Reviewer-heading text is instruction metadata, not DOCX content.",
                    },
                })
            elif item["scope"] == "docx":
                item.update({
                    "classification": "formatting_syntax",
                    "expected_visible_text": item["payload"],
                    "expected_format": {"bold": True},
                })
        blocked = finalize_markup_audit(
            residual_manifest, self.instruction, self.plan_file
        )
        self.assertFalse(blocked["gate_passed"])
        self.assertGreater(blocked["failed"], 0)
        self.assertTrue(any(
            item["scope"] == "docx" and item["result"] == "failed"
            for item in blocked["candidates"]
        ))

    def test_plan_find_old_markup_is_not_required_in_the_delivered_docx(self):
        self.instruction.write_text(
            "Replace the obsolete expression with the correctly formatted formula.",
            encoding="utf-8",
        )
        make_docx_runs(self.marked, [[
            ("The revised formula is H", {}),
            ("2", {"vertAlign": "subscript"}),
            ("O.", {}),
        ]])
        make_docx_runs(self.clean, [[
            ("The revised formula is H", {}),
            ("2", {"vertAlign": "subscript"}),
            ("O.", {}),
        ]])
        self.plan = {
            "revision_items": [{
                "id": "REV-OLD-FORMULA",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "paragraph_anchor": "p000001",
                    "find": "obsolete H~2~O notation",
                    "replace": "H2O",
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        old_markup = [
            item for item in manifest["candidates"] if item["scope"] == "plan_find"
        ]
        self.assertEqual([item["exact_token"] for item in old_markup], ["~2~"])
        old_markup[0]["classification"] = "formatting_syntax"
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["unresolved"], 0)
        self.assertEqual(old_markup[0]["exact_token"], "~2~")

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


    def test_scientific_approximation_tildes_do_not_pair_across_prose_runs(self):
        scientific_text = "at ~10 nm and ~20 nm with H2O in situ"
        self.instruction.write_text(scientific_text + "\n", encoding="utf-8")
        self.plan = {"revision_items": []}
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        mixed_runs = [[
            ("at ~10 nm and ~20 nm with H", {}),
            ("2", {"vertAlign": "subscript"}),
            (" ", {}),
            ("in situ", {"italic": True}),
        ]]
        make_docx_runs(self.marked, mixed_runs)
        make_docx_runs(self.clean, mixed_runs)

        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        false_pairs = [
            item for item in manifest["candidates"]
            if item["marker_type"] == "subscript"
            and item["exact_token"] == "~10 nm and ~"
        ]
        self.assertEqual(false_pairs, [])
        self.assertFalse(any(
            item["marker_type"] == "subscript"
            and item["exact_token"].startswith("~10 nm")
            for item in manifest["candidates"]
        ))

    def test_literal_expected_format_segments_match_mixed_runs_and_detect_tampering(self):
        self.instruction.write_text("Preserve the literal notation exactly.\n", encoding="utf-8")
        runs = [[
            ("Literal notation: ", {}),
            ("^2", {}),
            ("+", {"italic": True}),
            ("^.", {}),
        ]]
        make_docx_runs(self.marked, runs)
        make_docx_runs(self.clean, runs)
        token = "^2+^"
        self.plan = {
            "revision_items": [{
                "id": "REV-LITERAL-MIXED-RUNS",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "paragraph_anchor": "p000001",
                    "find": "previous notation",
                    "replace": token,
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        expected_segments = [
            {"start": 0, "end": 2, "properties": {}},
            {"start": 2, "end": 3, "properties": {"italic": True}},
            {"start": 3, "end": 4, "properties": {}},
        ]
        for item in manifest["candidates"]:
            if item["scope"] in {"plan_replace", "docx"} and item["exact_token"] == token:
                item.update({
                    "classification": "literal",
                    "expected_visible_text": token,
                    "expected_format": expected_segments,
                })

        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)
        self.assertEqual(report["failed"], 0)
        observed_segments = [
            row.get("observed_format")
            for item in report["candidates"]
            for row in item.get("observed_outputs", [])
        ]
        self.assertTrue(any(
            isinstance(segments, list)
            and [(part.get("start"), part.get("end")) for part in segments]
            == [(0, 2), (2, 3), (3, 4)]
            and segments[0]["properties"].get("italic", False) is False
            and segments[1]["properties"].get("italic", False) is True
            and segments[2]["properties"].get("italic", False) is False
            for segments in observed_segments
        ), observed_segments)

        # Re-scan after changing only the middle Run's native italic property.
        make_docx_runs(self.clean, [[
            ("Literal notation: ", {}),
            ("^2", {}),
            ("+", {}),
            ("^.", {}),
        ]])
        tampered = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        for item in tampered["candidates"]:
            if item["scope"] in {"plan_replace", "docx"} and item["exact_token"] == token:
                item.update({
                    "classification": "literal",
                    "expected_visible_text": token,
                    "expected_format": expected_segments,
                })
        blocked = finalize_markup_audit(tampered, self.instruction, self.plan_file)
        self.assertFalse(blocked["gate_passed"])
        self.assertGreater(blocked["failed"], 0)
        self.assertTrue(any(
            "Native Word run properties differ" in item["result_reason"]
            for item in blocked["candidates"]
        ))

    def test_unpaired_delimiter_pre_scan_offers_occurrence_locators_for_repeated_token(self):
        self.instruction.write_text("Keep the source separator literal.\n", encoding="utf-8")
        repeated_runs = [[
            ("left ", {}),
            ("~", {}),
            (" middle ", {}),
            ("~", {}),
            (" right", {}),
        ]]
        make_docx_runs(self.marked, repeated_runs)
        make_docx_runs(self.clean, repeated_runs)
        self.plan = {
            "revision_items": [{
                "id": "REV-REPEATED-DELIMITER",
                "targets": [{
                    "document": "Manuscript",
                    "part": "word/document.xml",
                    "output_file": str(self.marked.resolve()),
                    "paragraph_anchor": "p000001",
                    "find": "old separator",
                    "replace": "~",
                }],
            }],
        }
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        manifest = scan_markup_audit(self.instruction, self.plan_file, self.documents)
        candidate = next(
            item for item in manifest["candidates"]
            if item["scope"] == "plan_replace"
            and item["marker_type"] == "unpaired_delimiter"
        )
        self.assertEqual(candidate["paragraph_match_count"], 2)
        self.assertEqual(
            sorted({
                option["occurrence_index"]
                for option in candidate["locator_options"]
            }),
            [0, 1],
        )
        self.assertTrue(all(
            option.get("context_before") or option.get("context_after")
            for option in candidate["locator_options"]
        ))
        candidate.update({
            "classification": "literal",
            "expected_visible_text": "~",
            "expected_format": {},
            "locator": {"occurrence_index": 1},
        })
        report = finalize_markup_audit(manifest, self.instruction, self.plan_file)
        self.assertTrue(report["gate_passed"], report)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["unresolved"], 0)

if __name__ == "__main__":
    unittest.main()
