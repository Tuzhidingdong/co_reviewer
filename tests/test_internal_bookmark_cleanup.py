from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import co_reviewer_cli as cli


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _docx_bytes(*, include_internal: bool = True, pair_internal: bool = True) -> bytes:
    internal_start = (
        '<w:bookmarkStart w:id="30" w:name="_CR_OP_test-operation"/>'
        if include_internal else ""
    )
    internal_end = (
        '<w:bookmarkEnd w:id="30"/>'
        if include_internal and pair_internal else ""
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body><w:p>'
        '<w:bookmarkStart w:id="10" w:name="UserBookmark"/>'
        '<w:bookmarkStart w:id="20" w:name="_GoBack"/>'
        + internal_start
        + '<w:r><w:t>Bookmark preservation fixture.</w:t></w:r>'
        + internal_end
        + '<w:bookmarkEnd w:id="20"/>'
        + '<w:bookmarkEnd w:id="10"/>'
        + '</w:p><w:sectPr/></w:body></w:document>'
    ).encode("utf-8")
    members = {
        "[Content_Types].xml": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            b'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            b'<Default Extension="xml" ContentType="application/xml"/>'
            b'<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            b'</Types>'
        ),
        "word/document.xml": document_xml,
        "word/_rels/document.xml.rels": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
        ),
    }
    import io
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _document_xml(path: Path) -> bytes:
    with zipfile.ZipFile(path, "r") as archive:
        return archive.read("word/document.xml")


def _native_bookmark_tags(xml: bytes) -> list[bytes]:
    tags = re.findall(rb"<w:bookmark(?:Start|End)\b[^>]*/>", xml)
    return [tag for tag in tags if b'w:id="10"' in tag or b'w:id="20"' in tag]


class InternalBookmarkCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "marked.docx"
        self.source.write_bytes(_docx_bytes())

    def tearDown(self):
        self.temp.cleanup()

    def test_compile_clean_from_marked_strips_internal_and_preserves_native_bookmark_bytes(self):
        expected_native_tags = _native_bookmark_tags(_document_xml(self.source))
        output = self.root / "compiled-clean.docx"
        report_path = self.root / "compiled-clean.json"
        rc = cli.cmd_compile_clean_from_marked(SimpleNamespace(
            marked=str(self.source), out=str(output), report=str(report_path),
            revision_ledger=None, apply_report=None, revision_ids=None,
        ))
        self.assertEqual(rc, 0)
        clean_xml = _document_xml(output)
        self.assertNotIn(b"_CR_OP_", clean_xml)
        self.assertEqual(_native_bookmark_tags(clean_xml), expected_native_tags)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        cleanup = report["internal_bookmark_cleanup"]
        self.assertEqual(cleanup["removed_bookmark_names"], ["_CR_OP_test-operation"])
        self.assertEqual(cleanup["removed_bookmark_ids"], ["30"])
        self.assertEqual(cleanup["preserved_native_bookmark_count"], 2)
        self.assertEqual(report["clean_sha256"], hashlib.sha256(output.read_bytes()).hexdigest())

    def test_strip_internal_bookmarks_writes_hash_bound_report_and_never_changes_input(self):
        original = self.source.read_bytes()
        input_sha = hashlib.sha256(original).hexdigest()
        output = self.root / "clean-input.docx"
        report_path = self.root / "cleanup-report.json"
        rc = cli.cmd_strip_internal_bookmarks(SimpleNamespace(
            input=str(self.source), out=str(output), report=str(report_path)
        ))
        self.assertEqual(rc, 0)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), input_sha)
        clean_xml = _document_xml(output)
        self.assertNotIn(b"_CR_OP_", clean_xml)
        self.assertEqual(_native_bookmark_tags(clean_xml), _native_bookmark_tags(_document_xml(self.source)))
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["input_sha256"], input_sha)
        self.assertEqual(report["output_sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
        self.assertEqual(report["removed_bookmark_names"], ["_CR_OP_test-operation"])
        self.assertEqual(report["removed_bookmark_ids"], ["30"])
        self.assertEqual(report["preserved_native_bookmark_count"], 2)

    def test_strip_internal_bookmarks_no_op_still_writes_report(self):
        source = self.root / "native-only.docx"
        source.write_bytes(_docx_bytes(include_internal=False))
        output = self.root / "native-only-copy.docx"
        report_path = self.root / "native-only-report.json"
        rc = cli.cmd_strip_internal_bookmarks(SimpleNamespace(
            input=str(source), out=str(output), report=str(report_path)
        ))
        self.assertEqual(rc, 0)
        self.assertEqual(output.read_bytes(), source.read_bytes())
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "no_op")
        self.assertEqual(report["input_sha256"], report["output_sha256"])
        self.assertEqual(report["removed_bookmarks"], [])
        self.assertEqual(report["preserved_native_bookmark_count"], 2)

    def test_strip_internal_bookmarks_refuses_input_and_existing_output_overwrite(self):
        with self.assertRaisesRegex(ValueError, "paths must be distinct"):
            cli.cmd_strip_internal_bookmarks(SimpleNamespace(
                input=str(self.source), out=str(self.source), report=str(self.root / "same-report.json")
            ))
        existing = self.root / "existing.docx"
        existing.write_bytes(b"must remain unchanged")
        with self.assertRaisesRegex(FileExistsError, "refusing to overwrite"):
            cli.cmd_strip_internal_bookmarks(SimpleNamespace(
                input=str(self.source), out=str(existing), report=str(self.root / "existing-report.json")
            ))
        self.assertEqual(existing.read_bytes(), b"must remain unchanged")
        self.assertFalse((self.root / "existing-report.json").exists())

    def test_unpaired_internal_bookmark_fails_closed_without_output_artifacts(self):
        broken = self.root / "unpaired.docx"
        broken.write_bytes(_docx_bytes(pair_internal=False))
        output = self.root / "must-not-exist.docx"
        report = self.root / "must-not-exist.json"
        before = broken.read_bytes()
        with self.assertRaisesRegex(ValueError, "INTERNAL_BOOKMARK_UNPAIRED"):
            cli.cmd_strip_internal_bookmarks(SimpleNamespace(
                input=str(broken), out=str(output), report=str(report)
            ))
        self.assertEqual(broken.read_bytes(), before)
        self.assertFalse(output.exists())
        self.assertFalse(report.exists())


if __name__ == "__main__":
    unittest.main()
