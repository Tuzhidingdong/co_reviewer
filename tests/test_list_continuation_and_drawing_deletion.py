from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import co_reviewer_cli as cli
from co_reviewer.identity import sha256_file
from co_reviewer.document_engine import W, delete_drawings_in_paragraph, prepare_document, qn
from co_reviewer.working_view import accepted_view_docx_bytes
from co_reviewer.plan_compiler import compile_revision_plan

CT = "http://schemas.openxmlformats.org/package/2006/content-types"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _write_docx(path: Path, body: str, *, doc_rels: str = "", extra=None):
    members = {
        "[Content_Types].xml": (
            f'<Types xmlns="{CT}">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '</Types>'
        ).encode("utf-8"),
        "_rels/.rels": (
            f'<Relationships xmlns="{PKG_REL}">'
            '<Relationship Id="rIdDocument" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        ).encode("utf-8"),
        "word/document.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:document xmlns:w="{W}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<w:body>{body}<w:sectPr/></w:body></w:document>'
        ).encode("utf-8"),
        "word/_rels/document.xml.rels": (doc_rels or f'<Relationships xmlns="{PKG_REL}"></Relationships>').encode("utf-8"),
        "word/styles.xml": (
            f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>'
        ).encode("utf-8"),
    }
    if extra:
        members.update(extra)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)


def _numbered_anchor_paragraph(text: str = "Numbered anchor paragraph", num_id: str = "8") -> str:
    return (
        '<w:p><w:pPr>'
        '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="' + num_id + '"/></w:numPr>'
        '</w:pPr><w:r><w:t>' + text + '</w:t></w:r></w:p>'
    )


def _drawing_paragraph(caption: str = "Caption text") -> str:
    return (
        '<w:p><w:pPr><w:pStyle w:val="Normal"/></w:pPr>'
        '<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordpress"/>'
        '</w:drawing></w:r>'
        '<w:r><w:t>' + caption + '</w:t></w:r></w:p>'
    )


def _multi_drawing_paragraph(caption: str = "Caption text", count: int = 3) -> str:
    drawing_run = (
        '<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordpress"/>'
        '</w:drawing></w:r>'
    )
    return (
        '<w:p><w:pPr><w:pStyle w:val="Normal"/></w:pPr>'
        + drawing_run * count
        + '<w:r><w:t>' + caption + '</w:t></w:r></w:p>'
    )


class ListContinuationAndDrawingDeletionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.docx"
        self.output = self.root / "marked.docx"
        self.plan_path = self.root / "plan.json"

    def tearDown(self):
        self.temp.cleanup()

    def _compile_and_run_lifecycle(self, intents: list[dict], *, body: str, doc_rels: str = "", extra=None):
        _write_docx(self.source, body, doc_rels=doc_rels, extra=extra)
        plan = compile_revision_plan({
            "documents": {"Manuscript": {
                "input_file": str(self.source), "output_file": str(self.output),
            }},
            "intents": intents,
        })
        preflight = cli.preflight_plan(plan)
        self.assertTrue(preflight["passed"], preflight)
        self.plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc = cli.cmd_approve_plan(SimpleNamespace(
            plan=str(self.plan_path), ids=[i["id"] for i in intents],
            revision_ledger=None, actor="Unit Test Author",
        ))
        self.assertEqual(rc, 0)
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        reports = cli.apply_plan(plan, "Unit Test Author")
        for item in plan["revision_items"]:
            item["status"] = "applied"
        verification = cli.verify_apply_report(plan, reports)
        return plan, reports, verification

    def test_numbered_anchor_without_policy_is_fail_closed(self):
        _write_docx(self.source, _numbered_anchor_paragraph() + '<w:p><w:r><w:t>tail</w:t></w:r></w:p>')
        with self.assertRaisesRegex(ValueError, "PARAGRAPH_INSERTION_NUMBERING_AMBIGUOUS"):
            prepare_document(str(self.source), str(self.output), [{
                "action": "insert_paragraph", "part": "word/document.xml", "p_idx": 0,
                "find": "Numbered anchor paragraph", "inserted_text": "New paragraph",
                "position": "after", "operation_id": "OP-NONE",
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": sha256_file(self.source),
            }], "Unit Test Author")
        self.assertFalse(self.output.exists())

    def test_numbering_policy_none_and_inherit_through_full_lifecycle(self):
        body = _numbered_anchor_paragraph() + '<w:p><w:r><w:t>tail</w:t></w:r></w:p>'
        intents = [
            {
                "id": "INS-NONE", "action": "insert_paragraph", "document": "Manuscript",
                "anchor_text": "Numbered anchor paragraph", "p_idx": 0, "position": "after",
                "inserted_text": "Plain continuation paragraph", "numbering_policy": "none",
                "intent": "Insert an unnumbered continuation paragraph.",
            },
            {
                "id": "INS-INHERIT", "action": "insert_paragraph", "document": "Manuscript",
                "anchor_text": "Numbered anchor paragraph", "p_idx": 0, "position": "after",
                "inserted_text": "Numbered continuation paragraph", "numbering_policy": "inherit",
                "intent": "Insert a numbered continuation paragraph.",
            },
        ]
        _plan, _reports, verification = self._compile_and_run_lifecycle(intents, body=body)
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(verification["targets_verified"], 2)
        by_id = {r["revision_item_id"]: r for r in verification["results"]}
        self.assertTrue(by_id["INS-NONE"]["checks"]["numbering_policy_preserved"])
        self.assertTrue(by_id["INS-INHERIT"]["checks"]["numbering_policy_preserved"])

        with zipfile.ZipFile(self.output, "r") as archive:
            root = cli.parse_xml(archive.read("word/document.xml"))
        paragraphs = root.findall(f".//{{{W}}}body//{{{W}}}p")
        by_text = {}
        for para in paragraphs:
            text = "".join(node.text or "" for node in para.findall(f".//{{{W}}}t"))
            by_text[text] = para
        self.assertIsNone(by_text["Plain continuation paragraph"].find(f"{{{W}}}pPr/{{{W}}}numPr"))
        numpr = by_text["Numbered continuation paragraph"].find(f"{{{W}}}pPr/{{{W}}}numPr")
        self.assertIsNotNone(numpr)
        self.assertEqual(numpr.find(f"{{{W}}}numId").get(qn("val")), "8")

    def test_inherit_on_unnumbered_anchor_fails_closed(self):
        _write_docx(self.source, '<w:p><w:r><w:t>Ordinary anchor</w:t></w:r></w:p>')
        with self.assertRaisesRegex(ValueError, "PARAGRAPH_INSERTION_NUMBERING_INHERIT_REQUIRES_NUMBERED_ANCHOR"):
            prepare_document(str(self.source), str(self.output), [{
                "action": "insert_paragraph", "part": "word/document.xml", "p_idx": 0,
                "find": "Ordinary anchor", "inserted_text": "New paragraph",
                "position": "after", "numbering_policy": "inherit", "operation_id": "OP-INHERIT",
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": sha256_file(self.source),
            }], "Unit Test Author")

    def test_delete_drawings_through_full_lifecycle(self):
        body = _drawing_paragraph() + _drawing_paragraph("Second caption")
        rels = (
            f'<Relationships xmlns="{PKG_REL}">'
            '<Relationship Id="rIdImg1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>'
            '</Relationships>'
        )
        extra = {"word/media/image1.png": b"\x89PNG\r\n\x1a\n"}
        intents = [
            {
                "id": "DEL-IMG1", "action": "replace", "document": "Manuscript",
                "p_idx": 0, "find": "Caption text", "replace": "",
                "delete_drawings": True, "expected_drawing_count": 1,
                "intent": "Delete the first drawing and its caption via native Track Changes.",
            },
            {
                "id": "DEL-IMG2", "action": "replace", "document": "Manuscript",
                "p_idx": 1, "find": "Second caption", "replace": "",
                "delete_drawings": True, "expected_drawing_count": 1,
                "intent": "Delete the second drawing and its caption via native Track Changes.",
            },
        ]
        _plan, reports, verification = self._compile_and_run_lifecycle(intents, body=body, doc_rels=rels, extra=extra)
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(verification["targets_verified"], 2)
        for result in verification["results"]:
            check = result["checks"]["drawing_deletion"]
            self.assertTrue(check["checked"])
            self.assertTrue(check["passed"], check)
            self.assertEqual(check["deleted_in_marked"], 1)
            self.assertEqual(check["remaining_in_clean"], 0)
        self.assertEqual(reports[0]["results"][0]["deleted_drawing_count"], 1)
        marked = self.output.read_bytes()
        with zipfile.ZipFile(self.output, "r") as archive:
            marked_xml = archive.read("word/document.xml")
            self.assertIn(b"media/image1.png", archive.read("word/_rels/document.xml.rels"))
            self.assertIn("word/media/image1.png", archive.namelist())
        self.assertIn(b"<w:del ", marked_xml)
        clean = accepted_view_docx_bytes(marked)
        with zipfile.ZipFile(__import__("io").BytesIO(clean), "r") as archive:
            self.assertNotIn(b"<w:drawing", archive.read("word/document.xml"))

    def test_text_and_multiple_drawing_deletions_use_unique_revision_ids(self):
        body = _multi_drawing_paragraph("Mixed deletion caption", count=3)
        intents = [{
            "id": "DEL-TEXT-AND-IMAGES", "action": "replace", "document": "Manuscript",
            "p_idx": 0, "find": "Mixed deletion caption", "replace": "",
            "delete_drawings": True, "expected_drawing_count": 3,
            "intent": "Delete one caption and three drawings in the same paragraph.",
        }]
        _plan, reports, verification = self._compile_and_run_lifecycle(intents, body=body)
        self.assertTrue(verification["passed"], verification)
        self.assertEqual(verification["targets_verified"], 1)
        result = reports[0]["results"][0]
        self.assertEqual(result["deleted_drawing_count"], 3)
        text_delete_id = result["delete_revision_id"]
        drawing_delete_ids = result["drawing_delete_revision_ids"]
        self.assertEqual(drawing_delete_ids, list(range(text_delete_id + 1, text_delete_id + 4)))

        with zipfile.ZipFile(self.output, "r") as archive:
            marked_root = cli.parse_xml(archive.read("word/document.xml"))
        deleted_elements = marked_root.findall(".//w:del", {"w": W})
        deleted_ids = [element.get(qn("id")) for element in deleted_elements]
        self.assertEqual(len(deleted_ids), 4)
        self.assertTrue(all(revision_id is not None for revision_id in deleted_ids))
        self.assertEqual(
            len(deleted_ids), len(set(deleted_ids)),
            f"w:del revision IDs must be globally unique; found {deleted_ids!r}",
        )

    def test_delete_drawings_skips_only_explicit_text_revision_wrappers(self):
        paragraph = cli.parse_xml((
            f'<w:p xmlns:w="{W}">'
            '<w:del w:id="40"><w:r><w:delText>newly deleted text</w:delText></w:r></w:del>'
            '<w:ins w:id="41"><w:r><w:t>replacement text</w:t></w:r></w:ins>'
            '<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordpress"/>'
            '</w:drawing></w:r></w:p>'
        ).encode("utf-8"))
        next_rid, deleted_count, deleted_ids = delete_drawings_in_paragraph(
            paragraph, 1, "Unit Test Author", "2026-12-23T00:00:00Z", 42,
            allowed_revision_ids=[40, 41],
        )
        self.assertEqual((next_rid, deleted_count, deleted_ids), (43, 1, [42]))

        with self.assertRaisesRegex(ValueError, "DRAWING_DELETION_UNSUPPORTED_STRUCTURE"):
            delete_drawings_in_paragraph(
                paragraph, 0, "Unit Test Author", "2026-12-23T00:00:00Z", 43,
                allowed_revision_ids=[42],
            )

    def test_delete_drawings_count_mismatch_fails_closed(self):
        _write_docx(self.source, _drawing_paragraph())
        with self.assertRaisesRegex(ValueError, "DRAWING_DELETION_COUNT_MISMATCH"):
            prepare_document(str(self.source), str(self.output), [{
                "action": "replace", "part": "word/document.xml", "p_idx": 0,
                "find": "Caption text", "replace": "", "delete_drawings": True,
                "expected_drawing_count": 2, "operation_id": "OP-MISMATCH",
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": sha256_file(self.source),
            }], "Unit Test Author")
        self.assertFalse(self.output.exists())

    def test_delete_drawings_rejects_text_bearing_drawing_run(self):
        body = (
            '<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordpress"/>'
            '</w:drawing><w:t>inline text</w:t></w:r><w:r><w:t>Caption text</w:t></w:r></w:p>'
        )
        _write_docx(self.source, body)
        with self.assertRaisesRegex(ValueError, "DRAWING_DELETION_UNSUPPORTED_RUN"):
            prepare_document(str(self.source), str(self.output), [{
                "action": "replace", "part": "word/document.xml", "p_idx": 0,
                "find": "Caption text", "replace": "", "delete_drawings": True,
                "expected_drawing_count": 1, "operation_id": "OP-BADRUN",
                "target_identity_mode": "legacy_p_idx_explicit",
                "source_sha256": sha256_file(self.source),
            }], "Unit Test Author")


if __name__ == "__main__":
    unittest.main()
