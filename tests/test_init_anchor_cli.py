# tests/test_init_anchor_cli.py - backend/engine/bridge/init_anchor.py CLI 単体テスト
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
import pytest


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def run_cli(*args: str, repo_root: Path) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(repo_root / "backend" / "engine" / "bridge" / "init_anchor.py")] + list(args)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        cmd,
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def test_cli_scaffold_dry_run(repo_root: Path):
    """--scaffold --dry-run が正常終了し、正当な JSON を出力することの検証"""
    res = run_cli("--scaffold", "--dry-run", repo_root=repo_root)
    assert res.returncode == 0, f"CLI実行失敗: {res.stderr}"
    assert "--- [DRY-RUN] 生成された不変コアアンカー ---" in res.stdout
    assert "検証ステータス: PASS" in res.stdout


def test_cli_from_proposal_dry_run(repo_root: Path):
    """--from-proposal projects/course-navi-syllabus/shared/context/research_context.md --dry-run の検証"""
    res = run_cli(
        "--from-proposal",
        "projects/course-navi-syllabus/shared/context/research_context.md",
        "--dry-run",
        repo_root=repo_root,
    )
    assert res.returncode == 0, f"CLI実行失敗: {res.stderr}"
    assert any(w in res.stdout for w in ["カリキュラム", "知識グラフ", "コースナビゲーション", "履修"])
    assert "検証ステータス: PASS" in res.stdout


def test_cli_validate_existing_sample(repo_root: Path):
    """--validate projects/course-navi-syllabus/papers/sig-dbs-2026/anchor.sample.json の検証"""
    res = run_cli(
        "--validate",
        "projects/course-navi-syllabus/papers/sig-dbs-2026/anchor.sample.json",
        repo_root=repo_root,
    )
    assert res.returncode == 0
    assert "PASS:" in res.stdout


def test_cli_validate_nonexistent_file(repo_root: Path):
    """存在しないファイルの --validate で終了コード 2 が返ることの検証"""
    res = run_cli(
        "--validate",
        "context/non_existent_file.json",
        repo_root=repo_root,
    )
    assert res.returncode == 2
    assert "non_existent_file.json" in (res.stdout + res.stderr)


def test_cli_file_generation_and_overwrite_protection(repo_root: Path):
    """CLI によるファイル出力、上書き防止、および --overwrite の検証"""
    out_file = repo_root / "dist" / "cli_test_anchor.json"
    if out_file.exists():
        out_file.unlink()

    try:
        # 1. 新規ファイル作成
        res1 = run_cli(
            "--from-proposal",
            "projects/course-navi-syllabus/shared/context/research_context.md",
            "--output",
            str(out_file),
            repo_root=repo_root,
        )
        assert res1.returncode == 0, f"作成失敗: {res1.stderr}"
        assert out_file.exists()

        # scripts/validate_anchor.py で独立検証
        val_cmd = [sys.executable, str(repo_root / "backend" / "engine" / "guards" / "validate_anchor.py"), str(out_file)]
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        val_res = subprocess.run(val_cmd, cwd=repo_root, capture_output=True, text=True, encoding="utf-8", env=env)
        assert val_res.returncode == 0

        # 2. 上書き防止 (overwrite なし)
        res2 = run_cli(
            "--scaffold",
            "--output",
            str(out_file),
            repo_root=repo_root,
        )
        assert res2.returncode == 1
        assert "ファイル存在エラー" in (res2.stdout + res2.stderr) or "overwrite" in (res2.stdout + res2.stderr)

        # 3. 上書き許可 (--overwrite)
        res3 = run_cli(
            "--scaffold",
            "--output",
            str(out_file),
            "--overwrite",
            repo_root=repo_root,
        )
        assert res3.returncode == 0
        assert "SUCCESS:" in res3.stdout

    finally:
        if out_file.exists():
            out_file.unlink()


def test_cli_src_protection_blocked(repo_root: Path):
    """CLI で src/ 配下を指定した場合にセキュリティ遮断されることの検証"""
    res = run_cli(
        "--scaffold",
        "--output",
        "src/anchor.json",
        "--overwrite",
        repo_root=repo_root,
    )
    assert res.returncode == 1
    assert "[SECURITY_VIOLATION]" in (res.stdout + res.stderr)
    assert not (repo_root / "src" / "anchor.json").exists()
