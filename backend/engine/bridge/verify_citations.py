#!/usr/bin/env python3
"""scripts/verify_citations.py - 人間専管の参考文献承認・昇格 CLI ツール

目的:
  - LLM 作業用プール (bib/references.bib) のうち、人間（研究者）が一次文献と引用文脈を
    確認して承認したキーのみを bib/verified_references.bib へ安全に昇格させる。
  - 本ツールは CLI 専用であり、FastMCP (AI エージェント) には公開されない。
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

repo_root = Path(__file__).resolve().parents[3]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from backend.engine.audit.audit_citations_report import generate_citation_audit_data
from backend.mcp_hub.tools.bibtex_tool import parse_bib_entries

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _load_bibs(workspace_root: Path) -> Tuple[Path, Path, Dict[str, dict], Dict[str, dict]]:
    llm_path = workspace_root / "bib" / "references.bib"
    ver_path = workspace_root / "bib" / "verified_references.bib"

    llm_entries = parse_bib_entries(llm_path.read_text(encoding="utf-8")) if llm_path.exists() else {}
    ver_entries = parse_bib_entries(ver_path.read_text(encoding="utf-8")) if ver_path.exists() else {}
    return llm_path, ver_path, llm_entries, ver_entries


def approve_keys(
    workspace_root: Path,
    keys: List[str],
) -> Tuple[List[str], List[str], List[str]]:
    """指定されたキー群を references.bib から verified_references.bib へ承認追記する

    Returns:
        (approved_keys, already_verified_keys, not_found_keys)
    """
    _, ver_path, llm_entries, ver_entries = _load_bibs(workspace_root)

    approved: List[str] = []
    already: List[str] = []
    not_found: List[str] = []

    if not ver_path.exists():
        ver_path.parent.mkdir(parents=True, exist_ok=True)
        ver_path.write_text("% bib/verified_references.bib - Human-Verified References (True SSOT)\n", encoding="utf-8")

    existing_text = ver_path.read_text(encoding="utf-8")
    append_blocks: List[str] = []
    today_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    for k in keys:
        if k in ver_entries:
            already.append(k)
            continue
        if k not in llm_entries:
            not_found.append(k)
            continue

        entry = llm_entries[k]
        raw_bib = entry["raw_bibtex"].strip()
        append_blocks.append(f"%% verified_by: human | verified_at: {today_str}\n{raw_bib}")
        approved.append(k)

    if append_blocks:
        sep = "\n\n" if existing_text.strip() else "\n"
        new_text = existing_text.rstrip() + sep + "\n\n".join(append_blocks) + "\n"
        ver_path.write_text(new_text, encoding="utf-8")

    return approved, already, not_found


def show_status(workspace_root: Path, target_dir: str = "sample_src") -> int:
    """2層 BibTeX および原稿内引用の検証ステータスを表示する"""
    _, _, llm_entries, ver_entries = _load_bibs(workspace_root)
    print("=" * 72)
    print("  2層 BibTeX ガバナンス 検証ステータス")
    print("=" * 72)
    print(f"  LLM 作業プール (bib/references.bib):          {len(llm_entries)} 件")
    print(f"  人間検証済み SSOT (bib/verified_references.bib): {len(ver_entries)} 件")

    src_path = workspace_root / target_dir
    if src_path.exists():
        audit = generate_citation_audit_data(workspace_root=workspace_root, target_dir=target_dir)
        s = audit["summary"]
        print("-" * 72)
        print(f"  対象原稿 ({target_dir}/) 内の引用状況:")
        print(f"    引用キー総数:   {s['total_used_keys']} 件")
        print(f"    VERIFIED:       {s['verified_count']} 件")
        print(f"    UNVERIFIED_LLM: {s['unverified_llm_count']} 件")
        print(f"    MISMATCH:       {s['mismatch_count']} 件")
        print(f"    MISSING:        {s['missing_count']} 件")
        if s["unverified_llm_count"] > 0:
            unver_keys = [e["key"] for e in audit["used_entries"] if e["status"] == "UNVERIFIED_LLM"]
            print(f"    未承認キー:     {', '.join(unver_keys)}")
    print("=" * 72)
    return 0


def run_interactive_approval(workspace_root: Path, target_dir: str = "sample_src") -> int:
    """原稿内で引用されている未検証文献を1件ずつ対話表示し承認を受け付ける"""
    audit = generate_citation_audit_data(workspace_root=workspace_root, target_dir=target_dir)
    unverified = [e for e in audit["used_entries"] if e["status"] == "UNVERIFIED_LLM"]

    if not unverified:
        print(f"[{target_dir}] 承認待ちの UNVERIFIED_LLM 文献はありません。")
        return 0

    print(f"[{target_dir}] {len(unverified)} 件の未承認文献があります。1件ずつ確認します。\n")
    to_approve: List[str] = []

    for idx, entry in enumerate(unverified, 1):
        print("-" * 72)
        print(f"({idx}/{len(unverified)}) キー: {entry['key']}")
        print(f"  Title:   {entry['title']}")
        print(f"  Authors: {entry['authors']} ({entry['year']})")
        if entry["url"] or entry["doi"]:
            print(f"  URL/DOI: {entry['url'] or entry['doi']}")
        print("  引用箇所と文脈:")
        for occ in entry["occurrences"]:
            print(f"    - {occ['file']}:{occ['line_number']} ({occ['section_heading']})")
            print(f"      > {occ['context_snippet']}")

        while True:
            ans = input("\nこの引用を人間確認済みとして verified_references.bib に承認しますか？ [y=承認 / n=保留 / q=終了]: ").strip().lower()
            if ans in {"y", "yes"}:
                to_approve.append(entry["key"])
                break
            elif ans in {"n", "no", "s", "skip", ""}:
                break
            elif ans in {"q", "quit"}:
                if to_approve:
                    approved, _, _ = approve_keys(workspace_root, to_approve)
                    print(f"\n終了前に {len(approved)} 件を承認保存しました: {approved}")
                return 0

    if to_approve:
        approved, _, _ = approve_keys(workspace_root, to_approve)
        print(f"\n[OK] {len(approved)} 件を bib/verified_references.bib へ承認昇格しました: {approved}")
    else:
        print("\n承認された文献はありませんでした。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="人間専管 参考文献承認・昇格 CLI (verify_citations.py)")
    parser.add_argument("--status", action="store_true", help="現在の承認ステータスと未承認引用キーを表示する")
    parser.add_argument("--approve", nargs="+", metavar="KEY", help="指定した引用キーを verified_references.bib へ承認追記する")
    parser.add_argument("--interactive", action="store_true", help="原稿内の未承認引用を引用文脈とともに1件ずつ対話承認する")
    parser.add_argument("--target-dir", default="sample_src", help="対話・ステータス確認の対象原稿ディレクトリ (デフォルト: sample_src)")
    args = parser.parse_args()

    if args.approve:
        approved, already, not_found = approve_keys(repo_root, args.approve)
        if approved:
            print(f"[OK] bib/verified_references.bib へ承認昇格しました: {approved}")
        if already:
            print(f"[INFO] 既に承認済みのためスキップしました: {already}")
        if not_found:
            print(f"[ERROR] bib/references.bib に見つからないキーです: {not_found}", file=sys.stderr)
            return 1
        return 0

    if args.interactive:
        return run_interactive_approval(repo_root, target_dir=args.target_dir)

    # デフォルトまたは --status
    return show_status(repo_root, target_dir=args.target_dir)


if __name__ == "__main__":
    sys.exit(main())
