# tests/test_index_git_history.py - Git 履歴インデクサー単体・統合テスト
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.engine.bridge.index_git_history import (
    GitCommit,
    extract_milestones,
    generate_history_markdown,
    group_commits_by_scope,
    parse_conventional_commit,
    resolve_repo_path,
)


def test_parse_conventional_commit_with_scope():
    """スコープ付き Conventional Commit の正常パース検証"""
    commit = parse_conventional_commit(
        commit_hash="167d19a12345",
        date="2026-11-05",
        author="Developer",
        subject="feat(ingestion): 大学要覧PDFパーサーの実装",
        body="詳細なパーサーロジックの説明",
    )
    assert commit.commit_hash == "167d19a"
    assert commit.commit_type == "feat"
    assert commit.scope == "ingestion"
    assert commit.description == "大学要覧PDFパーサーの実装"
    assert commit.is_breaking is False
    assert commit.body == "詳細なパーサーロジックの説明"


def test_parse_conventional_commit_breaking_change():
    """破壊的変更フラグ（! および BREAKING CHANGE）の検知検証"""
    commit1 = parse_conventional_commit(
        commit_hash="abcdef123456",
        date="2026-11-01",
        author="Developer",
        subject="refactor(db)!: スキーマの大規模再編",
    )
    assert commit1.is_breaking is True
    assert commit1.commit_type == "refactor"
    assert commit1.scope == "db"

    commit2 = parse_conventional_commit(
        commit_hash="abcdef987654",
        date="2026-11-01",
        author="Developer",
        subject="fix: API互換性の変更",
        body="BREAKING CHANGE: エンドポイントパスを変更しました",
    )
    assert commit2.is_breaking is True


def test_parse_conventional_commit_fallback():
    """規約外コミットメッセージのフォールバック動作検証"""
    commit = parse_conventional_commit(
        commit_hash="112233445566",
        date="2026-10-15",
        author="Developer",
        subject="Merge branch 'main' into dev",
    )
    assert commit.commit_type == "other"
    assert commit.scope is None
    assert commit.description == "Merge branch 'main' into dev"


def test_group_commits_by_scope():
    """スコープ（コンポーネント）別の分類検証"""
    commits = [
        GitCommit("c1", "2026-11-01", "dev", "feat", "ingestion", "desc1", ""),
        GitCommit("c2", "2026-11-02", "dev", "fix", "db", "desc2", ""),
        GitCommit("c3", "2026-11-03", "dev", "feat", "ingestion", "desc3", ""),
        GitCommit("c4", "2026-11-04", "dev", "chore", None, "desc4", ""),
    ]
    grouped = group_commits_by_scope(commits)
    assert len(grouped["ingestion"]) == 2
    assert len(grouped["db"]) == 1
    assert len(grouped["general"]) == 1


def test_extract_milestones():
    """コミットメッセージからのマイルストーン・フェーズ抽出検証"""
    commits = [
        GitCommit("c1", "2026-11-05", "dev", "docs", "ingestion", "Phase 3.5 の要覧解析計画", ""),
        GitCommit("c2", "2026-10-08", "dev", "feat", "backend", "Milestone 6.2.1 準拠の実装", ""),
        GitCommit("c3", "2026-09-11", "dev", "feat", "general", "v3.6 Traefik導入", ""),
        GitCommit("c4", "2026-09-01", "dev", "fix", "db", "軽微な修正", ""),
    ]
    milestones = extract_milestones(commits)
    extracted_names = [m[0] for m in milestones]
    assert "Phase 3.5" in extracted_names
    assert "Milestone 6.2.1" in extracted_names
    assert "v3.6" in extracted_names


def test_generate_history_markdown():
    """Markdown 全文生成の整合性検証"""
    commits = [
        GitCommit("c1", "2026-11-05", "dev", "feat", "ingestion", "要覧パーサー実装", ""),
        GitCommit("c2", "2026-11-04", "dev", "feat", "db", "PostgreSQLローダー実装", ""),
    ]
    md = generate_history_markdown(Path("C:/dev/course-navigator"), commits)

    assert "# Course Navigator 開発変遷・実装履歴 SSOT" in md
    assert "## 1. 開発ブランチ構造と大学別ピボットの変遷" in md
    assert "## 2. 開発マイルストーンとフェーズ変遷" in md
    assert "## 3. コンポーネント別・開発変遷タイムライン" in md
    assert "## 4. 主要な設計決定・アーキテクチャ選定理由" in md
    assert "## 5. 論文執筆（第3章・第4章）における記述指針" in md
    assert "要覧パーサー実装" in md


def test_resolve_repo_path():
    """リポジトリパスの決定論的解決検証"""
    repo = resolve_repo_path()
    assert repo is not None
    assert repo.exists()
    assert (repo / ".git").exists()


def test_cli_dry_run_execution():
    """CLI --dry-run オプションの動作検証"""
    import os

    script_path = Path(__file__).resolve().parent.parent / "backend" / "engine" / "bridge" / "index_git_history.py"
    cmd = [sys.executable, str(script_path), "--dry-run"]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert result.returncode == 0
    assert "Course Navigator" in result.stdout
    assert "SSOT" in result.stdout
    assert "Git" in result.stderr


def test_cli_json_execution():
    """CLI --json --dry-run オプションの動作検証"""
    import os

    script_path = Path(__file__).resolve().parent.parent / "backend" / "engine" / "bridge" / "index_git_history.py"
    cmd = [sys.executable, str(script_path), "--json", "--dry-run", "--max-commits", "5"]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert len(data) <= 5
    assert "commit_hash" in data[0]
    assert "commit_type" in data[0]
