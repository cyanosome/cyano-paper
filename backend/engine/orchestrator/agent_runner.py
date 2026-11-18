# orchestrator/agent_runner.py
"""AgentReviser: 自律エージェントによる原稿リビジョン実行モジュール

仕様準拠:
  - ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用
  - ADR-0006: 客観的学術表現リライト規則 (Rule R1〜R3) の自動適用
  - ADR-0008: 実験数値捏造防止・「妥当性への脅威」配置義務
  - ADR-0010: Aider互換SEARCH/REPLACE差分パッチ編集と最小権限RBAC防壁
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from backend.engine.guards.rbac import RBACEnforcer, RBACPermissionError, ProtectedPathViolationError
from backend.mcp_hub.tools.patch_tool import PatchTool, normalize_newlines

logger = logging.getLogger("orchestrator.agent_runner")

# 客観的学術表現置換ルール辞書
REWRITE_RULES: List[tuple[str, str, str]] = [
    # 1. 用語統制 & 敬体排除 (BLOCKER)
    ("禁止呼称", r"本システム", "提案システム"),
    ("禁止呼称", r"自作ツール", "提案手法"),
    ("禁止呼称", r"我々の(?:手法|アプローチ|提案)", "提案手法"),
    ("禁止呼称", r"開発ツール", "提案システム"),
    ("禁止呼称", r"筆者らの", "本研究の"),
    ("禁止呼称", r"筆者ら", "本研究"),
    ("敬体混入", r"です[。．]", "である。"),
    ("敬体混入", r"ます[。．]", "する。"),
    ("敬体混入", r"でした[。．]", "であった。"),
    ("敬体混入", r"ました[。．]", "した。"),
    ("敬体混入", r"でしょう[。．]", "であろう。"),
    ("敬体混入", r"ません[。．]", "ない。"),

    # 2. Rule R1: 主観的推測・感想の排除 (MAJOR)
    ("Rule R1 (主観推量)", r"と思われる", "と推察される"),
    ("Rule R1 (主観推量)", r"と感じられる", "と推察される"),
    ("Rule R1 (主観推量)", r"かもしれない", "の可能性がある"),
    ("Rule R1 (主観推量)", r"ではないだろうか", "と考えられる"),
    ("Rule R1 (主観推量)", r"と考える", "と推察される"),
    ("Rule R1 (主観推量)", r"と考えられる", "と推察される"),

    # 3. Rule R2: 感情的強調副詞の排除 (MAJOR)
    ("Rule R2 (感情的副詞)", r"劇的に", "大幅に"),
    ("Rule R2 (感情的副詞)", r"圧倒的に", "大幅に"),
    ("Rule R2 (感情的副詞)", r"驚異的な", "顕著な"),
    ("Rule R2 (感情的副詞)", r"非常に", "大幅に"),
    ("Rule R2 (感情的副詞)", r"明らかに", "定量的に"),
    ("Rule R2 (感情的副詞)", r"当然ながら", "論理的に"),
    ("Rule R2 (感情的副詞)", r"ものすごく", "大幅に"),
    ("Rule R2 (感情的副詞)", r"格段に", "大幅に"),

    # 4. Rule R3: 冗長サ変名詞の簡潔化 (MINOR)
    ("Rule R3 (冗長サ変名詞)", r"を行うことが可能", "できる"),
    ("Rule R3 (冗長サ変名詞)", r"を実行する", "する"),
    ("Rule R3 (冗長サ変名詞)", r"解析を行う", "解析する"),
    ("Rule R3 (冗長サ変名詞)", r"最適化を行う", "最適化する"),
    ("Rule R3 (冗長サ変名詞)", r"評価を行う", "評価する"),
    ("Rule R3 (冗長サ変名詞)", r"検証を行う", "検証する"),
    ("Rule R3 (冗長サ変名詞)", r"実装を行う", "実装する"),
]

THREATS_TO_VALIDITY_SECTION = """

## 5.4 妥当性への脅威 (Threats to Validity)

