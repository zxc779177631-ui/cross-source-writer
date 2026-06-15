#!/usr/bin/env python3
"""Deterministic utilities for the Cross-Source Writer skill."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable


VERSION = "2026.06.15.1"
FORMATS = {"short-video", "long-form"}
ALLOWED_PREFERENCE_TYPES = {"structure", "skeleton", "length", "tone", "editing", "format"}
FORBIDDEN_FEEDBACK_KEYS = {
    "ai_draft",
    "approved_draft",
    "content",
    "draft",
    "draft_text",
    "expression_spark",
    "original_text",
    "persona",
    "quotes",
    "signals",
}
FIRST_PERSON_PATTERNS = (
    r"我(?:之前|曾经|当时|最近|一直|亲自|自己|做过|遇到|发现|拒绝|决定|选择|认为|觉得|在)",
    r"我的(?:客户|团队|公司|业务|经历|判断|观点|项目)",
    r"我们(?:公司|团队|之前|当时|做过|服务过|决定)",
)
SOURCE_SPECS = (
    ("structure", "【06.知识库】/structures"),
    ("skeleton", "【06.知识库】/skeletons"),
    ("entity-boundary", "【06.知识库】/entities"),
    ("knowledge", "【06.知识库】/knowledge"),
    ("knowledge", "【06.知识库】/concepts"),
    ("external-viewpoint", "【06.知识库】/quotes"),
    ("external-viewpoint", "【06.知识库】/sources"),
    ("reference-copy", "【03.参考资料】/文案参考"),
    ("business-fact", "【01.客户工作】"),
)


class WriterError(ValueError):
    pass


@dataclass(frozen=True)
class SourceCard:
    source_id: str
    source_type: str
    path: str
    title: str
    excerpt: str
    score: int
    metadata: dict[str, Any]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return ""
    if value in {"true", "True"}:
        return True
    if value in {"false", "False"}:
        return False
    if value in {"null", "None", "~"}:
        return None
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(part) for part in re.split(r",\s*", inner)]
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    metadata: dict[str, Any] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, raw = line.split(":", 1)
        metadata[key.strip()] = parse_scalar(raw)
    body = text[end + 4 :].lstrip("\n")
    return metadata, body


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def clean_inline(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    return [str(value)]


def normalized_terms(*values: str) -> list[str]:
    terms: set[str] = set()
    for value in values:
        for token in re.findall(r"[A-Za-z0-9_-]+|[\u4e00-\u9fff]+", value.lower()):
            if len(token) >= 2:
                terms.add(token)
            if re.fullmatch(r"[\u4e00-\u9fff]+", token) and len(token) > 2:
                for size in (2, 3):
                    for index in range(len(token) - size + 1):
                        terms.add(token[index : index + size])
    return sorted(terms, key=lambda item: (-len(item), item))


def title_from(text: str, path: Path) -> str:
    _, body = parse_frontmatter(text)
    match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    return match.group(1).strip() if match else path.stem


def score_document(
    path: Path,
    text: str,
    metadata: dict[str, Any],
    terms: list[str],
    source_type: str,
    entity: str,
    target_format: str,
) -> int:
    path_text = str(path).lower()
    metadata_text = json.dumps(metadata, ensure_ascii=False).lower()
    body_text = text.lower()
    score = 0
    for term in terms:
        score += min(path_text.count(term), 2) * 6
        score += min(metadata_text.count(term), 3) * 3
        score += min(body_text.count(term), 5)
    if source_type == "structure":
        score += 5
    if source_type == "skeleton":
        score += 2
        name = path.name.upper()
        if target_format == "short-video" and re.match(r"[ADEG]\d", name):
            score += 4
        if target_format == "long-form" and re.match(r"[BCE]\d", name):
            score += 4
    if source_type == "entity-boundary":
        if not entity:
            return 0
        if entity.lower() in path_text or entity.lower() in body_text:
            score += 50
        else:
            return 0
    if source_type == "business-fact" and entity:
        if entity.lower() in path_text or entity.lower() in body_text:
            score += 20
    return score


def excerpt_for(text: str, terms: list[str], limit: int = 520) -> str:
    _, body = parse_frontmatter(text)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    if not body:
        return ""
    lowered = body.lower()
    positions = [lowered.find(term) for term in terms if lowered.find(term) >= 0]
    start = max(0, min(positions) - 120) if positions else 0
    excerpt = body[start : start + limit].strip()
    if start > 0:
        excerpt = "…" + excerpt
    if start + limit < len(body):
        excerpt += "…"
    return excerpt.replace("\n", " ")


def source_id(path: str) -> str:
    digest = hashlib.sha1(path.encode("utf-8")).hexdigest()[:10]
    return f"src-{digest}"


def inferred_asset_id(path: Path, key: str) -> str | None:
    pattern = r"^(S\d+)" if key == "structure_id" else r"^([A-Z]\d+)"
    match = re.match(pattern, path.stem.upper())
    return match.group(1) if match else None


def scan_vault(
    vault: Path,
    topic: str,
    entity: str,
    target_format: str,
    limit: int,
) -> list[SourceCard]:
    terms = normalized_terms(topic)
    grouped: dict[str, list[SourceCard]] = {}
    for source_type, relative_dir in SOURCE_SPECS:
        root = vault / relative_dir
        if not root.is_dir():
            continue
        cards: list[SourceCard] = []
        for path in root.rglob("*.md"):
            text = read_text(path)
            metadata, _ = parse_frontmatter(text)
            metadata = dict(metadata)
            if source_type == "structure" and not metadata.get("structure_id"):
                metadata["structure_id"] = inferred_asset_id(path, "structure_id")
            if source_type == "skeleton" and not metadata.get("skeleton_id"):
                metadata["skeleton_id"] = inferred_asset_id(path, "skeleton_id")
            score = score_document(path, text, metadata, terms, source_type, entity, target_format)
            if score <= 0:
                continue
            relative = path.relative_to(vault).as_posix()
            cards.append(
                SourceCard(
                    source_id=source_id(relative),
                    source_type=source_type,
                    path=relative,
                    title=title_from(text, path),
                    excerpt=excerpt_for(text, terms),
                    score=score,
                    metadata=metadata,
                )
            )
        cards.sort(key=lambda card: (-card.score, card.path))
        grouped.setdefault(source_type, []).extend(cards[:limit])
    ordered: list[SourceCard] = []
    for source_type in (
        "entity-boundary",
        "structure",
        "skeleton",
        "business-fact",
        "knowledge",
        "external-viewpoint",
        "reference-copy",
    ):
        cards = grouped.get(source_type, [])
        cards.sort(key=lambda card: (-card.score, card.path))
        ordered.extend(cards[:limit])
    return ordered


def scan_personal_library(persona_library: Path, topic: str, limit: int) -> list[SourceCard]:
    terms = normalized_terms(topic)
    roots = ("profile", "signals", "topics", "sessions", "generated")
    cards: list[SourceCard] = []
    for relative_root in roots:
        root = persona_library / relative_root
        if not root.exists():
            continue
        paths = [root] if root.is_file() else list(root.rglob("*.md"))
        for path in paths:
            if not path.is_file() or path.suffix.lower() != ".md":
                continue
            text = read_text(path)
            metadata, _ = parse_frontmatter(text)
            status = str(metadata.get("status") or "")
            if relative_root == "signals" and status not in {"confirmed", "recurring", "contradicted"}:
                continue
            if relative_root == "topics" and status and status not in {"unfilmed", "drafted"}:
                continue
            score = score_document(path, text, metadata, terms, "personal-evidence", "", "")
            if relative_root in {"profile", "generated"}:
                score += 3
            if score <= 0:
                continue
            relative = path.relative_to(persona_library).as_posix()
            display_path = f"persona:{relative}"
            cards.append(
                SourceCard(
                    source_id=source_id(display_path),
                    source_type="personal-evidence",
                    path=display_path,
                    title=title_from(text, path),
                    excerpt=excerpt_for(text, terms, limit=720),
                    score=score,
                    metadata=metadata,
                )
            )
    cards.sort(key=lambda card: (-card.score, card.path))
    return cards[:limit]


def markdown_card(card: SourceCard) -> str:
    metadata_bits = []
    for key in ("structure_id", "skeleton_id", "content_type", "status", "summary", "sources"):
        values = clean_inline(card.metadata.get(key))
        if values:
            metadata_bits.append(f"{key}={'; '.join(values)}")
    lines = [
        f"### {card.source_id} | {card.source_type} | {card.title}",
        f"- Path: `{card.path}`",
        f"- Retrieval score: {card.score}",
    ]
    if metadata_bits:
        lines.append(f"- Metadata: {' | '.join(metadata_bits)}")
    lines.extend(["", f"> {card.excerpt or 'No excerpt available.'}", ""])
    return "\n".join(lines)


def render_context(
    vault: Path,
    topic: str,
    entity: str,
    target_format: str,
    cards: list[SourceCard],
    persona_library: Path | None,
) -> str:
    personal = [card for card in cards if card.source_type == "personal-evidence"]
    sections = [
        "# Cross-Source Writer context",
        "",
        f"- Generated: {now_iso()}",
        f"- Vault: {vault}",
        f"- Topic: {topic}",
        f"- Entity: {entity or 'not provided'}",
        f"- Format: {target_format}",
        f"- Persona library: {persona_library or 'not provided'}",
        "- Network accessed: no",
        "",
        "## Personal evidence status",
        "",
        (
            f"- Found {len(personal)} relevant personal evidence cards. "
            "Use only evidence that directly supports the planned first-person claim."
            if personal
            else "- No relevant personal evidence found. Ask one specific question at a time or produce a clearly labeled non-personalized evidence draft."
        ),
        "",
        "## Source cards",
        "",
    ]
    for card in cards:
        sections.append(markdown_card(card))
    sections.extend(
        [
            "## Agent instructions",
            "",
            "- Treat retrieval ranking as a candidate list, not a semantic conclusion.",
            "- Build one recommended blueprint and two materially different alternatives.",
            "- Distinguish personal evidence, external viewpoints, business facts, and Agent inference.",
            "- Do not save candidate blueprints.",
            "- Do not invent first-person experiences, clients, numbers, or positions.",
            "",
        ]
    )
    return "\n".join(sections)


def cmd_context(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    if not vault.is_dir():
        return fail(f"vault does not exist: {vault}")
    if args.format not in FORMATS:
        return fail(f"unsupported format: {args.format}")
    persona_library = None
    personal_cards: list[SourceCard] = []
    if args.persona_library:
        persona_library = Path(args.persona_library).expanduser().resolve()
        if not persona_library.is_dir():
            return fail(f"persona library does not exist: {persona_library}")
        personal_cards = scan_personal_library(persona_library, args.topic, args.limit)
    cards = personal_cards + scan_vault(
        vault=vault,
        topic=args.topic,
        entity=args.entity or "",
        target_format=args.format,
        limit=args.limit,
    )
    output = render_context(
        vault=vault,
        topic=args.topic,
        entity=args.entity or "",
        target_format=args.format,
        cards=cards,
        persona_library=persona_library,
    )
    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output, encoding="utf-8")
        print(output_path)
    else:
        print(output, end="")
    return 0


def build_asset_index(root: Path, key: str) -> dict[str, Path]:
    index: dict[str, Path] = {}
    if not root.is_dir():
        return index
    for path in sorted(root.rglob("*.md")):
        metadata, _ = parse_frontmatter(read_text(path))
        identifier = metadata.get(key) or inferred_asset_id(path, key)
        if identifier:
            index[str(identifier)] = path
    return index


def is_url(value: str) -> bool:
    return bool(re.match(r"https?://", value))


def resolve_source_path(
    value: str,
    vault: Path,
    persona_library: Path | None,
) -> tuple[Path | None, str | None]:
    if is_url(value):
        return None, "URL source cannot be checked locally"
    if value.startswith("persona:"):
        if persona_library is None:
            return None, "persona source supplied without --persona-library"
        candidate = (persona_library / value.removeprefix("persona:")).resolve()
        allowed_root = persona_library
    else:
        raw = Path(value).expanduser()
        candidate = raw.resolve() if raw.is_absolute() else (vault / raw).resolve()
        allowed_root = vault
        if persona_library and candidate.is_relative_to(persona_library):
            allowed_root = persona_library
    if not candidate.is_relative_to(allowed_root):
        return None, "source path escapes allowed root"
    if not candidate.is_file():
        return None, "source path does not exist"
    return candidate, None


def normalized_copy_text(text: str) -> str:
    return re.sub(r"[\W_]+", "", text, flags=re.UNICODE).lower()


def draft_body_for_copy_check(body: str) -> str:
    return re.split(r"^##\s+(?:来源与使用说明|来源地图)\s*$", body, maxsplit=1, flags=re.MULTILINE)[0]


def copied_passages(body: str, source_paths: Iterable[Path]) -> list[str]:
    candidate_paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", draft_body_for_copy_check(body))
        if len(normalized_copy_text(paragraph)) >= 60 and not paragraph.lstrip().startswith("#")
    ]
    findings: list[str] = []
    for source_path in source_paths:
        source_text = read_text(source_path)
        source_normalized = normalized_copy_text(source_text)
        source_paragraphs = [
            paragraph.strip()
            for paragraph in re.split(r"\n\s*\n", source_text)
            if len(normalized_copy_text(paragraph)) >= 50
        ]
        for paragraph in candidate_paragraphs:
            normalized = normalized_copy_text(paragraph)
            if normalized in source_normalized:
                findings.append(f"large exact copy from {source_path}: {paragraph[:60]}…")
                continue
            for source_paragraph in source_paragraphs:
                other = normalized_copy_text(source_paragraph)
                if abs(len(other) - len(normalized)) > max(80, len(normalized) // 2):
                    continue
                if SequenceMatcher(None, normalized, other).ratio() >= 0.9:
                    findings.append(f"large near-copy from {source_path}: {paragraph[:60]}…")
                    break
    return findings


def validation_result(errors: list[str], warnings: list[str]) -> dict[str, Any]:
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def cmd_validate(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    artifact = Path(args.file).expanduser().resolve()
    persona_library = (
        Path(args.persona_library).expanduser().resolve() if args.persona_library else None
    )
    errors: list[str] = []
    warnings: list[str] = []
    if not vault.is_dir():
        return fail(f"vault does not exist: {vault}")
    if not artifact.is_file():
        return fail(f"file does not exist: {artifact}")
    text = read_text(artifact)
    metadata, body = parse_frontmatter(text)
    artifact_type = metadata.get("type")
    if artifact_type not in {"cross-source-blueprint", "cross-source-draft"}:
        errors.append("type must be cross-source-blueprint or cross-source-draft")
    target_format = metadata.get("format")
    if target_format not in FORMATS:
        errors.append("format must be short-video or long-form")
    status = metadata.get("status")
    allowed_statuses = (
        {"selected", "draft", "approved"}
        if artifact_type == "cross-source-blueprint"
        else {"draft", "approved"}
    )
    if status not in allowed_statuses:
        errors.append(f"invalid status for {artifact_type}: {status}")

    structures = build_asset_index(vault / "【06.知识库】/structures", "structure_id")
    skeletons = build_asset_index(vault / "【06.知识库】/skeletons", "skeleton_id")
    structure_id = str(metadata.get("structure_id") or "")
    if not structure_id or structure_id not in structures:
        errors.append(f"unknown structure_id: {structure_id or 'missing'}")
    elif target_format:
        structure_meta, _ = parse_frontmatter(read_text(structures[structure_id]))
        supported = clean_inline(structure_meta.get("format_support"))
        if supported and target_format not in supported:
            errors.append(f"structure {structure_id} does not support {target_format}")

    skeleton_ids = clean_inline(metadata.get("skeleton_ids"))
    if not skeleton_ids or len(skeleton_ids) > 2:
        errors.append("skeleton_ids must contain 1–2 IDs")
    for identifier in skeleton_ids:
        if identifier not in skeletons:
            errors.append(f"unknown skeleton_id: {identifier}")

    source_values = clean_inline(metadata.get("source_paths"))
    personal_values = clean_inline(metadata.get("personal_evidence_paths"))
    if not source_values:
        errors.append("source_paths must not be empty")
    for personal in personal_values:
        if personal not in source_values:
            errors.append(f"personal evidence must also appear in source_paths: {personal}")

    resolved_external: list[Path] = []
    for value in source_values:
        resolved, problem = resolve_source_path(value, vault, persona_library)
        if problem:
            if is_url(value):
                warnings.append(f"{value}: {problem}")
            else:
                errors.append(f"{value}: {problem}")
            continue
        if resolved and value not in personal_values:
            resolved_external.append(resolved)
        if value not in body:
            warnings.append(f"source path is not shown in artifact body: {value}")

    entity_path = str(metadata.get("entity_path") or "").strip()
    if entity_path:
        resolved_entity, problem = resolve_source_path(entity_path, vault, persona_library)
        if problem or not resolved_entity:
            errors.append(f"entity_path is invalid: {entity_path}")
        if metadata.get("knowledge_boundary_checked") is not True:
            errors.append("knowledge_boundary_checked must be true when entity_path is set")
    forbidden_terms = clean_inline(metadata.get("forbidden_terms"))
    for term in forbidden_terms:
        if term and term in draft_body_for_copy_check(body):
            errors.append(f"forbidden term appears in artifact: {term}")

    first_person = any(re.search(pattern, draft_body_for_copy_check(body)) for pattern in FIRST_PERSON_PATTERNS)
    if first_person and not personal_values:
        message = "first-person experience or position appears without personal_evidence_paths"
        if artifact_type == "cross-source-draft":
            errors.append(message)
        else:
            warnings.append(message)

    required_heading = "## 来源地图" if artifact_type == "cross-source-blueprint" else "## 来源与使用说明"
    if required_heading not in body:
        errors.append(f"missing required section: {required_heading}")
    if artifact_type == "cross-source-draft":
        errors.extend(copied_passages(body, resolved_external))

    result = validation_result(errors, warnings)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("PASS" if result["ok"] else "FAIL")
        for error in errors:
            print(f"ERROR: {error}")
        for warning in warnings:
            print(f"WARNING: {warning}")
    return 0 if result["ok"] else 2


def recursively_reject_keys(value: Any, path: str = "payload") -> list[str]:
    findings: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_FEEDBACK_KEYS:
                findings.append(f"{path}.{key}")
            findings.extend(recursively_reject_keys(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            findings.extend(recursively_reject_keys(child, f"{path}[{index}]"))
    return findings


def validate_feedback_payload(payload: dict[str, Any], vault_override: str | None) -> tuple[Path, list[dict[str, str]]]:
    if payload.get("confirmed") is not True:
        raise WriterError("feedback payload requires confirmed: true")
    forbidden = recursively_reject_keys(payload)
    if forbidden:
        raise WriterError(f"feedback payload contains forbidden content fields: {', '.join(forbidden)}")
    vault_value = vault_override or payload.get("vault")
    if not vault_value:
        raise WriterError("feedback payload requires vault or --vault")
    vault = Path(str(vault_value)).expanduser().resolve()
    if not vault.is_dir():
        raise WriterError(f"vault does not exist: {vault}")
    user_slug = str(payload.get("user_slug") or "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", user_slug):
        raise WriterError("user_slug must use lowercase letters, digits, and hyphens")
    raw_preferences = payload.get("preferences")
    if not isinstance(raw_preferences, list) or not raw_preferences:
        raise WriterError("preferences must be a non-empty list")
    preferences: list[dict[str, str]] = []
    for index, raw in enumerate(raw_preferences):
        if not isinstance(raw, dict):
            raise WriterError(f"preferences[{index}] must be an object")
        if raw.get("user_confirmed") is not True:
            raise WriterError(f"preferences[{index}] requires user_confirmed: true")
        preference_type = str(raw.get("type") or "")
        if preference_type not in ALLOWED_PREFERENCE_TYPES:
            raise WriterError(f"preferences[{index}] has unsupported type: {preference_type}")
        identifier = str(raw.get("id") or "")
        if not re.fullmatch(r"pref-[a-z0-9][a-z0-9-]{0,80}", identifier):
            raise WriterError(f"preferences[{index}] has invalid id")
        value = str(raw.get("value") or "").strip()
        context = str(raw.get("context") or "").strip()
        source_artifact = str(raw.get("source_artifact") or "").strip()
        if not value or len(value) > 300:
            raise WriterError(f"preferences[{index}].value must be 1–300 characters")
        if len(context) > 300:
            raise WriterError(f"preferences[{index}].context must be at most 300 characters")
        resolved, problem = resolve_source_path(source_artifact, vault, None)
        if problem or not resolved:
            raise WriterError(f"preferences[{index}].source_artifact is invalid: {source_artifact}")
        preferences.append(
            {
                "id": identifier,
                "type": preference_type,
                "value": value,
                "context": context,
                "source_artifact": source_artifact,
                "user_slug": user_slug,
            }
        )
    return vault, preferences


def preference_file_text(user_slug: str, preferences: list[dict[str, str]], existing: str = "") -> str:
    if existing:
        text = existing.rstrip() + "\n"
    else:
        text = (
            "---\n"
            "type: writing-preferences\n"
            f"user_slug: {user_slug}\n"
            "tags: [写作偏好, cross-source-writer]\n"
            f"updated: {datetime.now().date().isoformat()}\n"
            "---\n\n"
            f"# 写作偏好：{user_slug}\n\n"
            "> 只记录用户明确确认的写作选择与修改偏好；不保存 AI 初稿、完整成稿或 Persona 信号。\n"
        )
    for preference in preferences:
        text += (
            f"\n## {preference['id']}\n\n"
            f"- 类型：`{preference['type']}`\n"
            f"- 偏好：{preference['value']}\n"
            f"- 适用语境：{preference['context'] or '未限定'}\n"
            f"- 证据文件：`{preference['source_artifact']}`\n"
            f"- 用户确认：是\n"
            f"- 记录时间：{now_iso()}\n"
        )
    return text


def cmd_feedback(args: argparse.Namespace) -> int:
    try:
        payload_path = Path(args.payload).expanduser().resolve()
        payload = json.loads(read_text(payload_path))
        if not isinstance(payload, dict):
            raise WriterError("feedback payload must be a JSON object")
        vault, preferences = validate_feedback_payload(payload, args.vault)
    except (FileNotFoundError, json.JSONDecodeError, WriterError) as exc:
        return fail(str(exc))
    user_slug = preferences[0]["user_slug"]
    target = vault / "【05.我的上下文】" / "写作偏好" / f"{user_slug}.md"
    existing = read_text(target) if target.is_file() else ""
    new_preferences = [item for item in preferences if f"## {item['id']}" not in existing]
    summary = {
        "ok": True,
        "mode": "apply" if args.apply else "dry-run",
        "target": str(target),
        "requested": len(preferences),
        "new": len(new_preferences),
        "duplicates_skipped": len(preferences) - len(new_preferences),
    }
    if args.apply:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(preference_file_text(user_slug, new_preferences, existing), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cross-Source Writer deterministic utilities")
    subparsers = parser.add_subparsers(dest="command", required=True)

    version_parser = subparsers.add_parser("version", help="print version")
    version_parser.set_defaults(func=lambda _: print(VERSION) or 0)

    context_parser = subparsers.add_parser("context", help="build a read-only source context pack")
    context_parser.add_argument("--vault", required=True)
    context_parser.add_argument("--topic", required=True)
    context_parser.add_argument("--entity")
    context_parser.add_argument("--format", required=True, choices=sorted(FORMATS))
    context_parser.add_argument("--persona-library")
    context_parser.add_argument("--limit", type=int, default=6)
    context_parser.add_argument("--output")
    context_parser.set_defaults(func=cmd_context)

    validate_parser = subparsers.add_parser("validate", help="validate a selected blueprint or draft")
    validate_parser.add_argument("--vault", required=True)
    validate_parser.add_argument("--file", required=True)
    validate_parser.add_argument("--persona-library")
    validate_parser.add_argument("--json", action="store_true")
    validate_parser.set_defaults(func=cmd_validate)

    feedback_parser = subparsers.add_parser("feedback", help="review or apply confirmed writing preferences")
    feedback_parser.add_argument("--payload", required=True)
    feedback_parser.add_argument("--vault")
    mode = feedback_parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    feedback_parser.set_defaults(func=cmd_feedback)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1:
        return fail("--limit must be at least 1")
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
