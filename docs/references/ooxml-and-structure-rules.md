# On-demand reference: ooxml-and-structure-rules.md

> Complete migrated rules for bounded safe spans, OOXML structure and metadata exemptions, historical revisions, bookmark/table/non-body locators and OMML.
>
> Original rule blocks and paragraph units below are migrated verbatim from the preceding main Skill. Do not summarize or weaken these requirements.

---

### Bounded Safe Span is only a structural candidate

The structure classifier may return `ALLOW_CANDIDATE` for an exact target that maps to one contiguous sequence of ordinary Word Runs outside every paired bookmark range. This narrow path may permit ordinary text elsewhere in the same paragraph when a bookmark range is present. It must never modify, copy, delete, reorder or rebalance bookmark/comment markers.

A Bounded Safe Span result is **not write authorization**. The operation must still pass the historical-revision gate, evidence-linked Authorized Change, Token Lock, Protected Content, mixed-format mapping, immutable Patch approval, native Track Changes Apply and exact Verify gates. The current automatic range adapter supports direct ordinary Runs and bookmark intervals only. Fields, Comment Ranges, hyperlinks, drawings, OMML, revision wrappers, malformed/unpaired markers, nested/unsupported structures and any target that cannot be uniquely mapped remain fail-closed.

### Deterministic Risk Tiers

Every prepared task receives a code-derived risk classification. Never copy a model-suggested tier or lower a tier manually:

- `TIER_0`: ordinary, single-scope wording changes with confirmed target/evidence and no scientific/reference/formatting signals.
- `TIER_1`: numeric/scientific tokens, units, citations, references, formatting changes, numbering, global or cross-document consistency, or multiple document roles. Keep these in a separate high-risk batch and show the exact operands and impact.
- `TIER_2`: ambiguous/unresolved target or evidence, missing linked evidence, unresolved questions or a non-executable disposition. Do not create a Patch; obtain clarification or keep the item blocked.

Automatic batch construction selects one non-Tier-2 risk tier at a time. Explicit task selection must also be homogeneous. The selected tier, policy version and deterministic reasons are part of the Workflow task scope fingerprint. Preparation recalculates the tier after exact PatchOperations are supplied, so a numeric or reference token in a `find/replace` operand can raise a previously low-risk task to Tier 1. Any later scope change invalidates preflight/approval fingerprints and requires renewed authorization.

For Tier 1 tasks, the author must provide a separate explicit risk-review confirmation when approving Workflow tasks. Include `--high-risk-review-confirmed` and a concise `--high-risk-review-note` describing the scientific, numeric, reference, formatting or cross-document scope reviewed. The evidence is stored in the Workflow task and bound into its scope fingerprint. After any upstream change/recheck, the prior Tier 1 review is cleared and must be renewed.

### Stage 1.5 — Historical revision baseline and target-scoped resolution

Start-CoReviewerRound.ps1 also runs revision-baseline on each copied Reviewers/Manuscript/SI DOCX and records the report paths and hashes in round_manifest.json. The command is zero-model-call and never modifies the source. Inspect reports/Manuscript_revision_baseline.json and, when present, reports/SI_revision_baseline.json before semantic discovery or any edit.

After exact candidate targets have been mapped, but before expensive manuscript discovery and before writing, run the target-scoped gate against the corresponding role's baseline. The target JSON must use exact Word part and zero-based p_idx values:

```powershell
$baseline = Join-Path $roundRoot "reports\Manuscript_revision_baseline.json"
$targets = Join-Path $roundRoot "plan\historical_targets.json"
$gate = Join-Path $roundRoot "reports\Manuscript_revision_gate.json"
python scripts/co_reviewer_cli.py targeted-revision-gate --inventory $baseline --targets $targets --out $gate
```

If the gate reports no overlap, continue. If it reports overlapping history, stop and show the author the exact structure IDs, Word parts, paragraphs and element types. Obtain an explicit choice of ACCEPT_EXISTING, REJECT_EXISTING, or SELECTIVE_ACCEPT_CONFLICTS; never infer that choice from model confidence. The selective list contains baseline structure_id values, not Word's numeric w:id.

For a supported conflict, resolve to a new DOCX path and retain the JSON evidence:

```powershell
$resolved = Join-Path $roundRoot "input\resolved\Manuscript.docx"
$resolutionReport = Join-Path $roundRoot "reports\Manuscript_history_resolution.json"
python scripts/co_reviewer_cli.py resolve-historical-revisions --marked (Join-Path $roundRoot "input\Manuscript.docx") --inventory $baseline --targets $targets --policy ACCEPT_EXISTING --out $resolved --report $resolutionReport
```

