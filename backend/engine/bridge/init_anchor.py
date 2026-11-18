#!/usr/bin/env python3
"""scripts/init_anchor.py - 不変コアアンカー (anchor.json) 初期自律作成・抽出・検証CLI

仕様準拠:
  - ADR-0007: 不変コアアンカー (anchor.json) スキーマの定義と三角論理突合プロトコルの採用
  - ADR-0011: 企画書・初期ドラフトからの対話的アンカー自律生成プロトコルとAgentツール化の採用方針

使い方:
  # 企画書からアンカー候補を自動抽出してプレビュー (Dry-run)
  uv run python scripts/init_anchor.py --from-proposal context/research_context.md --dry-run

  # 企画書から抽出して指定ファイルに保存
  uv run python scripts/init_anchor.py --from-proposal context/research_context.md --output context/anchor.draft.json

  # スキーマ準拠の足場JSONを生成
  uv run python scripts/init_anchor.py --scaffold --title-ja "新規論文題目" --venue "IPSJ DBS" --output context/anchor.draft.json

  # 既存アンカーファイルの検証
  uv run python scripts/init_anchor.py --validate context/anchor.sample.json
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# リポジトリルートを sys.path に追加して services モジュールを認識可能にする
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from backend.mcp_hub.tools.anchor_tool import AnchorTool
from backend.engine.guards.validate_anchor import Color, colorize


def prompt_input(prompt: str, default: str = "") -> str:
    """対話型入力の補助関数"""
    default_str = f" [{default}]" if default else ""
    try:
        val = input(f"{prompt}{default_str}: ").strip()
        return val if val else default
    except (EOFError, KeyboardInterrupt):
        print("\n入力を中断しました。")
        sys.exit(2)


def run_interactive_wizard(tool: AnchorTool) -> Dict[str, Any]:
    """対話型ウィザードでアンカーデータを構築する"""
    print(colorize("\n=== 不変コアアンカー 対話型作成ウィザード ===", Color.BOLD + Color.CYAN))
    print("研究の基本情報を順に入力してください。空行でデフォルト値が使用されます。\n")

    title_ja = prompt_input("和文論文タイトル (5〜100字)", "新規研究課題における自律的アプローチの提案と実証")
    title_en = prompt_input("英文論文タイトル (5〜200字)", "Autonomous Approach for Emerging Research Challenges")
    venue = prompt_input("投稿対象学会・研究会名", "情報処理学会 研究会")
    deadline = prompt_input("原稿締切日 (YYYY-MM-DD)", "2026-11-13")
    page_limit_str = prompt_input("最大ページ制限 (2〜12)", "6")
    try:
        page_limit = int(page_limit_str)
    except ValueError:
        page_limit = 6

    author_name = prompt_input("筆頭著者 氏名 (和文)", "情報 太郎")
    author_en = prompt_input("筆頭著者 氏名 (英文)", "Taro JOHO")
    affiliation = prompt_input("所属機関 (和文)", "情報学大学大学院")
    affiliation_en = prompt_input("所属機関 (英文)", "Graduate School of Informatics")

    print("\n-- 構造化要旨 (5要素) --")
    bg = prompt_input("1. 研究背景 (20字以上)", "近年，学術研究の高度化に伴い，複雑な課題設定と厳密な実証検証を迅速かつ高精度に遂行する手法が強く求められている．")
    prob = prompt_input("2. 解決すべき具体的課題 (20字以上)", "従来のアプローチでは網羅的な探索と決定論的な整合性検証の両立が困難であり，執筆・評価プロセスの効率が著しく低下していた．")
    app = prompt_input("3. 提案手法の中核思想 (20字以上)", "本研究では，専門認知役割を分離したマルチエージェント協調モデルおよび不変コアアンカー統制プロトコルを提案する．")
    res = prompt_input("4. 主要な実測評価結果 (20字以上)", "実証実験により，提案手法が従来手法と比較して処理レイテンシを約50%削減しつつ，論理的整合性を完全に維持できることを実証した．")
    conc = prompt_input("5. むすび・今後の展望 (10字以上)", "本成果により，複雑な研究執筆タスクにおける自律的かつ信頼性の高い探索パイプラインが確立された．")

    print("\n-- 主貢献 (Contributions) --")
    c1_title = prompt_input("貢献1 表題", "関心事の分離に基づく協調アーキテクチャの確立")
    c1_claim = prompt_input("貢献1 主張内容 (和文 15字以上)", "探索と検証の関心事を分離し，自律エージェント群が協調して動作するスケーラブルなパイプラインを設計した点．")

    c2_title = prompt_input("貢献2 表題", "早期枝刈りを伴う最適化アルゴリズムの提案")
    c2_claim = prompt_input("貢献2 主張内容 (和文 15字以上)", "前提条件の不整合を早期に排除するプルーニング機構を実現し，計算効率を大幅に向上させた点．")

    c3_title = prompt_input("貢献3 表題", "実データセットを用いた客観的優位性の実証")
    c3_claim = prompt_input("貢献3 主張内容 (和文 15字以上)", "実証実験を通じて，提案手法が従来手法と比較して処理時間を約50%短縮し，高い精度を達成することを実証した点．")

    candidate = {
        "$schema": "./schema/anchor.schema.json",
        "paper_metadata": {
            "title_ja": title_ja,
            "title_en": title_en,
            "target_venue": venue,
            "target_deadline": deadline,
            "page_limit": page_limit,
            "authors": [
                {
                    "name_ja": author_name,
                    "name_en": author_en,
                    "affiliation_ja": affiliation,
                    "affiliation_en": affiliation_en,
                }
            ],
            "keywords_ja": ["自律システム", "学術執筆", "マルチエージェント"],
            "keywords_en": ["Autonomous Systems", "Academic Writing", "Multi-Agent System"],
            "structured_abstract": {
                "background": bg,
                "problem": prob,
                "proposed_approach": app,
                "key_results": res,
                "conclusion": conc,
            },
        },
        "contributions": [
            {
                "id": "C1",
                "title": c1_title,
                "claim_ja": c1_claim,
                "claim_en": "Designed a scalable exploration pipeline decoupling broad discovery from rigorous validation.",
                "target_section_method": "3.1, 3.3",
                "target_section_eval": "5.2",
                "expected_metric": "latency_reduction_ratio",
                "target_baseline": "Baseline Exhaustive Search",
            },
            {
                "id": "C2",
                "title": c2_title,
                "claim_ja": c2_claim,
                "claim_en": "Proposed a constrained path optimization algorithm with early pruning to eliminate invalid trajectories.",
                "target_section_method": "3.4",
                "target_section_eval": "5.3",
                "expected_metric": "pruned_nodes_count",
                "target_baseline": "Greedy Search",
            },
            {
                "id": "C3",
                "title": c3_title,
                "claim_ja": c3_claim,
                "claim_en": "Empirically validated on real datasets that the proposed method reduces latency by ~50%.",
                "target_section_method": "3.4",
                "target_section_eval": "5.2, 5.3",
                "expected_metric": "constraint_satisfaction_rate",
                "target_baseline": "Single-Agent LLM",
            },
        ],
        "global_notation_table": [
            {
                "symbol": "$C$",
                "latex_cmd": "C",
                "definition": "全対象要素の有限集合",
                "type_or_domain": "Set of elements",
                "first_introduced_section": "3.2",
            },
            {
                "symbol": "$E$",
                "latex_cmd": "E",
                "definition": "要素間の依存関係を表す有向エッジ集合",
                "type_or_domain": "E \\subseteq C \\times C",
                "first_introduced_section": "3.2",
            },
        ],
    }
    return tool.repair_anchor(candidate)


def main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(
        description="不変コアアンカー (anchor.json) 初期自律作成・抽出・検証CLI (ADR-0011)"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--from-proposal",
        type=str,
        help="Markdown企画書・研究メモファイルパスからアンカーを自動抽出する",
    )
    group.add_argument(
        "--scaffold",
        action="store_true",
        help="スキーマ完全準拠の足場アンカーJSONテンプレートを生成する",
    )
    group.add_argument(
        "--interactive",
        action="store_true",
        help="対話型質問応答ウィザードでアンカーを構築する",
    )
    group.add_argument(
        "--validate",
        type=str,
        help="指定したアンカーJSONファイルを即時検証する",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="context/anchor.json",
        help="出力先アンカーファイルパス (デフォルト: context/anchor.json)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="出力先ファイルが既に存在する場合に上書きを許可する",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="ファイル書き込みを行わず、生成されたJSONを標準出力に表示する",
    )
    parser.add_argument(
        "--title-ja",
        type=str,
        help="和文タイトルの上書き",
    )
    parser.add_argument(
        "--title-en",
        type=str,
        help="英文タイトルの上書き",
    )
    parser.add_argument(
        "--venue",
        type=str,
        help="ターゲット学会・研究会名の上書き",
    )
    parser.add_argument(
        "--page-limit",
        type=int,
        help="最大ページ数の上書き",
    )

    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[3]
    tool = AnchorTool(repo_root)

    # 1. 単体検証モード
    if args.validate:
        target_path = Path(args.validate)
        if not target_path.is_absolute():
            target_path = repo_root / target_path
        if not target_path.exists():
            print(colorize(f"エラー: 検証対象ファイルが見つかりません: {target_path}", Color.RED), file=sys.stderr)
            return 2

        try:
            content = target_path.read_text(encoding="utf-8")
        except Exception as e:
            print(colorize(f"エラー: ファイルの読み込みに失敗しました: {e}", Color.RED), file=sys.stderr)
            return 2

        is_valid, errors, _ = tool.validate_anchor(content)
        if is_valid:
            print(colorize(f"PASS: '{target_path.name}' はスキーマおよびセマンティック検証に適合しています。", Color.GREEN))
            return 0
        else:
            print(colorize(f"FAIL: '{target_path.name}' に {len(errors)} 件の不備が検出されました:", Color.RED), file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            return 1

    # 2. アンカーデータの生成
    anchor_data: Optional[Dict[str, Any]] = None

    if args.from_proposal:
        prop_path = Path(args.from_proposal)
        if not prop_path.is_absolute():
            prop_path = repo_root / prop_path
        if not prop_path.exists():
            print(colorize(f"エラー: 企画書ファイルが見つかりません: {prop_path}", Color.RED), file=sys.stderr)
            return 2
        try:
            prop_text = prop_path.read_text(encoding="utf-8")
        except Exception as e:
            print(colorize(f"エラー: 企画書ファイルの読み込みに失敗しました: {e}", Color.RED), file=sys.stderr)
            return 2

        print(colorize(f"企画書 '{prop_path.name}' からアンカー情報を抽出中...", Color.CYAN))
        anchor_data = tool.extract_from_proposal(prop_text, auto_repair=True)

    elif args.interactive:
        anchor_data = run_interactive_wizard(tool)

    elif args.scaffold or (not args.from_proposal and not args.interactive and not args.validate):
        # デフォルトは足場生成
        anchor_data = tool.generate_scaffold()

    # メタデータの上書き
    if anchor_data and "paper_metadata" in anchor_data:
        meta = anchor_data["paper_metadata"]
        if args.title_ja:
            meta["title_ja"] = args.title_ja
        if args.title_en:
            meta["title_en"] = args.title_en
        if args.venue:
            meta["target_venue"] = args.venue
        if args.page_limit:
            meta["page_limit"] = max(2, min(12, args.page_limit))

    if not anchor_data:
        print(colorize("エラー: アンカーデータの生成に失敗しました。", Color.RED), file=sys.stderr)
        return 2

    # 3. 適合検証
    is_valid, errors, _ = tool.validate_anchor(anchor_data)
    if not is_valid:
        print(colorize(f"警告: 生成データに {len(errors)} 件のスキーマ不備があります。自動修復を試行します...", Color.YELLOW))
        anchor_data = tool.repair_anchor(anchor_data)
        is_valid, errors, _ = tool.validate_anchor(anchor_data)

    if not is_valid:
        print(colorize("エラー: 自動修復後もスキーマ検証を通過できませんでした:", Color.RED), file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    # 4. 出力または書き込み
    if args.dry_run:
        print(colorize("\n--- [DRY-RUN] 生成された不変コアアンカー ---", Color.BOLD + Color.GREEN))
        print(json.dumps(anchor_data, ensure_ascii=False, indent=2))
        print(colorize("\n検証ステータス: PASS (anchor.schema.json 適合確認済)", Color.GREEN))
        return 0

    out_path = Path(args.output)
    try:
        res = tool.commit_immutable_anchor(
            anchor_data=anchor_data,
            target_file=str(out_path),
            overwrite=args.overwrite,
        )
        if res["success"]:
            print(colorize(f"SUCCESS: {res['message']} ({res['target_file']})", Color.GREEN))
            return 0
        else:
            print(colorize(f"FAIL: {res['message']}", Color.RED), file=sys.stderr)
            for err in res["errors"]:
                print(f"  - {err}", file=sys.stderr)
            return 1
    except PermissionError as e:
        print(colorize(f"セキュリティエラー: {e}", Color.RED), file=sys.stderr)
        return 1
    except FileExistsError as e:
        print(colorize(f"ファイル存在エラー: {e}", Color.YELLOW), file=sys.stderr)
        print("上書き保存する場合は '--overwrite' フラグを指定してください。")
        return 1
    except Exception as e:
        print(colorize(f"保存処理中に予期せぬエラーが発生しました: {e}", Color.RED), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
