"""outline/ Markdown のデータモデルおよび双方向パーサ（案 A インライン記号形式）."""

from __future__ import annotations

import hashlib
import re
from typing import Literal

from pydantic import BaseModel, Field

OutlinePriority = Literal["P0", "P1", "P2"]
OutlineStatus = Literal["pending", "covered", "compressed", "omitted", "discovered"]

STATUS_TO_SYMBOL: dict[OutlineStatus, str] = {
    "pending": " ",
    "covered": "x",
    "compressed": "~",
    "omitted": "!",
    "discovered": "+",
}

STATUS_FROM_SYMBOL: dict[str, OutlineStatus] = {v: k for k, v in STATUS_TO_SYMBOL.items()}

_CROSSREF_PREFIXES = ("fig:", "tbl:", "eq:", "lst:", "sec:")

# 例: "- [P0][x] テキスト <!-- id: impl-01 --> <!-- reason: ... -->"
_ITEM_LINE_RE = re.compile(
    r"^(?P<indent>\s*)[-*]\s+"
    r"(?:\[(?P<priority>P[012])\]\s*)?"
    r"(?:\[(?P<status>[ x~!+])\]\s*)?"
    r"(?P<body>.+)$"
)
_ID_COMMENT_RE = re.compile(r"\s*<!--\s*id:\s*([A-Za-z0-9_.:-]+)\s*-->")
_REASON_COMMENT_RE = re.compile(r"\s*<!--\s*reason:\s*(.+?)\s*-->")
_CITE_BLOCK_RE = re.compile(r"\[@([^\]]+)\]")
_SINGLE_KEY_RE = re.compile(r"@([A-Za-z0-9_.:-]+)")
_CROSSREF_RE = re.compile(r"@((?:fig|tbl|eq|lst|sec):[A-Za-z0-9_.-]+)")


class OutlineItem(BaseModel):
    """outline/ 内の 1 箇条書き項目."""

    id: str
    section_path: str
    text: str
    priority: OutlinePriority = "P1"
    status: OutlineStatus = "pending"
    indent: str = ""
    cite_keys: list[str] = Field(default_factory=list)
    asset_refs: list[str] = Field(default_factory=list)
    omit_reason: str | None = None
    line_number: int = 0


class OutlineLine(BaseModel):
    """Markdown 復元用の行単位表現（非箇条書き行または項目参照）."""

    raw_line: str
    item_id: str | None = None


class OutlineDocument(BaseModel):
    """1 つの outline/*.md ファイルの構造化表現."""

    file_name: str
    items: list[OutlineItem] = Field(default_factory=list)
    lines: list[OutlineLine] = Field(default_factory=list)

    def get_item(self, item_id: str) -> OutlineItem | None:
        for item in self.items:
            if item.id == item_id:
                return item
        return None


def _generate_stable_id(file_stem: str, section_path: str, text: str, seen_ids: set[str]) -> str:
    seed = f"{file_stem}:{section_path}:{text}".encode("utf-8")
    digest = hashlib.sha1(seed).hexdigest()[:6]
    base = f"{file_stem}-{digest}"
    candidate = base
    idx = 2
    while candidate in seen_ids:
        candidate = f"{base}-{idx}"
        idx += 1
    seen_ids.add(candidate)
    return candidate


def _extract_refs(body: str) -> tuple[list[str], list[str]]:
    cites: list[str] = []
    for block in _CITE_BLOCK_RE.finditer(body):
        for m in _SINGLE_KEY_RE.finditer(block.group(0)):
            key = m.group(1)
            if not key.lower().startswith(_CROSSREF_PREFIXES) and key not in cites:
                cites.append(key)

    assets: list[str] = []
    for m in _CROSSREF_RE.finditer(body):
        ref = m.group(1)
        if ref not in assets:
            assets.append(ref)
    return cites, assets


