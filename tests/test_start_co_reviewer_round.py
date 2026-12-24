from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "scripts" / "Start-CoReviewerRound.ps1"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def q(local: str) -> str:
    return f"{{{W}}}{local}"


def write_docx(path: Path, text: str, *, comment: str | None = None) -> Path:
    document = ET.Element(q("document"))
    body = ET.SubElement(document, q("body"))
    paragraph = ET.SubElement(body, q("p"))
    run = ET.SubElement(paragraph, q("r"))
    node = ET.SubElement(run, q("t"))
    node.text = text
    ET.SubElement(body, q("sectPr"))
    members = {
        "[Content_Types].xml": b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        "word/document.xml": ET.tostring(document, encoding="utf-8", xml_declaration=True),
    }
    if comment is not None:
        comment_root = ET.Element(q("comments"))
        comment_node = ET.SubElement(comment_root, q("comment"), {
            q("id"): "1", q("author"): "Reviewer", q("date"): "2026-12-23T00:00:00Z",
        })
        comment_para = ET.SubElement(comment_node, q("p"))
        comment_run = ET.SubElement(comment_para, q("r"))
        comment_text = ET.SubElement(comment_run, q("t"))
        comment_text.text = comment
        members["word/comments.xml"] = ET.tostring(comment_root, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    return path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(shutil.which("powershell") or shutil.which("pwsh"), "PowerShell is required for launcher integration tests")
class StartCoReviewerRoundTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workspace_parent = self.root / "rounds"
        self.python = sys.executable

    def tearDown(self):
        self.temp.cleanup()

    @property
    def powershell(self) -> str:
        return shutil.which("powershell") or shutil.which("pwsh") or "pwsh"

    def run_starter(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.powershell, "-NoLogo", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-File", str(STARTER), *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, timeout=180, check=False,
        )

    def standard_args(self, manuscript: Path) -> list[str]:
        return ["-ManuscriptDocx", str(manuscript), "-WorkspaceParent", str(self.workspace_parent),
                "-PythonExe", self.python]

    def test_instruction_only_txt_creates_three_document_round_and_baselines(self):
        manuscript = write_docx(self.root / "Manuscript.docx", "Manuscript content.")
        si = write_docx(self.root / "SI.docx", "Supporting information content.")
        cover = write_docx(self.root / "CoverLetter.docx", "Cover letter content.")
        instructions = self.root / "instructions.txt"
        instructions.write_text("Revise the manuscript, SI and cover letter.", encoding="utf-8")
        originals = {path: sha256(path) for path in (manuscript, si, cover, instructions)}

        result = self.run_starter(*self.standard_args(manuscript),
                                  "-SupportingInformationDocx", str(si),
                                  "-CoverLetterDocx", str(cover),
                                  "-InstructionsFile", str(instructions))
        self.assertEqual(result.returncode, 0, msg=result.stdout + "\n" + result.stderr)
        round_root = next(self.workspace_parent.iterdir())
        manifest = json.loads((round_root / "round_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "instruction_only")
        self.assertTrue(os.path.samefile(manifest["source_instruction"]["path"], instructions))
        self.assertEqual(manifest["source_instruction"]["sha256"], originals[instructions])
        self.assertEqual(manifest["source_instruction"]["file_sha256"], originals[instructions])
        for name in ("Manuscript.docx", "SI.docx", "CoverLetter.docx", "Instructions.txt"):
            self.assertTrue((round_root / "input" / name).is_file(), name)
        self.assertEqual({row["role"] for row in manifest["source_files"]},
                         {"Manuscript", "SI", "CoverLetter", "Instructions"})
        for path, digest in originals.items():
            self.assertEqual(sha256(path), digest, f"Source modified: {path}")

        baselines = {row["role"]: row for row in manifest["revision_baselines"]}
        self.assertEqual(set(baselines), {"Manuscript", "SI", "CoverLetter"})
        for role, row in baselines.items():
            baseline = json.loads(Path(row["report"]).read_text(encoding="utf-8"))
            self.assertEqual(baseline["source_sha256"], row["source_sha256"])
            source_row = next(item for item in manifest["source_files"] if item["role"] == role)
            self.assertEqual(row["source_sha256"], source_row["sha256"])

        audit = json.loads(Path(manifest["artifacts"]["review_audit_report"]).read_text(encoding="utf-8"))
        inventory = json.loads(Path(manifest["artifacts"]["workspace_inventory"]).read_text(encoding="utf-8"))
        self.assertEqual(audit["mode"], "instruction_only")
        self.assertEqual(audit["comment_count"], 0)
        self.assertEqual({row["role"] for row in inventory}, {"Manuscript", "SI", "CoverLetter"})
        self.assertTrue((round_root / "reports" / "document_semantic_format_profile.json").is_file())

    def test_missing_reviewers_and_instructions_fails_closed(self):
        manuscript = write_docx(self.root / "Manuscript.docx", "Manuscript content.")
        result = self.run_starter(*self.standard_args(manuscript))
        self.assertNotEqual(result.returncode, 0, msg=result.stdout + "\n" + result.stderr)
        self.assertIn("At least one of -ReviewersDocx or -InstructionsFile", result.stdout + result.stderr)
        self.assertFalse(self.workspace_parent.exists())

    def test_legacy_reviewers_docx_invocation_keeps_comment_audit(self):
        reviewers = write_docx(self.root / "Reviewers.docx", "Reviewer comments.", comment="Please clarify this point.")
        manuscript = write_docx(self.root / "Manuscript.docx", "Manuscript content.")
        si = write_docx(self.root / "SI.docx", "Supporting information content.")
        originals = {path: sha256(path) for path in (reviewers, manuscript, si)}
        result = self.run_starter(*self.standard_args(manuscript),
                                  "-ReviewersDocx", str(reviewers),
                                  "-SupportingInformationDocx", str(si))
        self.assertEqual(result.returncode, 0, msg=result.stdout + "\n" + result.stderr)
        round_root = next(self.workspace_parent.iterdir())
        manifest = json.loads((round_root / "round_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "reviewer_response")
        self.assertTrue((round_root / "input" / "Reviewers.docx").is_file())
        audit = json.loads(Path(manifest["artifacts"]["review_audit_report"]).read_text(encoding="utf-8"))
        self.assertEqual(audit["mode"], "reviewer_response")
        self.assertEqual(audit["comment_count"], 1)
        self.assertEqual({row["role"] for row in manifest["revision_baselines"]},
                         {"Reviewers", "Manuscript", "SI"})
        for path, digest in originals.items():
            self.assertEqual(sha256(path), digest, f"Source modified: {path}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