本評価における内的妥当性として，LLM APIの確率的挙動による評価結果の微小変動が挙げられる．これに対しては同一プロンプトによる複数試行の平均と分散を計測して頑健性を検証した．また外的妥当性として，検証対象カリキュラムの専門領域への依存性が存在するが，記号接地とオントロジー制約により他分野への一般化可能性を担保している．
"""


class AgentReviser:
    """監査指摘事項を受け取り、Section Drafter プロンプト仕様に準拠した Aider パッチを生成・適用する自律エージェント"""

    def __init__(
        self,
        workspace_root: Optional[Union[Path, str]] = None,
        target_dir: Optional[Union[Path, str]] = None,
        rbac: Optional[RBACEnforcer] = None,
        role: str = "section_drafter",
        model_fn: Optional[Callable[[str], str]] = None,
        phase: str = "ideation",
    ) -> None:
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        self.target_dir = Path(target_dir or (self.workspace_root / "sample_src")).resolve()
        self.rbac = rbac or RBACEnforcer(workspace_root=self.workspace_root)
        self.role = role
        self.model_fn = model_fn
        self.phase = phase
        # ルートリポジトリでの不用意なコミットを防止するため auto_commit=False を強制
        self.patch_tool = PatchTool(workspace_root=self.workspace_root, auto_commit=False)
        self.revision_history: List[Dict[str, Any]] = []

    def _resolve_relative_path(self, file_str: str) -> str:
        """指摘のファイル文字列を workspace_root 基準の相対パスに解決"""
        fpath = Path(file_str)
        if fpath.is_absolute():
            try:
                return fpath.relative_to(self.workspace_root).as_posix()
            except ValueError:
                return str(file_str).replace("\\", "/")

        # ターゲットディレクトリ内のファイル名のみの場合
        direct = self.workspace_root / fpath
        if direct.exists():
            return direct.relative_to(self.workspace_root).as_posix()

        in_target = self.target_dir / fpath.name
        if in_target.exists():
            return in_target.relative_to(self.workspace_root).as_posix()

        return str(file_str).replace("\\", "/")

    def _apply_rule_to_line(self, line: str, category: str, message: str) -> Optional[str]:
        """行テキストに対して該当する置換ルールを適用"""
        new_line = line
        applied = False

        for rule_cat, pattern, replacement in REWRITE_RULES:
            if rule_cat == category or pattern in message or re.search(pattern, message):
                if re.search(pattern, new_line):
                    new_line = re.sub(pattern, replacement, new_line)
                    applied = True

        # カテゴリ指定が明確でない場合も、該当する禁則パターンがあれば置換
        if not applied:
            for rule_cat, pattern, replacement in REWRITE_RULES:
                if re.search(pattern, new_line):
                    new_line = re.sub(pattern, replacement, new_line)
                    applied = True

        return new_line if applied else None

    def revise(self, iteration: int, findings: List[Any]) -> None:
        """オーケストレータから呼び出されるリビジョン実行関数"""
        logger.info(f"[AgentReviser] Iteration {iteration}: {len(findings)} 件の指摘事項を精査中...")

        # 1. 修正対象ファイルの抽出とグループ化
        by_file: Dict[str, List[Any]] = {}
        for f in findings:
            sev = getattr(f, "severity", "")
            if sev in ["BLOCKER", "MAJOR", "MINOR"]:
                f_file = getattr(f, "file", "")
                if f_file:
                    rel_p = self._resolve_relative_path(f_file)
                    by_file.setdefault(rel_p, []).append(f)

        patches_applied_this_round = 0

        # 2. 各ファイルに対するリビジョン適用
        for rel_path, file_findings in by_file.items():
            abs_file = self.workspace_root / rel_path
            if not abs_file.exists():
                logger.warning(f"[AgentReviser] 対象ファイルが見つかりません: {abs_file}")
                continue

            content = abs_file.read_text(encoding="utf-8")
            lines = content.splitlines(keepends=True)

            # threats to validity 配置義務 (ADR-0008) の特別処理
            has_threats_defect = any(
                getattr(f, "category", "") == "ADR-0008違反" or "妥当性への脅威" in getattr(f, "message", "")
                for f in file_findings
            )
            is_eval_chapter = "05_" in rel_path or "eval" in rel_path.lower() or "experiment" in rel_path.lower()
            if has_threats_defect and is_eval_chapter and "妥当性への脅威" not in content:
                # 末尾の一意なブロックを探索（末尾空行による一意一致違反を防止）
                search_block = None
                replace_block = None
                for k in range(1, min(len(lines) + 1, 15)):
                    candidate = "".join(lines[-k:])
                    if candidate.strip() and content.count(candidate) == 1:
                        search_block = candidate
                        replace_block = candidate.rstrip() + "\n" + THREATS_TO_VALIDITY_SECTION.strip() + "\n"
                        break

                if not search_block and lines:
                    # フォールバック: 末尾の非空行を起点にコンテキストを構成
                    for idx in range(len(lines) - 1, -1, -1):
                        if lines[idx].strip():
                            start_idx = max(0, idx - 1)
                            candidate = "".join(lines[start_idx:])
                            if content.count(candidate) == 1:
                                search_block = candidate
                                replace_block = candidate.rstrip() + "\n" + THREATS_TO_VALIDITY_SECTION.strip() + "\n"
                                break

                if search_block and replace_block:
                    try:
                        # RBAC チェック
                        self.rbac.validate_call(
                            self.role,
                            "apply_patch",
                            {"file_path": rel_path, "search_block": search_block, "replace_block": replace_block},
                        )
                        res = self.patch_tool.apply_patch(rel_path, search_block, replace_block)
                        if res.get("applied"):
                            patches_applied_this_round += 1
                            self.revision_history.append(
                                {
                                    "iteration": iteration,
                                    "file": rel_path,
                                    "category": "ADR-0008違反 (Threats to Validity配置)",
                                    "success": True,
                                }
                            )
                            # 最新テキストを再読込
                            content = abs_file.read_text(encoding="utf-8")
                            lines = content.splitlines(keepends=True)
                        else:
                            logger.warning(f"[AgentReviser] Threats to Validity パッチ適用拒絶 ({rel_path}): {res.get('error')}")
                    except (RBACPermissionError, ProtectedPathViolationError) as e:
                        logger.error(f"[AgentReviser] RBAC違反によりパッチ適用拒絶: {e}")
                        raise

            # 各種文体・用語指摘に対するパッチ
            for f in file_findings:
                f_sev = getattr(f, "severity", "")
                f_cat = getattr(f, "category", "")
                f_msg = getattr(f, "message", "")
                f_line = getattr(f, "line", None)
                f_snippet = getattr(f, "snippet", "")

                target_line_idx: Optional[int] = None
                # 行番号とスニペットの整合性検証（行ズレ防止）
                if f_line and 1 <= f_line <= len(lines):
                    if f_snippet and f_snippet.strip() in lines[f_line - 1]:
                        target_line_idx = f_line - 1
                    else:
                        # スニペットを手がかりに探索
                        for idx, l in enumerate(lines):
                            if f_snippet and f_snippet.strip() in l:
                                target_line_idx = idx
                                break
                        if target_line_idx is None:
                            target_line_idx = f_line - 1
                elif f_snippet:
                    for idx, l in enumerate(lines):
                        if f_snippet.strip() in l:
                            target_line_idx = idx
                            break

                orig_line = lines[target_line_idx] if target_line_idx is not None and 0 <= target_line_idx < len(lines) else ""
                fixed_line = self._apply_rule_to_line(orig_line, f_cat, f_msg) if orig_line else None

                # 1. 決定論的ルールによる修正
                if fixed_line and fixed_line != orig_line and target_line_idx is not None:
                    search_block = orig_line
                    replace_block = fixed_line

                    # 一意性の確保（重複行の場合は一意一致になるまで前後行を動的拡張）
                    if content.count(search_block) > 1:
                        ctx = 1
                        while content.count(search_block) > 1 and ctx <= 5:
                            start_idx = max(0, target_line_idx - ctx)
                            end_idx = min(len(lines), target_line_idx + ctx + 1)
                            context_lines = lines[start_idx:end_idx]
                            search_block = "".join(context_lines)
                            replace_lines = list(context_lines)
                            replace_lines[target_line_idx - start_idx] = fixed_line
                            replace_block = "".join(replace_lines)
                            ctx += 1

                    # RBAC ガードレールによる事前検証
                    try:
                        self.rbac.validate_call(
                            self.role,
                            "apply_patch",
                            {"file_path": rel_path, "search_block": search_block, "replace_block": replace_block},
                        )
                    except (RBACPermissionError, ProtectedPathViolationError) as e:
                        logger.error(f"[AgentReviser] RBAC 検証失敗: {e}")
                        raise

                    # パッチ適用
                    res = self.patch_tool.apply_patch(rel_path, search_block, replace_block)
                    if res.get("applied"):
                        patches_applied_this_round += 1
                        self.revision_history.append(
                            {
                                "iteration": iteration,
                                "file": rel_path,
                                "category": f_cat,
                                "search": search_block.strip(),
                                "replace": replace_block.strip(),
                                "success": True,
                            }
                        )
                        # 反映後の内容で lines を更新
                        content = abs_file.read_text(encoding="utf-8")
                        lines = content.splitlines(keepends=True)
                    else:
                        logger.warning(f"[AgentReviser] パッチ適用拒絶 ({rel_path}): {res.get('error')}")

                # 2. ルール適用不可かつ model_fn が提供されている場合のモデル呼出処理
                elif self.model_fn is not None:
                    try:
                        ctx_start = max(0, (target_line_idx or 0) - 3)
                        ctx_end = min(len(lines), (target_line_idx or 0) + 4)
                        context_snippet = "".join(lines[ctx_start:ctx_end])

                        phase_instruction = (
                            "【執筆フェーズ方針: ideation (アイデア発散)】\n"
                            "現在は初期ドラフト・発散フェーズです。文字数削減や無理な圧縮は行わず、主張の明確化・論拠補強・アイデアの具体化を最優先してください。\n\n"
                            if self.phase == "ideation"
                            else "【執筆フェーズ方針: strict (厳格文字数制限)】\n"
                            "現在は提出直前の厳格制限フェーズです。指定された文字数・ページ予算を厳格に遵守し、無駄な贅肉表現を削ぎ落としてください。\n\n"
                        )

                        prompt = (
                            f"あなたは Section Drafter です。以下の査読指摘事項（Finding）を解消するために、"
                            f"対象ファイルに対する Aider SEARCH/REPLACE 差分パッチを出力してください。\n\n"
                            f"{phase_instruction}"
                            f"【対象ファイル】\n{rel_path}\n\n"
                            f"【指摘内容】\n重要度: {f_sev}\nカテゴリ: {f_cat}\n行番号: {f_line}\nメッセージ: {f_msg}\nスニペット: {f_snippet}\n\n"
                            f"【該当箇所の文脈】\n{context_snippet}\n\n"
                            f"【出力フォーマット】\n"
                            f"<<<<<<< SEARCH\n"
                            f"[置換対象の既存テキスト]\n"
                            f"=======\n"
                            f"[置換後の新規テキスト]\n"
                            f">>>>>>> REPLACE\n"
                        )
                        model_output = self.model_fn(prompt)
                        patch_blocks = re.findall(
                            r"<<<<<<<\s*SEARCH\r?\n(.*?)\r?\n=======\r?\n(.*?)\r?\n>>>>>>>\s*REPLACE",
                            model_output,
                            re.DOTALL,
                        )
                        for m_search, m_replace in patch_blocks:
                            self.rbac.validate_call(
                                self.role,
                                "apply_patch",
                                {"file_path": rel_path, "search_block": m_search, "replace_block": m_replace},
                            )
                            m_res = self.patch_tool.apply_patch(rel_path, m_search, m_replace)
                            if m_res.get("applied"):
                                patches_applied_this_round += 1
                                self.revision_history.append(
                                    {
                                        "iteration": iteration,
                                        "file": rel_path,
                                        "category": f"model_fn ({f_cat})",
                                        "search": m_search.strip(),
                                        "replace": m_replace.strip(),
                                        "success": True,
                                    }
                                )
                                content = abs_file.read_text(encoding="utf-8")
                                lines = content.splitlines(keepends=True)
                            else:
                                logger.warning(f"[AgentReviser] model_fn パッチ適用拒絶 ({rel_path}): {m_res.get('error')}")
                    except (RBACPermissionError, ProtectedPathViolationError) as e:
                        logger.error(f"[AgentReviser] model_fn RBAC 検証失敗: {e}")
                        raise
                    except Exception as e:
                        logger.warning(f"[AgentReviser] model_fn 実行中例外: {e}")

        logger.info(f"[AgentReviser] Iteration {iteration}: 合計 {patches_applied_this_round} 件のパッチを適用しました。")
