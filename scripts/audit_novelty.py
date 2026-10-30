# scripts/audit_novelty.py
"""客観的先行研究トリアージ＆精読チェックリスト生成 CLI ツール (Novelty Radar)

使用方法:
  uv run python scripts/audit_novelty.py
  uv run python scripts/audit_novelty.py --query "syllabus knowledge graph course exploration"
  uv run python scripts/audit_novelty.py --no-fetch  # 既存キャッシュのみで再集計・レポート更新
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Windows 文字コード対策
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.mcp_hub.tools.novelty_tool import NoveltyTool

DEFAULT_QUERIES = [
    "syllabus knowledge graph prerequisite",
    "course recommendation hybrid graph vector",
    "curriculum exploration LLM conversational",
    "大学 シラバス 履修 知識グラフ",
]


def run_audit(
    queries: list[str],
    limit_per_query: int = 10,
    no_fetch: bool = False,
    output_path: Path | None = None,
) -> int:
    workspace_root = ROOT
    tool = NoveltyTool(workspace_root=workspace_root)
    output_report = output_path or (workspace_root / "reports" / "reading_triage_matrix.md")

    print("=" * 72)
    print("  先行研究客観的トリアージ＆新規性・脅威分析 (Novelty Radar)")
    print("=" * 72)

    if not no_fetch:
        print(f"\n[1/3] 学術API群 (Semantic Scholar, arXiv, OpenAlex) から文献をスキャン中...")
        total_new = 0
        for q in queries:
            print(f"  - 検索クエリ: '{q}'")
            res = tool.search_and_cache(query=q, limit=limit_per_query)
            stats = res.get("provider_stats", {})
            for prov, info in stats.items():
                st = info.get("status", "unknown")
                cnt = info.get("count", 0)
                if st == "ok":
                    print(f"    [{prov:16}] 取得成功: {cnt} 件")
                elif st == "rate_limited_429":
                    print(f"    [{prov:16}] スキップ: HTTP 429 レート制限 (S2_API_KEY未設定のためフォールバック)")
                elif st == "rate_limited_skipped":
                    print(f"    [{prov:16}] スキップ: 前回のレート制限のためスキップ")
                else:
                    print(f"    [{prov:16}] ステータス: {st} ({cnt} 件)")
            print(f"    -> 今回保存: {res.get('new_saved', res['fetched_count'])} 件 | SQLite 累計ユニーク文献数: {res['cached_total']} 件\n")
            total_new += res["fetched_count"]
    else:
        print("\n[1/3] --no-fetch が指定されたため、既存ローカルキャッシュを使用します。")

    print("\n[2/3] context/anchor.json と照合し、4軸差分抽出と脅威度スコアリングを実行中...")
    evaluated = tool.evaluate_all_cached_papers()

    print(f"\n[3/3] 人間向け読書トリアージレポートを生成中...")
    out_file = tool.generate_triage_report(output_report)

    tier_1 = [p for p in evaluated if p["tier"] == "tier_1_threat"]
    tier_2 = [p for p in evaluated if p["tier"] == "tier_2_baseline"]
    tier_3 = [p for p in evaluated if p["tier"] == "tier_3_foundation"]

    print("\n" + "=" * 72)
    print("  先行研究トリアージ結果サマリー")
    print("=" * 72)
    print(f"  総スキャン文献数: {len(evaluated)} 件")
    print(f"  - Tier 1 (潜在的脅威・要精読論文) : {len(tier_1)} 件")
    print(f"  - Tier 2 (比較ベースライン論文)     : {len(tier_2)} 件")
    print(f"  - Tier 3 (動機・背景論文)           : {len(tier_3)} 件")
    print(f"  レポート出力先: {out_file.relative_to(workspace_root)}")
    print("=" * 72)

    if tier_1:
        print("\n【研究者が最優先で精読すべき論文 (Tier 1)】:")
        for idx, p in enumerate(tier_1[:5], 1):
            print(f"  {idx}. [{p['threat_score']:.3f}] {p['title'][:60]}... ({p['year']})")
            print(f"     URL: {p['url']}")
            for chk in p["reading_checklist"][:2]:
                print(f"     - 要確認: {chk}")
    else:
        print("\n[OK] 核心的な重複を持つ先行研究は見当たりません（独自性維持）。")

    print("\n詳細な精読チェックリストおよび4軸比較表は上記レポートを確認してください。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="客観的先行研究トリアージ＆精読チェックリスト生成")
    parser.add_argument("--query", "-q", action="append", help="検索クエリ（複数指定可）")
    parser.add_argument("--limit", "-l", type=int, default=8, help="クエリごとの取得上限")
    parser.add_argument("--no-fetch", action="store_true", help="外部API取得をスキップし既存キャッシュで再計算")
    parser.add_argument("--output", "-o", type=Path, default=None, help="出力レポートパス")

    args = parser.parse_args()
    queries = args.query if args.query else DEFAULT_QUERIES

    return run_audit(
        queries=queries,
        limit_per_query=args.limit,
        no_fetch=args.no_fetch,
        output_path=args.output,
    )


if __name__ == "__main__":
    sys.exit(main())
