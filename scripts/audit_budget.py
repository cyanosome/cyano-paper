# scripts/audit_budget.py
"""
IPSJ公式幾何学モデル (13Q/21H, 26字×47行×2段=564行) に基づく
論文原稿のページ数バジェット算定CLIツール。

ADR-0012に準拠:
- 執筆中の src/ は不可侵（指定がない限り sample_src をデフォルトとして安全に参照）
- 物理行数換算による客観的エビデンスを出力
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from services.mcp_hub.tools.bibtex_tool import resolve_active_bib_path


def audit_budget(target_dir: str = "sample_src") -> dict:
    workspace_root = Path.cwd()
    target_path = workspace_root / target_dir

    if not target_path.exists():
        raise FileNotFoundError(f"Target directory not found: {target_path}")

    md_files = sorted(list(target_path.glob("*.md")))
    total_chars = 0
    fig_count = 0
    wide_fig_count = 0
    tbl_count = 0
    wide_tbl_count = 0
    eq_count = 0
    sec_count = 0
    subsec_count = 0
    bib_count = 0

    # bib ファイルの確認 (citation_mode に連動)
    bib_path = resolve_active_bib_path(workspace_root)
    if bib_path.exists():
        bib_text = bib_path.read_text(encoding="utf-8")
        bib_count = len(re.findall(r"@\w+\{", bib_text))
    else:
        bib_count = 14

    chapter_details = []

    for f in md_files:
        text = f.read_text(encoding="utf-8")
        cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)

        if f.name.startswith("00_"):
            m = re.search(r"abstract:\s*\|\s*(.*?)(?=\n[a-zA-Z0-9_\-]+:|\z)", cleaned, flags=re.DOTALL)
            if m:
                cleaned = m.group(1)

        pure_chars = len(re.sub(r"\s+", "", cleaned))
        total_chars += pure_chars

        figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\}", cleaned))
        wide_figs = len(re.findall(r"!\[.*?\]\(.*?\)\{#[^}]*\.wide[^}]*\}", cleaned))
        figs_standard = figs - wide_figs

        tbls = len(re.findall(r"Table:.*?\{#[^}]*\}", cleaned))
        wide_tbls = len(re.findall(r"Table:.*?\{#[^}]*\.wide[^}]*\}", cleaned))
        tbls_standard = tbls - wide_tbls

        eqs = len(re.findall(r"\$\$[\s\S]*?\$\$", cleaned))

        secs = len(re.findall(r"^#\s+(?!#)", cleaned, flags=re.MULTILINE))
        subsecs = len(re.findall(r"^##\s+(?!#)", cleaned, flags=re.MULTILINE))

        fig_count += figs_standard
        wide_fig_count += wide_figs
        tbl_count += tbls_standard
        wide_tbl_count += wide_tbls
        eq_count += eqs
        sec_count += secs
        subsec_count += subsecs

        chapter_details.append({
            "file": f.name,
            "chars": pure_chars,
            "figures": figs,
            "tables": tbls,
            "equations": eqs,
        })

    # 物理行数計算 (1行=26文字、段落末尾空き率約12%考慮 → 実効約22.9文字/行)
    chars_per_line = 26.0 * 0.88
    text_lines = total_chars / chars_per_line
    header_lines = 35.0
    ref_lines = bib_count * 2.5
    heading_lines = (sec_count * 3.5) + (subsec_count * 2.5)
    fig_lines = (fig_count * 13.0) + (wide_fig_count * 28.0)
    tbl_lines = (tbl_count * 11.0) + (wide_tbl_count * 22.0)
    eq_lines = eq_count * 3.0

    total_lines = round(text_lines + header_lines + ref_lines + heading_lines + fig_lines + tbl_lines + eq_lines, 1)
    max_lines = 564.0  # 94行 × 6ページ
    est_pages = round(total_lines / 94.0, 2)
    remaining_lines = round(max_lines - total_lines, 1)
    remaining_chars = int(remaining_lines * chars_per_line)

    usage_percent = round((total_lines / max_lines) * 100, 1)

    if est_pages > 6.0:
        status = "超過 (OVER_BUDGET)"
    elif est_pages < 5.0:
        status = "不足 (UNDER_BUDGET)"
    else:
        status = "適正 (ON_TRACK)"

    return {
        "target_dir": target_dir,
        "total_chars": total_chars,
        "est_pages": est_pages,
        "total_lines": total_lines,
        "max_lines": max_lines,
        "usage_percent": usage_percent,
        "remaining_lines": remaining_lines,
        "remaining_chars": remaining_chars,
        "status": status,
        "elements": {
            "figures": fig_count + wide_fig_count,
            "tables": tbl_count + wide_tbl_count,
            "equations": eq_count,
            "references": bib_count,
            "sections": sec_count,
            "subsections": subsec_count,
        },
        "lines_breakdown": {
            "text": round(text_lines, 1),
            "header": header_lines,
            "references": round(ref_lines, 1),
            "headings": round(heading_lines, 1),
            "figures": round(fig_lines, 1),
            "tables": round(tbl_lines, 1),
            "equations": round(eq_lines, 1),
        },
        "chapters": chapter_details,
    }


def main():
    parser = argparse.ArgumentParser(description="IPSJ 6P 物理行数バジェット算定ツール (ADR-0012準拠)")
    parser.add_argument("--target", default="sample_src", help="検査対象ディレクトリ (デフォルト: sample_src)")
    args = parser.parse_args()

    res = audit_budget(args.target)

    print("=" * 70)
    print(f"  IPSJ 論文ページ数バジェット算定 (ADR-0012 幾何学モデル)")
    print(f"  対象: {res['target_dir']} | 判定: {res['status']}")
    print("=" * 70)
    print(f"● 純粋文字数     : {res['total_chars']:,} 文字")
    print(f"● 推定ページ数   : {res['est_pages']} / 6.0 ページ (利用率: {res['usage_percent']}%)")
    print(f"● 総消費行数     : {res['total_lines']} / {res['max_lines']} 行")
    if res['remaining_lines'] >= 0:
        print(f"● 残余スロット   : +{res['remaining_lines']} 行 (約 +{res['remaining_chars']} 文字分 追加可能)")
    else:
        print(f"● 超過スロット   : {res['remaining_lines']} 行 (約 {res['remaining_chars']} 文字分 削減が必要)")

    print("-" * 70)
    print("【要素および消費行数内訳】")
    lb = res["lines_breakdown"]
    el = res["elements"]
    print(f"  - 本文テキスト : {lb['text']} 行 (純粋文字数 {res['total_chars']:,} 字)")
    print(f"  - 第1Pヘッダー : {lb['header']} 行 (タイトル・著者・概要)")
    print(f"  - 参考文献     : {lb['references']} 行 ({el['references']} 件)")
    print(f"  - 章・節見出し : {lb['headings']} 行 (大見出し {el['sections']} 個, 中見出し {el['subsections']} 個)")
    print(f"  - 図 (Figure)  : {lb['figures']} 行 ({el['figures']} 点)")
    print(f"  - 表 (Table)   : {lb['tables']} 行 ({el['tables']} 点)")
    print(f"  - 数式 (Eq)    : {lb['equations']} 行 ({el['equations']} 式)")

    print("-" * 70)
    print("【各章の文字数内訳】")
    for c in res["chapters"]:
        print(f"  - {c['file']:<28}: {c['chars']:>5} 字 | 図{c['figures']} 表{c['tables']} 式{c['equations']}")
    print("=" * 70)


if __name__ == "__main__":
    main()
