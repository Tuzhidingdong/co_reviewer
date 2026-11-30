# v1-v5 iteration provenance audit — 2026-11-30 real-DOCX blind test

Task source: PR #5 `issuecomment-7268618447`. Scope: **read-only post-hoc process audit**.
No production/Apply/Verify/Clean/Final Gate command was rerun; no local file, DOCX, PDF,
Plan, receipt or report was modified. Only this report and a sanitized evidence index are published.

## 1. Executive summary

- **Judgment: PARTIALLY_SUPPORTED.**
- The four version transitions each have a direct artifact trail: a persisted CLI failure record, a
  changed `intents` snapshot with field-level differences, a regenerated Plan and a new authorization
  receipt. The changes are narrowly targeted at the exact failure reported by the preceding run.
- Per the persisted task context and the absence of any human edit/approval artifact, the corrections
  were implemented by the **Agent autonomously** (4/4 transitions). However, an independent operator
  attribution log (session transcript / user-attributed command log) is **not persisted in the round**;
  therefore "no human involvement" cannot be proven as a strong claim. It is classified as
  *autonomous correction, supported by artifact authorship and task context, not by an operator log*.
- Machine authorization receipts (`instruction_based_authorization`) exist for every version;
  they are **not** human approval. No `author_approval` receipt exists.

## 2. Version timeline (relative paths; hashes are full SHA-256)

