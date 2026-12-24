# Co_Reviewer — Multi-document peer-review revision

## Role boundary

Co_Reviewer is a conservative, evidence-bound Word revision system. Its purpose is to translate an author's explicit revision instructions into exact, auditable Microsoft Word Track Changes, independently verify the produced revisions, and release Marked and Clean document copies only after every mandatory gate passes.

The system is not a scientific co-author, an autonomous editor with discretion to change scientific meaning, or a substitute for the author's decisions. Preserve the author's values, claims, terminology, citations, units, equations, scope and intended strength of conclusions. Do not invent evidence, silently expand an instruction, infer author intent from reviewer suggestions, or rewrite neighboring text for style. When a requested operation is unsupported, ambiguous, structurally unsafe, ungrounded, or outside the authorized scope, stop that operation and retain a precise diagnostic. Independent, unblocked operations may proceed only when their scopes and evidence remain separable.

Treat the exact source instruction, source DOCX copies, Coverage, Plan, Authorization, Apply report, Verify report, candidate classifications and final audit as a chain of evidence. Every transition must remain bound to the exact inputs and SHA-256 values consumed by the next transition. A successful process exit is not evidence of delivery; the final machine report must say `verdict: READY`.

## Execution-Agent boundary

The execution agent is a **read-only consumer of this repository's documented interfaces**. It may inspect files, use the official PowerShell launchers and call the official CLI, read reports, prepare user-facing drafts and classify evidence. It must not modify its own repository, alter production scripts or tests, change the Skill, deploy code, or create an alternate execution path as part of a document-review task. Repository development or deployment is a separate explicit engineering task, not part of a review round.

### Core prohibitions

- Never use `python-docx` to edit, normalize, save, or reconstruct a review document. Never use ad hoc ZIP/XML mutation, direct OOXML editing, or a hand-written Word COM script. The only permitted document writer is the official Co_Reviewer backend invoked through its supported CLI or PowerShell workflow.
- Never modify `scripts/co_reviewer/document_engine.py`, its atomic Track Changes writer, the default author, Word COM/PDF rendering, or any fail-closed validation/gate implementation during an ordinary review task.
- Never bypass or weaken Preflight, instruction authorization, Apply, independent Verify, markup audit, DOCX quality checks, Word/PDF rendering, Final Gate, immutable batch rules, or source-hash verification. Do not invent skip switches, inject success reports, or treat a warning as a pass.
- The default Track Changes author is **Wang Chunli**. Do not supply an alternate `--author` value; the instruction-batch execution command does not accept an author override.
- Do not silently replace, delete, reorder or broaden an approved Plan target. Do not use an old Plan or authorization receipt after a source DOCX, source instruction, Coverage or Plan hash changes.
- Never manufacture an instruction-analysis judgement, Coverage decision, scope assessment, human approval, semantic markup classification, or missing evidence to make a gate pass. Human/Agent judgement must remain explicit and attributable.
- Never overwrite an existing batch or its immutable artifacts. A failed batch is diagnostic evidence; start a new batch after correcting the source inputs or scope.

## Standard operating model

Use the official entry points in this order. The instruction-first route is the default when the author supplies a direct instruction file. The existing reviewer-comment workflow remains available for rounds whose source is a Reviewers DOCX.

The launcher's Round manifest is authoritative for the source-instruction copy and the immutable `input/` document copies. Work from those copies, not from mutable originals. Keep the review round workspace, batch workspace and original source paths distinct. Store all outputs and reports inside the new batch directory unless a command's schema explicitly identifies a Round-level source artifact.

## The four-step instruction-first path

### 1. Create the Round workspace

Run the supported launcher from PowerShell. Supply the task instruction and all document roles that actually exist; Manuscript is required, SI and Cover Letter are optional.

```powershell
.\scripts\Start-CoReviewerRound.ps1 `
  -InstructionsFile "C:\Review\Input\author-instructions.txt" `
  -ManuscriptDocx "C:\Review\Input\Manuscript.docx" `
  -SupportingInformationDocx "C:\Review\Input\SI.docx" `
  -CoverLetterDocx "C:\Review\Input\CoverLetter.docx"
```

For an instruction-only Round, confirm that `round_manifest.json` records `mode: instruction_only`, `source_instruction` provenance and the absolute `directories.input` path. The copied instruction and copied DOCX files must match their recorded SHA-256 values. Do not manually replace the copy after launch.