Replace the policy only with the author's explicit choice. For SELECTIVE_ACCEPT_CONFLICTS, additionally pass --selective-ids with a JSON-array file. The resolver checks that the baseline SHA matches the exact input, writes a new DOCX, and verifies unrelated historical structures remain unchanged. It supports native w:ins/w:del, paired move wrappers and standard property snapshots with valid prior-state payloads. Comments/anchors, paragraph-mark topology deletions, table-structure changes, numbering changes, unsupported snapshots, ambiguous paths and malformed move pairs remain blocked. Never delete or flatten those structures manually.

When any source document is resolved, preserve the original round as evidence and start a fresh round using the new resolved copy as the Manuscript/SI input. This regenerates the audit, decision queue, source hashes and round manifest; do not reuse the old Decision Plan, inventory or approval fingerprints.

Use `--comment-author` only when filtering by the comment author's name. Do not filter comments by the manuscript author's name. `--refresh-cache` forces re-parsing; otherwise a changed DOCX SHA-256 invalidates only that file's cached inventory. Matching, numbering and decision-queue generation are cheap deterministic passes over the cached inventories and can be repeated without reopening the source DOCX files.

## Token and delegation rules

- Delegate deterministic parsing, indexing, XML operations and mechanical checks.
- Keep Supervisor context to compact reports and selected evidence.
- Batch independent operations where safe; do not impose a fixed maximum number of Worker calls.
- Reuse inventory for unchanged source files; re-inspect changed inputs or requested scopes only.
- Before starting any OpenCode Worker, first inspect the currently available OpenCode Go models, then show the user the proposed role, selected model, active project root, inputs, expected outputs and validation boundary. Do not start a Worker invisibly; obtain explicit authorization first. After completion, report Job ID, Session ID, project, role, model, final state, concise result summary and token usage. Every Worker task must identify role, model, project, inputs, expected outputs and validation requirements.


## P0 integrity gates and final-location rules

The initial Manuscript and SI baselines must be clean before a revision round is registered. The gate scans native insertions/deletions, move revisions, every Word *Change element, native comment definitions and comment anchors. Existing unresolved markup blocks the round with package-part and paragraph evidence; it is not silently accepted as the new baseline.

Final Marked and Clean deliverables physically remove Word comment definitions, comment anchors, comment-related package parts, relationships and content-type overrides. Marked files retain the in-line w:ins and w:del Track Changes that record the current Co_Reviewer edits. Do not remove those revisions as a shortcut for comment cleanup.

Every executable PatchOperation must carry a non-empty, exact source_comment_ids list. Each revised ResponseUnit must link the precise operation IDs that declare that comment ID. No post-hoc inference from task text or target overlap is permitted. The ResponseUnit disposition and locator requirement are explicit: reply_only/not_required; no_change/existing_anchor_required or no_change/manual_required (both require a confirmed Clean anchor); revised/required or revised/manual_required; clarification_needed remains blocked.

Final body-text page/line positions come only from Microsoft Word COM on the final Clean DOCX. Mapping is grouped by document role. If the role's Working Clean SHA changes, all existing page/line evidence for that role is invalidated and the role is repaginated/remapped together. Each mapped ResponseUnit is bound to the final DOCX SHA, PDF SHA, map artifact SHA, locator ID and source Working Clean SHA. The ledger rejects mixed final DOCX/PDF versions within one document role.

After Word refreshes built-in SEQ, REF, PAGE and PAGEREF fields (not citation-manager ADDIN fields), it repaginates and exports the PDF. Native numeric SEQ Figure and SEQ Table results are checked for gaps, duplicates and unexpected starting numbers. A deterministic numbering error blocks export. Chapter-reset, non-numeric or manually typed caption schemes are explicitly marked manual_review; they are not reported as automatically certified.

### Word bookmark ranges and malformed markers

The structure classifier pairs `w:bookmarkStart` and `w:bookmarkEnd` by identical `w:id` and forward XML document order. A valid pair is guarded only across the paragraphs whose XML subtrees intersect the actual marker-to-marker interval. Bookmark markers may legally occur as direct children of `w:body` or other supported containers, outside any `w:p`; an absent nearest paragraph does not mean the paired endpoint is missing. Resolve both marker positions from the part's XML order, then map the interval to intersecting paragraphs. Never extend a valid range to the beginning/end of the part merely because one endpoint is outside a paragraph.

An unmatched bookmark marker is a non-conformant orphan, not an open-ended range: never treat an unmatched start as protecting every paragraph through the end of the document, or an unmatched end as protecting every paragraph before it. Preserve the original marker unchanged and block edits only in the paragraph containing that orphan; when the orphan is outside all paragraphs and has no paragraph anchor, keep the affected part blocked. Duplicate or misordered marker groups remain fail-closed over the bounded XML document-order interval between observed markers.

Never delete, auto-close, renumber or relocate bookmark markers to make a plan pass. The missing boundary cannot be inferred safely from the remaining XML. Report the exact marker ID, marker paths, XML order and affected paragraph scope; let the user decide whether a separate, explicitly authorized document repair is warranted. Re-run the official `validate-plan` and `preflight-plan` gates after a classifier update. Do not claim that reducing a false-positive range validates unrelated formatting, text-match or evidence blockers.

