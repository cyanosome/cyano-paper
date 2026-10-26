# orchestrator/scope_calibrator.py
"""ScopeCalibrator: Area Chair 裁定による主張トーン引下げ (Scope Calibration) パッチ生成・適用器

仕様準拠:
  - ADR-0009: 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定プロトコル
  - ADR-0010: Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の採用
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from services.mcp_hub.tools.patch_tool import PatchTool


@dataclass
class CalibrationPatch:
    """Aider 互換 SEARCH/REPLACE 差分パッチデータクラス"""
    file_path: str
    search_block: str
    replace_block: str
    reason: str


class ScopeCalibrator:
    """Area Chair 裁定による Scope Calibration (主張トーン引下げ) エンジン (ADR-0009)"""

    DOWNGRADE_PATTERNS: List[Tuple[str, str, str]] = [
        (
            r"あらゆる環境下で[^\n。]*?劇的に上回る",
            "本評価条件においてベースラインを上回る",
            "過大主張 (あらゆる環境下) を実証された評価条件に限定",
        ),
        (
            r"あらゆる環境下で",
            "本評価条件において",
            "過大表現 (あらゆる環境下で) を評価条件に限定",
        ),
        (
            r"完全に解決し",
            "有効性を大幅に向上させ",
            "絶対的表現 (完全に解決) を客観的改善表現に修正",
        ),
        (
            r"完全に解決",
            "大幅に改善",
            "絶対的表現の客観的緩和",
        ),
        (
            r"驚異的なスループット向上を達成",
            "処理時間の短縮を達成",
            "主観的強調語の排除と定量的表現への置換",
        ),
        (
            r"100%の精度",
            "高い精度",
            "絶対的精度表現の緩和",
        ),
        (
            r"比類なき",
            "優れた",
            "主観的誇張表現の客観化",
        ),
        (
            r"いかなる状況でも",
            "本実験条件において",
            "絶対的条件表現の緩和",
        ),
        (
            r"完全に防止",
            "大幅に抑制",
            "絶対的断定表現の緩和",
        ),
        (
            r"あらゆる条件下",
            "評価対象の条件下",
            "適用範囲の限定",
        ),
    ]

    def __init__(self, workspace_root: Path, auto_commit: Optional[bool] = None):
        self.workspace_root = workspace_root
        self.patch_tool = PatchTool(workspace_root, auto_commit=auto_commit)

    def generate_calibrations(
        self,
        target_dir: Path,
        anchor_file: Optional[Path] = None,
    ) -> List[CalibrationPatch]:
        """誇張・過大主張を検知し、Aider互換 SEARCH/REPLACE パッチを生成する"""
        patches: List[CalibrationPatch] = []

        files_to_check: List[Path] = []
        for fname in ["01_introduction.md", "06_conclusion.md"]:
            fpath = target_dir / fname
            if fpath.exists():
                files_to_check.append(fpath)

        if anchor_file and anchor_file.exists():
            files_to_check.append(anchor_file)

        # 重複パスの排除
        seen_paths = set()
        unique_files: List[Path] = []
        for fp in files_to_check:
            resolved = fp.resolve()
            if resolved not in seen_paths:
                seen_paths.add(resolved)
                unique_files.append(fp)

        for fpath in unique_files:
            content = fpath.read_text(encoding="utf-8", errors="replace")
            rel_path = (
                str(fpath.relative_to(self.workspace_root))
                if fpath.is_relative_to(self.workspace_root)
                else str(fpath)
            )

            # 各パッチ適用後の状態を逐次シミュレートすることで
            # 後続パッチの SEARCH ブロックがディスク適用時と100%完全一致することを保証
            working_content = content

            for pattern, replacement, reason in self.DOWNGRADE_PATTERNS:
                search_pos = 0
                while True:
                    m = re.search(pattern, working_content[search_pos:])
                    if not m:
                        break

                    m_start = search_pos + m.start()
                    m_end = search_pos + m.end()
                    matched_text = m.group(0)

                    # 1. matched_text 自体が現 working_content 内で一意な場合
                    if working_content.count(matched_text) == 1:
                        patches.append(CalibrationPatch(
                            file_path=rel_path,
                            search_block=matched_text,
                            replace_block=replacement,
                            reason=reason,
                        ))
                        working_content = (
                            working_content[:m_start]
                            + replacement
                            + working_content[m_end:]
                        )
                        search_pos = m_start + len(replacement)
                    else:
                        # 2. 複数一致時は行コンテキストに拡張し、必要に応じて前後行を追加して一意化
                        start_pos = working_content.rfind("\n", 0, m_start)
                        end_pos = working_content.find("\n", m_end)
                        line_start = 0 if start_pos == -1 else start_pos + 1
                        line_end = len(working_content) if end_pos == -1 else end_pos

                        block_start = line_start
                        block_end = line_end

                        # 一意になるまでコンテキスト行を前後に拡張
                        while working_content.count(working_content[block_start:block_end]) > 1:
                            prev_nl = working_content.rfind("\n", 0, block_start - 1)
                            next_nl = working_content.find("\n", block_end + 1)
                            if prev_nl == -1 and next_nl == -1:
                                break
                            if prev_nl != -1:
                                block_start = prev_nl + 1
                            if next_nl != -1:
                                block_end = next_nl
                            else:
                                block_end = len(working_content)

                        block_text = working_content[block_start:block_end]
                        if working_content.count(block_text) == 1:
                            # このブロック内の matched_text 位置を置換
                            rel_match_start = m_start - block_start
                            rel_match_end = m_end - block_start
                            rep_block = (
                                block_text[:rel_match_start]
                                + replacement
                                + block_text[rel_match_end:]
                            )
                            patches.append(CalibrationPatch(
                                file_path=rel_path,
                                search_block=block_text,
                                replace_block=rep_block,
                                reason=reason,
                            ))
                            working_content = (
                                working_content[:block_start]
                                + rep_block
                                + working_content[block_end:]
                            )
                            search_pos = block_start + rel_match_start + len(replacement)
                        else:
                            # 一意化できない場合はスキップして進行
                            search_pos = m_end

        return patches

    def apply_calibrations(self, patches: List[CalibrationPatch]) -> List[Dict[str, Any]]:
        """生成されたパッチを PatchTool を通じて安全に適用する"""
        results = []
        for p in patches:
            res = self.patch_tool.apply_patch(
                file_path=p.file_path,
                search_block=p.search_block,
                replace_block=p.replace_block,
                commit_message=f"fix(scope-calibration): {p.reason}",
            )
            results.append({"patch": p, "result": res})
        return results
