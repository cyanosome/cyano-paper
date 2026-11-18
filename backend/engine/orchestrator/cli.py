# orchestrator/cli.py
"""CLI エントリーポイント: cyano-paper 収束制御・オーケストレーター

使い方:
  uv run python -m orchestrator.cli
  uv run python -m orchestrator.cli --target-dir sample_src --max-iter 3
  uv run python -m orchestrator.cli --target-dir sample_src --max-iter 3 --agent-mode
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from backend.engine.orchestrator.state_machine import ConvergenceOrchestrator


def main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="cyano-paper 収束制御・オーケストレーターCLI (Phase 4 / Phase 5)")
    parser.add_argument("--target-dir", default="sample_src", help="監査・収束対象ディレクトリ (デフォルト: sample_src)")
    parser.add_argument("--anchor", default="context/anchor.sample.json", help="不変コアアンカーファイル (デフォルト: context/anchor.sample.json)")
    parser.add_argument("--max-iter", type=int, default=3, help="最大反復回数 (デフォルト: 3)")
    parser.add_argument("--output-log", default="dist/iteration_history.json", help="反復履歴ログ出力先 (デフォルト: dist/iteration_history.json)")
    parser.add_argument("--db-path", default=None, help="実験データベースパス (デフォルト: data/experiments.db)")
    parser.add_argument("--agent-mode", action="store_true", default=False, help="自律エージェントリビジョン (AgentReviser) を有効化する")
    parser.add_argument("--phase", choices=["ideation", "strict"], default=None, help="執筆フェーズ (ideation: アイデア発散優先・文字数警告のみ / strict: 厳格文字数制限・超過即欠陥)")

    args = parser.parse_args()

    workspace_root = Path.cwd()
    target_dir = Path(args.target_dir)
    if not target_dir.is_absolute():
        target_dir = workspace_root / target_dir

    if not target_dir.exists():
        print(f"エラー: 指定された対象ディレクトリが存在しません: {target_dir}", file=sys.stderr)
        return 1

    anchor_file = Path(args.anchor)
    if not anchor_file.is_absolute():
        anchor_file = workspace_root / anchor_file

    output_log = Path(args.output_log)
    if not output_log.is_absolute():
        output_log = workspace_root / output_log

    db_path = None
    if args.db_path:
        db_path = Path(args.db_path)
        if not db_path.is_absolute():
            db_path = workspace_root / db_path

    reviser_fn = None
    if args.agent_mode:
        from backend.engine.guards.rbac import RBACEnforcer
        from backend.engine.orchestrator.agent_runner import AgentReviser
        rbac = RBACEnforcer(workspace_root=workspace_root)
        reviser = AgentReviser(workspace_root=workspace_root, target_dir=target_dir, rbac=rbac, phase=args.phase or "ideation")
        reviser_fn = reviser.revise

    print("=" * 72)
    print("  cyano-paper: 収束制御・オーケストレーション実行 (ADR-0009 / T_max=3)")
    print(f"  対象ディレクトリ: {target_dir}")
    print(f"  アンカーファイル: {anchor_file}")
    if db_path:
        print(f"  実験DB: {db_path}")
    print(f"  最大反復回数: {args.max_iter}")
    print(f"  エージェントモード: {'有効 (AgentReviser / RBACEnforcer)' if args.agent_mode else '無効 (手動/スタンドアロン)'}")
    print("=" * 72)

    orchestrator = ConvergenceOrchestrator(
        workspace_root=workspace_root,
        target_dir=target_dir,
        anchor_file=anchor_file,
        max_iterations=args.max_iter,
        reviser_fn=reviser_fn,
        telemetry_path=output_log,
        auto_commit=False,
        db_path=db_path,
        phase=args.phase,
    )

    result = orchestrator.run_convergence_loop()

    final_state = result["final_state"]
    print(f"\n【実行結果サマリ】")
    print(f"  最終ステート: {final_state}")
    print(f"  総イテレーション数: {result['total_iterations']}")
    print(f"  最良イテレーション: {result['best_iteration']} (Score: {result['best_score']:.1f})")
    print(f"  テレメトリログ: {result['telemetry_file']}")

    for rec in result["history"]:
        print(f"    - Iteration {rec['iteration']}: Score={rec['score']:.1f} (Blocker={rec['n_blocker']}, Major={rec['n_major']}, Minor={rec['n_minor']}) -> {rec['action_taken']}")

    if result.get("ac_intervention"):
        ac = result["ac_intervention"]
        print(f"\n  [Area Chair 強制裁定発火]: 理由={ac['reason']}, 適用パッチ数={ac['patches_applied']}")

    print("=" * 72)

    return 0 if final_state in ["ACCEPTED", "AC_INTERVENTION"] else 1


if __name__ == "__main__":
    sys.exit(main())
