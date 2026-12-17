# tests/test_triangular_aligner.py - TriangularAligner 三角論理突合テスト
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import pytest

from backend.engine.orchestrator.triangular_aligner import TriangularAligner


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def sample_anchor(repo_root: Path) -> dict:
    anchor_path = repo_root / "projects" / "sample-project" / "papers" / "sample-paper" / "anchor.sample.json"
    with open(anchor_path, encoding="utf-8") as f:
        return json.load(f)


def test_clean_sample_src_alignment(tmp_path: Path, sample_anchor: dict):
    """正常原稿に対する全貢献項目 ALIGNED 検証（独立フィクスチャ使用）"""
    # 独立した一時ワークスペースにクリーンな原稿と anchor.sample.json を構築
    context_dir = tmp_path / "context"
    context_dir.mkdir(parents=True, exist_ok=True)
    (context_dir / "anchor.sample.json").write_text(
        json.dumps(sample_anchor, ensure_ascii=False), encoding="utf-8"
    )

    draft_dir = tmp_path / "sample_src"
    draft_dir.mkdir(parents=True, exist_ok=True)

    c1_title = sample_anchor["contributions"][0]["title"]
    c2_title = sample_anchor["contributions"][1]["title"]
    c1_metric = sample_anchor["contributions"][0].get("expected_metric", "metric_1")
    c2_metric = sample_anchor["contributions"][1].get("expected_metric", "metric_2")

    (draft_dir / "01_introduction.md").write_text(
        f"# はじめに\n\n本研究の主貢献は以下の2点である。\n- **C1: {c1_title}**\n- **C2: {c2_title}**\n",
        encoding="utf-8",
    )
    (draft_dir / "05_evaluation.md").write_text(
        "# 評価実験\n\n"
        f"{c1_title} に関する {c1_metric} を計測した。レイテンシは 12.4 ms であった。\n"
        f"{c2_title} に関する {c2_metric} を実施し、5 名の被験者中 4 名から有効性が確認された。\n",
        encoding="utf-8",
    )
    (draft_dir / "06_conclusion.md").write_text(
        f"# むすび\n\n本稿では {c1_title} および {c2_title} を報告した。\n",
        encoding="utf-8",
    )

    aligner = TriangularAligner(workspace_root=tmp_path)
    records, findings = aligner.align_files(target_dir=draft_dir)

    assert len(records) == len(sample_anchor["contributions"])
    assert all(r.status == "ALIGNED" for r in records)
    assert len(findings) == 0


def test_unbacked_claim_detected(repo_root: Path, sample_anchor: dict):
    """第5章の実証欠落に対する UNBACKED_CLAIM (BLOCKER) 検知"""
    aligner = TriangularAligner(workspace_root=repo_root)

    sec1_text = "# はじめに\n\n1. **関心事の分離に基づく協調探索アーキテクチャの確立：**\n"
    # 第5章に C1 の実証・メトリックが一切出現しない
    sec5_text = "# 実験\n\n無関係な実験結果のみを記載する。\n"
    sec6_text = "# おわりに\n\n関心事の分離を総括する。\n"

    mock_anchor = {
        "contributions": [
            {
                "id": "C1",
                "title": "関心事の分離に基づく協調探索アーキテクチャの確立",
                "claim_ja": "広域探索と制約充足の関心事を分離した点．",
                "expected_metric": "nonexistent_custom_metric_xyz",
            }
        ]
    }

    records, findings = aligner.run_alignment(mock_anchor, sec1_text, sec5_text, sec6_text)
    assert len(records) == 1
    assert records[0].status == "UNBACKED_CLAIM"
    assert len(findings) == 1
    assert findings[0].severity == "BLOCKER"
    assert findings[0].file == "05_evaluation.md"
    assert "定量的実証が第5章または実験DBに存在しません" in findings[0].message


def test_scope_inflation_detected(repo_root: Path, sample_anchor: dict):
    """過大主張に対する SCOPE_INFLATION (BLOCKER) 検知"""
    aligner = TriangularAligner(workspace_root=repo_root)
    c1_title = sample_anchor["contributions"][0]["title"]
    c2_title = sample_anchor["contributions"][1]["title"]

    # 「あらゆる環境下で」などの誇張表現が混入
    sec1_text = (
        "# はじめに\n\n"
        f"- **C1: {c1_title}**\n"
        f"- **C2: {c2_title}**\n"
        "あらゆる環境下で完全に解決し，比類なき性能を達成した．\n"
    )
    sec5_text = (
        "# 実験\n\n"
        f"{c1_title} の latency は 5.4秒であった。\n"
        f"{c2_title} のインタビューを実施した。\n"
    )
    sec6_text = f"# おわりに\n\n{c1_title} と {c2_title} を総括する。\n"

    records, findings = aligner.run_alignment(sample_anchor, sec1_text, sec5_text, sec6_text)
    inflation_records = [r for r in records if r.status == "SCOPE_INFLATION"]
    assert len(inflation_records) >= 1

    blockers = [f for f in findings if f.severity == "BLOCKER" and "過大主張" in f.message]
    assert len(blockers) >= 1
    assert blockers[0].file == "01_introduction.md"


