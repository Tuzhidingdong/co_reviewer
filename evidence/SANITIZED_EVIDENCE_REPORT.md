# Sanitized evidence bundle — Co_Reviewer V2.3.3 blind-test follow-up

Read-only publication. The completed Round and all original evidence were not modified; no Apply/Verify was rerun and no DOCX/PDF was regenerated. No manuscript DOCX/PDF, manuscript text or raw log is included.

## 1. Input hash comparison (full values, before and after)

| File | Bytes | This-run before / after SHA-256 | Previous V2.3.2 value | Match |
|---|---:|---|---|---|
| `art_file_water_WangChunli_clean.docx` | 4,478,596 | `2c7f55b85721f1f73acf300e25367bdcc202e25f9ad3feb3e5cf0205c0dfa051` | `2c7f55b85721f1f73acf300e25367bdcc202e25f9ad3feb3e5cf0205c0dfa051` | YES |
| `Cover_Letter_Nature_Water.docx` | 29,744 | `9fbf54eba50d7080405babc6630640077f7ad88d0654ffb64b54499156964cd5` | `9fbf54eba50d7080405babc6630640077f7ad88d0654ffb64b54499156964cd5` | YES |
| `SI_water_WangChunli_clean.docx` | 5,001,910 | `bdd617faa4aa158e038f7ab32cae0aa6d2763088928ff555a4199b8f58f84c78` | `bdd617faa4aa158e038f7ab32cae0aa6d2763088928ff555a4199b8f58f84c78` | YES |
| `text_revision_instructions.txt` | 22,692 | `d544523bf733add1bfeff5fc4d0112ba9caacaada592652268d3051c30fcdb5f` | `d544523bf733add1bfeff5fc4d0112ba9caacaada592652268d3051c30fcdb5f` | YES |

The before values recorded in the Round's `input_hash_manifest.json` equal the after values; all four files were read-only copies and the originals were never written. Manifest: `reports/input_hash_manifest.json`; post-run check: `reports/final_integrity.json`.

## 2. Sanitized `final_markup_audit` evidence

Counts preserved from the original report: **total 138, passed 138, failed 0, unresolved 0, result PASS**.

| Document role | View | Candidates | PASS | FAIL | UNRESOLVED |
|---|---|---:|---:|---:|---:|
| Manuscript | clean | 40 | 40 | 0 | 0 |
| Manuscript | marked | 40 | 40 | 0 | 0 |
| Reviewers | clean | 15 | 15 | 0 | 0 |
| Reviewers | marked | 15 | 15 | 0 | 0 |
| SI | clean | 14 | 14 | 0 | 0 |
| SI | marked | 14 | 14 | 0 | 0 |

Every retained candidate has a stable ID (`MA-nnnn`), document role, Marked/Clean view, Word part, paragraph/target locator, markup kind and delimiter class, `literal`/`formatting_syntax` classification, expected Word format, observed Word format and PASS/FAIL/UNRESOLVED. All manuscript excerpts and full visible text are replaced with `[REDACTED]`; see `sanitized_final_markup_audit.json` for the 138 rows. A raw-character blacklist was not used; scientific `>` and author-line `*` characters were resolved from context.

## 3. Explicit old-defect check

| Pattern | Instruction TXT | Authored intents | Authorized Plan | Statement |
|---|---:|---:|---:|---|
| `vO2~~` | 0 | 0 | 0 | Did **not** occur in this run's source, authored intents or Plan; no candidate was created for it. |
| `cm^-1^` | 0 | 5 | 0 | Occurred only as authored inline formatting syntax (`^…^`) in the intents; the compiled Plan contains plain visible text plus native superscript format operations. |

For the five `cm^-1^` markup occurrences: classification `formatting_syntax`, expected native format `superscript` on the exponent token; the markup delimiters were absent from both Marked and Clean visible text (`failed=0`, `unresolved=0` across all 138 candidates), and the character/script run-format checks passed (Verify 44/44, markup audit PASS). Superscript-class candidate IDs (Marked and Clean views; includes the exponent notation cases): `MA-0009, MA-0010, MA-0013, MA-0014, MA-0017, MA-0018, MA-0019, MA-0020, MA-0023, MA-0024, MA-0027, MA-0028, MA-0029, MA-0030, MA-0033, MA-0034, MA-0041, MA-0042, MA-0047, MA-0048 …`. No literal `vO2~~` or `cm^-1^` residue was found. This audit did not ‘fix’ a defect it never encountered; it independently confirmed the notation was translated.

## 4. Audit integrity

