import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "SKILL.md"


class SkillReferencesIntegrityTests(unittest.TestCase):
    def test_main_skill_stays_within_byte_budget(self):
        content = SKILL.read_bytes()
        self.assertLessEqual(len(content), 25_000)
        self.assertGreaterEqual(len(content), 15_000)

    def test_every_linked_reference_exists_and_is_nonempty(self):
        text = SKILL.read_text(encoding="utf-8")
        paths = sorted(set(re.findall(r"\x60(docs/references/[^ \x60]+\.md)\x60", text)))
        self.assertEqual(
            paths,
            [
                "docs/references/batch-and-release-lifecycle.md",
                "docs/references/formatting-and-script-rules.md",
                "docs/references/ooxml-and-structure-rules.md",
                "docs/references/reference-and-citation-rules.md",
            ],
        )
        for relative in paths:
            with self.subTest(reference=relative):
                target = ROOT / relative
                self.assertTrue(target.is_file(), relative)
                self.assertGreater(target.stat().st_size, 0, relative)

    def test_main_entry_keeps_core_security_and_pipeline_terms(self):
        text = SKILL.read_text(encoding="utf-8")
        for required in (
            "Wang Chunli",
            "prepare-instruction-batch",
            "execute-instruction-batch",
            "deliver-instruction-batch",
            "Execution-Agent boundary",
            "final_markup_audit.json",
        ):
            with self.subTest(term=required):
                self.assertIn(required, text)


if __name__ == "__main__":
    unittest.main()
