#!/usr/bin/env python3
"""
scripts/society_profile.py - 学会テンプレート・幾何学予算パラメータのプラグイン解決層

役割:
  - templates/societies/<society_id>/society.yaml から学会ごとの LaTeX テンプレート、
    クラス/スタイル資産ディレクトリ、BibTeX スタイル、およびページ数幾何学パラメータを読み込む。
  - 未設定時は従来の IPSJ 6P 準拠パラメータへ安全にフォールバックする。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import yaml
except ImportError:
    yaml = None


@dataclass
class SocietyProfile:
    society_id: str = "ipsj_techrep"
    display_name: str = "情報処理学会 研究報告 (IPSJ SIG Technical Report)"
    template_latex: str = "templates/ipsj_template.latex"
    assets_dir: str = "templates/ipsj"
    bib_style: str = "ipsjsort"
    tex_engine: str = "platex"
    bib_engine: str = "pbibtex"
    postprocess_mode: str = "ipsj_twocolumn"
    chars_per_line: float = 26.0 * 0.88
    lines_per_page: float = 94.0
    max_pages: int = 6
    min_recommended_pages: float = 5.0
    header_lines: float = 35.0
    ref_lines_per_entry: float = 2.5
    sec_heading_lines: float = 3.5
    subsec_heading_lines: float = 2.5
    fig_lines: float = 13.0
    wide_fig_lines: float = 28.0
    tbl_lines: float = 11.0
    wide_tbl_lines: float = 22.0
    eq_lines: float = 3.0

    @property
    def max_lines(self) -> float:
        return round(self.lines_per_page * float(self.max_pages), 1)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["max_lines"] = self.max_lines
        return d


_SOCIETY_NAME_MAP: Dict[str, str] = {
    "ipsj": "ipsj_techrep",
    "ipsj_techrep": "ipsj_techrep",
    "ieice": "ieice_techrep",
    "ieice_techrep": "ieice_techrep",
}


def _load_yaml_dict(path: Path) -> Dict[str, Any]:
    if not path.exists() or yaml is None:
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def resolve_society_id(
    repo_root: Path,
    society_id: Optional[str] = None,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
) -> tuple[str, Optional[int]]:
    """paper.yaml / target_conf.yaml から society_id と明示 max_pages を解決する。"""
    cfg_max_pages: Optional[int] = None
    cfg_data: Dict[str, Any] = {}

    if project_id and paper_id:
        p_cfg = repo_root / "projects" / project_id / "papers" / paper_id / "paper.yaml"
        if p_cfg.exists():
            cfg_data = _load_yaml_dict(p_cfg)
    if not cfg_data:
        t_cfg = repo_root / "config" / "target_conf.yaml"
        if t_cfg.exists():
            cfg_data = _load_yaml_dict(t_cfg)

    fc = cfg_data.get("format_constraints", {}) if isinstance(cfg_data.get("format_constraints"), dict) else {}
    if isinstance(fc.get("max_pages"), int) and fc["max_pages"] > 0:
        cfg_max_pages = fc["max_pages"]

    raw_soc = society_id
    if not raw_soc:
        tgt = cfg_data.get("target", {}) if isinstance(cfg_data.get("target"), dict) else {}
        raw_soc = tgt.get("society_profile") or tgt.get("society") or "ipsj_techrep"

    norm = str(raw_soc).strip().lower()
    return _SOCIETY_NAME_MAP.get(norm, norm), cfg_max_pages


def load_society_profile(
    repo_root: Path,
    society_id: Optional[str] = None,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
) -> SocietyProfile:
    """templates/societies/<society_id>/society.yaml を読み込み SocietyProfile を返す。"""
    resolved_id, cfg_max_pages = resolve_society_id(
        repo_root=repo_root,
        society_id=society_id,
        project_id=project_id,
        paper_id=paper_id,
    )
    profile = SocietyProfile(society_id=resolved_id)

    yaml_path = repo_root / "templates" / "societies" / resolved_id / "society.yaml"
    data = _load_yaml_dict(yaml_path)
    if data:
        for str_field in ("display_name", "template_latex", "assets_dir", "bib_style", "tex_engine", "bib_engine", "postprocess_mode"):
            if isinstance(data.get(str_field), str) and data[str_field].strip():
                setattr(profile, str_field, data[str_field].strip())
        geom = data.get("geometry", {}) if isinstance(data.get("geometry"), dict) else data
        for num_field in (
            "chars_per_line",
            "lines_per_page",
            "min_recommended_pages",
            "header_lines",
            "ref_lines_per_entry",
            "sec_heading_lines",
            "subsec_heading_lines",
            "fig_lines",
            "wide_fig_lines",
            "tbl_lines",
            "wide_tbl_lines",
            "eq_lines",
        ):
            val = geom.get(num_field)
            if isinstance(val, (int, float)) and val > 0:
                setattr(profile, num_field, float(val))
        if isinstance(geom.get("max_pages"), int) and geom["max_pages"] > 0:
            profile.max_pages = int(geom["max_pages"])

    if cfg_max_pages is not None:
        profile.max_pages = cfg_max_pages

    return profile
