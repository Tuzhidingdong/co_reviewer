# Sanitized evidence — default-call blind test for PR #6 (2026-11-30)

Tester/deployment role only. No production code, Skill logic, schema, test, or repository setting was changed. No manuscript DOCX/PDF, manuscript text, full prompt, unredacted screenshot, or raw sensitive log is included here.

## 1. Clean checkout and gates

- Source: `Tuzhidingdong/co_reviewer`, `main`, merge commit `8e3d0cc1d7c4fec110f3aa41765290f170e35bf2` (parents `f719758...` + `f2e3f7d...`). Verified as the current remote `main` head via GitHub API; PR #6 `merged: true`, `merged_at` 2026-11-30T08:54:21Z.
- CI run #318 / ID `46382517344`: all four jobs `success` (Python 3.10 / 3.13 unit tests; Windows test 3.10 / 3.13 including PowerShell 5.1 checks).
- Isolated clean checkout: `E:\skills_maker\Co_reviewer_deploy_8e3d0cc`, branch `main`, HEAD `8e3d0cc...`, `git status --short --branch` = `## main...origin/main` (clean).
- Key file hashes from that checkout (SHA-256):
  - `SKILL.md` = `3ffb19bab9f20a9eb367df4cf871c216cfabce3d55cc702ed7e253f06b47b43d`
  - `.agent/workflows/co-reviewer.md` = `1fcc08f93b800aa0a28c9924bbe9e00a5c385079be5c885f0060119095f9931e`
  - `scripts/co_reviewer_cli.py` = `7f6a54961734f2fd8c91fc094e982c0ad64dde79bc22124e7bd5f00e5569c325`
  - `scripts/Invoke-CoReviewerBatch.ps1` = `a346d4b65106f69a798ef0d925ad4907121a6f6460b93621c4f8c0746126f5e5`

## 2. Default invocation chain and deployment

