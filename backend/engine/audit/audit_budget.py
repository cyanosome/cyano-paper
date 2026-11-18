# scripts/audit_budget.py
"""
IPSJ公式幾何学モデル (13Q/21H, 26字×47行×2段=564行) に基づく
論文原稿のページ数バジェット算定CLIツール。

ADR-0012に準拠:
- 執筆中の src/ は不可侵（指定がない限り sample_src をデフォルトとして安全に参照）
- 物理行数換算による客観的エビデンスを出力
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import re
from pathlib import Path

from backend.mcp_hub.tools.bibtex_tool import resolve_active_bib_path
from backend.engine.context.society_profile import load_society_profile


def audit_budget(
    target_dir: str = "sample_src",
    project_id: str | None = None,
    paper_id: str | None = None,
    society_id: str | None = None,
    workspace_root: Path | None = None,
) -> dict:
    workspace_root = workspace_root or Path.cwd()
    profile = load_society_profile(
        workspace_root, society_id=society_id, project_id=project_id, paper_id=paper_id
    )
    if project_id and paper_id and target_dir == "sample_src":
        p_dir = workspace_root / "projects" / project_id / "papers" / paper_id
        target_path = (p_dir / "drafts") if (p_dir / "drafts").exists() else (p_dir / "src")
    else:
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

    # SocietyProfile による動的幾何学行数計算
    chars_per_line = profile.chars_per_line
    text_lines = total_chars / chars_per_line
    header_lines = profile.header_lines
    ref_lines = bib_count * profile.ref_lines_per_entry
    heading_lines = (sec_count * profile.sec_heading_lines) + (subsec_count * profile.subsec_heading_lines)
    fig_lines = (fig_count * profile.fig_lines) + (wide_fig_count * profile.wide_fig_lines)
    tbl_lines = (tbl_count * profile.tbl_lines) + (wide_tbl_count * profile.wide_tbl_lines)
    eq_lines = eq_count * profile.eq_lines

    total_lines = round(text_lines + header_lines + ref_lines + heading_lines + fig_lines + tbl_lines + eq_lines, 1)
    max_lines = profile.max_lines
    est_pages = round(total_lines / profile.lines_per_page, 2)
    remaining_lines = round(max_lines - total_lines, 1)
    remaining_chars = int(remaining_lines * chars_per_line)

    usage_percent = round((total_lines / max_lines) * 100, 1)

    if est_pages > float(profile.max_pages):
        status = "超過 (OVER_BUDGET)"
    elif est_pages < profile.min_recommended_pages:
        status = "不足 (UNDER_BUDGET)"
    else:
        status = "適正 (ON_TRACK)"

    return {
        "society_id": profile.society_id,
        "max_pages": profile.max_pages,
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
    parser = argparse.ArgumentParser(description="学会テンプレート準拠 物理行数バジェット算定ツール")
    parser.add_argument("--target", default="sample_src", help="検査対象ディレクトリ (デフォルト: sample_src)")
    parser.add_argument("--project", default=None, help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--paper", default=None, help="論文ID (papers/<paper_id>/)")
    parser.add_argument("--society", default=None, help="学会プロファイルID (例: ipsj_techrep, ieice_techrep)")
    args = parser.parse_args()

    res = audit_budget(args.target, project_id=args.project, paper_id=args.paper, society_id=args.society)

    print("=" * 70)
    print(f"  学会準拠 ページ数バジェット算定 ({res['society_id']})")
    print(f"  対象: {res['target_dir']} | 判定: {res['status']}")
    print("=" * 70)
    print(f"● 純粋文字数     : {res['total_chars']:,} 文字")
    print(f"● 推定ページ数   : {res['est_pages']} / {float(res['max_pages'])} ページ (利用率: {res['usage_percent']}%)")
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
