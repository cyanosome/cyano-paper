# tests/test_writing_phase.py
"""執筆フェーズ制御 (ideation vs. strict) のユニットテスト

検証内容:
1. scripts/audit_paper.py:
   - ideation フェーズ: 文字数超過が INFO となり MAJOR 欠陥にならない
   - strict フェーズ: 文字数超過が MAJOR 欠陥となり、欠陥スコア U(t) に反映される
2. services/mcp_hub/tools/pandoc_tool.py:
   - pandoc_get_writing_phase / pandoc_set_writing_phase の動作
   - pandoc_check_page_budget におけるフェーズ考慮とステータス返却
3. orchestrator/state_machine.py:
   - ConvergenceOrchestrator が phase 引数を正しく受け取り伝播すること
"""

from __future__ import annotations

from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer

from backend.engine.audit.audit_paper import PaperAuditor, ChapterBudget
from backend.mcp_hub.tools.pandoc_tool import PandocTool
from backend.engine.orchestrator.state_machine import ConvergenceOrchestrator


def test_audit_paper_phase_behavior(tmp_path: Path) -> None:
    """audit_paper.py において ideation と strict で超過時の重大度が分岐することをテスト"""
    # テスト用マークダウンファイル作成（100文字超）
    sample_file = tmp_path / "01_intro.md"
    long_content = "これはテスト用の導入文です。" * 20  # 約260文字
    sample_file.write_text(long_content, encoding="utf-8")

    # 上限を100文字に設定
    budget = ChapterBudget(
        file_name="01_intro.md",
        title="はじめに",
        min_chars=10,
        max_chars=100,
        target_page=0.9,
    )

    # 1. ideation フェーズの検証
    auditor_ideation = PaperAuditor(repo_root=tmp_path, target_dir=".", phase="ideation")
    auditor_ideation.budgets = [budget]
    auditor_ideation.audit_chapter_file(budget)

    budget_findings_ideation = [
        f for f in auditor_ideation.findings if f.category == "バジェット参考"
    ]
    assert len(budget_findings_ideation) == 1
    assert budget_findings_ideation[0].severity == "INFO"
    majors_ideation = [f for f in auditor_ideation.findings if f.severity == "MAJOR"]
    assert len(majors_ideation) == 0

    # 2. strict フェーズの検証
    auditor_strict = PaperAuditor(repo_root=tmp_path, target_dir=".", phase="strict")
    auditor_strict.budgets = [budget]
    auditor_strict.audit_chapter_file(budget)

    budget_findings_strict = [
        f for f in auditor_strict.findings if f.category == "バジェット超過"
    ]
    assert len(budget_findings_strict) == 1
    assert budget_findings_strict[0].severity == "MAJOR"
    majors_strict = [f for f in auditor_strict.findings if f.severity == "MAJOR"]
    assert len(majors_strict) == 1


def test_pandoc_phase_mcp_tools() -> None:
    """MCP ツールのフェーズ取得・切り替えおよびページバジェットチェックの検証"""
    repo_root = Path(__file__).resolve().parent.parent
    tool = PandocTool(workspace_root=repo_root)
    server = MCPServer("test-phase-server")
    tool.register(server)

    get_phase_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_get_writing_phase")
    set_phase_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_set_writing_phase")
    check_budget_fn = next(t.fn for t in server._tool_manager.list_tools() if t.name == "pandoc_check_page_budget")

    orig_phase = get_phase_fn().get("phase")
    try:
        # 1. strict へ切り替え
        res_set = set_phase_fn(phase="strict")
        assert res_set.get("success") is True
        assert res_set.get("phase") == "strict"

        res_get = get_phase_fn()
        assert res_get.get("phase") == "strict"
        assert res_get.get("is_ideation") is False

        # 2. ideation へ戻す
        res_set2 = set_phase_fn(phase="ideation")
        assert res_set2.get("success") is True
        assert res_set2.get("phase") == "ideation"

        res_get2 = get_phase_fn()
        assert res_get2.get("phase") == "ideation"
        assert res_get2.get("is_ideation") is True

        # 不正なフェーズ名に対するバリデーション
        res_invalid = set_phase_fn(phase="invalid_phase")
        assert res_invalid.get("success") is False
        assert "error" in res_invalid

        # 3. check_page_budget におけるフェーズ考慮の検証
        # ideation 明示指定
        res_budget_ideation = check_budget_fn(target_dir="sample_src", phase="ideation")
        assert res_budget_ideation.get("phase") == "ideation"
        assert res_budget_ideation.get("is_strictly_enforced") is False

        # strict 明示指定
        res_budget_strict = check_budget_fn(target_dir="sample_src", phase="strict")
        assert res_budget_strict.get("phase") == "strict"
        assert res_budget_strict.get("is_strictly_enforced") is True

    finally:
        # 初期状態に必ず戻す
        if orig_phase in ["ideation", "strict"]:
            set_phase_fn(phase=orig_phase)


def test_orchestrator_phase_propagation(tmp_path: Path) -> None:
    """ConvergenceOrchestrator が phase 引数を正しく受け取り伝播することをテスト"""
    dummy_anchor = tmp_path / "anchor.json"
    dummy_anchor.write_text("{}", encoding="utf-8")

    orch = ConvergenceOrchestrator(
        workspace_root=tmp_path,
        target_dir=tmp_path,
        anchor_file=dummy_anchor,
        phase="strict",
    )
    assert orch.phase == "strict"

    # デフォルトの phase ("ideation") の確認
    orch_default = ConvergenceOrchestrator(
        workspace_root=tmp_path,
        target_dir=tmp_path,
        anchor_file=dummy_anchor,
    )
    assert orch_default.phase == "ideation"