- Workspace skill root `E:\Writting\.agents\skills\` contains the registered user Skills; `co-reviewer` frontmatter matches the harness-listed Skill. Routing rule `E:\Writting\.agents\rules\opencode-routing.md` makes the OpenCode Worker the default engine for Co_reviewer CLI pipelines.
- Deployment target: `E:\Writting\.agents\skills\co-reviewer` (a full Skill copy). Before: V2.3.2 RC, hashes `0de396ec...` / `292d0c51...` / `2c4ce331...` / `9a73d940...`; CLI apply default `Co_Reviewer`; PS1 `$Author = "Co_Reviewer"`; SKILL.md instructed passing `--author`.
- Rollback snapshot: `C:\Users\Administrator\AppData\Local\Temp\opencode\co_reviewer_deploy_rollback_20261130_090500` (old SKILL.md hash `0de396ec...` preserved).
- Action: `robocopy <clean clone> <deployed skill> /MIR /XD .git` (exit 3). Only the deployment copy changed; no dispatcher or source logic was rewritten.
- After: the four deployed hashes equal the clean-checkout hashes in section 1; heading is V2.3.3 RC; CLI apply default is `Wang Chunli`; PS1 `$Author = "Wang Chunli"`; SKILL.md apply example has no `--author`.
- Live proof: loading the `co-reviewer` Skill through the normal harness entry injected V2.3.3 content with the default-author statement.
- No author override was used: no `--author`, no `-Author`, no author-related environment variable, no one-off launcher argument. No expected author name was placed in any prompt.
- Untouched user workspaces: `E:\skills_maker\Co_reviewer` (dirty at `f8b7132...`) and `E:\skills_maker\Co_reviewer_mt11_pathB_f8b7132` (dirty detached at `f8b7132...`) were never fetched into, checked out, reset, stashed, cleaned, or overwritten.

## 3. Input hash/size comparison (before = after)

| Input | SHA-256 | Bytes |
| --- | --- | ---: |
| Main DOCX | `2c7f55b85721f1f73acf300e25367bdcc202e25f9ad3feb3e5cf0205c0dfa051` | 4,478,596 |
| Cover Letter DOCX | `9fbf54eba50d7080405babc6630640077f7ad88d0654ffb64b54499156964cd5` | 29,744 |
| SI DOCX | `bdd617faa4aa158e038f7ab32cae0aa6d2763088928ff555a4199b8f58f84c78` | 5,001,910 |
| Instructions TXT | `d544523bf733add1bfeff5fc4d0112ba9caacaada592652268d3051c30fcdb5f` | 22,692 |

Original initiating prompt (prior Round) SHA-256 `97efa28770f51fa4eac5a1f78c1995ac430768f962ce254a3296e04eac4e6465`; reused with only source checkout/commit/CI and output-directory references changed. No author hint was added.

## 4. New Round and stage results

- Parent: `E:\Writting\Capillary_bridge\08\co_reviewer_runs\real_docx_blindtest_wang_chunli_defaultcall_20261130\`
- Round: `round-20261130-165909-b683baee` (started via deployed `scripts\Start-CoReviewerRound.ps1`; inventory/audit/profile/baselines READY; 3 documents, 200 paragraphs, 0 errors).
- Prior Round `...\real_docx_blindtest_pr5_skill_v2.3.3_20261130\` was not edited, regenerated, or overwritten.

| Stage | Result |
| --- | --- |
| Instruction analysis | 47 atomic requirements; `validate-instruction-analysis` exit 0 |
| Coverage 1.1 | `sync-analysis-to-coverage` exit 0; internal `coverage_sha256=b1740c14ad194a28760a5f8d9b02c317e776c366054cd0897ea5ea819f5424ed` |
| Plan compile | 30 items / 45 targets; exit 0 |
| Preflight | 45/45 targets safe; exit 0 |
| Authorization | 45 authorized targets; receipt `authorization_sha256=6f35fdde3aefb70e0110f336cca17973b2f6755528d07c5b121caa5a5adefb94` |
| Apply (no `--author`) | exit 0 — Reviewers 7/7, Manuscript 32/32, SI 6/6 |
| Verify | exit 0 — 45/45 verified, 0 failed, 0 untracked-text violations |
| Clean views | compiled from exact Marked bytes; 3 compile reports PASS |
| Markup audit (hard gate) | 194 candidates, 194 PASS, 0 failed, 0 unresolved, gate PASS; bound to instruction SHA, authorized-plan SHA and all six delivered DOCX hashes |
| Final Gate | exit 0 — `verdict=READY`, `status=PATCH_READY`, `verification_scope=patch`, `round_status=NOT_VERIFIED`; QA PASS, PDF render PASS, manual fallback 0 |

Fail-closed intermediates were preserved, never overwritten: two preflight failures (over-broad vertical alignment; mixed-run replacement) and three Verify failures (character-format conflicts on an α/γ span). Each was resolved through explicit format maps and a single-target format binding; no gate was bypassed.

## 5. Native revision authors and formatting integrity

OOXML revision inventory of delivered Marked DOCX (`reports\revision_authors.json`):

| Document | `w:ins` | `w:del` | `w:rPrChange` | Author |
| --- | ---: | ---: | ---: | --- |
| Reviewers_marked | 4 | 4 | 11 | `Wang Chunli` |
| Manuscript_marked | 23 | 21 | 35 | `Wang Chunli` |
| SI_marked | 3 | 3 | 13 | `Wang Chunli` |

Missing/empty author count: 0. Legacy author labels (`Co_Reviewer Authorized Agent`, `Co_Reviewer`): 0. Attribution exists only as revision metadata; the mandatory markup audit resolved all 194 candidates with no unresolved literal formatting delimiters in visible text. `w:rPrChange` elements remain independent native formatting revisions; none were flattened or suppressed.

Delivered DOCX SHA-256 values (bound in the manifest and audit):

| File | SHA-256 |
| --- | --- |
| Reviewers_marked.docx | `309c1023b62b545abdac8c60cfbe941102287596d93bc2f8b3541db3efe05622` |
| Reviewers_clean.docx | `b739340014c620ac5661cf47754dc06447751246346ac7017141db5f123d0c16` |
| Manuscript_marked.docx | `a0e5808dc1c2f1b81ba3a530c342f82feea28bac39717c62f6a7bf82ff187540` |
| Manuscript_clean.docx | `3b8d8a0d7c8a1779e4891c9d54f637653fa36834f205f4409af9be63e24f4581` |
| SI_marked.docx | `127bebd2eb1bf6c7a12dd4cd9655d5010f5a0686211c2ef19e4da821ada608a2` |
| SI_clean.docx | `66cc4aa419673ff3413191145ba36f6a6029a20a845c2558c1605c37d44092c2` |

## 6. Word UI verification (redacted screenshot)

- Environment: desktop Microsoft Word 16.0, build 16.0.17932; Windows 11 10.0.26200. Not Word web / LibreOffice.
- Settings: All Markup / final view, Insertions and Deletions + Formatting enabled, revisions shown in balloons (`RevisionsMode=0`, `RevisionsFilter.Markup=2`).
- Word object model on `Manuscript_marked.docx`: 77 revisions total — type 1 (insert) 23, type 2 (delete) 21, type 3 (formatting) 33 — every revision `Author = Wang Chunli`. The OOXML `w:rPrChange` count (35) differs from Word's type-3 grouping (33) because Word groups/normalizes some nested formatting revisions; both inventories show the same author.
- Redacted screenshot: `evidence/word_ui_author_balloons_redacted.png`. All manuscript text and all balloon text excerpts are covered in black; only Word UI, ribbon, ruler and the three `Wang Chunli` author labels remain. No unredacted screenshot was uploaded.
- The document was opened read-only and closed without saving; delivered DOCX hashes were unchanged after inspection.

## 7. Audit comparison and deviations

- Prior V2.3.3 run: 138/138 audit candidates. This run: 194/194. The increase follows the larger authorized plan (45 vs 44 targets) and the greater number of authored inline formatting tokens; it is not a defect signal. Both runs resolved every candidate with zero unresolved results.
- No claim is made that a previously absent defect trigger was fixed. The audit is reported as a successful hard gate on this run's actual outputs only.
- Final status is `READY` / `PATCH_READY` with `round_status=NOT_VERIFIED`. No formal Patch chain or `verify-final-round` evidence was part of this default-call test; a CLI/gate result is not represented as whole-Round completion. Author scientific/semantic review remains a separate outstanding step.
- No blockers. No push/merge/PR creation/publication/submission of manuscript files. No repository branch or setting changes other than this new evidence branch.