### Table and non-body manual locators

When a target cannot safely receive an automatic body-line locator (including table cells and unsupported header/footer objects), set location_requirement to manual_required. The Word mapper still exports the final DOCX/PDF for that document role but does not invent a line number. After map-response-locations, enter one locator row for every exact linked PatchOperation:

    {
      "response_units": [
        {
          "response_unit_id": "<response-unit-id>",
          "operation_id": "<patch-operation-id>",
          "locator_text": "<author-confirmed locator text>",
          "page": null,
          "line_start": null,
          "line_end": null
        }
      ]
    }

Then record the author-confirmed locators against the Word-exported artifacts:

    python scripts/co_reviewer_cli.py record-manual-response-locations --ledger revision_ledger.json --word-map word_pdf_final/response_location_map.json --input manual_locations.json --out manual_location_map.json --actor "Human Author"

The command requires exact operation coverage for every manual-required ResponseUnit, validates the output DOCX/PDF and current Working Clean hashes, and stores mapping_method=manual with a stable locator ID. locator_text is mandatory. Page is optional; line numbers may be supplied only when the author has checked them. When line numbers are supplied, page, line_start and line_end must all be positive integers. Do not fill uncertain line numbers with estimates. A manual locator is visibly distinct from a Word COM location in the ledger and Response Letter.


A no_change ResponseUnit may use manual_required when its confirmed existing anchor is a table cell or non-body part. The Clean-view step must still re-resolve its paraId or exact source excerpt in the declared Word part. The manual-input row uses `locator_id`, formed from the anchor namespace and the current anchor identifier, not `operation_id`; it records a locator, never an executable Patch.


For a `no_change/manual_required` unit, the input uses the confirmed anchor key rather than a PatchOperation:

```json
{
  "response_units": [
    {
      "response_unit_id": "<response-unit-id>",
      "locator_id": "anchor:<anchor-id>",
      "locator_text": "<author-confirmed locator text>"
    }
  ]
}
```

The anchor evidence must already have been confirmed and re-resolved in the current Working Clean part. This records only the author's final locator; it does not create a PatchOperation or claim that the manuscript was changed.

### Stage 1.6 — Deterministic OMML preview (formula editing still gated)

A limited, deterministic LaTeX-to-OMML converter is available for a synthetic Word preview. It supports simple symbols/Greek letters, fractions, square roots, subscript/superscript, selected accents and plain/bold/italic text runs. Unsupported commands fail closed.

Create a preview outside the round's source folders:

\`\`\`powershell
python scripts/co_reviewer_cli.py preview-omml-docx --expression "<supported-LaTeX-expression>" --out "$roundRoot\reports\equation_preview.docx"
\`\`\`

Open the preview in Microsoft Word and inspect formula rendering, save/close/reopen it, and preserve the preview as a separate test artifact. This is not an edit of Manuscript/SI, contains no Track Changes, and does not enable formula replacement in production. The OMML structure classifier must continue to block edits to existing formulas until a separate whole-formula revision wrapper passes the supported Word-version acceptance.
- The OOXML classifier treats paragraph-scoped `w:proofErr` as a spelling/grammar annotation, not an editing-permission range. It preserves these anchors and treats them as boundaries between ordinary Run blocks; replacements must not cross them. `w:permStart` / `w:permEnd` remain protected. Misplaced proofing anchors remain blocked.
- Standard Word metadata exemptions are bound to exact package part, Word namespace, and parent-child context in the V2.3.3 engineering contract. This includes the registered `footnotePr`, `endnotePr`, `compat`, `docVars`, `doNotIncludeSubdocsInStats`, `view` and `embedSystemFonts` settings subtrees, plus `w:hidden` only as a direct child of a `w:style` in `word/styles.xml`. These parts remain byte-identical. Unknown children, unregistered compatibility options, misplaced elements, and document-protection/revision-generation settings remain fail-closed.
- A paragraph insertion whose anchor carries `w:numPr` requires an explicit `numbering_policy` of `none` or `inherit`: `none` removes `w:numPr` from the inserted paragraph (plain continuation), while `inherit` copies the anchor's simple `w:ilvl`/`w:numId` numbering verbatim. An omitted policy on a numbered anchor, `inherit` on an unnumbered anchor, or complex numbering snapshots remain fail-closed. The policy is bound into the approval fingerprint and independently re-checked by Verify.
- Controlled drawing deletion is available only as a pure deletion target (`replace=""`) with explicit `delete_drawings=true` and a positive `expected_drawing_count` bound to the exact `word/document.xml` paragraph. The writer wraps each plain drawing Run in a native `w:del` wrapper without rewriting image or relationship parts; any unexpected structure, text-bearing drawing Run, or count mismatch fails closed. Verify independently checks the deleted `w:del` drawing count in Marked and zero remaining drawings in Clean. This adapter never deletes or rewrites media/relationship package parts.