- Original `final_markup_audit.json` SHA-256: `0edfb012d8d6ccc7f1a53ed7854b40ffc254ef6d168f05427175050dee7f4388`
- Sanitized derivative SHA-256: `57c9bd05f2b7b36782ef9bd4ea6d9442aab63198081a62014370b04804651a03`
- Source instruction SHA-256: `d544523bf733add1bfeff5fc4d0112ba9caacaada592652268d3051c30fcdb5f`
- Authorized Plan SHA-256: `a1abdc20aa0997532a1335bee3c413b5cd15c4308817bf31fab2a794bba318fb`
- Audited DOCX SHA-256 values:
  - `Cover_Letter_Nature_Water_clean.docx`: `b55c1dfe1df5a9576b22aef38c3c0fc2685be09331cc150dd376c3ddabf97aa3`
  - `Cover_Letter_Nature_Water_marked.docx`: `c7c949e4bb290ac94e91f2055ee356221a28368bf0a8d29b2eeb6dfac6b9778a`
  - `SI_water_WangChunli_clean.docx`: `8253c9575251bc3fc39419c11f489179077735a9e7b772476d8183a57e0749a5`
  - `SI_water_WangChunli_marked.docx`: `36d51043e1f18379ab5e76375d4cbaff131be4827e2300489ee8826165a3d79e`
  - `art_file_water_WangChunli_clean.docx`: `4e7bd41b02653e52beeea9ba66fb27605f5d336ba415bcd32a9ba659c8f859d0`
  - `art_file_water_WangChunli_marked.docx`: `cdd005dabb71ce4cda8489d19b71f78fb5f75ef7452613cbdfda2c9ab1d15d77`
- All six delivered DOCX files were scanned in both Marked and accepted/Clean views; totals are itemised in section 2.
- No DOCX, Plan, Coverage, receipt or Verify report was edited after verification. The read-only markup-audit generator was re-run once after Final Gate with a stricter scanner; all bound hashes stayed identical. Final Gate report filenames were normalized to make the canonical file the READY result; the earlier BLOCKED result is preserved as final_gate_report.blocked_initial.* and is not hash-bound to any receipt.

## 5. Prompt equivalence proof

- Recovered original initiating prompt SHA-256: `97efa28770f51fa4eac5a1f78c1995ac430768f962ce254a3296e04eac4e6465`
- V2.3.3 reused prompt SHA-256: `24ea17be6ebd47e2fb1ee358b7d97fada02c2a5bdd9d5dfb0c6dd076438120ec`
- Changed lines: 8; only the permitted branch, commit, CI and isolated output-directory reference lines changed (verified programmatically: `True`).
- Redacted unified diff (reference lines only, no manuscript content):
```diff
--- recovered-original
+++ v2.3.3
@@ -4,13 +4,13 @@
 
 仓库：`https://github.com/Tuzhidingdong/co_reviewer.git`
 
-分支：`feat/paragraph-insert-reference-unified-clean-20261129`
+分支：`fix/skill-final-markup-audit-v2.3.3`
 
 指定提交：
 
-`f71975814081eee101107d53a629ff8f9ced34fb`
+`fb689fbe1562ad2125d17575923df278370f55f7`
 
-CI：`https://github.com/Tuzhidingdong/co_reviewer/actions/runs/46339408262`
+CI：`https://github.com/Tuzhidingdong/co_reviewer/actions/runs/46355503501`
 
 在独立目录检出指定提交。运行前确认 HEAD 精确一致且工作区干净。
 
@@ -47,7 +47,7 @@
 
 独立工作目录：
 
-`E:\Writting\Capillary_bridge\08\co_reviewer_runs\real_docx_blindtest_pr5_20261130`
+`E:\Writting\Capillary_bridge\08\co_reviewer_runs\real_docx_blindtest_pr5_skill_v2.3.3_20261130`
 
 本轮使用全新 Round、全新运行状态和独立输出目录。
 
