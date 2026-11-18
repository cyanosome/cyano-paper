# agents/rbac.py
"""RBACEnforcer: エージェントロール別最小権限アクセス制御 (Least Privilege) エンジン

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
  - ADR-0009: 収束制御・ステートマシン
  - 本番原稿ディレクトリ 'src/' の完全保護ガードレール (ProtectedPathViolationError)
"""

from __future__ import annotations

import fnmatch
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

import yaml

logger = logging.getLogger("agents.rbac")


class RBACPermissionError(Exception):
    """RBAC 権限違反例外"""
    pass


class ProtectedPathViolationError(RBACPermissionError):
    """保護対象ディレクトリ (src/ 等) への書き込み試行に対する致命的違反例外"""
    pass


# ツール名エイリアス対応表（抽象名 ↔ FastMCP 実装名）
TOOL_ALIASES: Dict[str, Set[str]] = {
    "search_bibtex": {"search_bibtex", "bibtex_search_citations"},
    "bibtex_search_citations": {"search_bibtex", "bibtex_search_citations"},
    "get_bibtex_entry": {"get_bibtex_entry", "bibtex_get_citation"},
    "bibtex_get_citation": {"get_bibtex_entry", "bibtex_get_citation"},
    "verify_citations": {"verify_citations", "bibtex_validate_citations_in_text"},
    "bibtex_validate_citations_in_text": {"verify_citations", "bibtex_validate_citations_in_text"},
    "list_citations": {"list_citations", "bibtex_list_citations"},
    "bibtex_list_citations": {"list_citations", "bibtex_list_citations"},
    "query_experiment_metrics": {"query_experiment_metrics", "metrics_query_readonly"},
    "metrics_query_readonly": {"query_experiment_metrics", "metrics_query_readonly"},
    "get_experiment_summary": {"get_experiment_summary", "metrics_get_experiment_summary"},
    "metrics_get_experiment_summary": {"get_experiment_summary", "metrics_get_experiment_summary"},
    "verify_claim_metric": {"verify_claim_metric", "metrics_verify_claim_value"},
    "metrics_verify_claim_value": {"verify_claim_metric", "metrics_verify_claim_value"},
    "inspect_draft": {"inspect_draft", "pandoc_inspect_draft"},
    "pandoc_inspect_draft": {"inspect_draft", "pandoc_inspect_draft"},
    "estimate_page_budget": {"estimate_page_budget", "pandoc_check_page_budget"},
    "pandoc_check_page_budget": {"estimate_page_budget", "pandoc_check_page_budget"},
    "build_paper_word": {"build_paper_word", "pandoc_build_draft"},
    "pandoc_build_draft": {"build_paper_word", "pandoc_build_draft"},
    "preview_patch": {"preview_patch", "patch_preview"},
    "patch_preview": {"preview_patch", "patch_preview"},
    "apply_patch": {"apply_patch", "patch_apply_search_replace"},
    "patch_apply_search_replace": {"apply_patch", "patch_apply_search_replace"},
    "rollback_patch": {"rollback_patch", "patch_rollback_last"},
    "patch_rollback_last": {"rollback_patch", "patch_rollback_last"},
    "anchor_validate_draft": {"anchor_validate_draft"},
    "anchor_generate_scaffold": {"anchor_generate_scaffold"},
    "anchor_extract_from_proposal": {"anchor_extract_from_proposal"},
    "anchor_commit_immutable": {"anchor_commit_immutable"},
    "novelty_search_candidates": {"novelty_search_candidates"},
    "novelty_assess_threats": {"novelty_assess_threats"},
    "novelty_generate_triage_report": {"novelty_generate_triage_report"},
    "literature_search_for_chapters": {"literature_search_for_chapters"},
    "literature_resolve_bibtex": {"literature_resolve_bibtex"},
    "literature_stage_candidate": {"literature_stage_candidate"},
    "literature_list_candidates": {"literature_list_candidates"},
    "literature_promote_candidates": {"literature_promote_candidates"},
    "literature_build_chapter_evidence_pack": {"literature_build_chapter_evidence_pack"},
    "system_info": {"system_info"},
}

WRITE_TOOL_NAMES: Set[str] = {
    "apply_patch",
    "patch_apply_search_replace",
    "rollback_patch",
    "patch_rollback_last",
    "anchor_commit_immutable",
}

PATCH_PATH_REQUIRED_TOOLS: Set[str] = {
    "apply_patch",
    "patch_apply_search_replace",
    "preview_patch",
    "patch_preview",
    "anchor_commit_immutable",
}


