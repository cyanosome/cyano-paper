#!/usr/bin/env python3
"""
scripts/knowledge_bridge.py - 外部「論文調査基盤 (Google Drive + Zotero)」Read-Only 連携アダプタ

役割:
  - 本執筆システムは PDF 保管や文献タグ・独自サーベイ DB を重複保持しない。
  - 外部の論文調査基盤からエクスポートされた BibTeX および調査ノート (Markdown / JSON) を
    Read-Only で読み込み、Track A 原稿の [CITE_SLOT] / [SURVEY_SLOT] へマッピングする。
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

try:
    import yaml
except ImportError:
    yaml = None

try:
    from backend.engine.guards.slot_validator import SlotItem, extract_slots
except ImportError:
    from backend.engine.guards.slot_validator import SlotItem, extract_slots


@dataclass
class ExternalSurveyNote:
    citation_key: str
    title: str = ""
    summary: str = ""
    what_they_did: List[str] = field(default_factory=list)
    what_they_did_not: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    source_path: str = ""


def _parse_bib_keys(bib_path: Path) -> set[str]:
    if not bib_path.exists():
        return set()
    text = bib_path.read_text(encoding="utf-8", errors="ignore")
    return set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", text))


def _coerce_str_list(val: Any) -> List[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


def load_external_survey_notes(notes_dir: Path) -> Dict[str, ExternalSurveyNote]:
    """
    外部調査基盤からエクスポートされた調査ノート群 (*.md / *.json) を Read-Only で読み込む。
    ディレクトリ未存在時も空辞書を返し、安全にフォールバックする。
    """
    notes: Dict[str, ExternalSurveyNote] = {}
    if not notes_dir.exists() or not notes_dir.is_dir():
        return notes

    for file_path in sorted(notes_dir.iterdir()):
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() == ".json":
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    key = str(item.get("citation_key") or file_path.stem).strip()
                    if not key:
                        continue
                    notes[key] = ExternalSurveyNote(
                        citation_key=key,
                        title=str(item.get("title", "")).strip(),
                        summary=str(item.get("summary", "")).strip(),
                        what_they_did=_coerce_str_list(item.get("what_they_did")),
                        what_they_did_not=_coerce_str_list(item.get("what_they_did_not")),
                        tags=_coerce_str_list(item.get("tags")),
                        source_path=str(file_path),
                    )
            except Exception:
                continue

        elif file_path.suffix.lower() == ".md":
            raw = file_path.read_text(encoding="utf-8")
            meta: Dict[str, Any] = {}
            body = raw
            lines = raw.splitlines()
            if lines and lines[0].strip() == "---" and yaml is not None:
                for i in range(1, len(lines)):
                    if lines[i].strip() == "---":
                        try:
                            meta = yaml.safe_load("\n".join(lines[1:i])) or {}
                        except Exception:
                            meta = {}
                        body = "\n".join(lines[i + 1 :]).strip()
                        break
            key = str(meta.get("citation_key") or file_path.stem).strip()
            if not key:
                continue
            notes[key] = ExternalSurveyNote(
                citation_key=key,
                title=str(meta.get("title", "")).strip(),
                summary=str(meta.get("summary") or body[:400]).strip(),
                what_they_did=_coerce_str_list(meta.get("what_they_did")),
                what_they_did_not=_coerce_str_list(meta.get("what_they_did_not")),
                tags=_coerce_str_list(meta.get("tags")),
                source_path=str(file_path),
            )

    return notes


def check_zotero_bib_sync(zotero_bib_path: Path, verified_bib_path: Path) -> Dict[str, List[str]]:
    """Zotero エクスポート .bib と verified_references.bib の差分キーを Read-Only で検査する。"""
    z_keys = _parse_bib_keys(zotero_bib_path)
    v_keys = _parse_bib_keys(verified_bib_path)
    return {
        "in_both": sorted(z_keys & v_keys),
        "only_in_zotero_export": sorted(z_keys - v_keys),
        "only_in_verified_bib": sorted(v_keys - z_keys),
    }


def build_injection_context(
    target_dir: Path,
    notes_dir: Path,
    verified_bib_path: Path | None = None,
) -> Dict[str, Any]:
    """
    Track A 原稿内の未解決 [CITE_SLOT] / [SURVEY_SLOT] と、
    外部調査基盤の確定ノート・verified BibTeX キーを突合した注入用コンテキストを返す。
    """
    slots: List[SlotItem] = []
    if target_dir.exists():
        for md_file in sorted(target_dir.glob("*.md")):
            raw = md_file.read_text(encoding="utf-8")
            slots.extend(extract_slots(raw, rel_path=md_file.name))

    notes = load_external_survey_notes(notes_dir)
    verified_keys = _parse_bib_keys(verified_bib_path) if verified_bib_path else set()

    slot_entries: List[Dict[str, Any]] = []
    for s in slots:
        need_text = s.attrs.get("need") or s.attrs.get("theme") or ""
        tokens = [t.lower() for t in re.split(r"[\s,、。・/|]+", need_text) if len(t) >= 2]

        candidates: List[Dict[str, Any]] = []
        for key, note in notes.items():
            haystack = " ".join(
                [key, note.title, note.summary] + note.what_they_did + note.tags
            ).lower()
            score = sum(1 for tok in tokens if tok in haystack)
            if not tokens or score > 0:
                candidates.append(
                    {
                        "citation_key": key,
                        "verified_in_bib": (key in verified_keys) if verified_bib_path else None,
                        "match_score": score,
                        "title": note.title,
                        "what_they_did": note.what_they_did,
                        "what_they_did_not": note.what_they_did_not,
                        "source_path": note.source_path,
                    }
                )
        candidates.sort(key=lambda c: c["match_score"], reverse=True)
        slot_entries.append(
            {
                "slot_type": s.slot_type,
                "slot_id": s.slot_id,
                "file": s.file,
                "line": s.line,
                "attrs": s.attrs,
                "matched_notes": candidates,
            }
        )

    return {
        "target_dir": str(target_dir),
        "notes_dir": str(notes_dir),
        "total_slots": len(slots),
        "total_external_notes": len(notes),
        "slots": slot_entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="外部論文調査基盤 (Drive/Zotero) 連携ブリッジ")
    parser.add_argument("--target-dir", default="sample_src", help="スロット抽出対象ディレクトリ")
    parser.add_argument("--notes-dir", default="context/survey_notes", help="外部調査ノートディレクトリ")
    parser.add_argument("--verified-bib", default="bib/verified_references.bib", help="検証済み BibTeX パス")
    args = parser.parse_args()

    ctx = build_injection_context(
        target_dir=Path(args.target_dir),
        notes_dir=Path(args.notes_dir),
        verified_bib_path=Path(args.verified_bib),
    )
    print(json.dumps(ctx, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
