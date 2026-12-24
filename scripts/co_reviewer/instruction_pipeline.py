# -*- coding: utf-8 -*-
"""Fail-closed orchestration for instruction-only review batches.

This module delegates every substantive operation to the public Co_Reviewer
CLI. It binds paths, records immutable SHA-256 evidence and stops immediately
when any official stage fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def _write_json(path: str | Path, value: dict[str, Any], *, new: bool = False) -> Path:
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if new:
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        return destination
    temporary = destination.with_name(destination.name + f".tmp-{os.getpid()}")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return destination


def _resolve(path: str | Path, *, base: Path | None = None) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.is_absolute() and base is not None:
        candidate = base / candidate
    return candidate.resolve()


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _record(manifest: dict[str, Any], key: str, path: str | Path) -> dict[str, str]:
    resolved = Path(path).expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Batch artifact is missing: {resolved}")
    item = {"path": str(resolved), "sha256": _sha256(resolved)}
    manifest.setdefault("artifacts", {})[key] = item
    return item


def _save_manifest(path: Path, manifest: dict[str, Any]) -> None:
    manifest["updated_at_utc"] = _utc_now()
    _write_json(path, manifest)


def _verify_artifacts(manifest: dict[str, Any], *, exclude: Iterable[str] = ()) -> None:
    excluded = set(exclude)
    for key, record in manifest.get("artifacts", {}).items():
        if key in excluded:
            continue
        if not isinstance(record, dict):
            raise ValueError(f"Malformed artifact record: {key}")
        path = Path(str(record.get("path", ""))).expanduser().resolve()
        expected = record.get("sha256")
        if not path.is_file() or not isinstance(expected, str) or _sha256(path) != expected:
            raise ValueError(f"Batch artifact SHA-256 mismatch or missing file: {key} ({path})")


def _run_cli(arguments: list[str]) -> int:
    # Re-enter the same official CLI parser and handlers; no writer or gate is
    # duplicated in this orchestration layer.
    import co_reviewer_cli

    return int(co_reviewer_cli.main(arguments) or 0)


def _fail(
    batch_dir: Path,
    manifest_path: Path,
    manifest: dict[str, Any],
    *,
    step: str,
    return_code: int,
    error: str | None = None,
    command: list[str] | None = None,
) -> int:
    reports = batch_dir / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    diagnostic = {
        "schema_version": "1.0",
        "status": "failed",
        "step": step,
        "return_code": int(return_code),
        "error": error,
        "command": command,
        "recorded_at_utc": _utc_now(),
    }
    diagnostic_path = reports / f"{step.replace('-', '_')}_failure.json"
    if not diagnostic_path.exists():
        _write_json(diagnostic_path, diagnostic, new=True)
    manifest["status"] = "failed"
    manifest["failure"] = {
        "step": step,
        "return_code": int(return_code),
        "error": error,
        "diagnostic": str(diagnostic_path.resolve()),
    }
    if diagnostic_path.is_file():
        _record(manifest, f"failure_{step}", diagnostic_path)
    _save_manifest(manifest_path, manifest)
    if error:
        print(f"[INSTRUCTION BATCH FAILED] {step}: {error}")
    else:
        print(f"[INSTRUCTION BATCH FAILED] {step}: exit={return_code}")
    print(f"[FAILURE DIAGNOSTIC] {diagnostic_path.resolve()}")
    return int(return_code) if return_code else 2


def _stage(
    batch_dir: Path,
    manifest_path: Path,
    manifest: dict[str, Any],
    step: str,
    arguments: list[str],
) -> int:
    print(f"[INSTRUCTION BATCH] {step}")
    return_code = _run_cli(arguments)
    if return_code != 0:
        return _fail(
            batch_dir, manifest_path, manifest,
            step=step, return_code=return_code, command=arguments,
        )
    return 0


def _round_context(round_root: Path) -> tuple[dict[str, Any], Path, Path, str]:
    manifest_path = round_root / "round_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"round_manifest.json not found: {manifest_path}")
    round_manifest = _read_json(manifest_path)
    directories = round_manifest.get("directories")
    source = round_manifest.get("source_instruction")
    if not isinstance(directories, dict) or not isinstance(source, dict):
        raise ValueError("round_manifest.json must contain directories and source_instruction objects.")
    if not isinstance(directories.get("input"), str):
        raise ValueError("round_manifest.json directories.input is required.")
    input_dir = _resolve(directories["input"], base=round_root)
    if not input_dir.is_dir() or not _is_within(input_dir, round_root):
        raise ValueError(f"Round input directory is missing or escapes the round root: {input_dir}")
    copied_value = source.get("file")
    if not isinstance(copied_value, str) or not copied_value.strip():
        raise ValueError("round_manifest.json source_instruction.file must identify the immutable input copy.")
    instruction = _resolve(copied_value, base=round_root)
    if not instruction.is_file() or not _is_within(instruction, input_dir):
        raise ValueError(f"Source instruction copy is missing or outside round input/: {instruction}")
    actual = _sha256(instruction)
    expected = source.get("file_sha256") or source.get("sha256")
    if not isinstance(expected, str) or actual != expected:
        raise ValueError("Round source instruction copy SHA-256 does not match round_manifest.json.")
    return round_manifest, manifest_path.resolve(), instruction, actual


def _round_artifact_path(
    round_root: Path,
    round_manifest: dict[str, Any],
    name: str,
    canonical_names: tuple[str, ...],
) -> Path:
    artifacts = round_manifest.get("artifacts", {})
    if isinstance(artifacts, dict) and isinstance(artifacts.get(name), str):
        candidate = _resolve(artifacts[name], base=round_root)
        if candidate.is_file():
            return candidate
    directories = round_manifest.get("directories", {})
    candidates = [round_root / filename for filename in canonical_names]
    if isinstance(directories, dict):
        for key in ("plan", "reports"):
            value = directories.get(key)
            if isinstance(value, str):
                folder = _resolve(value, base=round_root)
                candidates.extend(folder / filename for filename in canonical_names)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        f"Could not locate {name}; expected one of: "
        + ", ".join(str(item.resolve()) for item in candidates)
    )


def _load_batch(batch_dir: Path) -> tuple[Path, dict[str, Any]]:
    manifest_path = batch_dir / "batch_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"batch_manifest.json not found: {manifest_path}")
    manifest = _read_json(manifest_path)
    if manifest.get("schema_version") != "1.0":
        raise ValueError("Unsupported batch_manifest.json schema_version.")
    if Path(str(manifest.get("batch_dir", ""))).resolve() != batch_dir.resolve():
        raise ValueError("batch_manifest.json batch_dir does not match the requested directory.")
    return manifest_path.resolve(), manifest


def _plan_targets(
    plan_path: Path, batch_dir: Path, input_dir: Path, *, allow_output_exists: bool = False
) -> list[dict[str, str]]:
    plan = _read_json(plan_path)
    result: list[dict[str, str]] = []
    seen: dict[str, str] = {}
    for item in plan.get("revision_items", []):
        if not isinstance(item, dict):
            raise ValueError("Authorized Plan contains a malformed revision item.")
        targets = item.get("targets", [])
        if not isinstance(targets, list):
            raise ValueError(f"Plan item {item.get('id')} has malformed targets.")
        for target in targets:
            if not isinstance(target, dict):
                raise ValueError(f"Plan item {item.get('id')} has a malformed target.")
            source = _resolve(str(target.get("input_file", "")))
            output = _resolve(str(target.get("output_file", "")))
            if not source.is_file() or not _is_within(source, input_dir):
                raise ValueError(f"Plan target input must be an existing immutable round input copy: {source}")
            if not _is_within(output, batch_dir):
                raise ValueError(f"Plan target output must remain inside the immutable batch directory: {output}")
            if output.exists() and not allow_output_exists:
                raise FileExistsError(f"Marked output already exists; batch execution cannot overwrite it: {output}")
            role = str(target.get("document") or target.get("doc_role") or "Other")
            previous = seen.get(str(output))
            if previous is not None and previous != role:
                raise ValueError(f"One output path is bound to multiple document roles: {output}")
            seen[str(output)] = role
            entry = {"role": role, "input_file": str(source), "marked_file": str(output)}
            if entry not in result:
                result.append(entry)
    if not result:
        raise ValueError("Authorized Plan contains no deliverable DOCX targets.")
    return result


def _document_roles(role: str) -> tuple[str, str]:
    normalized = role.casefold().replace("_", "-")
    if normalized in {"manuscript", "marked-manuscript"}:
        return "marked-manuscript", "clean-manuscript"
    if normalized in {"si", "supplementary-information", "marked-si"}:
        return "marked-si", "clean-si"
    if normalized in {"coverletter", "cover-letter"}:
        return "marked-cover-letter", "clean-cover-letter"
    if normalized in {"responseletter", "response-letter"}:
        return "marked-response-letter", "clean-response-letter"
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-") or "document"
    return "marked-generic", "generic"



def _build_batch_intents(
    intents_source: Path,
    round_manifest: dict[str, Any],
    round_root: Path,
    input_dir: Path,
    batch_dir: Path,
    snapshot_path: Path,
    manifest: dict[str, Any],
) -> None:
    """Bind intent roles to verified Round copies and batch-local Marked outputs."""
    payload = _read_json(intents_source)
    intents = payload.get("intents")
    documents = payload.get("documents", {})
    if not isinstance(intents, list) or not intents:
        raise ValueError("intents.json must contain a non-empty intents array.")
    if not isinstance(documents, dict):
        raise ValueError("intents.json documents must be an object.")
    source_rows = round_manifest.get("source_files")
    if not isinstance(source_rows, list):
        raise ValueError("round_manifest.json source_files must enumerate copied document roles.")
    source_by_role = {
        str(row.get("role")): row
        for row in source_rows
        if isinstance(row, dict) and isinstance(row.get("role"), str)
    }
    roles = set(str(role) for role in documents)
    for row in intents:
        if not isinstance(row, dict):
            raise ValueError("intents.json contains a malformed intent row.")
        roles.add(str(row.get("doc_role") or row.get("document") or "Manuscript"))
    normalized_documents = dict(documents)
    source_documents: dict[str, dict[str, str]] = {}
    for role in sorted(roles):
        source_row = source_by_role.get(role)
        if not isinstance(source_row, dict):
            raise ValueError(f"Round manifest has no copied source document for role {role!r}.")
        raw_file = source_row.get("file")
        expected_sha = source_row.get("sha256")
        if not isinstance(raw_file, str) or not isinstance(expected_sha, str):
            raise ValueError(f"Round manifest source_files entry is incomplete for role {role!r}.")
        source_file = _resolve(raw_file, base=round_root)
        if not source_file.is_file() or not _is_within(source_file, input_dir):
            raise ValueError(f"Round input copy for {role!r} is missing or outside input/: {source_file}")
        actual_sha = _sha256(source_file)
        if actual_sha != expected_sha:
            raise ValueError(f"Round input copy SHA-256 mismatch for {role!r}: {source_file}")
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", role).strip("-.") or "document"
        marked_output = (batch_dir / "output" / "marked" / f"{slug}.marked.docx").resolve()
        if marked_output.exists():
            raise FileExistsError(f"Batch Marked output already exists: {marked_output}")
        entry = normalized_documents.get(role, {})
        if not isinstance(entry, dict):
            raise ValueError(f"Document registry entry for {role!r} must be an object.")
        entry = dict(entry)
        entry["input_file"] = str(source_file)
        entry["output_file"] = str(marked_output)
        normalized_documents[role] = entry
        for intent in intents:
            intent_role = str(intent.get("doc_role") or intent.get("document") or "Manuscript")
            if intent_role == role:
                # Paths are plumbing, not semantic intent. Always derive them
                # from the Round's verified role copy and this new batch.
                intent["input_file"] = str(source_file)
                intent["output_file"] = str(marked_output)
        source_documents[role] = {"path": str(source_file), "sha256": actual_sha}
        _record(manifest, f"source_document_{slug}", source_file)
    payload["documents"] = normalized_documents
    _write_json(snapshot_path, payload, new=True)
    manifest["source_documents"] = source_documents

def cmd_prepare_instruction_batch(args: argparse.Namespace) -> int:
    batch_dir = Path(args.batch_dir).expanduser().resolve()
    if batch_dir.exists():
        print(f"[ERROR] Batch directory already exists; refusing to overwrite: {batch_dir}")
        return 2
    batch_dir.mkdir(parents=True, exist_ok=False)
    for name in ("input", "plan", "reports", "output", "output/marked", "output/clean"):
        (batch_dir / name).mkdir(parents=True, exist_ok=True)
    manifest_path = batch_dir / "batch_manifest.json"
    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "preparing",
        "batch_dir": str(batch_dir),
        "created_at_utc": _utc_now(),
        "artifacts": {},
        "document_deliveries": [],
    }
    _save_manifest(manifest_path, manifest)
    step = "inspect-round-manifest"
    command: list[str] | None = None
    try:
        round_root = Path(args.round_root).expanduser().resolve()
        round_manifest, round_manifest_path, instruction_path, instruction_sha = _round_context(round_root)
        manifest["round_root"] = str(round_root)
        manifest["round_manifest"] = str(round_manifest_path)
        manifest["source_instruction"] = {
            "original_path": round_manifest.get("source_instruction", {}).get("path"),
            "path": str(instruction_path),
            "sha256": instruction_sha,
        }
        input_dir = _resolve(round_manifest["directories"]["input"], base=round_root)
        _record(manifest, "round_manifest", round_manifest_path)
        _record(manifest, "source_instruction", instruction_path)

        step = "locate-coverage-and-assessment"
        base_coverage = _round_artifact_path(
            round_root, round_manifest, "instruction_coverage",
            ("instruction_coverage.json",),
        )
        original_assessment = _round_artifact_path(
            round_root, round_manifest, "instruction_authorization_assessment",
            ("instruction_authorization_assessment.json",),
        )
        analysis_source = Path(args.instruction_analysis).expanduser().resolve()
        intents_source = Path(args.intents).expanduser().resolve()
        if not analysis_source.is_file() or not intents_source.is_file():
            raise FileNotFoundError("instruction-analysis and intents JSON files must both exist.")
        analysis_payload = _read_json(analysis_source)
        analysis_source_record = analysis_payload.get("source_instruction")
        if not isinstance(analysis_source_record, dict):
            raise ValueError("instruction_analysis.json lacks source_instruction provenance.")
        if analysis_source_record.get("sha256") != instruction_sha:
            raise ValueError("instruction_analysis source SHA-256 differs from round_manifest.json.")
        copied_analysis = batch_dir / "input" / "instruction_analysis.json"
        copied_intents = batch_dir / "input" / "intents.json"
        shutil.copyfile(analysis_source, copied_analysis)
        _record(manifest, "instruction_analysis", copied_analysis)
        _record(manifest, "intents", intents_source)
        _build_batch_intents(
            intents_source, round_manifest, round_root, input_dir,
            batch_dir, copied_intents, manifest,
        )
        _record(manifest, "intents_snapshot", copied_intents)
        _record(manifest, "base_coverage", base_coverage)
        _record(manifest, "source_assessment", original_assessment)
        manifest["input_dir"] = str(input_dir)

        step = "validate-instruction-analysis"
        command = [
            "validate-instruction-analysis",
            "--analysis", str(copied_analysis),
            "--out", str(batch_dir / "reports" / "instruction_analysis_validation.json"),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        _record(manifest, "instruction_analysis_validation", batch_dir / "reports" / "instruction_analysis_validation.json")

        step = "sync-analysis-to-coverage"
        synced_coverage = batch_dir / "instruction_coverage.json"
        command = [
            "sync-analysis-to-coverage",
            "--analysis", str(copied_analysis),
            "--coverage", str(base_coverage),
            "--out", str(synced_coverage),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        # Bind Coverage to the immutable Round input copy and recompute its
        # official canonical digest after deterministic semantic propagation.
        from co_reviewer.instruction_coverage import instruction_coverage_sha256
        synced = _read_json(synced_coverage)
        source_binding = synced.get("source_instruction")
        if not isinstance(source_binding, dict) or source_binding.get("sha256") != instruction_sha:
            raise ValueError("Synced Coverage source hash differs from the immutable Round instruction.")
        source_binding["file"] = str(instruction_path)
        source_binding["sha256"] = instruction_sha
        synced["coverage_sha256"] = instruction_coverage_sha256(synced)
        _write_json(synced_coverage, synced)
        _record(manifest, "coverage", synced_coverage)

        step = "compile-plan"
        compiled_plan_path = batch_dir / "plan" / "revision_plan.compiled.json"
        preflight_plan_path = batch_dir / "plan" / "revision_plan.preflighted.json"
        command = [
            "compile-plan",
            "--intents", str(copied_intents),
            "--instruction-coverage", str(synced_coverage),
            "--instruction-analysis", str(copied_analysis),
            "--out", str(compiled_plan_path),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        _record(manifest, "compiled_plan", compiled_plan_path)
        _plan_targets(compiled_plan_path, batch_dir, input_dir)
        shutil.copyfile(compiled_plan_path, preflight_plan_path)

        step = "preflight-plan"
        preflight_report = batch_dir / "reports" / "preflight_report.json"
        command = [
            "preflight-plan", "--plan", str(preflight_plan_path), "--out", str(preflight_report),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        preflight_payload = _read_json(preflight_report)
        plan_after_preflight = _read_json(preflight_plan_path)
        items = plan_after_preflight.get("revision_items", [])
        if (
            preflight_payload.get("passed") is not True
            or preflight_payload.get("targets_total") != preflight_payload.get("targets_preflighted")
        ):
            raise ValueError("Preflight did not pass every target; instruction authorization is blocked.")
        if not items or any(
            not isinstance(item, dict) or item.get("status") != "planned"
            for item in items
        ):
            raise ValueError("Preflighted Plan is not an entirely pending planned Plan; instruction authorization is blocked.")
        _record(manifest, "preflighted_plan", preflight_plan_path)
        _record(manifest, "preflight_report", preflight_report)

        step = "bind-agent-assessment"
        assessment_payload = _read_json(original_assessment)
        if assessment_payload.get("source_instruction_sha256") != instruction_sha:
            raise ValueError("Agent scope assessment is not bound to this Round's source instruction SHA-256.")
        coverage_sha = synced.get("coverage_sha256")
        original_coverage = _read_json(base_coverage)
        original_coverage_sha = original_coverage.get("coverage_sha256")
        assessment_coverage_sha = assessment_payload.get("coverage_sha256")
        if assessment_coverage_sha == original_coverage_sha and coverage_sha != original_coverage_sha:
            # Rebind only a digest after deterministic Agent analysis transfer;
            # no reviewed IDs, target references or conflict conclusions change.
            assessment_payload["coverage_sha256"] = coverage_sha
        elif assessment_coverage_sha != coverage_sha:
            raise ValueError("Agent scope assessment is not bound to the exact synced Coverage SHA-256.")
        plan_sha = _sha256(preflight_plan_path)
        bound_plan_sha = assessment_payload.get("preflight_plan_sha256")
        if bound_plan_sha not in (None, "", plan_sha):
            raise ValueError("Agent scope assessment is bound to a different Preflight Plan SHA-256.")
        assessment_payload["preflight_plan_sha256"] = plan_sha
        assessment_copy = batch_dir / "instruction_authorization_assessment.json"
        _write_json(assessment_copy, assessment_payload, new=True)
        _record(manifest, "assessment", assessment_copy)

        step = "authorize-instruction-plan"
        authorized_plan = batch_dir / "plan" / "revision_plan.instruction_authorized.json"
        authorization = batch_dir / "instruction_based_authorization.json"
        command = [
            "authorize-instruction-plan",
            "--plan", str(preflight_plan_path),
            "--instruction-coverage", str(synced_coverage),
            "--assessment", str(assessment_copy),
            "--out-plan", str(authorized_plan),
            "--out-authorization", str(authorization),
            "--instruction-analysis", str(copied_analysis),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        auth_plan_data = _read_json(authorized_plan)
        if auth_plan_data.get("authorization_mode") != "instruction_based" or auth_plan_data.get("approved") is not True:
            raise ValueError("Authorization command did not produce an instruction-authorized Plan.")
        auth_data = _read_json(authorization)
        if auth_data.get("status") != "authorized":
            raise ValueError("Authorization command did not produce an authorized receipt.")
        _record(manifest, "authorized_plan", authorized_plan)
        _record(manifest, "authorization", authorization)
        manifest["status"] = "prepared"
        manifest["next_command"] = f"execute-instruction-batch --batch-dir {batch_dir}"
        _save_manifest(manifest_path, manifest)
        print(f"[BATCH PREPARED] {batch_dir}")
        print(f"[NEXT] execute-instruction-batch --batch-dir {batch_dir}")
        return 0
    except Exception as exc:
        return _fail(
            batch_dir, manifest_path, manifest,
            step=step, return_code=2, error=str(exc), command=command,
        )


def cmd_execute_instruction_batch(args: argparse.Namespace) -> int:
    batch_dir = Path(args.batch_dir).expanduser().resolve()
    try:
        manifest_path, manifest = _load_batch(batch_dir)
        if manifest.get("status") != "prepared":
            raise ValueError(f"execute-instruction-batch requires status=prepared, got {manifest.get('status')!r}.")
        _verify_artifacts(manifest)
        round_root = Path(manifest["round_root"]).resolve()
        input_dir = Path(manifest["input_dir"]).resolve()
        plan_path = Path(manifest["artifacts"]["authorized_plan"]["path"]).resolve()
        coverage_path = Path(manifest["artifacts"]["coverage"]["path"]).resolve()
        authorization_path = Path(manifest["artifacts"]["authorization"]["path"]).resolve()
        instruction_path = Path(manifest["source_instruction"]["path"]).resolve()
        reports_dir = batch_dir / "reports"

        step = "apply"
        apply_report = reports_dir / "apply_report.json"
        command = [
            "apply",
            "--plan", str(plan_path),
            "--report", str(apply_report),
            "--instruction-coverage", str(coverage_path),
            "--instruction-authorization", str(authorization_path),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        _record(manifest, "apply_report", apply_report)

        step = "verify"
        verify_report = reports_dir / "verification_report.json"
        command = [
            "verify",
            "--plan", str(plan_path),
            "--apply-report", str(apply_report),
            "--out", str(verify_report),
            "--instruction-coverage", str(coverage_path),
            "--instruction-authorization", str(authorization_path),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        _record(manifest, "verification_report", verify_report)

        step = "compile-clean-from-marked"
        targets = _plan_targets(plan_path, batch_dir, input_dir, allow_output_exists=True)
        deliveries: list[dict[str, str]] = []
        used_clean_paths: set[str] = set()
        for index, target in enumerate(targets, start=1):
            marked = Path(target["marked_file"])
            if not marked.is_file():
                raise FileNotFoundError(f"Apply did not produce the expected Marked DOCX: {marked}")
            marked_role, clean_role = _document_roles(target["role"])
            clean_name = re.sub(r"[^A-Za-z0-9._-]+", "-", marked.stem).strip("-.") or f"document-{index}"
            clean = (batch_dir / "output" / "clean" / f"{index:02d}-{clean_name}.clean.docx").resolve()
            if str(clean) in used_clean_paths or clean.exists():
                raise FileExistsError(f"Clean output path already exists or is duplicated: {clean}")
            used_clean_paths.add(str(clean))
            compile_report = reports_dir / f"clean_{index:02d}.compile.json"
            command = [
                "compile-clean-from-marked",
                "--marked", str(marked),
                "--apply-report", str(apply_report),
                "--out", str(clean),
                "--report", str(compile_report),
            ]
            if _stage(batch_dir, manifest_path, manifest, step, command):
                return 2
            _record(manifest, f"marked_{index:02d}", marked)
            _record(manifest, f"clean_{index:02d}", clean)
            _record(manifest, f"clean_compile_{index:02d}", compile_report)
            deliveries.extend([
                {"kind": "marked", "role": marked_role, "path": str(marked), "sha256": _sha256(marked)},
                {"kind": "clean", "role": clean_role, "path": str(clean), "sha256": _sha256(clean)},
            ])

        step = "scan-markup-audit"
        candidates_path = reports_dir / "final_markup_audit.candidates.json"
        documents: list[str] = []
        for delivery in deliveries:
            documents.extend(["--document", f"{delivery['role']}={delivery['path']}"])
        command = [
            "scan-markup-audit",
            "--instructions", str(instruction_path),
            "--plan", str(plan_path),
            *documents,
            "--out", str(candidates_path),
        ]
        if _stage(batch_dir, manifest_path, manifest, step, command):
            return 2
        candidate_payload = _read_json(candidates_path)
        candidate_count = candidate_payload.get("total")
        if not isinstance(candidate_count, int):
            candidate_count = len(candidate_payload.get("candidates", []))
        _record(manifest, "candidate_manifest", candidates_path)
        manifest["document_deliveries"] = deliveries
        manifest["candidate_count"] = candidate_count
        manifest["status"] = "executed"
        manifest["next_command"] = (
            "Classify every candidate in final_markup_audit.candidates.json, then run "
            f"deliver-instruction-batch --batch-dir {batch_dir}"
        )
        _save_manifest(manifest_path, manifest)
        print(f"[BATCH EXECUTED] Marked+Clean documents={len(deliveries)}; markup candidates={candidate_count}")
        print(
            "[NEXT] Please complete semantic classification in "
            "final_markup_audit.candidates.json, then run "
            f"deliver-instruction-batch --batch-dir {batch_dir}"
        )
        return 0
    except Exception as exc:
        if "manifest_path" in locals() and "manifest" in locals():
            return _fail(
                batch_dir, manifest_path, manifest,
                step=locals().get("step", "execute-instruction-batch"),
                return_code=2, error=str(exc), command=locals().get("command"),
            )
        print(f"[ERROR] {exc}")
        return 2


def cmd_deliver_instruction_batch(args: argparse.Namespace) -> int:
    batch_dir = Path(args.batch_dir).expanduser().resolve()
    try:
        manifest_path, manifest = _load_batch(batch_dir)
        if manifest.get("status") != "executed":
            raise ValueError(f"deliver-instruction-batch requires status=executed, got {manifest.get('status')!r}.")
        # Semantic classification is the only intentionally human-editable
        # artifact. All other SHA-anchored inputs remain immutable.
        _verify_artifacts(manifest, exclude={"candidate_manifest"})
        plan_path = Path(manifest["artifacts"]["authorized_plan"]["path"]).resolve()
        coverage_path = Path(manifest["artifacts"]["coverage"]["path"]).resolve()
        authorization_path = Path(manifest["artifacts"]["authorization"]["path"]).resolve()
        apply_report = Path(manifest["artifacts"]["apply_report"]["path"]).resolve()
        verify_report = Path(manifest["artifacts"]["verification_report"]["path"]).resolve()
        instruction_path = Path(manifest["source_instruction"]["path"]).resolve()
        deliveries = manifest.get("document_deliveries", [])
        if not isinstance(deliveries, list) or not deliveries:
            raise ValueError("Batch manifest contains no Marked/Clean delivery mappings.")
        candidates_path = (
            Path(args.candidates).expanduser().resolve()
            if args.candidates else batch_dir / "reports" / "final_markup_audit.candidates.json"
        )
        if not candidates_path.is_file():
            raise FileNotFoundError(f"Candidate manifest not found: {candidates_path}")
        reports_dir = batch_dir / "reports"
        final_audit = reports_dir / "final_markup_audit.json"

        step = "finalize-markup-audit"
        command = [
            "finalize-markup-audit",
            "--candidates", str(candidates_path),
            "--instructions", str(instruction_path),
            "--plan", str(plan_path),
            "--out", str(final_audit),
        ]
        return_code = _run_cli(command)
        if final_audit.is_file():
            _record(manifest, "final_markup_audit", final_audit)
        audit = _read_json(final_audit) if final_audit.is_file() else {}
        failed = audit.get("failed", 0)
        unresolved = audit.get("unresolved", 0)
        if return_code != 0 or failed > 0 or unresolved > 0 or audit.get("gate_passed") is not True:
            manifest["markup_audit_summary"] = {
                "total": audit.get("total"),
                "passed": audit.get("passed"),
                "failed": failed,
                "unresolved": unresolved,
                "gate_passed": audit.get("gate_passed"),
            }
            _save_manifest(manifest_path, manifest)
            return _fail(
                batch_dir, manifest_path, manifest,
                step=step, return_code=return_code or 1,
                error=f"Markup audit blocked delivery: failed={failed}, unresolved={unresolved}, gate_passed={audit.get('gate_passed')}.",
                command=command,
            )
        _record(manifest, "candidate_manifest", candidates_path)
        manifest["markup_audit_summary"] = {
            "total": audit.get("total"),
            "passed": audit.get("passed"),
            "failed": failed,
            "unresolved": unresolved,
            "gate_passed": True,
        }
        _save_manifest(manifest_path, manifest)

        step = "final-gate"
        final_gate_json = reports_dir / "final_gate_report.json"
        final_gate_md = reports_dir / "final_gate_report.md"
        docs = [str(Path(item["path"]).resolve()) for item in deliveries]
        role_args: list[str] = []
        for item in deliveries:
            role_args.extend(["--document-role", f"{Path(item['path']).resolve()}={item['role']}"])
        command = [
            "final-gate",
            "--plan", str(plan_path),
            "--markup-audit", str(final_audit),
            "--verify-report", str(verify_report),
            "--apply-report", str(apply_report),
            "--docs", *docs,
            "--round-root", str(Path(manifest["round_root"]).resolve()),
            "--instruction-coverage", str(coverage_path),
            "--instruction-authorization", str(authorization_path),
            *role_args,
            "--out-json", str(final_gate_json),
            "--out-md", str(final_gate_md),
        ]
        return_code = _run_cli(command)
        if final_gate_json.is_file():
            _record(manifest, "final_gate_report", final_gate_json)
        if final_gate_md.is_file():
            _record(manifest, "final_gate_markdown", final_gate_md)
        report = _read_json(final_gate_json) if final_gate_json.is_file() else {}
        verdict = report.get("verdict")
        manifest["final_gate_verdict"] = verdict
        manifest["status"] = "delivered" if return_code == 0 and verdict == "READY" else "blocked"
        _save_manifest(manifest_path, manifest)
        print(f"[FINAL GATE] verdict={verdict}; markup_audit=PASS")
        if return_code == 0 and verdict == "READY":
            print(f"[BATCH READY] {batch_dir}")
            return 0
        return _fail(
            batch_dir, manifest_path, manifest,
            step=step, return_code=return_code or 1,
            error=f"Final Gate verdict is {verdict!r}; only READY can exit successfully.",
            command=command,
        )
    except Exception as exc:
        if "manifest_path" in locals() and "manifest" in locals():
            return _fail(
                batch_dir, manifest_path, manifest,
                step=locals().get("step", "deliver-instruction-batch"),
                return_code=2, error=str(exc), command=locals().get("command"),
            )
        print(f"[ERROR] {exc}")
        return 2


def add_instruction_pipeline_commands(subparsers: argparse._SubParsersAction) -> None:
    prepare = subparsers.add_parser(
        "prepare-instruction-batch",
        help="Prepare a hash-bound, preflighted and instruction-authorized immutable batch.",
    )
    prepare.add_argument("--round-root", required=True)
    prepare.add_argument("--instruction-analysis", required=True)
    prepare.add_argument("--intents", required=True)
    prepare.add_argument("--batch-dir", required=True)
    prepare.set_defaults(func=cmd_prepare_instruction_batch)

    execute = subparsers.add_parser(
        "execute-instruction-batch",
        help="Apply, verify, compile Clean derivatives and scan Marked/Clean markup.",
    )
    execute.add_argument("--batch-dir", required=True)
    execute.set_defaults(func=cmd_execute_instruction_batch)

    deliver = subparsers.add_parser(
        "deliver-instruction-batch",
        help="Finalize semantic markup audit and run the mandatory Final Delivery Gate.",
    )
    deliver.add_argument("--batch-dir", required=True)
    deliver.add_argument("--candidates", help="Classified candidates JSON; defaults to reports/final_markup_audit.candidates.json.")
    deliver.set_defaults(func=cmd_deliver_instruction_batch)
