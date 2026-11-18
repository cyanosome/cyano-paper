#!/usr/bin/env python3
"""
scripts/survey_profiles.py - 文献サーベイ・新規性比較軸プロファイルの外部化＆動的生成

役割:
  - literature_survey_tool.py のテーマプロファイルおよび novelty_tool.py の比較軸・
    本研究ポジショニングを、設定ファイル (survey_profiles.yaml) または anchor.json から動的構築する。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:
    yaml = None


DEFAULT_THEME_PROFILES: Dict[str, Dict[str, Any]] = {
    "general": {
        "label": "汎用学術検索（第1・2章共通）",
        "expansion_terms": "",
        "usage_guide": "クエリに直接合致する先行研究・理論文献として書誌と要約を精査して引用する。",
    }
}


@dataclass
class SurveyProfileSet:
    theme_profiles: Dict[str, Dict[str, Any]] = field(default_factory=lambda: dict(DEFAULT_THEME_PROFILES))
    our_position: Dict[str, str] = field(
        default_factory=lambda: {
            "data_modality": "プロジェクト設定 / anchor.json 準拠データ構造",
            "retrieval_arch": "提案手法アーキテクチャ",
            "interaction": "システム出力・対話/提示インタフェース",
            "evaluation": "定量実験・客観評価",
            "defense_template": "anchor.json に定義された主貢献に基づき、前提条件と設計範囲の違いを客観的に記述する。",
            "combinatorial_summary": "anchor.json に定義された要素技術の組み合わせおよび検証範囲として誠実にスコープ定義する。",
        }
    )
    source_path: Optional[str] = None


def _load_yaml_dict(path: Path) -> Dict[str, Any]:
    if not path.exists() or yaml is None:
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def build_profiles_from_anchor(anchor_data: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """anchor.json の構造化要旨・貢献から検索プロファイルを動的生成する。"""
    profiles: Dict[str, Dict[str, Any]] = dict(DEFAULT_THEME_PROFILES)
    meta = anchor_data.get("paper_metadata", {}) if isinstance(anchor_data.get("paper_metadata"), dict) else {}
    sa = anchor_data.get("structured_abstract", {}) if isinstance(anchor_data.get("structured_abstract"), dict) else {}
    title = str(meta.get("title_en") or meta.get("title_ja") or "").strip()

    if sa.get("background") or sa.get("problem"):
        profiles["anchor_background"] = {
            "label": f"背景・課題 ({title[:30]})" if title else "第1章: 背景・課題",
            "expansion_terms": str(sa.get("problem") or sa.get("background") or "")[:120],
            "usage_guide": "第1章の課題設定・背景理論の裏付けとして引用する。",
        }
    if sa.get("proposed_approach"):
        profiles["anchor_method"] = {
            "label": "第2・3章: 提案手法・技術比較",
            "expansion_terms": str(sa.get("proposed_approach") or "")[:120],
            "usage_guide": "第2章関連研究での技術的対比対象として引用する。",
        }

    for contrib in anchor_data.get("contributions", []) or []:
        if not isinstance(contrib, dict):
            continue
        cid = str(contrib.get("id") or "").strip()
        ctitle = str(contrib.get("title") or "").strip()
        if cid and ctitle:
            profiles[f"contrib_{cid.lower()}"] = {
                "label": f"貢献 {cid}: {ctitle}",
                "expansion_terms": str(contrib.get("claim_en") or contrib.get("claim_ja") or ctitle)[:120],
                "usage_guide": f"主貢献 {cid} に関連する先行研究との差別化根拠として位置づける。",
            }
    return profiles


def load_survey_profiles(
    repo_root: Path,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    anchor_data: Optional[Dict[str, Any]] = None,
) -> SurveyProfileSet:
    """survey_profiles.yaml または anchor.json からサーベイ・新規性プロファイルを解決する。"""
    result = SurveyProfileSet()

    candidates: List[Path] = []
    if project_id and paper_id:
        candidates.append(repo_root / "projects" / project_id / "papers" / paper_id / "survey_profiles.yaml")
    if project_id:
        candidates.append(repo_root / "projects" / project_id / "survey_profiles.yaml")
    candidates.append(repo_root / "templates" / "defaults" / "survey_profiles.yaml")

    for cand in candidates:
        data = _load_yaml_dict(cand)
        if data:
            result.source_path = str(cand)
            if isinstance(data.get("theme_profiles"), dict):
                merged = dict(DEFAULT_THEME_PROFILES)
                for k, v in data["theme_profiles"].items():
                    if isinstance(v, dict):
                        merged[str(k)] = v
                result.theme_profiles = merged
            if isinstance(data.get("our_position"), dict):
                for k, v in data["our_position"].items():
                    if isinstance(v, str) and v.strip():
                        result.our_position[str(k)] = v.strip()
            break

    # anchor_data が提供され、YAML で明示されていない項目があれば anchor から動的生成して補完
    if anchor_data and isinstance(anchor_data, dict):
        dyn = build_profiles_from_anchor(anchor_data)
        for k, v in dyn.items():
            if k not in result.theme_profiles:
                result.theme_profiles[k] = v

        sa = anchor_data.get("structured_abstract", {})
        contribs = anchor_data.get("contributions", [])
        if result.source_path is None and isinstance(sa, dict):
            approach = str(sa.get("proposed_approach") or "").strip()
            key_res = str(sa.get("key_results") or "").strip()
            if approach:
                result.our_position["retrieval_arch"] = approach[:45]
                result.our_position["combinatorial_summary"] = (
                    f"anchor.json に定義された提案手法（{approach[:60]}）と既存研究の設計差を誠実に整理する。"
                )
            if key_res:
                result.our_position["evaluation"] = key_res[:45]
            if contribs and isinstance(contribs[0], dict):
                c_title = str(contribs[0].get("title") or "")
                if c_title:
                    result.our_position["defense_template"] = (
                        f"anchor.json の主貢献（{c_title}）の前提条件と適用範囲の差異を客観的に対比する。"
                    )

    return result
