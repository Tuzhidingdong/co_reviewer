# Excluded and unresolved files — Task 001 source parity

## Excluded from sync (non-source / runtime artifacts)

- Ignored runtime caches in the local repo: 107 files under
  `.co-reviewer-cache/`, `scripts/__pycache__/`, `scripts/co_reviewer/__pycache__/`,
  `tests/__pycache__/`. These are generated caches, not source; excluded by rule 5/6.
- GitHub-only non-source files present at PR HEAD but absent locally:
  - `outputs/format_real_docx_acceptance_batch5_blocked/authorization_recheck.json`
  - `outputs/format_real_docx_acceptance_batch5_blocked/candidate_index.json`
  - `outputs/format_real_docx_acceptance_batch5_blocked/readonly_structure_analysis.json`
  These are historical run artifacts, not source; excluded by rule 6.

## GitHub-only source files NOT synced (category 3, 26 files)

The local branch is `feat/paragraph-insert-reference-transaction-20261123` @ `f8b7132`,
which has no common ancestor with the PR branch `fix/verify-script-map-alignment-20261129` @ `93fbf1ec`
(unrelated histories; symmetric difference 1293 / 26 commits). The following source-like paths exist
in the PR HEAD tree but not in the local tracked list. They are **not** local deletions proven by the
worktree; deleting them from the snapshot would be an unjustified interpretation, so they were not
synced or deleted. They remain a documented difference, not a hidden "sync success".

- docs/reports/deterministic_format_compiler_batch3_report.md
- docs/reports/format_execution_integrity_batch4_report.md
- docs/reports/format_real_docx_acceptance_batch5_report.md
- docs/reports/format_requirements_batch1_report.md
- docs/reports/format_run_safety_batch2_report.md
- schemas/format-compile-trace.schema.json
- schemas/format-requirements.schema.json
- schemas/instruction-authorization-assessment.schema.json
- schemas/instruction-based-authorization.schema.json
- schemas/run-format-analysis.schema.json
- scripts/co_reviewer/insert_authorization.py
- scripts/co_reviewer/instruction_analysis.py
- tests/test_character_format_integrity.py
- tests/test_final_round_verification.py
- tests/test_format_mapping_two_defects.py
- tests/test_format_operation_integrity.py
- tests/test_insert_authorization_source.py
- tests/test_instruction_analysis_producer.py
- tests/test_instruction_based_authorization.py
- tests/test_instruction_lifecycle.py
- tests/test_minfix_baseline_regression.py
- tests/test_mt11_path_b.py
- tests/test_revision_scoped_format.py
- tests/test_script_format_integrity.py
- tests/test_target_scoped_format.py
- tests/test_verify_contract_and_insert_order.py

## Local-only source files (category 4)

None. All 154 local tracked files exist in the PR HEAD tree.

## Unresolved

- No local file was classified as sensitive-but-uploadable; all 154 local tracked files are
  source-like (Python, tests, schemas, docs, config, workflow docs).
- The two locally modified files were mirrored byte-for-byte; their original `f8b7132` blob hashes
  are recorded in `SOURCE_PARITY_REPORT.md` for traceability.
