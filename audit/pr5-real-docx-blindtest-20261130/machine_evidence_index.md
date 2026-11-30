# Machine evidence index — 2026-11-30 real-DOCX blind test (sanitized)

All artifacts below remain in the local round directory `<ROUND_ROOT>` and were **not** uploaded.
Raw JSON/logs are **not** published: `find`/`replace` fields contain manuscript/instruction text.
Only basenames, sizes, SHA-256 values and non-sensitive status fields are listed here.

| Local evidence file (relative to round root) | bytes | SHA-256 |
|---|---:|---|
| `FINAL_REPORT.md` | 9557 | `ade1b2dc3c6ca5442749a12a638b597e85f5119a16025cb06d6a905bfb569720` |
| `reports/final_gate_report.json` | 5766 | `275af5544babccb9d44c8986ef360bd5faa0c4141c793c90f77447b70401c484` |
| `reports/verify_report.v5.json` | 234466 | `762be77e052d0bf78927ef63ffb3d547086390e3dbc3dbf2e57d4746a0046405` |
| `reports/integrity_hashes.json` | 5549 | `fa664c796a1cade48c25ce80390e13c12d703b67767cbe06f216fbe8bfa6e688` |
| `reports/content_verification.json` | 4526 | `76f93f7a54cf603c604725e39624245a6dd9234561a1ced3c27051529be42794` |
| `reports/format_verification.json` | 9446 | `c5c7c7152c77f879c1cbf41e1409b7fb6ab085a4e1279516960d849f9e65019d` |
| `reports/revision_apply_report.v5.json` | 861709 | `1eacdfd0cb1df9647ee037685dd65dee4aae42bca52fd52d629e3bddc2d41dbb` |
| `reports/preflight_report.v5.json` | 1713870 | `b51125c283a5859b83a02102d8a10890d36aa3f126dc68e07054d9a6f0894889` |
| `plan/instruction_coverage.v5.json` | 47358 | `4cfa46dff92c68ada9761d487fbcd5094a5b07699574f4632a00891d26ef2d82` |
| `plan/instruction_analysis.json` | 41937 | `f96cccf2c2b51cb853321ce352b074d8d82407f8d2b049d32f0b82cf68f03b1a` |
| `plan/intents.v5.json` | 38055 | `177acac451572881c30d3b0ff0392578e836b2188f288aeea07442edf3525431` |
| `plan/revision_plan.instruction_authorized.v5.json` | 155811 | `37e075ed963ab330492b4d9da8eabbd7e6ed7acbdfdfce314e512662d147fb7d` |
| `plan/instruction_authorization_assessment.v5.json` | 4742 | `a88deb1068bd3abba1e7cc834091ab8f700c189ad4415a61b13e941a1cd06b65` |
| `plan/instruction_based_authorization.v5.json` | 27316 | `3aeba4c4773b8bad62bcdb6a470c656b1e0687981365ac8d9924b655f041031e` |
| `logs/RUN_LOG.md` | 3707 | `02cc659e73c45c120c31cccc47a43870a17f67bc3c50774984f8fd6995ca90c7` |

## Machine-readable status (no document text)

- Verify: `passed=True`, `targets_total=46`, `targets_verified=46`, `targets_failed=0`, `untracked_text_violations=0`, `character_format_integrity=PASS`, `format_operation_contract=PASS`
- Final Gate: `verdict=READY`, `status=PATCH_READY`, `scope=patch`, `round_status=NOT_VERIFIED`, `blockers=0`, `documents=6`
- All eight Final Gate checks: instruction_coverage=PASS, verify=PASS, instruction_lifecycle=PASS, character_format_integrity=PASS, format_operation_contract=PASS, docx_quality=PASS, word_com_pdf=PASS, zero_silent_fallback=PASS
- Instruction authorization: `instruction_based_authorization` / `authorized`, `authorized_targets=46`; assessment `eligible` with all four problem arrays empty.
- Independent local content check: `all_pass=True`; character-format check: `all_pass=True`
- Original inputs: `originals_all_unchanged=True` (4 files); delivered outputs: 3 Marked DOCX + 3 Clean DOCX + 6 PDF.

See `hash_manifest.json` for full hashes, sizes and the before/after SHA table.