def parse_outline_markdown(content: str, file_name: str = "outline.md") -> OutlineDocument:
    """案 A インライン形式の outline Markdown をパースする."""
    file_stem = re.sub(r"[^A-Za-z0-9_-]", "", file_name.rsplit(".", 1)[0])[:16] or "sec"
    headings: dict[int, str] = {}
    items: list[OutlineItem] = []
    doc_lines: list[OutlineLine] = []
    seen_ids: set[str] = set()

    for line_no, raw in enumerate(content.splitlines(), start=1):
        stripped = raw.strip()
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            headings[level] = title
            for lv in list(headings.keys()):
                if lv > level:
                    del headings[lv]
            doc_lines.append(OutlineLine(raw_line=raw))
            continue

        item_match = _ITEM_LINE_RE.match(raw)
        if not item_match:
            doc_lines.append(OutlineLine(raw_line=raw))
            continue

        indent = item_match.group("indent") or ""
        priority_raw = item_match.group("priority")
        status_sym = item_match.group("status")
        body = item_match.group("body").strip()

        id_match = _ID_COMMENT_RE.search(body)
        item_id = id_match.group(1) if id_match else None
        if id_match:
            body = _ID_COMMENT_RE.sub("", body).strip()

        reason_match = _REASON_COMMENT_RE.search(body)
        omit_reason = reason_match.group(1).strip() if reason_match else None
        if reason_match:
            body = _REASON_COMMENT_RE.sub("", body).strip()

        section_path = " > ".join(headings[k] for k in sorted(headings.keys())) or "(root)"
        if not item_id:
            item_id = _generate_stable_id(file_stem, section_path, body, seen_ids)
        else:
            seen_ids.add(item_id)

        priority: OutlinePriority = priority_raw if priority_raw in ("P0", "P1", "P2") else "P1"
        status: OutlineStatus = STATUS_FROM_SYMBOL.get(status_sym or " ", "pending")
        cite_keys, asset_refs = _extract_refs(body)

        item = OutlineItem(
            id=item_id,
            section_path=section_path,
            text=body,
            priority=priority,
            status=status,
            indent=indent,
            cite_keys=cite_keys,
            asset_refs=asset_refs,
            omit_reason=omit_reason,
            line_number=line_no,
        )
        items.append(item)
        doc_lines.append(OutlineLine(raw_line=raw, item_id=item_id))

    return OutlineDocument(file_name=file_name, items=items, lines=doc_lines)


def format_outline_item(item: OutlineItem) -> str:
    """1 つの OutlineItem を案 A フォーマット行へ整形する."""
    sym = STATUS_TO_SYMBOL[item.status]
    parts = [f"{item.indent}- [{item.priority}][{sym}] {item.text} <!-- id: {item.id} -->"]
    if item.omit_reason and item.status in ("omitted", "compressed"):
        parts.append(f"<!-- reason: {item.omit_reason} -->")
    return " ".join(parts)


def render_outline_markdown(doc: OutlineDocument) -> str:
    """OutlineDocument を元の見出し・空行を保ったまま Markdown へ再シリアライズする."""
    item_by_id = {item.id: item for item in doc.items}
    out_lines: list[str] = []
    rendered_ids: set[str] = set()

    for line in doc.lines:
        if line.item_id and line.item_id in item_by_id:
            out_lines.append(format_outline_item(item_by_id[line.item_id]))
            rendered_ids.add(line.item_id)
        else:
            out_lines.append(line.raw_line)

    # 新規発見 (discovered) など lines にまだない項目があれば末尾へ追記
    extra_items = [it for it in doc.items if it.id not in rendered_ids]
    if extra_items:
        if out_lines and out_lines[-1].strip():
            out_lines.append("")
        out_lines.append("## 本文から逆抽出された追加項目")
        for it in extra_items:
            out_lines.append(format_outline_item(it))

    return "\n".join(out_lines) + ("\n" if out_lines else "")
