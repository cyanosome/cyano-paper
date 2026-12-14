"""outline/ と manuscript/ の参照検証・ステータス同期・集計ロジック."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.engine.outline.outline_schema import (
    OutlineDocument,
    OutlineItem,
    OutlineStatus,
    parse_outline_markdown,
    render_outline_markdown,
)
from backend.mcp_hub.tools.bibtex_tool import parse_bib_entries

_ID_REF_COMMENT_RE = re.compile(r"<!--\s*(?:id|ref):\s*([A-Za-z0-9_.:-]+)\s*-->")
_DEF_LABEL_RE = re.compile(r"\{#((?:fig|tbl|eq|lst|sec):[A-Za-z0-9_.-]+)")


def _normalize_for_match(text: str) -> str:
    s = re.sub(r"\[@[^\]]+\]", "", text)
    s = re.sub(r"<!--.*?-->", "", s)
    s = re.sub(r"[`*_「」『』()（）、。，．\s]+", "", s)
    return s.lower()


def _collect_defined_labels(search_dirs: list[Path]) -> set[str]:
    labels: set[str] = set()
    for d in search_dirs:
        if not d.exists():
            continue
        for md in d.glob("*.md"):
            for m in _DEF_LABEL_RE.finditer(md.read_text(encoding="utf-8")):
                labels.add(m.group(1))
    return labels


def validate_outline_references(
    outline_dir: Path,
    bib_path: Path,
    manuscript_dir: Path | None = None,
) -> dict[str, Any]:
    """outline/ 内の引用キー (@citekey) と相互参照 (@fig:, @tbl:) の実在を検証する."""
    if not outline_dir.exists():
        raise FileNotFoundError(f"outline ディレクトリが見つかりません: {outline_dir}")

    bib_entries = parse_bib_entries(bib_path.read_text(encoding="utf-8")) if bib_path.exists() else {}
    search_dirs = [outline_dir] + ([manuscript_dir] if manuscript_dir and manuscript_dir.exists() else [])
    defined_labels = _collect_defined_labels(search_dirs)

    missing_cites: list[dict[str, Any]] = []
    missing_assets: list[dict[str, Any]] = []
    total_items = 0

    for md_file in sorted(outline_dir.glob("*.md")):
        doc = parse_outline_markdown(md_file.read_text(encoding="utf-8"), file_name=md_file.name)
        total_items += len(doc.items)
        for item in doc.items:
            for key in item.cite_keys:
                if key not in bib_entries:
                    missing_cites.append(
                        {"file": md_file.name, "item_id": item.id, "line": item.line_number, "key": key}
                    )
            for ref in item.asset_refs:
                if ref not in defined_labels:
                    missing_assets.append(
                        {"file": md_file.name, "item_id": item.id, "line": item.line_number, "ref": ref}
                    )

    return {
        "valid": len(missing_cites) == 0 and len(missing_assets) == 0,
        "total_items": total_items,
        "missing_cites": missing_cites,
        "missing_assets": missing_assets,
    }


def _extract_manuscript_refs_and_text(manuscript_file: Path) -> tuple[set[str], str]:
    if not manuscript_file.exists():
        return set(), ""
    text = manuscript_file.read_text(encoding="utf-8")
    explicit_ids = {m.group(1) for m in _ID_REF_COMMENT_RE.finditer(text)}
    return explicit_ids, _normalize_for_match(text)


def _infer_item_status(
    item: OutlineItem,
    explicit_ids: set[str],
    norm_manuscript: str,
    overrides: dict[str, tuple[OutlineStatus, str | None]] | None = None,
) -> tuple[OutlineStatus, str | None]:
    if overrides and item.id in overrides:
        return overrides[item.id]
    if item.id in explicit_ids:
        return ("covered", None)

    norm_item = _normalize_for_match(item.text)
    if not norm_item or not norm_manuscript:
        return (item.status if item.status != "pending" else "pending", item.omit_reason)

    # 項目文の主要部分一致、または引用キーの一致で簡易判定
    if len(norm_item) >= 8 and norm_item[:16] in norm_manuscript:
        return ("covered", None)

    # 引用キーがすべて本文に含まれていれば covered 候補
    if item.cite_keys and all(f"@{k}" in norm_manuscript or k.lower() in norm_manuscript for k in item.cite_keys):
        return ("covered", None)

    return (item.status, item.omit_reason)


def apply_sync_to_outline(
    outline_dir: Path,
    manuscript_dir: Path,
    *,
    strict_mode: bool = False,
    overrides_by_file: dict[str, dict[str, tuple[OutlineStatus, str | None]]] | None = None,
    write_back: bool = True,
) -> dict[str, Any]:
    """manuscript/ の内容を基準に outline/ 各ファイルのステータスを同期・可視化する."""
    if not outline_dir.exists():
        raise FileNotFoundError(f"outline ディレクトリが見つかりません: {outline_dir}")

    results: list[dict[str, Any]] = []
    counts: dict[str, int] = {"pending": 0, "covered": 0, "compressed": 0, "omitted": 0, "discovered": 0}

    for md_file in sorted(outline_dir.glob("*.md")):
        raw = md_file.read_text(encoding="utf-8")
        doc: OutlineDocument = parse_outline_markdown(raw, file_name=md_file.name)
        ms_file = manuscript_dir / md_file.name
        explicit_ids, norm_ms = _extract_manuscript_refs_and_text(ms_file)
        file_overrides = (overrides_by_file or {}).get(md_file.name)

        updated_items: list[OutlineItem] = []
        omitted_ids: list[str] = []
        for item in doc.items:
            new_status, new_reason = _infer_item_status(item, explicit_ids, norm_ms, file_overrides)
            if strict_mode and new_status == "pending":
                new_status = "omitted"
                new_reason = new_reason or "strict phase により未記載（紙面制約）"
            item_updated = item.model_copy(update={"status": new_status, "omit_reason": new_reason})
            updated_items.append(item_updated)
            counts[new_status] = counts.get(new_status, 0) + 1
            if new_status == "omitted":
                omitted_ids.append(item.id)

        new_doc = OutlineDocument(file_name=doc.file_name, items=updated_items, lines=doc.lines)
        if write_back:
            md_file.write_text(render_outline_markdown(new_doc), encoding="utf-8")

        results.append(
            {
                "file": md_file.name,
                "total": len(updated_items),
                "omitted_ids": omitted_ids,
            }
        )

    return {"files": results, "counts": counts}


def summarize_outline_status(outline_dir: Path) -> dict[str, Any]:
    """outline/ 全体の優先度別・ステータス別サマリーを集計する."""
    if not outline_dir.exists():
        raise FileNotFoundError(f"outline ディレクトリが見つかりません: {outline_dir}")

    by_priority: dict[str, dict[str, int]] = {
        "P0": {"pending": 0, "covered": 0, "compressed": 0, "omitted": 0, "discovered": 0},
        "P1": {"pending": 0, "covered": 0, "compressed": 0, "omitted": 0, "discovered": 0},
        "P2": {"pending": 0, "covered": 0, "compressed": 0, "omitted": 0, "discovered": 0},
    }
    omitted_items: list[dict[str, str]] = []
    total = 0

    for md_file in sorted(outline_dir.glob("*.md")):
        doc = parse_outline_markdown(md_file.read_text(encoding="utf-8"), file_name=md_file.name)
        for item in doc.items:
            total += 1
            by_priority[item.priority][item.status] += 1
            if item.status == "omitted":
                omitted_items.append(
                    {
                        "file": md_file.name,
                        "id": item.id,
                        "priority": item.priority,
                        "text": item.text,
                        "reason": item.omit_reason or "",
                    }
                )

    return {"total": total, "by_priority": by_priority, "omitted_items": omitted_items}
