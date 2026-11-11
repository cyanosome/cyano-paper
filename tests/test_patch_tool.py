# tests/test_patch_tool.py - PatchTool (Git/Patch MCP) 単体テスト
from __future__ import annotations

import json
import subprocess
from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.patch_tool import PatchTool, normalize_newlines


@pytest.fixture
def temp_git_repo(tmp_path: Path) -> Path:
    """テスト用の一時 Git ワークスペースを作成"""
    repo = tmp_path / "git_repo"
    repo.mkdir()

    # Git の初期化
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)

    # テスト対象ファイルの作成
    doc_file = repo / "document.md"
    doc_content = (
        "# タイトル\n\n"
        "第一段落の既存テキストです。\n\n"
        "重複する共通文言です。\n\n"
        "第二段落の既存テキストです。\n\n"
        "重複する共通文言です。\n"
    )
    doc_file.write_text(doc_content, encoding="utf-8")

    # 初回コミット
    subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-m", "initial commit"], cwd=str(repo), check=True)

    return repo


def test_preview_patch(temp_git_repo: Path):
    """プレビュー機能と一意完全一致規則の検証"""
    patch_tool = PatchTool(workspace_root=temp_git_repo)
    server = MCPServer("test-patch")
    patch_tool.register(server)

    preview_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "patch_preview")

    # 1. 正常系: 一意一致
    res_ok = preview_func(
        file_path="document.md",
        search_block="第一段落の既存テキストです。",
        replace_block="第一段落の置換後テキストです。",
    )
    assert res_ok["can_apply"] is True
    assert res_ok["match_count"] == 1
    assert "第一段落の置換後テキストです。" in res_ok["diff"]

    # 2. 異常系: 0件一致 (存在しないテキスト)
    res_zero = preview_func(
        file_path="document.md",
        search_block="存在しない行です。",
        replace_block="新しい行。",
    )
    assert res_zero["can_apply"] is False
    assert res_zero["match_count"] == 0
    assert "見つかりません" in res_zero["error"]

    # 3. 異常系: 複数箇所一致 (曖昧)
    res_multi = preview_func(
        file_path="document.md",
        search_block="重複する共通文言です。",
        replace_block="新しい文言。",
    )
    assert res_multi["can_apply"] is False
    assert res_multi["match_count"] == 2
    assert "複数箇所" in res_multi["error"]


def test_apply_patch_and_rollback(temp_git_repo: Path):
    """パッチの安全な適用、自動コミット、およびロールバック機能の検証"""
    patch_tool = PatchTool(workspace_root=temp_git_repo)
    server = MCPServer("test-patch")
    patch_tool.register(server)

    apply_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "patch_apply_search_replace")
    rollback_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "patch_rollback_last")

    doc_file = temp_git_repo / "document.md"

    # 1. パッチ適用 (コミット)
    res_apply = apply_func(
        file_path="document.md",
        search_block="第二段落の既存テキストです。",
        replace_block="第二段落の改訂テキストです。",
        commit_message="fix: update second paragraph",
    )
    assert res_apply["applied"] is True
    assert "第二段落の改訂テキストです。" in doc_file.read_text(encoding="utf-8")

    # 2. ロールバック実行 (git revert HEAD)
    res_rollback = rollback_func()
    assert res_rollback["success"] is True
    # 元のテキストに戻っていること
    assert "第二段落の既存テキストです。" in doc_file.read_text(encoding="utf-8")
    assert "第二段落の改訂テキストです。" not in doc_file.read_text(encoding="utf-8")


def test_directory_traversal_defense(temp_git_repo: Path):
    """ワークスペース外へのアクセスが防御されることの検証"""
    patch_tool = PatchTool(workspace_root=temp_git_repo)
    server = MCPServer("test-patch")
    patch_tool.register(server)

    apply_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "patch_apply_search_replace")

    res = apply_func(
        file_path="../../etc/passwd",
        search_block="root",
        replace_block="hacked",
    )
    assert res["applied"] is False
    assert "不正なファイルパス" in res["error"]


def test_abstract_file_and_anchor_abstract_locked(temp_git_repo: Path):
    """sample_src/00_abstract.md および anchor*.json の structured_abstract 変更が物理拒絶されること"""
    (temp_git_repo / "sample_src").mkdir()
    (temp_git_repo / "sample_src" / "00_abstract.md").write_text(
        "---\nabstract: |\n  確定アブストラクト原文。\n---\n",
        encoding="utf-8",
    )
    (temp_git_repo / "sample_src" / "01_introduction.md").write_text(
        "# はじめに\n\n第1章の本文。\n",
        encoding="utf-8",
    )
    (temp_git_repo / "context").mkdir()
    anchor_obj = {
        "paper_metadata": {
            "structured_abstract": {
                "background": "背景テキストの原文そのままです。",
                "problem": "課題テキストの原文そのままです。",
                "proposed_approach": "提案手法テキストの原文そのままです。",
                "key_results": "結果テキストの原文そのままです。",
                "conclusion": "結論テキストの原文そのままです。",
            }
        },
        "contributions": [{"id": "C1", "target_section_method": "3.1"}],
    }
    anchor_text = json.dumps(anchor_obj, ensure_ascii=False, indent=2) + "\n"
    (temp_git_repo / "context" / "anchor.json").write_text(anchor_text, encoding="utf-8")
    (temp_git_repo / "context" / "anchor.sample.json").write_text(anchor_text, encoding="utf-8")

    patch_tool = PatchTool(workspace_root=temp_git_repo, auto_commit=False)

    # 1. sample_src/00_abstract.md への書き込みは拒絶される
    res_abs = patch_tool.apply_patch(
        "sample_src/00_abstract.md",
        "確定アブストラクト原文。",
        "改変されたアブストラクト。",
    )
    assert res_abs["applied"] is False
    assert "禁止" in res_abs["error"]
    assert "確定アブストラクト原文。" in (temp_git_repo / "sample_src" / "00_abstract.md").read_text(encoding="utf-8")

    # 2. sample_src/01_introduction.md はロックされず編集可能
    res_intro = patch_tool.apply_patch(
        "sample_src/01_introduction.md",
        "第1章の本文。",
        "第1章の改訂本文。",
    )
    assert res_intro["applied"] is True

    # 3. anchor.json / anchor.sample.json の structured_abstract 改変は拒絶される
    for rel_anchor in ["context/anchor.json", "context/anchor.sample.json"]:
        res_anchor_abs = patch_tool.apply_patch(
            rel_anchor,
            '"background": "背景テキストの原文そのままです。"',
            '"background": "改変された背景テキスト。"',
        )
        assert res_anchor_abs["applied"] is False
        assert "ABSTRACT_LOCKED" in res_anchor_abs["error"]

    # 4. anchor.json の contributions 更新は引き続き許可される
    res_anchor_contrib = patch_tool.apply_patch(
        "context/anchor.json",
        '"target_section_method": "3.1"',
        '"target_section_method": "3.1, 3.2"',
    )
    assert res_anchor_contrib["applied"] is True
