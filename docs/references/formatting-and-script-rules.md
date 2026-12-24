# On-demand reference: formatting-and-script-rules.md

> Complete migrated rules for Semantic Profile, Run/character formatting maps, two-pass FormatChange and paragraph insertion formatting.
>
> Original rule blocks and paragraph units below are migrated verbatim from the preceding main Skill. Do not summarize or weaken these requirements.

---

### Stage 1.1 — Build and reuse the document semantic/format profile

The initial audit also creates `reports/document_semantic_format_profile.json`. Read this profile during the initial manuscript analysis; do not reopen the entire original DOCX later just to rediscover formatting.

The profile deliberately separates two zones:

- `body_occurrences`: independent instances of single-letter symbols, Greek letters, superscript/subscript characters, mathematical symbols and directly formatted Runs, each with its own occurrence ID, position, paragraph style, format properties and surrounding context.
- `reference_occurrences` and `reference_entries`: bibliography-only instances, paragraphs and reference-list style groups. These are a separate formatting system. Never use a body occurrence as a reference-list formatting source, or a reference entry as a body formatting source.

The profile records every occurrence separately. Occurrences are never merged or assigned one global format merely because they share the same visible character; their contexts, positions and format properties remain distinct.

For body edits, choose a source occurrence only when it has the same contextual semantic role as the new content; glyph identity alone is insufficient. For a bibliography edit, compare the corresponding bibliographic field against comparable entries in the same reference list. Use the profile's style groups and comparable entries; never select the most frequent pattern automatically when multiple patterns exist.

During the initial manuscript analysis, create `reports/document_semantic_annotations.json` conforming to `schemas/document-semantic-annotations.schema.json`. This is a sparse, occurrence-specific semantic archive bound to the profile's workspace fingerprint and each document's source/profile hashes. Annotate only occurrences that may need semantic disambiguation or reusable special formatting; do not spend tokens classifying ordinary prose characters.

Each annotation must identify the exact `occurrence_id`, its contextual `semantic_role`, short evidence from the archived context or an explicit definition, and confidence. Use `semantic_group` only when multiple occurrences represent the same concept. Never merge occurrences merely because their visible glyph is the same. For references, identify bibliographic field roles (author, title, journal, year, volume, pages, DOI, etc.) separately from body symbols. The reference field format source must still come from another comparable entry in the same reference list.

The profile stores direct Run properties and surrounding text. The annotation file stores the initial semantic interpretation. Later tasks must consult these two artifacts rather than rereading the whole DOCX. When choosing a format source, first find an annotation with the same contextual semantic role/group, then select its corresponding occurrence ID. If no matching annotation exists, use the archived contexts to make a bounded decision for that operation; do not rescan the original DOCX or invent format properties.

If a new character needs a non-default format, use a profile occurrence as its source. In the executable scope, declare `two_pass: true`, provide `format_authorization` with the target document's per-document `profile_fingerprint` (not the aggregate workspace profile fingerprint) and the zone, and add `format_operations` with `source_occurrence_id`, `find`, `scope_find` (the exact replacement text) and `scope_offset`. Do not invent the `properties` values: Workflow Preparation resolves those values from the cited source occurrence. The code rejects unknown IDs, stale profiles, unsupported direct properties, cross-zone sources and paragraph-style mismatches. For text that needs no special formatting, omit FormatChange and allow the existing source paragraph/run style to apply. For `vertAlign=subscript` or `vertAlign=superscript`, `find` must be an exact local token and must exactly equal the referenced occurrence's `text`; it must contain no whitespace. Never apply vertical alignment to a multiword phrase or sentence. Format separate local tokens with separate operations.