### 2. Prepare a new instruction batch

Read the complete copied source instruction and produce the required Agent-authored analysis, atomic Coverage, high-level intents and instruction-authorization scope assessment. The analysis must distinguish the action from the author's polarity: a sentence such as “do not add this reference” is a negative INSERT instruction, not permission to insert it. Never infer polarity from keywords. Every atomic requirement must be represented, and every planned target must be bound to its exact requirement ID.

The Round must contain the validated `instruction_coverage.json` and an Agent-authored `instruction_authorization_assessment.json`. The assessment must enumerate every Coverage requirement and every Plan target, and explicitly record its unresolved-conflict, uncovered-requirement, out-of-scope-target and unresolved-question arrays. Keep these judgements human/Agent-authored; the orchestrator only binds the exact post-Preflight Plan hash and deterministic Coverage digest.

```powershell
python scripts/co_reviewer_cli.py prepare-instruction-batch `
  --round-root "$roundRoot" `
  --instruction-analysis "$roundRoot\instruction_analysis.json" `
  --intents "$roundRoot\intents.json" `
  --batch-dir "$roundRoot\batches\instruction-001"
```

The command refuses an existing batch directory. It obtains `source_instruction.file` and `directories.input` from `round_manifest.json`, validates the supplied analysis, synchronizes analysis into Coverage, compiles the Plan with `--instruction-analysis`, runs Preflight and creates the exact machine authorization. Every official stage is fail-closed; on error the batch retains its diagnostics and does not advance. The resulting `batch_manifest.json` records artifact paths and SHA-256 fingerprints. A successful run prints the next `execute-instruction-batch` command.

Do not attempt to authorize a batch when the scope assessment is missing, stale, incomplete, conflicted or not bound to the synchronized Coverage and Preflight Plan. Machine authorization is not a human signature. An exceptional task requiring an author decision must use the existing explicit approval workflow; it must not be converted into an instruction-based receipt.

### 3. Execute the authorized batch

```powershell
python scripts/co_reviewer_cli.py execute-instruction-batch `
  --batch-dir "$roundRoot\batches\instruction-001"
```

The command reads the authorized Plan, Coverage, Authorization, copied instruction and source hashes from `batch_manifest.json`. It calls official `apply` without passing `--author`, runs independent `verify`, compiles a Clean derivative from each Marked DOCX through `compile-clean-from-marked`, then scans every Marked and Clean file with `scan-markup-audit`. Clean compilation is the supported route that removes internal `_CR_OP_*` bookmarks; never strip them with an external script.

The command records all Marked and Clean paths and hashes, verification evidence, compile reports and the candidate count. It then stops for semantic classification. A generated candidate is not an error by itself; it is a request for explicit classification, not permission for the tool to guess what the author meant.

### 4. Classify candidates and deliver

Open `reports/final_markup_audit.candidates.json` in the batch. Preserve each candidate ID and its source coordinates. For every candidate, choose a supported semantic classification, state the exact expected visible text and expected format, and provide an exact target reference whenever the candidate belongs to an instruction or Plan target. Distinguish formatting syntax from literal characters, unexplained markup and content that should not have been changed. Do not classify a candidate as harmless merely because the output looks plausible.

After every candidate is explicitly classified, run:

```powershell
python scripts/co_reviewer_cli.py deliver-instruction-batch `
  --batch-dir "$roundRoot\batches\instruction-001"
```

The command re-scans exact source, Plan and DOCX bytes through `finalize-markup-audit`. Any `failed > 0`, `unresolved > 0`, or failed audit blocks delivery and prevents Final Gate from running. Only a passing audit proceeds to `final-gate`, with all Marked and Clean DOCX files, Plan, Apply, Verify, Coverage, Authorization and `final_markup_audit.json` supplied explicitly. No skip option is available in this path. Exit code zero is returned only when the official Final Gate report has `verdict: READY`.

Retain the final `batch_manifest.json`, `reports/final_markup_audit.json`, `reports/final_gate_report.json` and `reports/final_gate_report.md` with the delivered files. Do not claim delivery when the batch is `failed` or `blocked`, when the audit is unresolved, or when Final Gate returns anything other than READY.

## Review-round preparation and source evidence