class RBACEnforcer:
    """宣言的 RBAC マトリクスに基づくツール実行・パスアクセス検証ガードレール"""

    def __init__(
        self,
        matrix_path: Optional[Union[Path, str]] = None,
        workspace_root: Optional[Union[Path, str]] = None,
    ) -> None:
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        if matrix_path is None:
            default_path = self.workspace_root / ".agents" / "rbac_matrix.yaml"
            pkg_default = Path(__file__).resolve().parents[3] / ".agents" / "rbac_matrix.yaml"
            self.matrix_path = default_path if default_path.exists() else pkg_default
        else:
            self.matrix_path = Path(matrix_path)
            if not self.matrix_path.is_absolute():
                self.matrix_path = (self.workspace_root / self.matrix_path).resolve()

        self.matrix: Dict[str, Any] = self.load_matrix(self.matrix_path)

    def load_matrix(self, matrix_path: Union[Path, str]) -> Dict[str, Any]:
        """YAML ファイルから RBAC ポリシーマトリクスを読み込む"""
        p = Path(matrix_path)
        if not p.exists():
            raise FileNotFoundError(f"RBAC マトリクスファイルが見つかりません: {p}")

        text = p.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
        if not isinstance(data, dict) or "roles" not in data:
            raise ValueError(f"不正な RBAC マトリクス形式です: {p}")

        return data

    @property
    def roles(self) -> Dict[str, Any]:
        return self.matrix.get("roles", {})

    def _canonicalize_role(self, role: str) -> str:
        """ロール名を正規化（kebab-case, Title Case -> snake_case）"""
        return role.strip().lower().replace(" ", "_").replace("-", "_")

    def _get_role_config(self, role: str) -> Dict[str, Any]:
        c_role = self._canonicalize_role(role)
        if c_role not in self.roles:
            raise RBACPermissionError(f"未知のエージェントロールです: '{role}'")
        return self.roles[c_role]

    def _normalize_rel_path(self, path: Union[str, Path]) -> str:
        """パスを workspace_root 基準の POSIX 相対パス (スラッシュ区切り) に正規化。
        Windows ジャンクション (external/ 等) が物理リンク先に解決されてワークスペース外と誤判定されるのを防ぐため、
        まず論理的正規化 (normpath) を行い、トラバーサル脱出を安全に検知する。
        """
        p = Path(path)
        try:
            if p.is_absolute():
                norm = os.path.normpath(str(p))
            else:
                norm = os.path.normpath(os.path.join(str(self.workspace_root), str(p)))

            ws_str = os.path.normpath(str(self.workspace_root))

            norm_lower = norm.lower()
            ws_lower = ws_str.lower()

            if norm_lower == ws_lower:
                return "."
            if norm_lower.startswith(ws_lower + os.sep.lower()) or norm_lower.startswith(ws_lower + "/"):
                rel = os.path.relpath(norm, ws_str)
                return Path(rel).as_posix()

            return "__OUTSIDE_WORKSPACE__"
        except Exception:
            return "__OUTSIDE_WORKSPACE__"

    def _matches_pattern(self, rel_path: str, pattern: str) -> bool:
        """glob / prefix パターンマッチング"""
        if pattern.endswith("/**"):
            prefix = pattern[:-3]
            if rel_path == prefix or rel_path.startswith(prefix + "/"):
                return True
        if fnmatch.fnmatch(rel_path, pattern):
            return True
        if rel_path == pattern:
            return True
        return False

    def check_tool_permission(self, role: str, tool_name: str) -> bool:
        """指定されたロールが対象ツールを実行可能か判定する"""
        role_cfg = self._get_role_config(role)

        # エイリアス集合を展開
        synonyms = TOOL_ALIASES.get(tool_name, {tool_name})

        # 1. denied_tools の明示的拒絶チェック
        denied_tools = set(role_cfg.get("denied_tools", []))
        if any(syn in denied_tools for syn in synonyms):
            return False

        # 2. allowed_tools のホワイトリスト照合
        allowed_tools = set(role_cfg.get("allowed_tools", []))
        if any(syn in allowed_tools for syn in synonyms):
            return True

        return False

    def _assert_not_protected_path(self, rel_path: str, raw_path: Union[str, Path]) -> None:
        """保護対象パス (src/, external/, bib/verified_references.bib, sample_src/00_abstract.md) への書き込みを遮断する"""
        parts = [part.lower() for part in Path(rel_path).parts]
        rel_posix = rel_path.lower().lstrip("./")
        if (parts and parts[0] == "src") or rel_posix == "src" or rel_posix.startswith("src/"):
            raise ProtectedPathViolationError(
                f"本番原稿ディレクトリ 'src/' への書き込みは全ロールで永久に禁止されています: {raw_path}"
            )
        if (parts and parts[0] == "external") or rel_posix == "external" or rel_posix.startswith("external/"):
            raise ProtectedPathViolationError(
                f"保護ディレクトリ 'external/' への書き込みは全ロールで永久に禁止されています: {raw_path}"
            )
        if rel_posix == "bib/verified_references.bib":
            raise ProtectedPathViolationError(
                f"人間検証済み文献SSOT 'bib/verified_references.bib' への書き込みは全ロールで永久に禁止されています: {raw_path}"
            )
        if rel_posix == "sample_src/00_abstract.md":
            raise ProtectedPathViolationError(
                f"確定アブストラクト 'sample_src/00_abstract.md' は不変SSOTとして物理ロックされており、全ロールで永久に禁止されています: {raw_path}"
            )

    def check_path_permission(
        self,
        role: str,
        path: Union[str, Path],
        is_write: bool = False,
        raise_on_violation: bool = False,
    ) -> bool:
        """指定ロールによる対象パスへのアクセス権限を判定する。
        is_write=True の場合、'src/' 配下等への書き込みは常に ProtectedPathViolationError を送出する。
        """
        role_cfg = self._get_role_config(role)
        rel_path = self._normalize_rel_path(path)

        if rel_path == "__OUTSIDE_WORKSPACE__":
            if raise_on_violation:
                raise RBACPermissionError(f"ワークスペース外のパスへのアクセスは拒絶されます: {path}")
            return False

        # 読取専用アクセス (is_write=False)
        if not is_write:
            return True

        # 書込アクセス (is_write=True)
        # 1. 保護対象パスガードレール (全ロール例外なく拒絶)
        self._assert_not_protected_path(rel_path, path)

        # 2. forbidden_paths によるブラックリスト照合
        forbidden_patterns = role_cfg.get("forbidden_paths", [])
        for pattern in forbidden_patterns:
            if self._matches_pattern(rel_path, pattern):
                if raise_on_violation:
                    raise RBACPermissionError(
                        f"ロール '{role}' にとってパス '{rel_path}' は禁止パス ({pattern}) に該当します。"
                    )
                return False

        # 3. allowed_write_paths によるホワイトリスト照合
        allowed_patterns = role_cfg.get("allowed_write_paths", [])
        for pattern in allowed_patterns:
            if self._matches_pattern(rel_path, pattern):
                return True

        if raise_on_violation:
            raise RBACPermissionError(
                f"ロール '{role}' にはパス '{rel_path}' への書込権限が付与されていません。"
            )
        return False

    def validate_path(self, role: str, path: Union[str, Path], is_write: bool = False) -> None:
        """check_path_permission を実行し、拒絶時に例外を送出する"""
        self.check_path_permission(role, path, is_write=is_write, raise_on_violation=True)

    def validate_call(
        self,
        role: str,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
    ) -> None:
        """エージェントからの tools/call 要求を検証し、権限違反時に例外を送出する。"""
        synonyms = TOOL_ALIASES.get(tool_name, {tool_name})
        is_write_tool = bool(synonyms & WRITE_TOOL_NAMES)
        is_patch_tool = bool(synonyms & PATCH_PATH_REQUIRED_TOOLS)

        target_file = None
        if arguments and isinstance(arguments, dict):
            target_file = (
                arguments.get("file_path")
                or arguments.get("path")
                or arguments.get("target_file")
                or arguments.get("file")
            )

        # パッチ・編集操作系ツールは target_file 引数の指定が必須
        if is_patch_tool:
            if arguments is None or not isinstance(arguments, dict):
                raise RBACPermissionError(f"ツール '{tool_name}' の実行には引数辞書の指定が必須です。")
            if not target_file or not str(target_file).strip():
                raise RBACPermissionError(f"ツール '{tool_name}' には対象ファイルパス引数の指定が必須です。")

        # 1. 書込系ツールにおける保護パス ('src/', 'external/', 'bib/verified_references.bib') ガードレール最優先検査
        if is_write_tool and target_file:
            rel_path = self._normalize_rel_path(target_file)
            self._assert_not_protected_path(rel_path, target_file)

        # 2. ツール実行権限の照合
        if not self.check_tool_permission(role, tool_name):
            raise RBACPermissionError(
                f"ロール '{role}' にはツール '{tool_name}' の実行権限がありません。"
            )

        # 3. 書込系ツールのロール権限およびパス検証
        if is_write_tool:
            role_cfg = self._get_role_config(role)
            if not role_cfg.get("can_apply_patches", False):
                raise RBACPermissionError(
                    f"ロール '{role}' はパッチ適用権限 (can_apply_patches=False) を持っていません。"
                )

            if target_file:
                self.validate_path(role, target_file, is_write=True)