**Script-format preservation (superscript/subscript) is mandatory and never inferred silently.** When a long mixed-format replacement reuses a source Run that carries `vertAlign=superscript` or `vertAlign=subscript`, the default expectation is that the same source script formatting is preserved on the exact matching tokens of the replacement. The Apply writer recovers source script tokens by conservative character alignment (non-whitespace source tokens only, Unicode minus normalized to ASCII `-`); if a script token cannot be recovered unambiguously, Apply fails closed with `MAPPED_SCRIPT_SEGMENT_NEEDS_EXPLICIT_PASS2` and requires an explicit Pass-2 `format_operations` entry. There is no silent baseline fallback: never rely on the old baseline-reset heuristic that dropped script formatting from a long replacement. Formatting a whole sentence or multiword phrase as script is never valid; when a source script Run spans more than a local token, use a `replacement_format_map` or explicit Pass-2 format operations with exact token scopes.

The reference profile reports multiple style groups without choosing a majority. If an explicit current author instruction conflicts with historical formatting observations, the current instruction takes precedence unless a confirmed mandatory journal rule or stronger safety constraint applies. Record the difference in the Round; do not silently veto the current instruction based only on a historical profile.

The command also writes a bounded `review_decision_queue.json` conforming to `schemas/review-decision.schema.json`. Each comment packet contains the native anchor once, compact match coordinates, and at most 8 context excerpts of at most 1,200 characters each. Use `--comment-ids <comment-id>` when only one comment needs semantic analysis; the full audit report remains complete while the AI queue contains only the selected item. Use this as the only model input for semantic decisions, one comment at a time.

For each selected item, the Supervisor determines a structured `disposition` (`manuscript`, `si`, `reply_only`, `manuscript_and_si`, `no_change`, or `clarification_needed`), evidence-based rationale, exact targets, response outline, supporting evidence, missing evidence/questions and confidence. A clear user request to address reviewer feedback authorizes routine, evidence-supported revisions within that request; do not pause for routine Plan/Coverage review. Do not promote candidate matches to confirmed targets, invent evidence, or expand scope. Set `requires_user_approval` only when an explicit unresolved question, material conflict, unsupported claim, ambiguous target or other exception requires the author to decide. Otherwise keep all decisions traceable and proceed under instruction-based authorization.

The XML inventory provides stable part/paragraph/paraId coordinates, not rendered page and line numbers. Word pagination and line wrapping depend on layout. Do not invent page/line values from XML; obtain them only after rendering/layout inspection in Word or report stable paragraph coordinates. Decide whether work belongs in Manuscript, SI, Reply only, multiple documents, no change or requires clarification. Cite supplied evidence. Routine decisions proceed automatically after the Plan/Coverage checks; unresolved material decisions pause for the author. Never infer scientific results or invent edits.

For exact Run boundaries and local formatting, use the read-only `inspect-runs` command before preparing `replacement_format_map` or `format_operations`:
```powershell
python scripts/co_reviewer_cli.py inspect-runs --docx input.docx --paragraph p000123 --find "exact span"
python scripts/co_reviewer_cli.py inspect-runs --docx input.docx --contains "unique paragraph text" --out run_map.json
```
The JSON includes Run offsets, direct bold/italic/script properties, complex boundaries and exact `source_offset` mappings. Paragraph indices are 1-based; source offsets are 0-based. The command never modifies the DOCX.

#### Mandatory source-markup-to-Word-format audit

Mechanical Verify proves that the DOCX matches the authorized Plan; it does **not** prove that the Plan correctly translated every formatting notation in the author's instructions or replacement text. Therefore, before treating a batch as deliverable, independently audit the actual Marked and accepted/Clean DOCX outputs against the original instruction, Coverage and approved Plan:

