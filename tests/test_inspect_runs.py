"""Read-only Run inspection with mixed formatting and exact source offsets."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import co_reviewer_cli as cli
from test_format_preservation import make_styled_docx


class InspectRunsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "runs.docx"
        make_styled_docx(self.path, [[
            ("ab", {}), ("cd", {"i": True}),
            ("2", {"vertAlign":"subscript"}),
            ("3", {"vertAlign":"superscript"}),
        ]])

    def tearDown(self):
        self.tmp.cleanup()

    def test_mixed_format_offsets_and_find_source_mapping(self):
        report = cli.inspect_runs_report(self.path,paragraph="p000001",find="cd23")
        self.assertEqual(report["paragraph_index"],1)
        self.assertEqual(report["paragraph_text"],"abcd23")
        self.assertEqual([(r["start"],r["end"]) for r in report["runs"]],[(0,2),(2,4),(4,5),(5,6)])
        self.assertTrue(report["runs"][1]["direct_properties"]["italic"])
        self.assertEqual(report["runs"][2]["direct_properties"]["vertAlign"],"subscript")
        self.assertEqual(report["runs"][3]["direct_properties"]["vertAlign"],"superscript")
        mapping = report["find_mapping"]
        self.assertEqual((mapping["find_start"],mapping["find_end"]),(2,6))
        self.assertEqual([
            (s["find_start"],s["find_end"],s["source_offset"],s["paragraph_offset"])
            for s in mapping["segments"]
        ],[(0,2,0,2),(2,3,2,4),(3,4,3,5)])

    def test_find_source_offsets_reuse_replacement_format_map(self):
        report = cli.inspect_runs_report(self.path,paragraph="p000001",find="cd23")
        format_map = [
            {
                "replacement_start": segment["find_start"],
                "replacement_end": segment["find_end"],
                "source_offset": segment["source_offset"],
            }
            for segment in report["find_mapping"]["segments"]
        ]
        with zipfile.ZipFile(self.path) as archive:
            root = cli.parse_xml(archive.read("word/document.xml"))
        paragraph = root.find(".//w:p", cli.NS)
        cli.validate_replacement_format_map_in_paragraph(
            paragraph, "cd23", "cd23", format_map
        )

    def test_cli_parser_registers_read_only_command(self):
        args = cli.build_parser().parse_args([
            "inspect-runs","--docx",str(self.path),"--paragraph","1","--find","cd23"])
        self.assertEqual(args.cmd,"inspect-runs")
        self.assertFalse(self.path.with_suffix(".json").exists())


if __name__ == "__main__":
    unittest.main()