```

## 6. Final-gate separation

- CLI consumes `final_markup_audit.json`: **False** — No occurrence of 'final_markup_audit' in repo Python sources; CLI final-gate has no such argument..
- Markup audit: separate Skill-mandated hard gate, result **PASS**, exit code 0.
- CLI `final-gate`: **READY** / `PATCH_READY` / `round_status=NOT_VERIFIED`, exit code 0. BLOCKED (exit 1), preserved.
- No CLI integration is implied: the two gates were executed independently.

## 7. Coverage / target-count reconciliation

| Metric | V2.3.2 | V2.3.3 |
|---|---:|---:|
| Atomic requirements | 29 | 31 |
| Plan items | 30 | 30 |
| Physical targets | 46 | 44 |

Requirement counts by document and status:

| Round | CoverLetter planned | CoverLetter no_change | Manuscript planned | SI planned |
|---|---:|---:|---:|---:|
| V2.3.2 | 4 | 1 | 21 | 3 |
| V2.3.3 | 4 | 1 | 23 | 3 |

Plan items and targets by document:

| Round | Items (MS / CL / SI) | Targets (MS / CL or Other / SI) |
|---|---|---|
| V2.3.2 | 30 total | 46 total ({'Manuscript': 33, 'Other': 7, 'SI': 6}) |
| V2.3.3 | 30 total | 44 total ({'Manuscript': 31, 'Reviewers': 7, 'SI': 6}) |

Redacted prior→current requirement mapping (IDs and source line ranges only):

| Task | V2.3.2 requirement IDs (lines) | V2.3.3 requirement IDs (lines) |
|---|---|---|
| CL-01 | `REQ-CL-01-01` L15–L21 (planned) | `REQ-CL-01-A` L15–L23 (planned) |
| CL-02 | `REQ-CL-02-01` L25–L31 (planned); `REQ-CL-02-02` L25–L32 (no_change) | `REQ-CL-02-A` L25–L31 (planned); `REQ-CL-02-B` L25–L33 (no_change) |
| CL-03 | `REQ-CL-03-01` L35–L41 (planned) | `REQ-CL-03-A` L35–L43 (planned) |
| CL-04 | `REQ-CL-04-01` L45–L51 (planned) | `REQ-CL-04-A` L45–L53 (planned) |
| MT-01 | `REQ-MT-01-01` L59–L65 (planned) | `REQ-MT-01-A` L59–L67 (planned) |
| MT-02 | `REQ-MT-02-01` L69–L75 (planned) | `REQ-MT-02-A` L69–L76 (planned) |
| MT-03 | `REQ-MT-03-01` L78–L84 (planned); `REQ-MT-03-02` L78–L89 (planned) | `REQ-MT-03-A` L78–L84 (planned); `REQ-MT-03-B` L78–L91 (planned) |
| MT-04 | `REQ-MT-04-01` L93–L99 (planned) | `REQ-MT-04-A` L93–L100 (planned) |
| MT-06 | `REQ-MT-06-01` L104–L110 (planned) | `REQ-MT-06-A` L104–L112 (planned) |
| MT-07 | `REQ-MT-07-01` L114–L120 (planned) | `REQ-MT-07-A` L114–L121 (planned) |
| MT-08 | `REQ-MT-08-01` L123–L129 (planned) | `REQ-MT-08-A` L123–L130 (planned) |
| MT-09 | `REQ-MT-09-01` L132–L138 (planned); `REQ-MT-09-02` L132–L143 (planned) | `REQ-MT-09-A` L132–L138 (planned); `REQ-MT-09-B` L132–L145 (planned) |
| MT-10 | `REQ-MT-10-01` L147–L153 (planned); `REQ-MT-10-02` L147–L158 (planned); `REQ-MT-10-03` L147–L160 (planned); `REQ-MT-10-04` L147–L164 (planned); `REQ-MT-10-04B` L147–L164 (planned); `REQ-MT-10-05` L147–L167 (planned) | `REQ-MT-10-A` L147–L153 (planned); `REQ-MT-10-B` L147–L158 (planned); `REQ-MT-10-C` L147–L160 (planned); `REQ-MT-10-D1` L147–L163 (planned); `REQ-MT-10-D2` L147–L164 (planned); `REQ-MT-10-D3` L147–L165 (planned); `REQ-MT-10-D4` L147–L166 (planned); `REQ-MT-10-D5` L147–L167 (planned) |
| MT-11 | `REQ-MT-11-01` L170–L177 (planned) | `REQ-MT-11-A` L170–L178 (planned) |
| MT-12 | `REQ-MT-12-01` L180–L188 (planned) | `REQ-MT-12-A` L180–L188 (planned) |
| MT-13 | `REQ-MT-13-01` L190–L197 (planned) | `REQ-MT-13-A` L190–L197 (planned) |
| MT-15 | `REQ-MT-15-01` L201–L209 (planned) | `REQ-MT-15-A` L201–L209 (planned) |
| MT-17 | `REQ-MT-17-01` L212–L218 (planned) | `REQ-MT-17-A` L212–L219 (planned) |
| SI-03 | `REQ-SI-03-01` L227–L234 (planned) | `REQ-SI-03-A` L227–L234 (planned) |
| SI-04 | `REQ-SI-04-01` L236–L243 (planned) | `REQ-SI-04-A` L236–L244 (planned) |
| SI-09 | `REQ-SI-09-01` L249–L256 (planned) | `REQ-SI-09-A` L249–L256 (planned) |

Explanation: Two extra atomic requirements: the three bibliography renumber operations were recorded as three separate requirements (REQ-MT-10-D3/D4/D5) instead of being grouped under one prior requirement, and the two insertions were recorded as D1/D2. Two fewer physical targets: two redundant Pass-2 format-only targets were no longer needed (MT-09b alpha italic is inherited from the source run; MT-10b exponent formatting is preserved by the validated replacement_format_map). No requested operation was dropped, merged into an untraceable target, or reclassified as no_change without evidence; the only no_change is the CL-02 conditional gamma check, present with source evidence in both rounds.

All original requested operations covered: **True**. No requirement was dropped, merged into an untraceable target, or reclassified as `no_change` without evidence; the sole `no_change` is the CL-02 conditional gamma check, supported by current-source evidence in both rounds.