| Version | `intents` SHA-256 | Plan SHA-256 | Authorization SHA-256 | Verify log outcome | `intents` mtime (UTC, ordering aid only) |
|---|---|---|---|---|---|
| v1 | `8f7744b79ba793da1884aeaf1f1042ae07ec06ca4a732f2fd86ab0d567143941` | `98e1c60b7bc5cd324a1c56fda6f320215abb69aca0143a592392a352d2c33a28` | `c124fb3508e9122b35a0084d34b6a5f9fdcd2d729f52673426e3e4aa9086ca4b` | [ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 43, failed 2. | 2026-11-30T03:26:05.899110+00:00 |
| v2 | `34d1df992f2c9c48894cba2d4ca58f3614be0cc3a4648cee6a79122034ef455e` | `daeee794dd4e069c21b98b449e987c6569920c304729f95fec0965ca6dfaddaa` | `2c09f0ea865ecce1b932e28bd4aca6ae7fb94998ff6491f51785eb01122a6f69` | [ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 43, failed 2. | 2026-11-30T03:31:33.381470+00:00 |
| v3 | `fb75ea5f50d5f7ab180893052d790015907418447c334ee0b9ca8278e76dec9c` | `7e0a526698749e0938d3e125b3a8f8e7fbdf907de7cb712b80e5fdda6034f3bb` | `97a93829bd8023177fcaf97c785134c07ac56d046aae71870d89f384ac668341` | [ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 44, failed 1. | 2026-11-30T03:35:57.124507+00:00 |
| v4 | `1502aa44640a9e47a7bbd7d9bff3eb844dde1328814f46935060aa1c3c8d9ff9` | `68a1e7a25c253ef4dc97f06b9494d8886f6aafe65cd1c0899a39323bebbe0556` | `387a00ca33dc9d888b53aa159096b474decb1e7507605001bcd040160001be84` | [VERIFY] 45/45 targets verified; 0 failed. | 2026-11-30T03:39:03.123950+00:00 |
| v5 | `177acac451572881c30d3b0ff0392578e836b2188f288aeea07442edf3525431` | `32223c3712d58e111e31ae0595691538b2186f4f59f369060206177d4d7841f7` | `3aeba4c4773b8bad62bcdb6a470c656b1e0687981365ac8d9924b655f041031e` | [VERIFY] 46/46 targets verified; 0 failed. | 2026-11-30T03:43:39.671699+00:00 |

Version numbering basis: the filenames themselves (`intents.json` = v1, `.v2` … `.v5`) plus execution
order recorded in `logs/RUN_LOG.md`. No separate version registry or release tag exists; the numbering
is not independently defined beyond these artifacts.

## 3. Failure -> correction mapping

### v1 -> v2
- Observed failure (persisted machine log `logs/verify.log`): `[ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 43, failed 2.`. Verify wrote no report.
- Target-level detail (MT10INS2 insertion anchor invalidated by a same-paragraph renumber edit;
  MT09b character-format expectation conflict): produced by `analysis/debug_verify.py` and recorded in
  the Agent-authored `logs/RUN_LOG.md`; the diagnostic **stdout was not persisted**, so the per-target
  failure detail is only partially machine-evidenced.
- Change (field-level diff, see `intents_diff_summary.json`): MT10INS2 `find`/`anchor_text` +
  `inserted_format_map` changed; MT09b `replacement_format_map` changed; all `output_file` values
  moved to a new `outputs/v2/` directory. Generator: `analysis/make_v2.py`, `analysis/fix_mt09b_map.py`.
- Operator source: Agent, from the CLI failure and its own diagnostic script. No human instruction
  artifact exists for this change.

### v2 -> v3
- Observed failure (`logs/verify.v2.log`): `[ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 43, failed 2.`.
- Change: MT10INS2 `find`/`anchor_text`/`position`/`inserted_format_map` changed (anchor moved to an
  unchanged paragraph with same-anchor ordering); MT09b gained `format_intent`. Generator:
  `analysis/make_v3.py`; diagnostic `analysis/debug_verify_v2.py`.
- Operator source: Agent, from the CLI failure. No human instruction artifact.

### v3 -> v4
- Observed failure (`logs/verify.v3.log`): `[ERROR] Verify target coverage is incomplete: expected 45 target(s), verified 44, failed 1.`.
- Change: MT09b `format_intent` token extended. Generator: `analysis/make_v4.py`; diagnostic
  `analysis/debug_verify_v3.py`.
- Operator source: Agent, from the CLI failure. No human instruction artifact.

### v4 -> v5
- Machine status at v4 was actually **successful**: `logs/verify.v4.log` = `[VERIFY] 45/45 targets verified; 0 failed.`, and
  `reports/verify_report.v4.json` persists with 45/45 passed. The trigger for v5 was an Agent-authored
  independent content scan (scripts `analysis/verify_content.py`, `analysis/scan_markup.py`) that found
  literal markup remnants in the v4 output. **No machine report of that v4 content failure is persisted**;
  the reason is documented only in `logs/RUN_LOG.md` and `FINAL_REPORT.md` (Agent-authored narrative).
- Change: MT08 `replace` + `replacement_format_map` rebuilt; MT10b `replace` rebuilt; Coverage regenerated
  as `instruction_coverage.v5.json` because target count rose 45 -> 46; all outputs redirected to
  `outputs/v5/`. Generators: `analysis/make_v5.py`, `analysis/make_coverage_v.py`.
- Operator source: Agent's own QA check, not a human report. No human instruction artifact.

## 4. Human intervention classification

| Category | Count (transitions) | Evidence basis |
|---|---:|---|
| Autonomous correction (Agent diagnosed from tool output and implemented) | 4 (v1->v2, v2->v3, v3->v4, v4->v5) | CLI failure logs + field-level intents diffs + persisted Agent-authored generator scripts with rationale comments; no human fix instruction persisted |
| Human guidance (person identified problem or direction, Agent implemented) | 0 evidenced | no persisted human message pointing at a specific defect during v1-v5 |
| Human direct edit (person edited Plan/input/receipt/document/intermediate) | 0 evidenced | all version files are outputs of persisted scripts; no external edit record; file mtimes alone are not used to attribute operators |
| Human authorization/approval (scientific or workflow decision) | 0 for the fixes | initial blind-test task was human-assigned, but specific fixes had no approval receipt; machine `instruction_based_authorization` is explicitly not human approval |
| Unverifiable attribution | see section 6 | no persisted operator log / session transcript |

Counting rule: one "correction event" = one adjacent-version pair with changed `intents` fields and a
regenerated Plan/receipt. The initial task assignment is not counted as a correction event.

## 5. Input / Round / code continuity

- All five versions live in the same round directory `<ROUND_ROOT>`; no second Round folder, no
  marker of a Round restart, input replacement, or restore-from-old-state was found in the artifacts.
- Authorization receipts for v1-v5 all carry the same `source_instruction.sha256` (`d544523bf733…`)
  and the same three input DOCX SHA-256 values (`2c7f55b85721…`, `9fbf54eba50d…`,
  `bdd617faa4aa…`); `reports/integrity_hashes.json` confirms originals unchanged.
- Local clone HEAD is `f71975814081eee101107d53a629ff8f9ced34fb`, matching the pinned baseline.
  There is no per-command code-SHA log, so continuous invariance *during* the round is only
  indirectly supported by the final state and unchanged input hashes.
- Output directories differ by version (`outputs/`, `outputs/v2/` … `outputs/v5/`): earlier outputs
  were preserved as evidence rather than deleted or overwritten.

## 6. Unverifiable items and missing evidence

- Independent operator identity/command attribution log (who typed each command) — missing; cannot be inferred from mtimes.
- Full session/task transcript as a persisted file — missing; the "no human guidance" statement rests on the task context and absence of contrary artifacts, not on a stored transcript.
- v1-v3 per-target Verify failure details (target IDs and offsets) — diagnostic stdout was not tee'd to a file; only overall counts persist in logs.
- v4 independent content-scan failure report — missing; only Agent-authored narrative persists.
- Verbatim CLI argv for compile/preflight/authorize/verify per version — summarized in `RUN_LOG.md`, not stored verbatim.
- Per-version code-SHA attestations — only final HEAD is persisted.

## 7. Judgment and scope

**PARTIALLY_SUPPORTED.** The provenance of *what changed and why* is directly evidenced by persisted
artifacts for all four transitions, and the changes are consistent with autonomous Agent diagnosis.
The stronger claim that *no human was involved at all* lacks an independent operator log and is therefore
marked unverifiable rather than asserted. This audit does not alter the prior conclusion that Verify and
Final Gate passed while `ROUND_COMPLETE` remains unproven.

## 8. SHA-256 of new files published here

`intents_diff_summary.json`: `dec9672f94bf9651d6b5edad3d787cbad91a645633cfeeb0cfbf98c551e31601`
`provenance_evidence_index.md`: `b05f584ca4fe4a928b2955184f5eba5a2b76c7a2fa40f6e70214cccd064bc1df`
