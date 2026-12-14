#!/usr/bin/env python3
"""scripts/audit_citations_report.py - 引用論文ごとの文脈・検証ステータス監査レポート生成ツール

目的:
  - 論文原稿 (sample_src/ または src/) 内で引用されている全参考文献キーについて、
    「どのファイル・行・セクションで」「どのような主張の文脈で引用されているか」を抽出し、
    人間（研究者）が一次文献と照合して bib/verified_references.bib へ承認昇格するための
    監査レポート (reports/citation_audit_report.md) を生成する。
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

repo_root = Path(__file__).resolve().parents[3]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from backend.mcp_hub.tools.bibtex_tool import parse_bib_entries

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

CROSSREF_PREFIXES = ("fig:", "tbl:", "eq:", "lst:", "sec:")
CITE_BLOCK_RE = re.compile(r"\[@([a-zA-Z0-9_\-\:\.]+)(?:\s*;\s*@([a-zA-Z0-9_\-\:\.]+))*\]")
SINGLE_KEY_RE = re.compile(r"@([a-zA-Z0-9_\-\:\.]+)")


@dataclass
class CitationOccurrence:
    file: str
    line_number: int
    section_heading: str
    context_snippet: str


@dataclass
class CitationAuditEntry:
    key: str
    status: str  # VERIFIED | UNVERIFIED_LLM | METADATA_MISMATCH | MISSING
    citation_count: int
    title: str = ""
    authors: str = ""
    year: str = ""
    doi: str = ""
    url: str = ""
    abstract: str = ""
    mismatch_detail: str = ""
    occurrences: List[CitationOccurrence] = field(default_factory=list)


def _normalize_str(s: str) -> str:
    return re.sub(r"[\s{}\"]+", " ", s or "").strip().lower()


def _extract_context_snippet(lines: List[str], line_idx: int, key: str) -> str:
    """該当行および隣接行から引用を含む文脈スニペットを抽出する"""
    target_line = lines[line_idx].strip()
    # 段落の前後行も少し取得して文が切れないようにする
    prev_line = lines[line_idx - 1].strip() if line_idx > 0 else ""
    combined = target_line
    if prev_line and not prev_line.startswith("#") and not prev_line.startswith("|") and not prev_line.startswith("---"):
        # 直前行が同じ段落の続きなら文頭補完用に結合
        combined = f"{prev_line} {target_line}"

    # 句点（。または．）で分割し、該当キーを含む文とその1つ前の文を抽出
    sentences = re.split(r"(?<=[。．])\s*", combined)
    matched_indices = [i for i, s in enumerate(sentences) if f"@{key}" in s]
    if matched_indices:
        idx = matched_indices[0]
        start = max(0, idx - 1)
        snippet = " ".join(sentences[start : idx + 1]).strip()
    else:
        snippet = target_line

    if len(snippet) > 360:
        snippet = snippet[:357] + "..."
    return snippet


def _lookup_cached_abstract(db_path: Path, title: str, doi: str) -> str:
    """data/literature_cache.db からキャッシュ済み Abstract があれば取得する"""
    if not db_path.exists():
        return ""
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='papers'")
        if not cur.fetchone():
            conn.close()
            return ""
        if doi:
            cur.execute("SELECT abstract FROM papers WHERE lower(doi) = ? LIMIT 1", (doi.lower(),))
            row = cur.fetchone()
            if row and row[0]:
                conn.close()
                return str(row[0]).strip()
        if title:
            clean_t = _normalize_str(title)
            cur.execute("SELECT title, abstract FROM papers WHERE abstract IS NOT NULL")
            for db_t, db_abs in cur.fetchall():
                if _normalize_str(db_t) == clean_t and db_abs:
                    conn.close()
                    return str(db_abs).strip()
        conn.close()
    except Exception:
        pass
    return ""


def generate_citation_audit_data(
    workspace_root: Path,
    target_dir: str = "sample_src",
    llm_bib_rel: str = "bib/references.bib",
    verified_bib_rel: str = "bib/verified_references.bib",
) -> Dict[str, Any]:
    """原稿ディレクトリと2層 BibTeX を突合し、引用監査データの構造化辞書を返す"""
    src_path = workspace_root / target_dir
    if not src_path.exists():
        raise FileNotFoundError(f"原稿ディレクトリが見つかりません: {src_path}")

    llm_bib_path = workspace_root / llm_bib_rel
    verified_bib_path = workspace_root / verified_bib_rel

    llm_entries = parse_bib_entries(llm_bib_path.read_text(encoding="utf-8")) if llm_bib_path.exists() else {}
    ver_entries = parse_bib_entries(verified_bib_path.read_text(encoding="utf-8")) if verified_bib_path.exists() else {}

    occurrences_by_key: Dict[str, List[CitationOccurrence]] = {}

    md_files = sorted(src_path.glob("*.md"))
    for md_file in md_files:
        lines = md_file.read_text(encoding="utf-8").splitlines()
        current_heading = "(冒頭 / 見出しなし)"
        rel_file = f"{target_dir}/{md_file.name}"

        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("#"):
                current_heading = stripped
                continue

            for block_match in CITE_BLOCK_RE.finditer(line):
                block_text = block_match.group(0)
                for key_match in SINGLE_KEY_RE.finditer(block_text):
                    key = key_match.group(1)
                    if key.lower().startswith(CROSSREF_PREFIXES):
                        continue
                    snippet = _extract_context_snippet(lines, i, key)
                    occurrences_by_key.setdefault(key, []).append(
                        CitationOccurrence(
                            file=rel_file,
                            line_number=i + 1,
                            section_heading=current_heading,
                            context_snippet=snippet,
                        )
                    )

    cache_db = workspace_root / "data" / "literature_cache.db"
    used_entries: List[CitationAuditEntry] = []

    for key in sorted(occurrences_by_key.keys()):
        occs = occurrences_by_key[key]
        in_ver = key in ver_entries
        in_llm = key in llm_entries

        mismatch_detail = ""
        if in_ver and in_llm:
            ve = ver_entries[key]
            le = llm_entries[key]
            v_title = _normalize_str(ve.get("title", ""))
            l_title = _normalize_str(le.get("title", ""))
            v_doi = _normalize_str(ve.get("fields", {}).get("doi", ""))
            l_doi = _normalize_str(le.get("fields", {}).get("doi", ""))
            if (v_doi and l_doi and v_doi != l_doi) or (v_title and l_title and v_title != l_title):
                status = "METADATA_MISMATCH"
                mismatch_detail = (
                    f"verified({ve.get('title', '')} / {v_doi}) != references({le.get('title', '')} / {l_doi})"
                )
            else:
                status = "VERIFIED"
            primary = ve
        elif in_ver:
            status = "VERIFIED"
            primary = ver_entries[key]
        elif in_llm:
            status = "UNVERIFIED_LLM"
            primary = llm_entries[key]
        else:
            status = "MISSING"
            primary = {}

        fields = primary.get("fields", {})
        title = primary.get("title", "")
        doi = fields.get("doi", "")
        url = fields.get("url", "") or (f"https://doi.org/{doi}" if doi else "")
        abstract = fields.get("abstract", "") or _lookup_cached_abstract(cache_db, title, doi)

        used_entries.append(
            CitationAuditEntry(
                key=key,
                status=status,
                citation_count=len(occs),
                title=title,
                authors=primary.get("author", ""),
                year=primary.get("year", ""),
                doi=doi,
                url=url,
                abstract=abstract,
                mismatch_detail=mismatch_detail,
                occurrences=occs,
            )
        )

    # 未使用文献の収集 (bib/references.bib または bib/verified_references.bib に存在するが未使用)
    used_key_set = set(occurrences_by_key.keys())
    unused_entries: List[Dict[str, str]] = []
    all_defined_keys = sorted(set(llm_entries.keys()) | set(ver_entries.keys()))
    for k in all_defined_keys:
        if k not in used_key_set:
            e = ver_entries.get(k) or llm_entries[k]
            unused_entries.append({
                "key": k,
                "status": "VERIFIED" if k in ver_entries else "UNVERIFIED_LLM",
                "title": e.get("title", ""),
                "authors": e.get("author", ""),
                "year": e.get("year", ""),
            })

    summary = {
        "target_dir": target_dir,
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "total_used_keys": len(used_entries),
        "verified_count": sum(1 for e in used_entries if e.status == "VERIFIED"),
        "unverified_llm_count": sum(1 for e in used_entries if e.status == "UNVERIFIED_LLM"),
        "mismatch_count": sum(1 for e in used_entries if e.status == "METADATA_MISMATCH"),
        "missing_count": sum(1 for e in used_entries if e.status == "MISSING"),
        "unused_count": len(unused_entries),
    }

    return {
        "summary": summary,
        "used_entries": [asdict(e) for e in used_entries],
        "unused_entries": unused_entries,
    }


def render_citation_audit_markdown(audit_data: Dict[str, Any]) -> str:
    """監査データから人間精読用の Markdown レポート文字列を生成する"""
    s = audit_data["summary"]
    used = audit_data["used_entries"]
    unused = audit_data["unused_entries"]

    lines: List[str] = [
        "# 参考文献・引用文脈監査レポート (Citation Context Audit Report)",
        "",
        f"- **対象原稿ディレクトリ**: `{s['target_dir']}`",
        f"- **生成日時**: {s['generated_at']}",
        f"- **検証済み SSOT**: `bib/verified_references.bib`",
        f"- **LLM 作業プール**: `bib/references.bib`",
        "",
        "## 1. サマリー (Audit Summary)",
        "",
        "| 検証ステータス | 件数 | 意味・人間による推奨アクション |",
        "| :--- | :---: | :--- |",
        f"| **`VERIFIED`** | {s['verified_count']} | 人間承認済み（`verified_references.bib` 登録済み） |",
        f"| **`UNVERIFIED_LLM`** | {s['unverified_llm_count']} | **要人間確認**：LLM 引用プールのみに存在．下記の引用文脈と一次文献を照合し，`verify_citations.py --approve <key>` で承認してください |",
        f"| **`METADATA_MISMATCH`** | {s['mismatch_count']} | **要注意**：`verified_references.bib` と `references.bib` でタイトルまたは DOI が不一致 |",
        f"| **`MISSING`** | {s['missing_count']} | **致命的欠陥**：どの `.bib` にも存在しない未解決引用 (`[?]`) |",
        f"| **本文未使用エントリ** | {s['unused_count']} | `.bib` に登録されているが本文中で一度も引用されていない文献 |",
        "",
        "---",
        "",
        "## 2. 本文中で引用されている文献と使用文脈 (Used Citations)",
        "",
    ]

    if not used:
        lines.append("（本文中で引用されている文献はありません）")
        lines.append("")
    else:
        # UNVERIFIED / MISSING / MISMATCH を先に、VERIFIED を後に並べて人間が確認しやすくする
        priority = {"MISSING": 0, "METADATA_MISMATCH": 1, "UNVERIFIED_LLM": 2, "VERIFIED": 3}
        sorted_used = sorted(used, key=lambda x: (priority.get(x["status"], 9), x["key"]))

        for entry in sorted_used:
            badge = entry["status"]
            lines.append(f"### [{badge}] `{entry['key']}` （引用回数: {entry['citation_count']} 回）")
            lines.append("")
            if entry["status"] == "MISSING":
                lines.append("- **状態**: どちらの BibTeX ファイルにも定義が見つかりません（要調査・修正）。")
            else:
                clean_title = re.sub(r"[{}]", "", entry["title"] or "")
                lines.append(f"- **Title**: {clean_title}")
                lines.append(f"- **Authors / Year**: {entry['authors']} ({entry['year']})")
                if entry["url"] or entry["doi"]:
                    lines.append(f"- **Primary Source**: {entry['url'] or entry['doi']}")
                if entry["mismatch_detail"]:
                    lines.append(f"- **不一致詳細**: `{entry['mismatch_detail']}`")
                if entry["abstract"]:
                    abs_short = entry["abstract"][:400] + ("..." if len(entry["abstract"]) > 400 else "")
                    lines.append(f"- **Abstract (参考)**: {abs_short}")

            lines.append("- **論文内の引用箇所と文脈**:")
            for idx, occ in enumerate(entry["occurrences"], 1):
                lines.append(f"  {idx}. `{occ['file']}:{occ['line_number']}` （{occ['section_heading']}）")
                lines.append(f"     > {occ['context_snippet']}")
            lines.append("")

    lines.extend([
        "---",
        "",
        "## 3. 本文中で未引用の登録済み文献 (Unused References)",
        "",
    ])

    if not unused:
        lines.append("（未引用の文献はありません）")
        lines.append("")
    else:
        lines.extend([
            "| 引用キー | ステータス | 年 | タイトル | 著者 |",
            "| :--- | :--- | :---: | :--- | :--- |",
        ])
        for u in unused:
            t_safe = re.sub(r"[{}]", "", u["title"] or "").replace("|", "\\|")
            a_safe = (u["authors"] or "").replace("|", "\\|")
            lines.append(f"| `{u['key']}` | `{u['status']}` | {u['year']} | {t_safe} | {a_safe} |")
        lines.append("")

    return "\n".join(lines)


def write_citation_audit_report(
    workspace_root: Path,
    target_dir: str = "sample_src",
    output_path: str = "reports/citation_audit_report.md",
    llm_bib_rel: str = "bib/references.bib",
    verified_bib_rel: str = "bib/verified_references.bib",
) -> Tuple[Path, Dict[str, Any]]:
    """監査レポートを生成しファイルへ書き出す"""
    audit_data = generate_citation_audit_data(
        workspace_root=workspace_root,
        target_dir=target_dir,
        llm_bib_rel=llm_bib_rel,
        verified_bib_rel=verified_bib_rel,
    )
    md_text = render_citation_audit_markdown(audit_data)

    out_file = workspace_root / output_path
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(md_text, encoding="utf-8")
    return out_file, audit_data


def main() -> int:
    parser = argparse.ArgumentParser(description="引用論文ごとの引用文脈・検証ステータス監査レポート生成ツール")
    parser.add_argument("--project", default=None, help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--paper", default=None, help="論文ID (papers/<paper_id>/)")
    parser.add_argument("--target-dir", default=None, help="監査対象の原稿ディレクトリ (未指定時はプロジェクト設定から解決)")
    parser.add_argument(
        "--output",
        default=None,
        help="出力先 Markdown レポートパス",
    )
    parser.add_argument("--json", action="store_true", help="JSON 形式で標準出力に出力する")
    args = parser.parse_args()

    target_dir = args.target_dir or "sample_src"
    output_path = args.output or "reports/citation_audit_report.md"
    llm_bib_rel = "bib/references.bib"
    verified_bib_rel = "bib/verified_references.bib"

    if args.project and args.paper:
        from backend.engine.context.project_context import resolve_paper_context

        ctx = resolve_paper_context(
            repo_root=repo_root,
            project_id=args.project,
            paper_id=args.paper,
            target_dir=args.target_dir,
        )
        target_dir = ctx.src_dir.relative_to(repo_root).as_posix()
        llm_bib_rel = ctx.bib_path.relative_to(repo_root).as_posix()
        verified_bib_rel = ctx.verified_bib_path.relative_to(repo_root).as_posix()
        if not args.output:
            output_path = (ctx.paper_dir / "reports" / "citation_audit_report.md").relative_to(repo_root).as_posix()

    out_file, audit_data = write_citation_audit_report(
        workspace_root=repo_root,
        target_dir=target_dir,
        output_path=output_path,
        llm_bib_rel=llm_bib_rel,
        verified_bib_rel=verified_bib_rel,
    )

    if args.json:
        print(json.dumps(audit_data, indent=2, ensure_ascii=False))
    else:
        s = audit_data["summary"]
        print("=== 引用文脈監査レポート生成完了 ===")
        print(f"  出力ファイル: {out_file}")
        print(
            f"  引用キー総数: {s['total_used_keys']} "
            f"(VERIFIED: {s['verified_count']}, UNVERIFIED_LLM: {s['unverified_llm_count']}, "
            f"MISMATCH: {s['mismatch_count']}, MISSING: {s['missing_count']}, 未使用: {s['unused_count']})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
