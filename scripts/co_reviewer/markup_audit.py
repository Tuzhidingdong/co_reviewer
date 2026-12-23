# -*- coding: utf-8 -*-
"""Read-only, hash-bound audit of source markup and delivered Word formatting."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
NS = {"w": W_NS}
W = "{" + W_NS + "}"
W14_PARA_ID = "{" + W14_NS + "}paraId"

# These are structural recognizers, not rejection rules. Every match is emitted
# as a candidate and must be classified by the reviewer/Agent.
_MARKUP_RE = re.compile(
    # Inline delimiters must touch their payload: no whitespace directly
    # after an opener or immediately before a closer.
    r"(?P<bold>\*\*(?!\s)[^*\r\n]+?(?<!\s)\*\*)"
    r"|(?P<strike>~~(?!\s)[^~\r\n]+?(?<!\s)~~)"
    r"|(?P<italic>(?<!\*)\*(?!\s)[^*\r\n]+?(?<!\s)\*(?!\*))"
    # A bounded payload prevents prose tildes/carets from pairing across sentences.
    r"|(?P<subscript>(?<!~)~(?!\s)[^~\r\n]{1,64}?(?<!\s)~(?!~))"
    r"|(?P<superscript>(?<!\^)\^(?!\s)[^^\r\n]{1,64}?(?<!\s)\^(?!\^))"
)
_STANDALONE_DOUBLE_TILDE_RE = re.compile(r"~~")
_SUPPORTED_PART_RE = re.compile(
    r"^word/(?:document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$"
    r"|^word/glossary/document\.xml$"
)
_FORMAT_DEFAULTS = {
    "bold": False,
    "italic": False,
    "strike": False,
    "dstrike": False,
    "underline": False,
    "vertAlign": "baseline",
}
_FORMAT_ALIASES = {
    "b": "bold",
    "i": "italic",
    "dstrike": "dstrike",
    "double_strike": "dstrike",
    "subscript": "vertAlign",
    "superscript": "vertAlign",
}


class MarkupAuditError(ValueError):
    """Raised when a markup audit input cannot be read or safely mapped."""


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).expanduser().open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _q(local: str) -> str:
    return W + local


def _bool_property(rpr: ET.Element | None, local: str) -> bool:
    if rpr is None:
        return False
    node = rpr.find(_q(local))
    if node is None:
        return False
    value = (node.get(_q("val")) or "1").strip().lower()
    return value not in {"0", "false", "off", "no", "none"}


def _run_format(run: ET.Element | None) -> dict[str, Any]:
    rpr = run.find(_q("rPr")) if run is not None else None
    vert = "baseline"
    if rpr is not None:
        node = rpr.find(_q("vertAlign"))
        if node is not None:
            value = (node.get(_q("val")) or "").strip().lower()
            if value in {"subscript", "superscript"}:
                vert = value
    underline = False
    if rpr is not None:
        node = rpr.find(_q("u"))
        if node is not None:
            underline = (node.get(_q("val")) or "single").strip().lower() not in {
                "0", "false", "off", "none"
            }
    return {
        "bold": _bool_property(rpr, "b"),
        "italic": _bool_property(rpr, "i"),
        "strike": _bool_property(rpr, "strike"),
        "dstrike": _bool_property(rpr, "dstrike"),
        "underline": underline,
        "vertAlign": vert,
    }


def _paragraph_records(part: str, root: ET.Element) -> list[dict[str, Any]]:
    """Read visible paragraph text and direct run formatting using stdlib XML."""
    records: list[dict[str, Any]] = []
    parent_map = {
        child: parent
        for parent in root.iter()
        for child in list(parent)
    }
    visible_tags = {
        _q("t"), _q("tab"), _q("br"), _q("cr"),
        _q("noBreakHyphen"), _q("softHyphen"),
    }
    for paragraph_index, paragraph in enumerate(root.iter(_q("p")), 1):
        chunks: list[str] = []
        formats: list[dict[str, Any]] = []
        for text_node in paragraph.iter():
            if text_node.tag not in visible_tags:
                continue
            ancestor = parent_map.get(text_node)
            nearest_run = None
            nested_paragraph = False
            deleted = False
            while ancestor is not None and ancestor is not paragraph:
                if ancestor.tag == _q("p"):
                    nested_paragraph = True
                elif ancestor.tag in {_q("del"), _q("moveFrom")}:
                    deleted = True
                elif ancestor.tag == _q("r") and nearest_run is None:
                    nearest_run = ancestor
                ancestor = parent_map.get(ancestor)
            if nested_paragraph or deleted:
                continue

            if text_node.tag == _q("t"):
                value = text_node.text or ""
            elif text_node.tag == _q("tab"):
                value = "\t"
            elif text_node.tag in {_q("br"), _q("cr")}:
                value = "\n"
            elif text_node.tag == _q("noBreakHyphen"):
                value = "\u2011"
            else:
                value = "\u00ad"
            if not value:
                continue
            props = _run_format(nearest_run)
            chunks.append(value)
            formats.extend(dict(props) for _ in value)

        text_value = "".join(chunks)
        if not text_value:
            continue
        para_id = paragraph.get(W14_PARA_ID)
        anchor = f"paraId:{para_id}" if para_id else f"p{paragraph_index:06d}"
        records.append({
            "part": part,
            "paragraph_anchor": anchor,
            "paragraph_index": paragraph_index,
            "text": text_value,
            "char_formats": formats,
        })
    return records

def _scan_docx(path: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    source = Path(path).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".docx":
        raise MarkupAuditError(f"Delivered document is missing or is not DOCX: {source}")
    paragraphs: list[dict[str, Any]] = []
    parts: list[str] = []
    try:
        with zipfile.ZipFile(source, "r") as archive:
            names = sorted(
                name for name in archive.namelist()
                if _SUPPORTED_PART_RE.match(name)
            )
            for part in names:
                try:
                    root = ET.fromstring(archive.read(part))
                except ET.ParseError as exc:
                    raise MarkupAuditError(f"Invalid Word XML part {part} in {source}: {exc}") from exc
                parts.append(part)
                paragraphs.extend(_paragraph_records(part, root))
    except (OSError, zipfile.BadZipFile) as exc:
        raise MarkupAuditError(f"Cannot read DOCX package {source}: {exc}") from exc
    if "word/document.xml" not in parts:
        raise MarkupAuditError(f"DOCX has no supported main document part: {source}")
    return paragraphs, parts


def _instruction_text(path: Path) -> list[tuple[str, str, str]]:
    if path.suffix.lower() == ".docx":
        paragraphs, _ = _scan_docx(path)
        return [
            (item["text"], item["part"], item["paragraph_anchor"])
            for item in paragraphs
        ]
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise MarkupAuditError(f"Instruction file must be UTF-8 text or DOCX: {path}") from exc
    return [
        (line, "text/plain", f"line:{index}")
        for index, line in enumerate(content.splitlines(), 1)
    ]


def _find_markup(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    covered: list[tuple[int, int]] = []
    type_to_markers = {
        "bold": ("**", "**"),
        "italic": ("*", "*"),
        "strike": ("~~", "~~"),
        "subscript": ("~", "~"),
        "superscript": ("^", "^"),
    }
    for match in _MARKUP_RE.finditer(text):
        marker_type = match.lastgroup or "unknown"
        opening, closing = type_to_markers[marker_type]
        start, end = match.span()
        token = match.group(0)
        found.append({
            "start": start,
            "end": end,
            "token": token,
            "payload": token[len(opening):len(token) - len(closing)],
            "marker_type": marker_type,
            "marker_open": opening,
            "marker_close": closing,
            "payload_start": start + len(opening),
            "payload_end": end - len(closing),
        })
        covered.append((start, end))

    # A trailing/dangling double-tilde token is still a candidate, not an
    # automatic failure. This intentionally does not blacklist '~' globally.
    for match in _STANDALONE_DOUBLE_TILDE_RE.finditer(text):
        start, end = match.span()
        if any(start < right and end > left for left, right in covered):
            continue
        found.append({
            "start": start,
            "end": end,
            "token": "~~",
            "payload": "",
            "marker_type": "unpaired_double_tilde",
            "marker_open": "~~",
            "marker_close": "",
            "payload_start": start,
            "payload_end": end,
        })
        covered.append((start, end))

    # Record unmatched delimiter-like tokens as candidates, without treating
    # any raw character as a rejection condition. Classification remains explicit.
    delimiter_tokens = list(re.finditer(r"\*\*|\*|\^|~", text))
    unmatched = [
        match for match in delimiter_tokens
        if not any(match.start() < right and match.end() > left for left, right in covered)
    ]
    counts: dict[str, int] = {}
    for match in unmatched:
        token = match.group(0)
        counts[token] = counts.get(token, 0) + 1
    for token, count in counts.items():
        if count % 2 == 0:
            continue
        match = next(item for item in reversed(unmatched) if item.group(0) == token)
        start, end = match.span()
        found.append({
            "start": start,
            "end": end,
            "token": token,
            "payload": "",
            "marker_type": "unpaired_delimiter",
            "marker_open": token,
            "marker_close": "",
            "payload_start": start,
            "payload_end": end,
        })
    return sorted(found, key=lambda item: (item["start"], item["end"], item["marker_type"]))


def _format_segments(formats: list[dict[str, Any]], start: int, end: int) -> list[dict[str, Any]]:
    if start >= end:
        return []
    result: list[dict[str, Any]] = []
    index = start
    while index < min(end, len(formats)):
        props = formats[index]
        stop = index + 1
        while stop < min(end, len(formats)) and formats[stop] == props:
            stop += 1
        result.append({
            "start": index - start,
            "end": stop - start,
            "properties": dict(props),
        })
        index = stop
    return result


def _candidate_id(
    scope: str,
    source_identity: dict[str, Any],
    target_identity: dict[str, Any] | None,
    part: str,
    anchor: str,
    start: int,
    end: int,
    token: str,
) -> str:
    # File locations remain useful manifest metadata, but are not identity:
    # identical source bytes in a relocated round copy must re-scan identically.
    source_digest = (
        source_identity.get("content_sha256")
        or source_identity.get("sha256")
        or source_identity.get("plan_sha256")
    )
    logical_role = source_identity.get("logical_role")
    if not logical_role:
        kind = source_identity.get("kind")
        logical_role = (
            "source_instruction" if kind == "source_instruction"
            else "plan_sha256" if kind in {"plan_target_text", "plan_format_operation"}
            else source_identity.get("document_role") or kind
        )
    stable_source = {
        "content_sha256": source_digest,
        "logical_role": logical_role,
    }
    # Preserve logical Plan operand identity without carrying plan_file/output_file
    # absolute paths into the digest.
    for field in ("revision_item_id", "target_index", "field", "operation_index"):
        if field in source_identity:
            stable_source[field] = source_identity[field]
    stable_target = None
    if target_identity is not None:
        stable_target = {
            field: target_identity.get(field)
            for field in (
                "revision_item_id", "target_index", "part",
                "paragraph_anchor", "paragraph_index",
            )
            if target_identity.get(field) is not None
        }
    identity = json.dumps(
        [scope, stable_source, stable_target, part, anchor, start, end, token],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "MA-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]


def _make_candidate(
    *,
    scope: str,
    text: str,
    match: dict[str, Any],
    source_identity: dict[str, Any],
    target_identity: dict[str, Any] | None = None,
    document: str | None = None,
    role: str | None = None,
    part: str = "",
    anchor: str = "",
    char_formats: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    start, end = match["start"], match["end"]
    payload_start, payload_end = match["payload_start"], match["payload_end"]
    payload = match["payload"]
    format_start, format_end = (
        (payload_start, payload_end) if payload else (start, end)
    )
    observed = (
        _format_segments(char_formats or [], format_start, format_end)
        if char_formats is not None else None
    )
    return {
        "candidate_id": _candidate_id(
            scope, source_identity, target_identity, part, anchor, start, end, match["token"]
        ),
        "scope": scope,
        "source_identity": source_identity,
        "target_identity": target_identity,
        "document": document,
        "document_role": role,
        "part": part,
        "paragraph_anchor": anchor,
        "span": {"start": start, "end": end},
        "format_span": {"start": format_start, "end": format_end},
        "exact_token": match["token"],
        "marker_type": match["marker_type"],
        "marker_open": match["marker_open"],
        "marker_close": match["marker_close"],
        "payload": payload,
        "observed_visible_text": payload,
        "paragraph_visible_text": text if scope == "docx" else None,
        "observed_format": observed,
        "context_before": text[max(0, start - 64):start],
        "context_after": text[end:min(len(text), end + 64)],
        "classification": "unresolved",
        "expected_visible_text": None,
        "expected_format": None,
        "result": "unresolved",
        "result_reason": "Awaiting explicit semantic classification.",
    }


def _target_identity(item: Mapping[str, Any], target: Mapping[str, Any], index: int) -> dict[str, Any]:
    output_file = target.get("output_file")
    resolved_output = (
        str(Path(str(output_file)).expanduser().resolve())
        if isinstance(output_file, str) and output_file.strip() else None
    )
    raw_paragraph_index = target.get("paragraph_index")
    if raw_paragraph_index is None and isinstance(target.get("p_idx"), int) and not isinstance(target.get("p_idx"), bool):
        raw_paragraph_index = target.get("p_idx") + 1
    paragraph_index = (
        raw_paragraph_index
        if isinstance(raw_paragraph_index, int) and not isinstance(raw_paragraph_index, bool)
        and raw_paragraph_index > 0 else None
    )
    return {
        "revision_item_id": str(item.get("id") or item.get("revision_item_id") or ""),
        "target_index": index,
        "document": target.get("document"),
        "part": target.get("part"),
        "paragraph_anchor": target.get("paragraph_anchor") or target.get("anchor"),
        "paragraph_index": paragraph_index,
        "output_file": resolved_output,
    }


def _inventory(
    instructions: str | Path,
    plan_path: str | Path,
    documents: list[dict[str, str]],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    instruction_path = Path(instructions).expanduser().resolve()
    plan_file = Path(plan_path).expanduser().resolve()
    if not instruction_path.is_file():
        raise MarkupAuditError(f"Original instruction file does not exist: {instruction_path}")
    if not plan_file.is_file():
        raise MarkupAuditError(f"Plan file does not exist: {plan_file}")
    try:
        plan = json.loads(plan_file.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MarkupAuditError(f"Cannot parse Plan JSON {plan_file}: {exc}") from exc
    if not isinstance(plan, dict):
        raise MarkupAuditError("Plan JSON root must be an object.")

    source_sha = sha256_file(instruction_path)
    plan_sha = sha256_file(plan_file)
    doc_meta: list[dict[str, Any]] = []
    paragraphs_by_path: dict[str, list[dict[str, Any]]] = {}
    roles_seen: set[str] = set()
    for spec in documents:
        path = Path(spec["path"]).expanduser().resolve()
        role = str(spec["role"]).strip().lower()
        if not role:
            raise MarkupAuditError(f"Document role is empty for {path}")
        paragraphs, parts = _scan_docx(path)
        digest = sha256_file(path)
        doc_meta.append({
            "path": str(path),
            "role": role,
            "sha256": digest,
            "parts_scanned": parts,
            "paragraphs_scanned": len(paragraphs),
        })
        paragraphs_by_path[str(path)] = paragraphs
        roles_seen.add(role)

    candidates: list[dict[str, Any]] = []
    for text_value, part, anchor in _instruction_text(instruction_path):
        for match in _find_markup(text_value):
            candidates.append(_make_candidate(
                scope="instruction",
                text=text_value,
                match=match,
                source_identity={
                    "kind": "source_instruction",
                    "logical_role": "source_instruction",
                    "content_sha256": source_sha,
                    "path": str(instruction_path),
                    "sha256": source_sha,
                },
                part=part,
                anchor=anchor,
            ))

    plan_targets: list[tuple[dict[str, Any], dict[str, Any], int, dict[str, Any]]] = []
    for item in plan.get("revision_items", []):
        if not isinstance(item, Mapping):
            continue
        for index, target in enumerate(item.get("targets", [])):
            if not isinstance(target, Mapping):
                continue
            identity = _target_identity(item, target, index)
            plan_targets.append((dict(item), dict(target), index, identity))
            for field, scope in (("find", "plan_find"), ("replace", "plan_replace")):
                value = target.get(field)
                if not isinstance(value, str) or not value:
                    continue
                source = {
                    "kind": "plan_target_text",
                    "logical_role": "plan_sha256",
                    "content_sha256": plan_sha,
                    "plan_sha256": plan_sha,
                    "plan_file": str(plan_file),
                    "revision_item_id": identity["revision_item_id"],
                    "target_index": index,
                    "field": field,
                }
                for match in _find_markup(value):
                    candidates.append(_make_candidate(
                        scope=scope,
                        text=value,
                        match=match,
                        source_identity=source,
                        target_identity=identity,
                        part="plan:revision_items.targets",
                        anchor=f"{identity['revision_item_id']}[target:{index}].{field}",
                    ))
            for operation_index, operation in enumerate(target.get("format_operations", [])):
                if not isinstance(operation, Mapping):
                    continue
                for field, scope in (("find", "plan_find"), ("replace", "plan_replace")):
                    value = operation.get(field)
                    if not isinstance(value, str) or not value:
                        continue
                    source = {
                        "kind": "plan_format_operation",
                        "logical_role": "plan_sha256",
                        "content_sha256": plan_sha,
                        "plan_sha256": plan_sha,
                        "plan_file": str(plan_file),
                        "revision_item_id": identity["revision_item_id"],
                        "target_index": index,
                        "operation_index": operation_index,
                        "field": field,
                    }
                    for match in _find_markup(value):
                        candidates.append(_make_candidate(
                            scope=scope,
                            text=value,
                            match=match,
                            source_identity=source,
                            target_identity=identity,
                            part="plan:revision_items.targets.format_operations",
                            anchor=(
                                f"{identity['revision_item_id']}[target:{index}]"
                                f".format_operations[{operation_index}].{field}"
                            ),
                        ))

    for meta in doc_meta:
        path = meta["path"]
        for paragraph in paragraphs_by_path[path]:
            text_value = paragraph["text"]
            for match in _find_markup(text_value):
                linked_targets = [
                    identity for _, _, _, identity in plan_targets
                    if identity.get("output_file") == path
                    and (
                        not identity.get("part")
                        or identity.get("part") == paragraph["part"]
                    )
                    and (
                        not identity.get("paragraph_anchor")
                        or identity.get("paragraph_anchor") == paragraph["paragraph_anchor"]
                    )
                    and (
                        not identity.get("paragraph_index")
                        or identity.get("paragraph_index") == paragraph["paragraph_index"]
                    )
                ]
                doc_target_identity: dict[str, Any]
                if len(linked_targets) == 1:
                    doc_target_identity = linked_targets[0]
                elif linked_targets:
                    doc_target_identity = {
                        "kind": "ambiguous_target_set",
                        "document_path": path,
                        "target_identities": linked_targets,
                    }
                else:
                    doc_target_identity = {
                        "kind": "delivered_document",
                        "document_path": path,
                        "document_role": meta["role"],
                    }
                candidates.append(_make_candidate(
                    scope="docx",
                    text=text_value,
                    match=match,
                    source_identity={
                        "kind": "delivered_docx",
                        "logical_role": meta["role"],
                        "document_role": meta["role"],
                        "content_sha256": meta["sha256"],
                        "path": path,
                        "sha256": meta["sha256"],
                    },
                    target_identity=doc_target_identity,
                    document=path,
                    role=meta["role"],
                    part=paragraph["part"],
                    anchor=paragraph["paragraph_anchor"],
                    char_formats=paragraph["char_formats"],
                ))

    plan_candidates = [
        item for item in candidates
        if item["scope"] in {"plan_find", "plan_replace"}
    ]
    # Enrich Plan operand candidates with what the independent XML reader sees
    # in the currently delivered output(s). These are observations only; semantic
    # classification remains unresolved until the Agent supplies it.
    for candidate in plan_candidates:
        target = candidate.get("target_identity") or {}
        output_file = target.get("output_file")
        if not output_file:
            candidate["observed_outputs"] = []
            continue
        direct = [item for item in doc_meta if item["path"] == output_file]
        if not direct:
            candidate["observed_outputs"] = []
            continue
        group = _document_group(str(direct[0]["role"]))
        output_docs = [
            item for item in doc_meta
            if _document_group(str(item["role"])) == group
        ] or direct
        payload = str(candidate.get("payload") or "")
        exact_token = str(candidate.get("exact_token") or "")
        observe_bound_delimiter = (
            not payload and candidate.get("marker_type") == "unpaired_delimiter"
        )
        observation_text = payload or exact_token
        observations = []
        locator_options: list[dict[str, Any]] = []
        paragraph_match_counts: list[int] = []
        if observation_text:
            for doc in output_docs:
                target_part = target.get("part")
                target_anchor = target.get("paragraph_anchor")
                target_index = target.get("paragraph_index")
                candidate_paragraphs = paragraphs_by_path[doc["path"]]
                if observe_bound_delimiter:
                    candidate_paragraphs = [
                        paragraph for paragraph in candidate_paragraphs
                        if (not target_part or paragraph["part"] == target_part)
                        and (not target_anchor or paragraph["paragraph_anchor"] == target_anchor)
                        and (not target_index or paragraph["paragraph_index"] == target_index)
                    ]
                for paragraph in candidate_paragraphs:
                    offsets: list[int] = []
                    offset = 0
                    while True:
                        found = paragraph["text"].find(observation_text, offset)
                        if found < 0:
                            break
                        offsets.append(found)
                        offset = found + 1
                    if observe_bound_delimiter:
                        paragraph_match_counts.append(len(offsets))
                    local_options: list[dict[str, Any]] = []
                    for occurrence_index, found in enumerate(offsets):
                        end = found + len(observation_text)
                        option = {
                            "document": doc["path"],
                            "document_role": doc["role"],
                            "part": paragraph["part"],
                            "paragraph_anchor": paragraph["paragraph_anchor"],
                            "paragraph_index": paragraph["paragraph_index"],
                            "occurrence_index": occurrence_index,
                            "start": found,
                            "end": end,
                        }
                        before = paragraph["text"][max(0, found - 32):found]
                        after = paragraph["text"][end:min(len(paragraph["text"]), end + 32)]
                        if before:
                            option["context_before"] = before
                        if after:
                            option["context_after"] = after
                        local_options.append(option)
                        observations.append({
                            "document": doc["path"],
                            "document_role": doc["role"],
                            "part": paragraph["part"],
                            "paragraph_anchor": paragraph["paragraph_anchor"],
                            "observed_visible_text": observation_text,
                            "markup_token_visible": exact_token in paragraph["text"],
                            "observed_format": _format_segments(
                                paragraph["char_formats"], found, end
                            ),
                            "occurrence_index": occurrence_index,
                        })
                    if observe_bound_delimiter and len(offsets) > 1:
                        locator_options.extend(local_options)
        candidate["observed_outputs"] = observations
        if observations:
            candidate["observed_format"] = observations[0]["observed_format"]
        if observe_bound_delimiter and paragraph_match_counts:
            candidate["paragraph_match_count"] = max(paragraph_match_counts)
            if candidate["paragraph_match_count"] > 1:
                candidate["locator_options"] = locator_options
    target_ref_options = []
    for _, _, _, identity in plan_targets:
        if not identity.get("output_file"):
            continue
        option = {
            "revision_item_id": identity["revision_item_id"],
            "target_index": identity["target_index"],
            "document": identity.get("document"),
            "part": identity.get("part"),
            "paragraph_anchor": identity.get("paragraph_anchor"),
            "paragraph_index": identity.get("paragraph_index"),
            "output_file": identity["output_file"],
        }
        if option not in target_ref_options:
            target_ref_options.append(option)

    for candidate in candidates:
        if candidate["scope"] == "instruction":
            related = [
                item for item in plan_candidates
                if item["exact_token"] == candidate["exact_token"]
            ]
            candidate["related_candidate_ids"] = [item["candidate_id"] for item in related]
            candidate["related_targets"] = [
                item["target_identity"] for item in related if item["target_identity"] is not None
            ]
            # A compiled Plan may have stripped source delimiters and moved the
            # native formatting intent into format_operations/replacement_format_map.
            # Give the reviewer explicit, exact target references even when no
            # Plan operand contains the original markup token.
            candidate["target_ref_options"] = target_ref_options

    candidates.sort(key=lambda item: (
        item["scope"], item["part"], item["paragraph_anchor"],
        item["span"]["start"], item["candidate_id"],
    ))
    payload = {
        "schema_version": "1.0",
        "source_instruction_file": str(instruction_path),
        "source_instruction_sha256": source_sha,
        "plan_file": str(plan_file),
        "plan_sha256": plan_sha,
        "documents": doc_meta,
        "candidates": candidates,
        "total": len(candidates),
        "passed": 0,
        "failed": 0,
        "unresolved": len(candidates),
        "gate_passed": False,
        "prescan_only": True,
    }
    return payload, paragraphs_by_path


def scan_markup_audit(
    instructions: str | Path,
    plan: str | Path,
    documents: list[dict[str, str]],
) -> dict[str, Any]:
    """Create an unresolved candidate manifest without modifying any source or DOCX."""
    if not documents:
        raise MarkupAuditError("At least one delivered DOCX must be supplied.")
    payload, _ = _inventory(instructions, plan, documents)
    return payload


def _normalize_expected_format(expected: Mapping[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key, value in expected.items():
        name = _FORMAT_ALIASES.get(str(key), str(key))
        if name not in _FORMAT_DEFAULTS:
            raise MarkupAuditError(f"Unsupported expected Word format property: {key}")
        if name == "vertAlign" and key in {"subscript", "superscript"}:
            if value is not True:
                raise MarkupAuditError(f"{key} expectation must be true when using this alias.")
            value = key
        normalized[name] = value
    return normalized


def _normalize_expected_format_spec(
    expected: Mapping[str, Any] | list[dict[str, Any]],
) -> dict[str, Any] | list[dict[str, Any]]:
    """Normalize a uniform format object or an exact, contiguous run-segment map."""
    if isinstance(expected, Mapping):
        return _normalize_expected_format(expected)
    if not isinstance(expected, list) or not expected:
        raise MarkupAuditError("expected_format must be an object or a non-empty segment array.")
    normalized_segments: list[dict[str, Any]] = []
    cursor = 0
    for index, segment in enumerate(expected):
        if not isinstance(segment, Mapping):
            raise MarkupAuditError(f"expected_format segment {index} must be an object.")
        start = segment.get("start")
        end = segment.get("end")
        properties = segment.get("properties")
        if (
            isinstance(start, bool) or not isinstance(start, int)
            or isinstance(end, bool) or not isinstance(end, int)
            or start != cursor or end <= start
            or not isinstance(properties, Mapping)
        ):
            raise MarkupAuditError(
                "expected_format segments must be contiguous positive ranges with properties objects."
            )
        normalized_segments.append({
            "start": start,
            "end": end,
            "properties": _normalize_expected_format(properties),
        })
        cursor = end
    return normalized_segments


def _format_matches(
    char_formats: list[dict[str, Any]],
    start: int,
    end: int,
    expected: Mapping[str, Any] | list[dict[str, Any]],
) -> bool:
    normalized = _normalize_expected_format_spec(expected)
    if start < 0 or end > len(char_formats) or start >= end:
        return False
    if isinstance(normalized, list):
        if normalized[-1]["end"] != end - start:
            return False
        for segment in normalized:
            for props in char_formats[start + segment["start"]:start + segment["end"]]:
                for key, default in _FORMAT_DEFAULTS.items():
                    if props.get(key, default) != segment["properties"].get(key, default):
                        return False
        return True
    for props in char_formats[start:end]:
        for key, default in _FORMAT_DEFAULTS.items():
            if props.get(key, default) != normalized.get(key, default):
                return False
    return True


def _document_group(role: str) -> str:
    normalized = role.lower().replace("_", "-")
    if "supplementary" in normalized or normalized.endswith("-si") or normalized == "si":
        return "si"
    if "response" in normalized:
        return "response"
    if "cover-letter" in normalized:
        return "cover-letter"
    if "manuscript" in normalized or normalized in {"marked", "clean"}:
        return "manuscript"
    if normalized.endswith("-generic") or normalized == "generic":
        return "generic"
    return normalized


def _candidate_output_documents(
    candidate: Mapping[str, Any],
    doc_meta: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    target = candidate.get("target_identity") or {}
    output_file = target.get("output_file")
    if not output_file:
        return []
    resolved = str(Path(str(output_file)).expanduser().resolve())
    direct = [doc for doc in doc_meta if doc["path"] == resolved]
    if not direct:
        return []
    group = _document_group(str(direct[0]["role"]))
    grouped = [doc for doc in doc_meta if _document_group(str(doc["role"])) == group]
    return grouped or direct


def _locate_visible_text(
    paragraphs: list[dict[str, Any]],
    visible_text: str,
    *,
    part: str | None = None,
    paragraph_anchor: str | None = None,
    paragraph_index: int | None = None,
    locator: Mapping[str, Any] | None = None,
) -> list[tuple[dict[str, Any], int]]:
    """Locate text only inside the selected paragraph, then disambiguate locally."""
    if not visible_text:
        return []
    if not isinstance(locator, Mapping):
        return []
    allowed_locator_fields = {
        "context_before", "context_after", "expected_context", "occurrence_index",
    }
    if set(locator) - allowed_locator_fields:
        return []
    for field in ("context_before", "context_after", "expected_context"):
        if field in locator and (
            not isinstance(locator[field], str) or not locator[field]
        ):
            return []
    scoped = [
        paragraph for paragraph in paragraphs
        if (not part or paragraph["part"] == part)
        and (not paragraph_anchor or paragraph["paragraph_anchor"] == paragraph_anchor)
        and (not paragraph_index or paragraph["paragraph_index"] == paragraph_index)
    ]
    matches: list[tuple[dict[str, Any], int]] = []
    expected_context = locator.get("expected_context")
    context_before = locator.get("context_before")
    context_after = locator.get("context_after")

    for paragraph in scoped:
        text_value = paragraph["text"]
        if isinstance(expected_context, str) and expected_context:
            if visible_text not in expected_context:
                continue
            context_starts = []
            offset = 0
            while True:
                found_context = text_value.find(expected_context, offset)
                if found_context < 0:
                    break
                context_starts.append(found_context)
                offset = found_context + 1
            for context_start in context_starts:
                inner = expected_context
                inner_offset = 0
                while True:
                    relative = inner.find(visible_text, inner_offset)
                    if relative < 0:
                        break
                    matches.append((paragraph, context_start + relative))
                    inner_offset = relative + 1
            continue

        offset = 0
        while True:
            found = text_value.find(visible_text, offset)
            if found < 0:
                break
            end = found + len(visible_text)
            if isinstance(context_before, str) and context_before:
                if text_value[max(0, found - len(context_before)):found] != context_before:
                    offset = found + 1
                    continue
            if isinstance(context_after, str) and context_after:
                if text_value[end:end + len(context_after)] != context_after:
                    offset = found + 1
                    continue
            matches.append((paragraph, found))
            offset = found + 1

    occurrence_index = locator.get("occurrence_index")
    if occurrence_index is not None:
        if isinstance(occurrence_index, bool) or not isinstance(occurrence_index, int) or occurrence_index < 0:
            return []
        if occurrence_index >= len(matches):
            return []
        return [matches[occurrence_index]]
    return matches


def _verify_replacement_candidate(
    candidate: dict[str, Any],
    doc_meta: list[dict[str, Any]],
    paragraphs_by_path: dict[str, list[dict[str, Any]]],
) -> tuple[bool, str]:
    docs = _candidate_output_documents(candidate, doc_meta)
    if not docs:
        return False, "Target output_file is absent from the audited DOCX set."
    target = candidate.get("target_identity") or {}
    expected = candidate["expected_visible_text"]
    classification = candidate["classification"]
    if classification == "literal":
        expected = candidate["exact_token"]
    raw_locator = candidate.get("locator")
    if raw_locator is not None and not isinstance(raw_locator, Mapping):
        return False, "Explicit target locator must be an object."
    locator = raw_locator if raw_locator is not None else {}
    target_paragraph_index = target.get("paragraph_index")
    if not target.get("paragraph_anchor") and not target_paragraph_index:
        return False, "Target identity has no paragraph anchor/index; exact paragraph binding is required."
    for doc in docs:
        matches = _locate_visible_text(
            paragraphs_by_path[doc["path"]],
            expected,
            part=target.get("part"),
            paragraph_anchor=target.get("paragraph_anchor"),
            paragraph_index=target_paragraph_index,
            locator=locator,
        )
        if len(matches) != 1 and candidate.get("scope") == "plan_replace" and target.get("paragraph_index") is not None:
            # Paragraph insertions shift source-relative paragraph indices in the
            # delivered DOCX. Re-bind only by exact text + part + global uniqueness.
            matches = _locate_visible_text(
                paragraphs_by_path[doc["path"]],
                expected,
                part=target.get("part"),
                paragraph_anchor=target.get("paragraph_anchor"),
                paragraph_index=None,
                locator=locator,
            )
        if len(matches) != 1:
            return False, (
                f"Expected visible text must resolve uniquely inside the bound target paragraph "
                f"for {doc['role']} {Path(doc['path']).name}; found {len(matches)} occurrences."
            )
        paragraph, start = matches[0]
        end = start + len(expected)
        if classification == "formatting_syntax":
            decorated = candidate["marker_open"] + expected + candidate["marker_close"]
            if decorated and decorated in paragraph["text"]:
                return False, f"Formatting delimiters remain visible in {doc['role']} target paragraph."
        if not _format_matches(
            paragraph["char_formats"], start, end, candidate["expected_format"]
        ):
            return False, f"Native Word run properties differ from expectation in {doc['role']} output."
        candidate.setdefault("observed_outputs", []).append({
            "document": doc["path"],
            "document_role": doc["role"],
            "part": paragraph["part"],
            "paragraph_anchor": paragraph["paragraph_anchor"],
            "observed_visible_text": expected,
            "observed_format": _format_segments(paragraph["char_formats"], start, end),
        })
    return True, "Expected visible text and native Word formatting verified in the bound target paragraph."


def _verify_plan_find_candidate(
    candidate: dict[str, Any],
    doc_meta: list[dict[str, Any]],
    paragraphs_by_path: dict[str, list[dict[str, Any]]],
) -> tuple[bool, str]:
    """A Plan find operand is old source text, not a final-output presence requirement."""
    docs = _candidate_output_documents(candidate, doc_meta)
    if not docs:
        return False, "Plan find target output_file is absent from the audited DOCX set."
    target = candidate.get("target_identity") or {}
    target_paragraph_index = target.get("paragraph_index")
    if not target.get("paragraph_anchor") and not target_paragraph_index:
        return False, "Plan find target identity has no paragraph anchor/index; exact paragraph binding is required."
    for doc in docs:
        paragraphs = [
            paragraph for paragraph in paragraphs_by_path[doc["path"]]
            if (not target.get("part") or paragraph["part"] == target.get("part"))
            and (
                not target.get("paragraph_anchor")
                or paragraph["paragraph_anchor"] == target.get("paragraph_anchor")
            )
            and (
                not target_paragraph_index
                or paragraph["paragraph_index"] == target_paragraph_index
            )
        ]
        if not paragraphs:
            return False, (
                f"Plan find target paragraph is absent from {doc['role']} "
                f"{Path(doc['path']).name}."
            )
        if candidate.get("classification") == "formatting_syntax":
            token = str(candidate.get("exact_token") or "")
            if token and any(token in paragraph["text"] for paragraph in paragraphs):
                return False, (
                    f"Unconverted Plan find formatting syntax remains visible in "
                    f"{doc['role']} target paragraph."
                )
    return True, "Old Plan find text is not required in final output; no unconverted formatting marker remains."


def _resolve_instruction_target(
    candidate: Mapping[str, Any],
    doc_meta: list[dict[str, Any]],
    paragraphs_by_path: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, Any] | None, str]:
    target_ref = candidate.get("target_ref")
    if not isinstance(target_ref, Mapping):
        return None, "Formatting-syntax instruction candidates require an explicit target_ref."
    revision_item_id = target_ref.get("revision_item_id")
    target_index = target_ref.get("target_index")
    if isinstance(revision_item_id, str) and revision_item_id and isinstance(target_index, int) and not isinstance(target_index, bool):
        options = [
            item for item in candidate.get("target_ref_options", [])
            if item.get("revision_item_id") == revision_item_id
            and item.get("target_index") == target_index
        ]
        if len(options) != 1 or not options[0].get("output_file"):
            return None, "target_ref revision_item_id/target_index does not resolve to one exact Plan output target."
        return dict(options[0]), ""

    document = target_ref.get("document")
    part = target_ref.get("part")
    anchor = target_ref.get("paragraph_anchor")
    if not all(isinstance(value, str) and value.strip() for value in (document, part, anchor)):
        return None, "target_ref must use revision_item_id + target_index or document + part + paragraph_anchor."
    requested_document = str(document).strip()
    matching_docs = []
    for doc in doc_meta:
        role = str(doc.get("role") or "")
        path = str(doc.get("path") or "")
        same_document = (
            requested_document == role
            or requested_document == path
            or requested_document == Path(path).stem
            or _document_group(requested_document) == _document_group(role)
        )
        if not same_document:
            continue
        if any(
            row["part"] == part and row["paragraph_anchor"] == anchor
            for row in paragraphs_by_path.get(path, [])
        ):
            matching_docs.append(doc)
    if not matching_docs:
        return None, "target_ref document/part/paragraph_anchor does not resolve in the audited DOCX set."
    chosen = matching_docs[0]
    return {
        "document": requested_document,
        "part": part,
        "paragraph_anchor": anchor,
        "output_file": chosen["path"],
    }, ""


def _evaluate_candidate(
    candidate: dict[str, Any],
    doc_meta: list[dict[str, Any]],
    paragraphs_by_path: dict[str, list[dict[str, Any]]],
    candidates_by_id: dict[str, dict[str, Any]],
) -> None:
    classification = candidate.get("classification")
    scope = candidate.get("scope")

    if classification == "instruction_only":
        if scope != "instruction":
            candidate["result"] = "unresolved"
            candidate["result_reason"] = "instruction_only is permitted only for scope=instruction."
            return
        confirmation = candidate.get("confirmation")
        if (
            not isinstance(confirmation, Mapping)
            or confirmation.get("confirmed") is not True
            or not isinstance(confirmation.get("by"), str)
            or not confirmation.get("by", "").strip()
            or not isinstance(confirmation.get("note"), str)
            or not confirmation.get("note", "").strip()
        ):
            candidate["result"] = "unresolved"
            candidate["result_reason"] = "instruction_only requires explicit confirmation (confirmed, by, and note)."
            return
        candidate["result"] = "passed"
        candidate["result_reason"] = "Explicitly confirmed instruction-only formatting; it is not written to the delivered DOCX."
        return

    if classification not in {"literal", "formatting_syntax"}:
        candidate["result"] = "unresolved"
        candidate["result_reason"] = "Classification must be literal, formatting_syntax, or instruction_only for instruction scope."
        return

    expected_text = candidate.get("expected_visible_text")
    expected_format = candidate.get("expected_format")
    if scope != "plan_find" and (
        not isinstance(expected_text, str)
        or not isinstance(expected_format, (Mapping, list))
    ):
        candidate["result"] = "unresolved"
        candidate["result_reason"] = "expected_visible_text and expected_format are required."
        return
    if scope == "plan_find" and expected_format is not None and not isinstance(expected_format, (Mapping, list)):
        candidate["result"] = "unresolved"
        candidate["result_reason"] = "expected_format must be an object when supplied."
        return
    if expected_format is not None:
        try:
            _normalize_expected_format_spec(expected_format)
        except MarkupAuditError as exc:
            candidate["result"] = "unresolved"
            candidate["result_reason"] = str(exc)
            return

    if classification == "literal" and expected_text is not None and expected_text != candidate["exact_token"]:
        candidate["result"] = "unresolved"
        candidate["result_reason"] = "Literal classification must preserve the exact token as visible text."
        return
    if classification == "formatting_syntax" and scope != "plan_find" and not expected_text:
        candidate["result"] = "unresolved"
        candidate["result_reason"] = "Formatting syntax requires a non-empty expected visible text span."
        return

    if scope == "docx":
        if classification == "formatting_syntax":
            candidate["result"] = "failed"
            candidate["result_reason"] = "Formatting-control delimiters remain in delivered visible DOCX text."
            return
        path = str(candidate.get("document") or "")
        paragraph = next(
            (
                item for item in paragraphs_by_path.get(path, [])
                if item["part"] == candidate["part"]
                and item["paragraph_anchor"] == candidate["paragraph_anchor"]
            ),
            None,
        )
        span = candidate.get("span") or {}
        if paragraph is None or not _format_matches(
            paragraph["char_formats"], int(span.get("start", -1)),
            int(span.get("end", -1)), expected_format or {},
        ):
            candidate["result"] = "failed"
            candidate["result_reason"] = "Literal token is not preserved with the expected native Word run properties."
            return
        candidate["result"] = "passed"
        candidate["result_reason"] = "Literal token is present; direct Word run properties match the expectation."
        return

    if scope == "plan_find":
        passed, reason = _verify_plan_find_candidate(candidate, doc_meta, paragraphs_by_path)
        candidate["result"] = "passed" if passed else "failed"
        candidate["result_reason"] = reason
        return

    if scope == "plan_replace":
        candidate["observed_outputs"] = []
        if classification == "literal":
            candidate["format_span"] = dict(candidate["span"])
        passed, reason = _verify_replacement_candidate(candidate, doc_meta, paragraphs_by_path)
        candidate["result"] = "passed" if passed else "failed"
        candidate["result_reason"] = reason
        return

    if scope == "instruction":
        if classification == "formatting_syntax":
            target, reason = _resolve_instruction_target(candidate, doc_meta, paragraphs_by_path)
            if target is None:
                candidate["result"] = "failed"
                candidate["result_reason"] = reason
                return
            projected = dict(candidate)
            projected["scope"] = "plan_replace"
            projected["target_identity"] = target
            projected["observed_outputs"] = []
            passed, reason = _verify_replacement_candidate(projected, doc_meta, paragraphs_by_path)
            candidate["observed_outputs"] = projected.get("observed_outputs", [])
            candidate["result"] = "passed" if passed else "failed"
            candidate["result_reason"] = reason
            return

        # A literal instruction may be informational and absent from the document.
        # When a target_ref is supplied, however, literal retention is checked there.
        if candidate.get("target_ref") is not None:
            target, reason = _resolve_instruction_target(candidate, doc_meta, paragraphs_by_path)
            if target is None:
                candidate["result"] = "failed"
                candidate["result_reason"] = reason
                return
            projected = dict(candidate)
            projected["scope"] = "plan_replace"
            projected["target_identity"] = target
            projected["observed_outputs"] = []
            passed, reason = _verify_replacement_candidate(projected, doc_meta, paragraphs_by_path)
            candidate["observed_outputs"] = projected.get("observed_outputs", [])
            candidate["result"] = "passed" if passed else "failed"
            candidate["result_reason"] = reason
            return
        candidate["result"] = "passed"
        candidate["result_reason"] = "Instruction text explicitly classified as literal; no document target was bound."
        return

    candidate["result"] = "unresolved"
    candidate["result_reason"] = f"Unsupported markup candidate scope: {scope!r}."


def finalize_markup_audit(
    candidates: str | Path | Mapping[str, Any],
    instructions: str | Path,
    plan: str | Path,
) -> dict[str, Any]:
    """Re-scan current inputs and verify the Agent's classifications against actual DOCX XML."""
    candidate_path: Path | None = None
    if isinstance(candidates, Mapping):
        supplied = dict(candidates)
    else:
        candidate_path = Path(candidates).expanduser().resolve()
        try:
            supplied = json.loads(candidate_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MarkupAuditError(f"Cannot parse candidate manifest {candidate_path}: {exc}") from exc
    if not isinstance(supplied, dict) or not isinstance(supplied.get("candidates"), list):
        raise MarkupAuditError("Candidate manifest must be an object with a candidates array.")
    if not isinstance(supplied.get("documents"), list):
        raise MarkupAuditError("Candidate manifest must include the complete documents array.")

    doc_specs = []
    for item in supplied["documents"]:
        if not isinstance(item, Mapping) or not item.get("path") or not item.get("role"):
            raise MarkupAuditError("Candidate manifest contains a malformed document binding.")
        doc_specs.append({"path": str(item["path"]), "role": str(item["role"])})
    fresh, paragraphs_by_path = _inventory(instructions, plan, doc_specs)

    audit_errors: list[str] = []
    for field in ("source_instruction_sha256", "plan_sha256"):
        if supplied.get(field) != fresh.get(field):
            audit_errors.append(f"{field} changed after pre-scan.")
    old_docs = {
        str(Path(item["path"]).expanduser().resolve()): item
        for item in supplied["documents"] if isinstance(item, Mapping) and item.get("path")
    }
    for item in fresh["documents"]:
        previous = old_docs.get(item["path"])
        if previous is None:
            audit_errors.append(f"Document was not present in the pre-scan manifest: {item['path']}")
        elif previous.get("sha256") != item["sha256"]:
            audit_errors.append(f"Delivered DOCX changed after pre-scan: {item['path']}")
        elif str(previous.get("role", "")).lower() != item["role"]:
            audit_errors.append(f"Document role changed after pre-scan: {item['path']}")
    if len(old_docs) != len(fresh["documents"]):
        audit_errors.append("The delivered DOCX set changed after pre-scan.")

    supplied_by_id = {
        item.get("candidate_id"): item
        for item in supplied["candidates"] if isinstance(item, Mapping)
    }
    fresh_ids = {item["candidate_id"] for item in fresh["candidates"]}
    supplied_ids = set(supplied_by_id)
    if fresh_ids != supplied_ids:
        audit_errors.append(
            "Candidate set changed after pre-scan "
            f"(missing={len(fresh_ids - supplied_ids)}, extra={len(supplied_ids - fresh_ids)})."
        )

    candidates_out: list[dict[str, Any]] = []
    for current in fresh["candidates"]:
        annotation = supplied_by_id.get(current["candidate_id"], {})
        current["classification"] = annotation.get("classification", "unresolved")
        current["expected_visible_text"] = annotation.get("expected_visible_text")
        current["expected_format"] = annotation.get("expected_format")
        for field in ("target_ref", "confirmation"):
            if field in annotation:
                current[field] = annotation[field]
        # context_before/context_after at the candidate's top level are source
        # excerpts for review, not document locators. Only an explicit locator
        # object may constrain matching inside the bound delivery paragraph.
        if "locator" in annotation:
            current["locator"] = annotation["locator"]
        current["result"] = "unresolved"
        current["result_reason"] = "Awaiting explicit semantic classification."
        candidates_out.append(current)

    candidates_by_id = {item["candidate_id"]: item for item in candidates_out}
    # Evaluate output mappings before instruction candidates that depend on them.
    evaluation_order = sorted(
        candidates_out,
        key=lambda item: (
            0 if item["scope"] == "plan_replace" else
            1 if item["scope"] == "docx" else
            2 if item["scope"] == "plan_find" else 3,
            item["candidate_id"],
        ),
    )
    for candidate in evaluation_order:
        _evaluate_candidate(candidate, fresh["documents"], paragraphs_by_path, candidates_by_id)

    passed = sum(item["result"] == "passed" for item in candidates_out)
    failed = sum(item["result"] == "failed" for item in candidates_out) + len(audit_errors)
    unresolved = sum(item["result"] == "unresolved" for item in candidates_out)
    total = len(candidates_out) + len(audit_errors)
    return {
        "schema_version": "1.0",
        "candidate_manifest_file": str(candidate_path) if candidate_path else None,
        "candidate_manifest_sha256": sha256_file(candidate_path) if candidate_path and candidate_path.is_file() else None,
        "generated_at_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "source_instruction_file": fresh["source_instruction_file"],
        "source_instruction_sha256": supplied.get("source_instruction_sha256"),
        "plan_file": fresh["plan_file"],
        "plan_sha256": supplied.get("plan_sha256"),
        "documents": [
            {
                "path": item["path"],
                "role": item["role"],
                "sha256": old_docs.get(item["path"], {}).get("sha256"),
                "parts_scanned": item["parts_scanned"],
                "paragraphs_scanned": item["paragraphs_scanned"],
            }
            for item in fresh["documents"]
        ],
        "candidates": candidates_out,
        "audit_errors": audit_errors,
        "total": total,
        "passed": passed,
        "failed": failed,
        "unresolved": unresolved,
        "gate_passed": failed == 0 and unresolved == 0 and not audit_errors,
    }


def write_json_report(path: str | Path, value: Mapping[str, Any]) -> None:
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    fd, temporary_name = tempfile.mkstemp(prefix="." + destination.name + ".", dir=str(destination.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(data)
        Path(temporary_name).replace(destination)
    except Exception:
        try:
            Path(temporary_name).unlink(missing_ok=True)
        except OSError:
            pass
        raise