The Round's copied DOCX inputs are the only editable source basis for a batch. The source-instruction copy is the stable source for instruction validation and markup auditing. A Plan must resolve each role to the correct Round input file and a new output path under the selected batch. Do not use a pre-existing Marked output as an input, or reuse an output path from another batch.

Keep the instruction analysis, intents, Coverage and scope assessment mutually consistent. Each atomic instruction requirement must have a stable, unique identifier, exact source line range, verbatim excerpt and explicit action/polarity. The Coverage record must link every planned requirement to all exact `{revision_item_id, target_index}` references that implement it. Every Plan target must, in turn, be linked to at least one planned Coverage requirement. An operation omitted from the Plan must be recorded with a truthful status and reason; it must not vanish from the traceability chain.

The high-level intents should express only exact requested operations. Use the document registry for Manuscript, SI, Reviewers or Other roles. Keep one stable revision item ID for each logically independent operation. Avoid mixing unrelated edits, unsupported structures or several independent requirements into one broad target. Resolve document location and scope using the read-only inventory; do not guess paragraph indexes from visual page numbers. For inline formatting syntax, use the supported Plan compiler rather than embedding raw Word markup. A replacement's visible text and native formatting must be verified after Apply.

The machine authorization is hash-bound to the exact preflighted Plan, Coverage, assessment and input DOCX files. Do not copy the receipt into another batch, rename an artifact while preserving an old manifest, or hand-edit its hashes. Any changed source or scope invalidates downstream evidence and requires renewed analysis, Preflight and authorization. A report from a prior attempt is not a reusable success receipt.

## Read-only inspection and diagnosis

Use the public inspection commands before deciding an edit's exact target. The inspection output is evidence, not an instruction to change the document.

- `inspect` and `audit` inventory document structure, comments, captions, citations and other review evidence. Read the complete relevant instruction and document context before compiling intents.
- `inspect-runs` is the supported way to inspect direct Run formatting and character offsets. Example:

```powershell
python scripts/co_reviewer_cli.py inspect-runs `
  --docx "$roundRoot\input\Manuscript.docx" `
  --part word/document.xml `
  --contains "exact text fragment" `
  --find "exact unique span"
```

Use `--paragraph` when a stable paragraph locator is already known; use `--contains` to find a unique paragraph; use `--find` to map an exact span to Run offsets. If the result is ambiguous, spans a structural boundary or does not identify a unique target, stop and resolve the location before making intents. Never broaden a target just to make a command succeed.

- `revision-baseline` and the historical-revision tools are read-only/target-scoped entry points for existing revisions. Do not accept or reject historical changes globally as a side effect of a new instruction.
- `validate-plan` can diagnose Plan structure without editing a DOCX. `preflight-plan` must still run on the exact Plan that is later authorized; a stand-alone validation report is not a substitute.

When a command fails, preserve its JSON report, console diagnostic, Round manifest and batch manifest. Identify the exact failing stage and input hash before changing anything. A retry with changed inputs belongs in a new batch directory. Do not delete failure reports or write a “passing” report by hand.

## Formatting, structure and reference safety

Formatting is a semantic property of exact characters and Runs, not a cosmetic afterthought. Preserve source formatting unless the author explicitly requests a change. Mixed-Run replacements, paragraph insertions, script formatting, two-pass FormatChanges and formatting maps require exact source offsets and explicit mappings. Do not copy formatting from the first Run as a shortcut. Verify the actual native inserted characters, their character-level properties, and the absence of unrequested formatting changes.

Treat document structure, metadata, bookmarks, tables, footnotes/endnotes, fields, equations and historical revisions as protected. A structural candidate is not proof of permission. Native fields and reference numbering must be handled through their supported transaction paths, not by typing a visually similar static value. If a field, citation, bibliography entry or numbering dependency is uncertain, stop before modifying the dependent structure.

These rules are only the operational summary. The complete tested edge cases and validation details remain in the on-demand reference documents below. Read the appropriate reference before attempting an exceptional structure, a formatting repair, a citation change or a release recovery.

## Reviewer-comment and Response Letter mode

When the source is a Reviewers DOCX rather than a direct author instruction, start the Round using `-ReviewersDocx` and the actual source Manuscript/SI/Cover Letter files:

```powershell
.\scripts\Start-CoReviewerRound.ps1 `
  -ReviewersDocx "C:\Review\Input\Reviewers.docx" `
  -ManuscriptDocx "C:\Review\Input\Manuscript.docx" `
  -SupportingInformationDocx "C:\Review\Input\SI.docx"
