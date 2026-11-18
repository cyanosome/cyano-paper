#!/usr/bin/env python3
"""
scripts/slot_validator.py - 空欄スロット先行執筆（Track A）および並列引用検証モジュール

役割:
  - Track A 執筆時に未確定の引用・関連研究・実験事実を保持する型付きスロット
    ([CITE_SLOT: ...], [SURVEY_SLOT: ...], [FACT_SLOT: ...]) を抽出・検証する。
  - ideation フェーズでは INFO として作業進捗を可視化し、
    strict フェーズでは未解決スロットの残存を BLOCKER として遮断する。
  - 1 箇所に 3 件以上の文献を束ねる雑な並列引用 (Citation Stacking) を検知する。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List

try:
    from backend.engine.guards.lint_guards import mask_non_prose
except ImportError:
    from backend.engine.guards.lint_guards import mask_non_prose


@dataclass
class SlotFinding:
    severity: str  # BLOCKER, MAJOR, MINOR, INFO
    category: str
    file: str
    line: int | None
    message: str
    snippet: str = ""


@dataclass
class SlotItem:
    slot_type: str  # CITE_SLOT, SURVEY_SLOT, FACT_SLOT
    slot_id: str
    attrs: Dict[str, str] = field(default_factory=dict)
    file: str = ""
    line: int = 0
    raw: str = ""


_SLOT_BLOCK_RE = re.compile(r"\[(CITE_SLOT|SURVEY_SLOT|FACT_SLOT)\s*:([^\]]+)\]")
_ATTR_RE = re.compile(r'([a-zA-Z0-9_]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s|\]]+))')
_CITE_BLOCK_RE = re.compile(r"\[@([^\]]+)\]")


def _mask_code_and_comments_only(text: str) -> str:
    """コードブロックと HTML コメントのみ行数を保って空白マスクする（スロットや引用自体は残す）。"""
    def _keep_newlines(m: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    text = re.sub(r"```[\s\S]*?```", _keep_newlines, text)
    text = re.sub(r"<!--[\s\S]*?-->", _keep_newlines, text)
    text = re.sub(r"`[^`\n]+`", _keep_newlines, text)
    return text


def extract_slots(raw_text: str, rel_path: str = "") -> List[SlotItem]:
    """原稿テキストから型付き空欄スロットを抽出する。"""
    masked = _mask_code_and_comments_only(raw_text)
    slots: List[SlotItem] = []

    for idx, line in enumerate(masked.splitlines(), start=1):
        for m in _SLOT_BLOCK_RE.finditer(line):
            slot_type = m.group(1)
            body = m.group(2).strip()
            attrs: Dict[str, str] = {}
            for am in _ATTR_RE.finditer(body):
                key = am.group(1)
                val = am.group(2) if am.group(2) is not None else (am.group(3) if am.group(3) is not None else am.group(4))
                attrs[key] = val or ""
            slot_id = attrs.get("id") or body[:30]
            slots.append(
                SlotItem(
                    slot_type=slot_type,
                    slot_id=slot_id,
                    attrs=attrs,
                    file=rel_path,
                    line=idx,
                    raw=m.group(0),
                )
            )
    return slots


def check_slots_for_phase(phase: str, rel_path: str, raw_text: str) -> List[SlotFinding]:
    """フェーズ（ideation / strict）に応じて未解決スロットを検査する。"""
    slots = extract_slots(raw_text, rel_path=rel_path)
    if not slots:
        return []

    is_strict = str(phase).lower().strip() == "strict"
    findings: List[SlotFinding] = []
    for s in slots:
        if is_strict:
            findings.append(
                SlotFinding(
                    severity="BLOCKER",
                    category=f"未解決スロット ({s.slot_type})",
                    file=rel_path,
                    line=s.line,
                    message=(
                        f"strict フェーズで未解決の空欄スロット `{s.slot_id}` が残存しています。"
                        "外部調査基盤の確定データを用いて遅延注入するか、不要であれば削除してください。"
                    ),
                    snippet=s.raw[:60],
                )
            )
        else:
            findings.append(
                SlotFinding(
                    severity="INFO",
                    category=f"作業中スロット ({s.slot_type})",
                    file=rel_path,
                    line=s.line,
                    message=f"[Ideation Phase] 空欄スロット `{s.slot_id}` は遅延注入待ちです。",
                    snippet=s.raw[:60],
                )
            )
    return findings


def check_citation_stacking(
    phase: str,
    rel_path: str,
    raw_text: str,
    max_inline_citations: int = 2,
) -> List[SlotFinding]:
    """1 箇所に 3 件以上の文献キーを束ねる雑な並列引用 (Citation Stacking) を検知する。"""
    if str(phase).lower().strip() != "strict":
        return []

    masked = _mask_code_and_comments_only(raw_text)
    findings: List[SlotFinding] = []

    for idx, line in enumerate(masked.splitlines(), start=1):
        for m in _CITE_BLOCK_RE.finditer(line):
            inner = m.group(1)
            keys: List[str] = []
            for part in re.split(r";\s*", inner):
                km = re.search(r"@?([a-zA-Z0-9_\-\:\.]+)", part.strip())
                if km:
                    k = km.group(1)
                    if not k.lower().startswith(("fig:", "tbl:", "eq:", "lst:", "sec:")):
                        keys.append(k)
            if len(keys) > max_inline_citations:
                findings.append(
                    SlotFinding(
                        severity="MINOR",
                        category="並列引用過多 (CITATION_STACKING)",
                        file=rel_path,
                        line=idx,
                        message=(
                            f"1箇所に {len(keys)} 件の文献が束ねられています（{', '.join(keys)}）。"
                            "各文献の主張範囲の混同を防ぐため、個別の文脈・主張ごとに引用を分離してください。"
                        ),
                        snippet=m.group(0)[:60],
                    )
                )
    return findings


def run_slot_validations(phase: str, rel_path: str, raw_text: str) -> List[SlotFinding]:
    """スロット残存チェックと並列引用チェックを一括実行する。"""
    results: List[SlotFinding] = []
    results.extend(check_slots_for_phase(phase, rel_path, raw_text))
    results.extend(check_citation_stacking(phase, rel_path, raw_text))
    return results