1. Inventory every formatting-control delimiter or markup-like token present in the relevant source instruction and executable `find`/`replace` text (including paired or trailing forms such as `~~` and `^...^`). For each occurrence, explicitly classify it as either (a) literal text the author wants printed, or (b) notation that must be converted into native Word formatting. Do not infer the classification from the Plan alone; reconcile it with the author's instruction and surrounding scientific/text context. If ambiguous, block and request clarification rather than silently choosing.
2. For notation classified as formatting, verify that the Plan represents the intended visible characters and native Word run properties, and that the delimiters themselves are absent from the final visible text. Check the actual DOCX text and run properties independently; do not rely only on Verify's Plan-to-output comparison. For superscript/subscript/italic/bold/strike or other supported formatting, compare the exact intended character span with the actual Word formatting. For literal-text classifications, verify the literal characters are preserved exactly and are not accidentally formatted.
3. Scan the complete delivered Marked and accepted/Clean views, including body paragraphs, tables and other supported text-bearing Word parts, for unclassified or unconverted markup-like remnants. A raw-character blacklist is forbidden: characters such as `^` or `~` may be legitimate scientific or literal text. Every occurrence must be resolved against the source/Plan classification; unresolved candidates fail the audit.
4. Write a machine-readable `reports/final_markup_audit.json` bound to the exact source-instruction SHA-256, Plan SHA-256, and each audited DOCX SHA-256. For every candidate record its source/target identity, exact token/span, classification (`literal` or `formatting_syntax`), expected visible text/format, observed visible text/format, and result. Include document/part and paragraph anchor. The report must include total, passed, failed and unresolved counts.
5. This audit is a mandatory delivery gate, not an optional extra QA step. Any failed or unresolved candidate, missing report, hash mismatch, or unscanned delivered DOCX blocks delivery even when `verify` and `final-gate` otherwise report READY. Correct only the affected Plan/targets in a new isolated batch, then rerun Apply, Verify, this audit and Final Gate against the resulting exact artifacts. Preserve failed-batch evidence; never overwrite it. Do not create a new full production package for a diagnostic-only check.

This audit checks instruction-to-Plan translation and final visible formatting. It does not establish scientific correctness or replace author semantic review.

Use the official read-only scanner and finalizer before Final Gate. Pass **every** delivered Marked and Clean DOCX explicitly, and classify each candidate in the generated JSON (`classification`, `expected_visible_text`, `expected_format`). Do not infer whether a candidate is literal or formatting syntax from its characters alone:

```powershell
$approvedPlan = Join-Path $batchDir "revision_plan.applied.json"
$instructionFile = "<exact-original-instruction-file>"
$markedDocx = "<delivered-marked.docx>"
$cleanDocx = "<delivered-clean.docx>"
$candidates = Join-Path $batchDir "reports\final_markup_audit.candidates.json"
$markupAudit = Join-Path $batchDir "reports\final_markup_audit.json"

python scripts/co_reviewer_cli.py scan-markup-audit `
  --instructions $instructionFile `
  --plan $approvedPlan `
  --document "marked-manuscript=$markedDocx" `
  --document "clean-manuscript=$cleanDocx" `
  --out $candidates

# Agent/reviewer fills classification, expected_visible_text and expected_format
# for every candidate in $candidates, preserving candidate IDs and coordinates.
python scripts/co_reviewer_cli.py finalize-markup-audit `
  --candidates $candidates `
  --instructions $instructionFile `
  --plan $approvedPlan `
  --out $markupAudit

python scripts/co_reviewer_cli.py final-gate `
  --plan $approvedPlan `
  --docs $markedDocx $cleanDocx `
  --round-root $roundRoot `
  --markup-audit $markupAudit