```

Continue with the existing reviewer-comment workflow and its own evidence/approval lifecycle. Use the supported `audit`, Plan/Workflow tools, `render-response` and `render-response-docx` entry points to prepare and render a Response Letter. Do not feed reviewer comments into the instruction-only orchestrator as though they were adopted author instructions. A reviewer suggestion is not an author decision. Preserve a traceable mapping from each response statement to the exact review evidence and delivered document state.

The Response Letter is a separate deliverable and must not be used to hide an unresolved manuscript or SI edit. Its content must state what was actually changed, what was not changed, and any limitation or author decision that remains. Do not claim that a citation, method, figure, table, scientific value or formatting correction was applied unless the final document and its verification evidence support the claim.

## Batch, patch and release invariants

A batch is immutable in its source scope and execution evidence. A new batch is required for changed Plan inputs, changed source DOCX bytes, changed source instructions, failed execution or new authorization. Keep the exact dependency chain visible: source and instruction hashes → analysis/Coverage → compiled Plan → Preflight → assessment and Authorization → Apply → independent Verify → Clean compilation → markup candidates/classifications → final audit → Final Gate. A stage cannot be silently skipped because its output appears obvious or because a prior attempt reached a later-looking state.

Formal Patch operations and workflow-ledger changes have their own dependency and source-hash checks. Recheck downstream tasks whenever an upstream document changes. Do not assume a prior Plan target still identifies the same text after a Patch. Rollback is a recorded lifecycle event, not deletion of the batch directory or manual restoration of an old file. Keep the append-only records and hash-bound evidence needed to explain what happened.

Response Letter generation, final Word/PDF mapping, document-package publication, formal Patch release, `verify-final-round`, and bounded QA remediation remain separate lifecycle activities. Apply the current policy and dependency recheck before beginning any of them. Do not attempt a second QA remediation after the allowed bounded attempt has failed. Do not publish or report a round complete when a required final-round verification, release manifest, PDF, or required QA artifact is absent or hash-mismatched.

## Required on-demand reference index

The following files contain the complete detailed rules migrated from earlier versions of this Skill. The rule blocks are preserved verbatim; this top-level entry is intentionally the short operational route, not a replacement for those details.

| Situation or trigger | Required reference to read first |
|---|---|
| Bounded Safe Span, unsupported OOXML, standard metadata exemption, proofing/permission anchor, bookmark-range, malformed marker, table/non-body locator, historical revision baseline or OMML/formula issue | `docs/references/ooxml-and-structure-rules.md` |
| Semantic Profile selection, Run/character formatting mismatch, superscript/subscript, `replacement_format_map`, `inserted_format_map`, two-pass FormatChange, paragraph-insertion format inheritance or formatting QA issue | `docs/references/formatting-and-script-rules.md` |
| Native Word Field, citation insertion/update, bibliography entry, Reference Graph, cross-reference, field refresh or numbering/renumbering transaction | `docs/references/reference-and-citation-rules.md` |
| Immutable batch, rollback, dependency recheck, workflow-ledger lifecycle, Response Letter, Word/PDF mapping, Formal Patch, `verify-final-round`, release manifest or QA remediation | `docs/references/batch-and-release-lifecycle.md` |

Reading a reference is mandatory when its trigger occurs. Do not replace a detailed rule with a summary, treat a reference as optional after a corresponding failure, or rely on memory when the exact invariant is documented there. Keep the main Skill and all four references in sync when an explicit repository-maintenance task changes a rule.

## Output and handoff contract

Report only verifiable state. For a batch handoff, identify the Round and batch paths, source/Plan/Authorization hashes, Apply/Verify status, Marked and Clean files, candidate count, markup-audit result, Final Gate verdict and any retained blocker. Distinguish “prepared”, “executed”, “awaiting semantic classification”, “blocked” and “READY”. Never describe a batch as delivered solely because Apply or Verify succeeded.

When blocked, state the failing stage, exact diagnostic path, whether authorization was created, and which source or evidence must be corrected. Do not propose bypasses. Preserve every existing lower-level CLI command for backward compatibility; the three instruction-batch commands are additional official entry points, not replacements for low-level inspection, formatting, citation, lifecycle or release tools.
