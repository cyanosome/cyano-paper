#!/usr/bin/env python3
"""cli/outline.py - outline/ 検証・同期・可視化 CLI エントリポイント."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from backend.engine.context.project_context import resolve_paper_context
from backend.engine.outline.outline_schema import parse_outline_markdown, render_outline_markdown
from backend.engine.outline.outline_sync import (
    apply_sync_to_outline,
    summarize_outline_status,
    validate_outline_references,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Outline 管理・同期 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd in ("format", "validate", "sync", "status"):
        p = sub.add_parser(cmd)
        p.add_argument("--project", default=None, help="プロジェクトID (projects/<project_id>/)")
        p.add_argument("--paper", default=None, help="論文ID (papers/<paper_id>/)")
        p.add_argument("--outline-dir", default=None, help="outline ディレクトリパス")
        p.add_argument("--manuscript-dir", default=None, help="manuscript ディレクトリパス")
        if cmd == "sync":
            p.add_argument("--strict", action="store_true", help="未記載項目を omitted としてマークする")
            p.add_argument("--dry-run", action="store_true", help="書き戻しせず結果のみ表示")
        p.add_argument("--json", action="store_true", help="JSON 形式で出力")

    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    ctx = resolve_paper_context(repo_root=root, project_id=args.project, paper_id=args.paper)

    outline_dir = Path(args.outline_dir) if args.outline_dir else (ctx.paper_dir / "outline")
    if not outline_dir.is_absolute():
        outline_dir = (root / outline_dir).resolve()

    manuscript_dir = Path(args.manuscript_dir) if args.manuscript_dir else ctx.src_dir
    if not manuscript_dir.is_absolute():
        manuscript_dir = (root / manuscript_dir).resolve()

    if args.command == "format":
        formatted_files = []
        for md in sorted(outline_dir.glob("*.md")):
            doc = parse_outline_markdown(md.read_text(encoding="utf-8"), file_name=md.name)
            md.write_text(render_outline_markdown(doc), encoding="utf-8")
            formatted_files.append({"file": md.name, "items": len(doc.items)})
        if args.json:
            print(json.dumps({"formatted": formatted_files}, ensure_ascii=False, indent=2))
        else:
            for f in formatted_files:
                print(f"[format] {f['file']}: {f['items']} items")
        return 0

    if args.command == "validate":
        res = validate_outline_references(outline_dir, ctx.bib_path, manuscript_dir=manuscript_dir)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"[validate] items={res['total_items']}, valid={res['valid']}")
            for mc in res["missing_cites"]:
                print(f"  MISSING CITE: {mc['file']}:{mc['line']} @{mc['key']} ({mc['item_id']})")
            for ma in res["missing_assets"]:
                print(f"  MISSING ASSET: {ma['file']}:{ma['line']} @{ma['ref']} ({ma['item_id']})")
        return 0 if res["valid"] else 1

    if args.command == "sync":
        res = apply_sync_to_outline(
            outline_dir,
            manuscript_dir,
            strict_mode=args.strict,
            write_back=not args.dry_run,
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"[sync] counts={res['counts']}")
        return 0

    if args.command == "status":
        res = summarize_outline_status(outline_dir)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"[status] total={res['total']}")
            for prio, c in res["by_priority"].items():
                print(f"  {prio}: {c}")
            if res["omitted_items"]:
                print("  Omitted items:")
                for oi in res["omitted_items"]:
                    print(f"    - [{oi['priority']}] {oi['file']}#{oi['id']}: {oi['text']} ({oi['reason']})")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