```

scan-markup-audit exits successfully after writing the unresolved candidate inventory; it does not classify or approve candidates. finalize-markup-audit independently rebuilds the inventory and returns non-zero unless all candidates pass. The final-gate command **hard-validates** the final report, instruction/Plan/document hashes, and exact Marked + Clean delivery set. When --markup-audit is omitted, Final Gate searches the batch `reports/final_markup_audit.json`; absence, malformed content, stale hashes, failed/unresolved candidates, or any omitted delivered DOCX blocks Final Gate. There is no skip switch.

Only after the author has reviewed the revised Manuscript/SI and confirmed scientific meaning/cross-document consistency, record verification against the exact Patch IDs:

```powershell
python scripts/co_reviewer_cli.py confirm-verified --plan (Join-Path $batchDir "revision_plan.applied.json") --revision-ledger $revisionLedger --ids <patch-id> --semantic-review-confirmed
python scripts/co_reviewer_cli.py sync-workflow-ledger --workflow-ledger $preparedWorkflow --revision-ledger $revisionLedger
python scripts/co_reviewer_cli.py publish-batch --workflow-ledger $preparedWorkflow --revision-ledger $revisionLedger --batch-dir $batchDir
```

Publication atomically moves the Workflow Ledger's active-document pointers to the verified Marked DOCX outputs. Do not publish before every Patch in the batch is verified and the Workflow Ledger is synchronized. A later batch must be built from the newly published active pointers, never from the original source DOCX. Continue until all in-scope document-changing tasks are verified or explicitly blocked/deferred. Preserve the same Workflow Ledger, RevisionLedger and `runs/` root throughout the round.

## Frozen semantic-profile-first editing policy (2026-11-22)

Formatting decisions must be front-loaded into the initial source inventory and reusable profile. Do not add a second whole-manuscript read after the first inventory solely to rediscover symbol meanings or formatting.

Do not use an LLM after Apply to re-judge whether the same semantic/format decision was correct, and do not introduce repeated AI QA/remediation loops. The author-approved content plan and the profile-backed format source are the decision inputs. After Apply, retain only deterministic execution-integrity checks needed to prove that the authorized target was edited, native Track Changes was written, the source was not overwritten, and the DOCX package remains structurally readable. Existing deterministic transaction, hash, exact-text and Marked-to-Clean safeguards are not replaced by an LLM check.

## Mandatory production editing path and formatting safeguards

- A paragraph insertion whose anchor contains multiple direct Run formats may proceed only with an explicit `inserted_format_map`. Each segment has exactly `inserted_start`, `inserted_end`, and `source_offset`; segments must cover the complete inserted text contiguously, and each `source_offset` is measured from the exact unique `anchor_text` occurrence and must resolve to one ordinary source Run. Each inserted segment inherits the direct formatting of that one Run. Do not allow one map segment to select a complex/non-text Run, an offset outside the anchor, a gap, an overlap, or a null offset. Without a map, the existing uniform-Run-only fallback remains; never silently copy the first Run's formatting from a mixed-format anchor. The same map is carried through Patch, approval fingerprint, Preflight, Apply and Verify; Verify independently rebuilds expected Run formatting from the exact source anchor and approved map.
- For a text replacement that requires special formatting on newly inserted characters, use one explicit `two_pass: true` PatchOperation: Pass 1 inserts the exact replacement under native Track Changes; Pass 2 applies FormatChange only to exact `scope_find`/`scope_offset` spans inside that replacement. A separate format-only target is valid only when it declares `applies_to_target_index` pointing to the exact preceding replacement target; it must share the same document, part and paragraph, and its `find`/`replace` must equal that target's replacement. Format operations are never inherited merely because they affect the same paragraph. Verify and Apply use the explicit binding to isolate targets and to build exact character-level script expectations.
- Character-level format mapping must distinguish individual characters inside a source Run. A mapped replacement segment may retain implicit superscript/subscript only when it is whitespace-free and its length exactly matches the selected source span from that Run. When a scoped FormatChange refines script within a word, that explicit token overrides the broader source-derived expectation for the rest of the word; unrelated script formatting must not leak to neighbouring characters. Longer, whitespace-containing or length-mismatched replacement text must be baseline for vertical alignment; restore required script only through explicit Unicode script characters or exact scoped FormatChanges. A sub/superscript FormatChange over any whitespace-containing target is refused.
- Verify must independently compare actual inserted character-level vertical alignment against the exact authorized Pass-2 script targets. Any unrequested superscript/subscript character outside those target spans fails Verify, even if the Apply report records the same unexpected formatting. It also checks exact inserted revision IDs, text, full paragraph position, and historical format snapshots. A passing substring-presence check is not sufficient.

### Standard Plan Compilation (`compile-plan`)

- Use `compile-plan` as the standard high-level plan compilation path to convert concise edit intents (including inline formatting `*italic*`, `^sup^`, `~sub~`, `**bold**` and explicit `FormatChange` intents) into a validated `revision_plan.json` with two-pass `Text` + `FormatChange` orchestration:

```powershell
python scripts/co_reviewer_cli.py compile-plan --intents "$roundRoot\intents.json" --out "$roundRoot\revision_plan.json"
```

