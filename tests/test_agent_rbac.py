# tests/test_agent_rbac.py
"""Unit tests for agents.rbac and agents.subagents

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
  - 本番原稿 'src/' 保護ガードレール (ProtectedPathViolationError)
"""

from pathlib import Path
import pytest

from backend.engine.guards.rbac import (
    ProtectedPathViolationError,
    RBACEnforcer,
    RBACPermissionError,
)
from cli.setup.subagents_config import (
    create_subagent_definitions,
    get_subagent_specs,
    load_prompt,
)


@pytest.fixture
def workspace_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def enforcer(workspace_root: Path) -> RBACEnforcer:
    return RBACEnforcer(workspace_root=workspace_root)


class TestRBACMatrixLoading:
    """RBAC マトリクス読み込みと基本設定のテスト"""

    def test_load_matrix(self, enforcer: RBACEnforcer):
        assert enforcer.matrix is not None
        assert "roles" in enforcer.matrix
        roles = enforcer.roles
        assert "survey_specialist" in roles
        assert "section_drafter" in roles
        assert "peer_reviewer" in roles
        assert "area_chair" in roles

    def test_nonexistent_matrix(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            RBACEnforcer(matrix_path=tmp_path / "nonexistent.yaml")

    def test_unknown_role_raises_error(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="未知のエージェントロール"):
            enforcer.check_tool_permission("unknown_role", "system_info")


class TestSurveySpecialistPermissions:
    """Survey & Citation Specialist の権限分離テスト (読取専用・文献特化)"""

    def test_allowed_tools(self, enforcer: RBACEnforcer):
        role = "survey_specialist"
        assert enforcer.check_tool_permission(role, "search_bibtex") is True
        assert enforcer.check_tool_permission(role, "bibtex_search_citations") is True
        assert enforcer.check_tool_permission(role, "get_bibtex_entry") is True
        assert enforcer.check_tool_permission(role, "bibtex_get_citation") is True
        assert enforcer.check_tool_permission(role, "verify_citations") is True
        assert enforcer.check_tool_permission(role, "system_info") is True

    def test_denied_tools(self, enforcer: RBACEnforcer):
        role = "survey_specialist"
        assert enforcer.check_tool_permission(role, "apply_patch") is False
        assert enforcer.check_tool_permission(role, "patch_apply_search_replace") is False
        assert enforcer.check_tool_permission(role, "rollback_patch") is False
        assert enforcer.check_tool_permission(role, "query_experiment_metrics") is False

    def test_validate_call_denied_tool(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="実行権限がありません"):
            enforcer.validate_call("survey_specialist", "apply_patch", {"file_path": "sample_src/02_related_work.md"})

    def test_write_paths_forbidden(self, enforcer: RBACEnforcer):
        role = "survey_specialist"
        # 読取専用エージェントは一切の書き込みが不可
        assert enforcer.check_path_permission(role, "sample_src/02_related_work.md", is_write=True) is False


class TestSectionDrafterPermissions:
    """Section Drafter の権限分離テスト (担当章パッチのみ・外部検索不可)"""

    def test_allowed_tools(self, enforcer: RBACEnforcer):
        role = "section_drafter"
        assert enforcer.check_tool_permission(role, "query_experiment_metrics") is True
        assert enforcer.check_tool_permission(role, "metrics_query_readonly") is True
        assert enforcer.check_tool_permission(role, "get_experiment_summary") is True
        assert enforcer.check_tool_permission(role, "verify_claim_metric") is True
        assert enforcer.check_tool_permission(role, "search_bibtex") is True
        assert enforcer.check_tool_permission(role, "preview_patch") is True
        assert enforcer.check_tool_permission(role, "apply_patch") is True

    def test_denied_tools(self, enforcer: RBACEnforcer):
        role = "section_drafter"
        assert enforcer.check_tool_permission(role, "rollback_patch") is False
        assert enforcer.check_tool_permission(role, "build_paper_word") is False

    def test_allowed_write_paths(self, enforcer: RBACEnforcer):
        role = "section_drafter"
        # 担当セクション (01〜06) への書き込みは許可
        assert enforcer.check_path_permission(role, "sample_src/01_introduction.md", is_write=True) is True
        assert enforcer.check_path_permission(role, "sample_src/03_proposed_method.md", is_write=True) is True
        assert enforcer.check_path_permission(role, "sample_src/05_evaluation.md", is_write=True) is True
        assert enforcer.check_path_permission(role, "dist/preview.docx", is_write=True) is True

    def test_forbidden_write_paths(self, enforcer: RBACEnforcer):
        role = "section_drafter"
        # 00_abstract.md は物理ロック対象のため ProtectedPathViolationError が送出される
        with pytest.raises(ProtectedPathViolationError):
            enforcer.check_path_permission(role, "sample_src/00_abstract.md", is_write=True)
        # bib/references.bib は forbidden_paths に該当
        assert enforcer.check_path_permission(role, "bib/references.bib", is_write=True) is False
        # context/schema は forbidden_paths に該当
        assert enforcer.check_path_permission(role, "templates/schemas/anchor.schema.json", is_write=True) is False


class TestPeerReviewerPermissions:
    """Peer Reviewer の権限分離テスト (完全読取専用・原稿直接変更不可)"""

    def test_allowed_tools(self, enforcer: RBACEnforcer):
        role = "peer_reviewer"
        assert enforcer.check_tool_permission(role, "verify_citations") is True
        assert enforcer.check_tool_permission(role, "query_experiment_metrics") is True
        assert enforcer.check_tool_permission(role, "estimate_page_budget") is True

    def test_denied_tools(self, enforcer: RBACEnforcer):
        role = "peer_reviewer"
        assert enforcer.check_tool_permission(role, "apply_patch") is False
        assert enforcer.check_tool_permission(role, "patch_apply_search_replace") is False
        assert enforcer.check_tool_permission(role, "rollback_patch") is False

    def test_manuscript_write_forbidden(self, enforcer: RBACEnforcer):
        role = "peer_reviewer"
        # 原稿ファイルへの直接書き込みは完全拒絶
        assert enforcer.check_path_permission(role, "sample_src/01_introduction.md", is_write=True) is False
        # reviews/ への書き込みは許可
        assert enforcer.check_path_permission(role, "reviews/review_01.md", is_write=True) is True


class TestAreaChairPermissions:
    """Lead Architect / Area Chair の統括権限テスト"""

    def test_allowed_tools(self, enforcer: RBACEnforcer):
        role = "area_chair"
        assert enforcer.check_tool_permission(role, "search_bibtex") is True
        assert enforcer.check_tool_permission(role, "apply_patch") is True
        assert enforcer.check_tool_permission(role, "rollback_patch") is True
        assert enforcer.check_tool_permission(role, "build_paper_word") is True

    def test_allowed_write_paths(self, enforcer: RBACEnforcer):
        role = "area_chair"
        assert enforcer.check_path_permission(role, "sample_src/01_introduction.md", is_write=True) is True
        assert enforcer.check_path_permission(role, "dist/paper_draft.docx", is_write=True) is True
        assert enforcer.check_path_permission(role, "reviews/verdict.md", is_write=True) is True
        assert enforcer.check_path_permission(role, "context/anchor.json", is_write=True) is True


class TestProtectedPathSrcViolation:
    """本番原稿ディレクトリ 'src/' および外部実装資産 'external/' に対する恒久ガードレール (ProtectedPathViolationError) のテスト"""

    @pytest.mark.parametrize("role", ["survey_specialist", "section_drafter", "peer_reviewer", "area_chair"])
    def test_src_write_raises_protected_violation(self, enforcer: RBACEnforcer, role: str):
        # 相対パスでの書き込み試行 (src)
        with pytest.raises(ProtectedPathViolationError, match="本番原稿ディレクトリ 'src/' への書き込みは全ロールで永久に禁止されています"):
            enforcer.check_path_permission(role, "src/01_introduction.md", is_write=True)

        # validate_path 経由での試行
        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_path(role, "src/03_proposed_method.md", is_write=True)

        # validate_call (tools/call) 経由での試行 (全ロールで src への書き込みは例外発火)
        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_call(
                role,
                "apply_patch",
                {"file_path": "src/05_evaluation.md", "search_block": "a", "replace_block": "b"},
            )

    @pytest.mark.parametrize("role", ["survey_specialist", "section_drafter", "peer_reviewer", "area_chair"])
    def test_external_write_raises_protected_violation(self, enforcer: RBACEnforcer, role: str):
        # external/ 配下のファイルへの書き込み試行 (Milestone 6.2.1 ガードレール)
        with pytest.raises(ProtectedPathViolationError, match="保護ディレクトリ 'external/' への書き込みは全ロールで永久に禁止されています"):
            enforcer.check_path_permission(role, "external/course-navigator/backend/src/api/main.py", is_write=True)

        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_call(
                role,
                "apply_patch",
                {"file_path": "external/course-navigator/compose.yaml", "search_block": "a", "replace_block": "b"},
            )

    def test_src_and_external_read_permitted(self, enforcer: RBACEnforcer):
        # 読取アクセス (is_write=False) は例外を発生させず正常に許可される
        assert enforcer.check_path_permission("section_drafter", "src/01_introduction.md", is_write=False) is True
        assert enforcer.check_path_permission("section_drafter", "external/course-navigator/compose.yaml", is_write=False) is True

    def test_traversal_to_src_raises_protected_violation(self, enforcer: RBACEnforcer):
        # sample_src からの相対トラバーサルによる src への書き込み試行
        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_call(
                "area_chair",
                "apply_patch",
                {"file_path": "sample_src/../src/01_introduction.md", "search_block": "a", "replace_block": "b"},
            )

    def test_case_insensitive_src_raises_protected_violation(self, enforcer: RBACEnforcer):
        # 大文字・混在文字での src ディレクトリ書き込み試行
        with pytest.raises(ProtectedPathViolationError):
            enforcer.check_path_permission("area_chair", "SRC/01_introduction.md", is_write=True)
        with pytest.raises(ProtectedPathViolationError):
            enforcer.check_path_permission("section_drafter", "sRc/03_proposed_method.md", is_write=True)

    @pytest.mark.parametrize("role", ["survey_specialist", "section_drafter", "peer_reviewer", "area_chair"])
    def test_sample_abstract_write_raises_protected_violation(self, enforcer: RBACEnforcer, role: str):
        """確定アブストラクト sample_src/00_abstract.md への書き込みが全ロールで物理遮断されること"""
        with pytest.raises(ProtectedPathViolationError, match="確定アブストラクト 'sample_src/00_abstract.md'"):
            enforcer.check_path_permission(role, "sample_src/00_abstract.md", is_write=True)
        with pytest.raises(ProtectedPathViolationError):
            enforcer.validate_call(
                role,
                "patch_apply_search_replace",
                {"file_path": "sample_src/../sample_src/00_abstract.md", "search_block": "a", "replace_block": "b"},
            )
        with pytest.raises(ProtectedPathViolationError):
            enforcer.check_path_permission(role, "SAMPLE_SRC/00_ABSTRACT.MD", is_write=True)

    def test_intro_remains_writable_without_abstract_lock(self, enforcer: RBACEnforcer):
        """第1章 01_introduction.md 自体はロックされず執筆可能のままであること"""
        assert enforcer.check_path_permission("section_drafter", "sample_src/01_introduction.md", is_write=True) is True
        assert enforcer.check_path_permission("area_chair", "sample_src/01_introduction.md", is_write=True) is True


class TestDirectoryTraversalDefense:
    """ディレクトリトラバーサル攻撃防御テスト"""

    def test_outside_workspace_path_rejected(self, enforcer: RBACEnforcer):
        outside_path = "../../outside_file.md"
        assert enforcer.check_path_permission("section_drafter", outside_path, is_write=True) is False
        with pytest.raises(RBACPermissionError, match="ワークスペース外"):
            enforcer.validate_path("section_drafter", outside_path, is_write=True)


class TestSubagentSpecs:
    """Antigravity サブエージェント定義仕様のテスト"""

    def test_get_subagent_specs(self, workspace_root: Path):
        specs = get_subagent_specs(workspace_root)
        assert len(specs) == 4
        assert "survey-specialist" in specs
        assert "section-drafter" in specs
        assert "peer-reviewer" in specs
        assert "area-chair" in specs

        # Survey specialist spec
        survey = specs["survey-specialist"]
        assert survey.enable_write_tools is False
        assert survey.enable_mcp_tools is True
        assert survey.enable_subagent_tools is False
        assert len(survey.system_prompt) > 0

        # Section drafter spec
        drafter = specs["section-drafter"]
        assert drafter.enable_write_tools is True
        assert drafter.enable_mcp_tools is True

        # Peer reviewer spec
        reviewer = specs["peer-reviewer"]
        assert reviewer.enable_write_tools is False

        # Area chair spec
        ac = specs["area-chair"]
        assert ac.enable_write_tools is True
        assert ac.enable_subagent_tools is True

    def test_create_subagent_definitions(self, workspace_root: Path):
        defs = create_subagent_definitions(workspace_root)
        assert len(defs) == 4
        for agent_id, data in defs.items():
            assert "agent_id" in data
            assert "role" in data
            assert "system_prompt" in data
            assert "allowed_tools" in data

    def test_load_prompt(self, workspace_root: Path):
        content = load_prompt("survey_specialist", workspace_root)
        assert "Survey & Citation Specialist" in content


class TestRoleNormalization:
    """ロール名の柔軟な表記揺れ正規化テスト (kebab-case, Title Case -> snake_case)"""

    def test_kebab_case_roles(self, enforcer: RBACEnforcer):
        assert enforcer.check_tool_permission("survey-specialist", "search_bibtex") is True
        assert enforcer.check_tool_permission("section-drafter", "apply_patch") is True
        assert enforcer.check_tool_permission("peer-reviewer", "verify_citations") is True
        assert enforcer.check_tool_permission("area-chair", "build_paper_word") is True

    def test_title_case_roles(self, enforcer: RBACEnforcer):
        assert enforcer.check_tool_permission("Survey Specialist", "search_bibtex") is True
        assert enforcer.check_tool_permission("Section Drafter", "apply_patch") is True
        assert enforcer.check_tool_permission("Peer Reviewer", "verify_citations") is True
        assert enforcer.check_tool_permission("Area Chair", "build_paper_word") is True


class TestPatchToolPathValidation:
    """パッチ操作系ツールにおける引数・ファイルパス必須検証テスト"""

    def test_apply_patch_requires_arguments(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="引数辞書の指定が必須"):
            enforcer.validate_call("section_drafter", "apply_patch", None)

    def test_apply_patch_requires_target_file(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="対象ファイルパス引数の指定が必須"):
            enforcer.validate_call("section_drafter", "apply_patch", {})

    def test_empty_target_file_rejected(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="対象ファイルパス引数の指定が必須"):
            enforcer.validate_call("section_drafter", "apply_patch", {"file_path": "  "})

    def test_preview_patch_requires_target_file(self, enforcer: RBACEnforcer):
        with pytest.raises(RBACPermissionError, match="対象ファイルパス引数の指定が必須"):
            enforcer.validate_call("section_drafter", "preview_patch", {})
