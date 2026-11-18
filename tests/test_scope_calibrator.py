# tests/test_scope_calibrator.py - ScopeCalibrator パッチ抽出・適用テスト
from __future__ import annotations

import json
import subprocess
from pathlib import Path
import pytest

from backend.engine.orchestrator.scope_calibrator import ScopeCalibrator, CalibrationPatch


@pytest.fixture
def temp_calib_git_repo(tmp_path: Path) -> Path:
    """テスト用の独立した Git リポジトリ環境を作成"""
    repo = tmp_path / "calib_repo"
    repo.mkdir()

    # Git 初期化
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test AC"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "ac@example.com"], cwd=str(repo), check=True)

    # 誇張表現を含む原稿ファイルの作成
    sec1 = repo / "01_introduction.md"
    sec1.write_text(
        "# はじめに\n\n"
        "提案手法はあらゆる環境下で既存手法を劇的に上回る。\n"
        "本研究は課題を完全に解決し、驚異的なスループット向上を達成した。\n",
        encoding="utf-8",
    )

    sec6 = repo / "06_conclusion.md"
    sec6.write_text(
        "# おわりに\n\n"
        "提案手法は100%の精度を誇り、比類なき成果を示した。\n",
        encoding="utf-8",
    )

    # 初回コミット
    subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-m", "initial draft with overclaiming"], cwd=str(repo), check=True)

    return repo


def test_generate_calibrations_extraction(temp_calib_git_repo: Path):
    """過大表現・誇張語句からのパッチ抽出検証"""
    calibrator = ScopeCalibrator(workspace_root=temp_calib_git_repo, auto_commit=True)
    patches = calibrator.generate_calibrations(target_dir=temp_calib_git_repo)

    assert len(patches) >= 4
    file_paths = [p.file_path for p in patches]
    assert any("01_introduction.md" in fp for fp in file_paths)
    assert any("06_conclusion.md" in fp for fp in file_paths)

    search_blocks = [p.search_block for p in patches]
    assert any("完全に解決し" in sb for sb in search_blocks)
    assert any("驚異的なスループット向上を達成" in sb for sb in search_blocks)
    assert any("100%の精度" in sb for sb in search_blocks)
    assert any("比類なき" in sb for sb in search_blocks)


def test_apply_calibrations_in_temp_git(temp_calib_git_repo: Path):
    """一時 Git リポジトリ上での安全なパッチ適用と自動コミット検証"""
    calibrator = ScopeCalibrator(workspace_root=temp_calib_git_repo, auto_commit=True)
    patches = calibrator.generate_calibrations(target_dir=temp_calib_git_repo)

    results = calibrator.apply_calibrations(patches)
    assert len(results) == len(patches)
    assert all(r["result"]["applied"] is True for r in results)
    assert all(r["result"]["commit_hash"] != "local_only" for r in results)

    # 適用後のファイル内容検証 (過大表現が消去され、客観的表現に置換されていること)
    sec1_text = (temp_calib_git_repo / "01_introduction.md").read_text(encoding="utf-8")
    assert "完全に解決し" not in sec1_text
    assert "有効性を大幅に向上させ" in sec1_text
    assert "驚異的なスループット向上を達成" not in sec1_text
    assert "処理時間の短縮を達成" in sec1_text

    sec6_text = (temp_calib_git_repo / "06_conclusion.md").read_text(encoding="utf-8")
    assert "100%の精度" not in sec6_text
    assert "高い精度" in sec6_text
    assert "比類なき" not in sec6_text
    assert "優れた" in sec6_text


def test_clean_files_produce_zero_calibrations(tmp_path: Path):
    """誇張表現のないクリーン原稿ではパッチが0件となること"""
    clean_dir = tmp_path / "clean_dir"
    clean_dir.mkdir()

    (clean_dir / "01_introduction.md").write_text("# はじめに\n\n提案手法の客観的評価を行う．\n", encoding="utf-8")
    (clean_dir / "06_conclusion.md").write_text("# おわりに\n\n本稿の成果を総括した．\n", encoding="utf-8")

    calibrator = ScopeCalibrator(workspace_root=clean_dir, auto_commit=False)
    patches = calibrator.generate_calibrations(target_dir=clean_dir)
    assert len(patches) == 0


def test_anchor_file_calibration(temp_calib_git_repo: Path):
    """anchor.json に過大主張が含まれる場合のパッチ生成・適用検証"""
    anchor_file = temp_calib_git_repo / "anchor.json"
    anchor_file.write_text(
        json.dumps({
            "contributions": [
                {
                    "id": "C1",
                    "claim_ja": "あらゆる環境下で完全に解決し、比類なき性能を達成した点．",
                }
            ]
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "anchor.json"], cwd=str(temp_calib_git_repo), check=True)
    subprocess.run(["git", "commit", "-m", "add anchor.json"], cwd=str(temp_calib_git_repo), check=True)

    calibrator = ScopeCalibrator(workspace_root=temp_calib_git_repo, auto_commit=True)
    patches = calibrator.generate_calibrations(target_dir=temp_calib_git_repo, anchor_file=anchor_file)

    anchor_patches = [p for p in patches if "anchor.json" in p.file_path]
    assert len(anchor_patches) >= 1

    calibrator.apply_calibrations(anchor_patches)
    updated_anchor = anchor_file.read_text(encoding="utf-8")
    assert "比類なき" not in updated_anchor
    assert "優れた" in updated_anchor


def test_multiple_patterns_same_line(tmp_path: Path):
    """同一行内に複数の異なる過大主張および重複パターンが存在する場合の全件置換検証"""
    test_dir = tmp_path / "multi_pat_dir"
    test_dir.mkdir()

    intro = test_dir / "01_introduction.md"
    intro.write_text(
        "# はじめに\n\n"
        "本研究はあらゆる環境下で完全に解決し、比類なき性能を達成した。あらゆる環境下でも同様である。\n",
        encoding="utf-8",
    )

    calibrator = ScopeCalibrator(workspace_root=test_dir, auto_commit=False)
    patches = calibrator.generate_calibrations(target_dir=test_dir)
    assert len(patches) >= 3

    calibrator.apply_calibrations(patches)
    updated = intro.read_text(encoding="utf-8")
    assert "あらゆる環境下で" not in updated
    assert "完全に解決し" not in updated
    assert "比類なき" not in updated
    assert "本評価条件において" in updated
    assert "有効性を大幅に向上させ" in updated
    assert "優れた" in updated