def test_conclusion_drift_detected(repo_root: Path, sample_anchor: dict):
    """結言での総括漏れに対する CONCLUSION_DRIFT (MAJOR) 検知"""
    aligner = TriangularAligner(workspace_root=repo_root)

    c1_title = sample_anchor["contributions"][0]["title"]
    c2_title = sample_anchor["contributions"][1]["title"]
    c1_metric = sample_anchor["contributions"][0].get("expected_metric", "metric_1")
    c2_metric = sample_anchor["contributions"][1].get("expected_metric", "metric_2")

    sec1_text = f"# はじめに\n\n- **C1: {c1_title}**\n- **C2: {c2_title}**\n"
    sec5_text = (
        "# 実験\n\n"
        f"{c1_title} の {c1_metric} および latency 12.4 ms を測定した。\n"
        f"{c2_title} の {c2_metric} を実施した。\n"
    )
    # 第6章から C2 の言及を意図的に欠落させる
    sec6_text = f"# おわりに\n\n本稿では {c1_title} について総括した。\n"

    records, findings = aligner.run_alignment(sample_anchor, sec1_text, sec5_text, sec6_text)
    drift_records = [r for r in records if r.status == "CONCLUSION_DRIFT"]
    assert len(drift_records) == 1
    assert drift_records[0].contribution_id == "C2"

    majors = [f for f in findings if f.severity == "MAJOR" and "第6章（結言）で総括されていません" in f.message]
    assert len(majors) == 1
    assert majors[0].file == "06_conclusion.md"


def test_sqlite_experiments_db_verification(repo_root: Path, tmp_path: Path):
    """SQLite experiments.db 接続およびデータ存在検査"""
    # 1. 正常系: 実在する data/experiments.db
    real_db = repo_root / "projects" / "sample-project" / "shared" / "experiments.db"
    aligner_real = TriangularAligner(workspace_root=repo_root, db_path=real_db)
    assert aligner_real._verify_in_db("latency_reduction_ratio") is True

    # 2. 異常系: 空のテーブルしか持たない一時DB
    empty_db = tmp_path / "empty_experiments.db"
    conn = sqlite3.connect(empty_db)
    conn.execute("CREATE TABLE benchmark_results (id INTEGER PRIMARY KEY);")
    conn.commit()
    conn.close()

    aligner_empty = TriangularAligner(workspace_root=repo_root, db_path=empty_db)
    assert aligner_empty._verify_in_db("latency_reduction_ratio") is False

    # 3. DBファイル自体が存在しない場合 (未設定時はスキップ扱い)
    non_existent = tmp_path / "none.db"
    aligner_none = TriangularAligner(workspace_root=repo_root, db_path=non_existent)
    assert aligner_none._verify_in_db("latency_reduction_ratio") is True

    # 4. 異常系: DBに存在しない架空メトリックの拒絶 (ADR-0008)
    assert aligner_real._verify_in_db("nonexistent_fake_metric_xyz") is False


def test_triangular_aligner_blank_inputs(repo_root: Path, sample_anchor: dict):
    """完全に空白のドラフトが入力された場合、各章の欠落が全件報告されること"""
    aligner = TriangularAligner(workspace_root=repo_root)
    records, findings = aligner.run_alignment(sample_anchor, "", "", "")

    assert len(records) == len(sample_anchor["contributions"])
    assert all(r.status == "UNBACKED_CLAIM" for r in records)

    # 01_intro (明示的宣言欠損), 05_eval (定量的実証欠損), 06_conclusion (結言総括欠損) の指摘がすべて網羅されること
    files_with_findings = {f.file for f in findings}
    assert "01_introduction.md" in files_with_findings
    assert "05_evaluation.md" in files_with_findings
    assert "06_conclusion.md" in files_with_findings


def test_title_splitting_does_not_mutilate_kanji(repo_root: Path):
    """タイトルに含まれる『用』『基』『に』等の漢字が文字クラス誤用で切断されないこと"""
    aligner = TriangularAligner(workspace_root=repo_root)
    mock_contrib = {
        "id": "C1",
        "title": "実用的な基盤技術の確立",
        "claim_ja": "実用的な基盤技術を開発した点．",
        "expected_metric": "latency_reduction_ratio",
    }
    keywords = aligner._extract_keywords(mock_contrib)
    # 単一漢字で分断されず、意味のあるフレーズとして抽出されること
    assert any("実用的な基盤技術" in kw for kw in keywords)


def test_scope_inflation_in_sec6_targets_sec6_file(repo_root: Path, sample_anchor: dict):
    """第6章のみに過大表現が存在する場合、01_introduction ではなく 06_conclusion が報告されること"""
    aligner = TriangularAligner(workspace_root=repo_root)
    c1_title = sample_anchor["contributions"][0]["title"]
    c2_title = sample_anchor["contributions"][1]["title"]

    sec1_text = f"# はじめに\n\n- **C1: {c1_title}**\n- **C2: {c2_title}**\n"
    sec5_text = (
        f"# 実験\n\n{c1_title} の latency は 12.4 ms であり、{c2_title} のインタビューを実施した。\n"
    )
    sec6_text = f"# おわりに\n\n{c1_title} と {c2_title} により提案手法は100%の精度を達成し、比類なき性能を示した。\n"

    records, findings = aligner.run_alignment(sample_anchor, sec1_text, sec5_text, sec6_text)
    sec6_blockers = [f for f in findings if f.file == "06_conclusion.md" and f.severity == "BLOCKER"]
    assert len(sec6_blockers) >= 1
    # 01_introduction には過大表現がないため、01_introduction の過大主張 BLOCKER は出ないこと
    sec1_inflation = [f for f in findings if f.file == "01_introduction.md" and "過大主張" in f.message]
    assert len(sec1_inflation) == 0

