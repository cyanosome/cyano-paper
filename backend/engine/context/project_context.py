#!/usr/bin/env python3
"""
scripts/project_context.py - Project × Paper 2階層ワークスペース解決レイヤ (API-Ready)

役割:
  - プロジェクト共有資産層 (`projects/<project_id>/shared/`) と
    論文インスタンス層 (`projects/<project_id>/papers/<paper_id>/`) を解決する。
  - 従来のルート直下構造 (`src/`, `sample_src/`, `config/target_conf.yaml`) への
    後方互換を保ちつつ、Path.cwd() 依存を排除した PaperContext を提供する。
  - 将来の FastAPI + React + PostgreSQL Web 基盤 (Phase 4) からそのまま呼び出せる
    ステートレス＆JSONシリアライズ可能なコンテキストモデルを提供する。
"""

from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:
    yaml = None

try:
    from backend.engine.guards.lint_guards import infer_chapter_role
except ImportError:
    from backend.engine.guards.lint_guards import infer_chapter_role


@dataclass
class ChapterSpec:
    file_name: str
    title: str
    min_chars: int = 300
    max_chars: int = 2500
    target_page: float = 1.0
    role: str = "default"


DEFAULT_CHAPTER_SPECS: List[ChapterSpec] = [
    ChapterSpec("00_abstract.md", "00 アブストラクト", 350, 600, 0.4, "abstract"),
    ChapterSpec("01_introduction.md", "01 はじめに", 1000, 1600, 0.8, "introduction"),
    ChapterSpec("02_related_work.md", "02 関連研究", 850, 1300, 0.7, "related_work"),
    ChapterSpec("03_proposed_method.md", "03 提案手法", 1500, 2400, 1.4, "proposed_method"),
    ChapterSpec("04_evaluation.md", "04 評価実験", 1200, 2100, 1.4, "evaluation"),
    ChapterSpec("05_conclusion.md", "05 むすび", 400, 800, 0.4, "conclusion"),
]


_ROLE_DEFAULT_BUDGETS: Dict[str, tuple[int, int, float]] = {
    "abstract": (350, 600, 0.4),
    "introduction": (900, 1600, 0.8),
    "related_work": (850, 1300, 0.7),
    "proposed_method": (1500, 2600, 1.4),
    "implementation": (750, 1200, 0.7),
    "evaluation": (1200, 2200, 1.4),
    "conclusion": (350, 800, 0.4),
    "acknowledgements": (50, 400, 0.2),
    "default": (300, 2000, 0.8),
}


@dataclass
class PaperContext:
    repo_root: Path
    project_id: Optional[str]
    paper_id: Optional[str]
    project_dir: Path
    paper_dir: Path
    shared_dir: Path
    src_dir: Path
    config_path: Path
    anchor_path: Path
    bib_path: Path
    verified_bib_path: Path
    survey_notes_dir: Optional[Path]
    experiments_db_path: Optional[Path]
    dist_dir: Path
    assets_dir: Path
    outline_dir: Optional[Path] = None
    context_mode: str = "shared"
    writing_phase: str = "ideation"
    citation_mode: str = "llm_assisted"
    max_pages: int = 6
    society: str = "IPSJ"
    source_code_repos: List[Dict[str, str]] = field(default_factory=list)
    chapters: List[ChapterSpec] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """FastAPI / JSON 出力向けのシリアライズ表現を返す。"""
        return {
            "project_id": self.project_id,
            "paper_id": self.paper_id,
            "project_dir": str(self.project_dir),
            "paper_dir": str(self.paper_dir),
            "shared_dir": str(self.shared_dir),
            "src_dir": str(self.src_dir),
            "config_path": str(self.config_path),
            "anchor_path": str(self.anchor_path),
            "bib_path": str(self.bib_path),
            "verified_bib_path": str(self.verified_bib_path),
            "survey_notes_dir": str(self.survey_notes_dir) if self.survey_notes_dir else None,
            "experiments_db_path": str(self.experiments_db_path) if self.experiments_db_path else None,
            "dist_dir": str(self.dist_dir),
            "assets_dir": str(self.assets_dir),
            "outline_dir": str(self.outline_dir) if self.outline_dir else None,
            "context_mode": self.context_mode,
            "writing_phase": self.writing_phase,
            "citation_mode": self.citation_mode,
            "max_pages": self.max_pages,
            "society": self.society,
            "source_code_repos": self.source_code_repos,
            "chapters": [asdict(c) for c in self.chapters],
        }


def _load_yaml_safe(path: Path) -> Dict[str, Any]:
    if not path.exists() or yaml is None:
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _extract_markdown_title(md_path: Path) -> str:
    try:
        for line in md_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("# "):
                return s[2:].strip()
    except Exception:
        pass
    stem = md_path.stem
    return stem.replace("_", " ")


def discover_chapters(src_dir: Path, paper_cfg: Dict[str, Any]) -> List[ChapterSpec]:
    """
    paper.yaml / target_conf.yaml の `chapters` 定義、または実ディレクトリ内の
    `0[0-9]_*.md` ファイルスキャンから章構成を動的に解決する。
    """
    explicit = paper_cfg.get("chapters")
    if isinstance(explicit, list) and explicit:
        specs: List[ChapterSpec] = []
        for item in explicit:
            if not isinstance(item, dict) or not item.get("file"):
                continue
            fname = str(item["file"])
            role = str(item.get("role") or infer_chapter_role(fname))
            d_min, d_max, d_page = _ROLE_DEFAULT_BUDGETS.get(role, _ROLE_DEFAULT_BUDGETS["default"])
            specs.append(
                ChapterSpec(
                    file_name=fname,
                    title=str(item.get("title") or fname),
                    min_chars=int(item.get("min_chars", d_min)),
                    max_chars=int(item.get("max_chars", d_max)),
                    target_page=float(item.get("target_page", d_page)),
                    role=role,
                )
            )
        if specs:
            return specs

    if src_dir.exists():
        md_files = sorted(
            p for p in src_dir.glob("*.md")
            if re.match(r"^\d{2}_", p.name)
        )
        if md_files:
            specs = []
            for p in md_files:
                role = infer_chapter_role(p.name)
                d_min, d_max, d_page = _ROLE_DEFAULT_BUDGETS.get(role, _ROLE_DEFAULT_BUDGETS["default"])
                title = "00 アブストラクト" if role == "abstract" else _extract_markdown_title(p)
                specs.append(
                    ChapterSpec(
                        file_name=p.name,
                        title=title,
                        min_chars=d_min,
                        max_chars=d_max,
                        target_page=d_page,
                        role=role,
                    )
                )
            return specs

    return list(DEFAULT_CHAPTER_SPECS)


def resolve_paper_context(
    repo_root: Path,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    target_dir: Optional[str] = None,
    bib_file: Optional[str] = None,
    config_file: Optional[str] = None,
    anchor_file: Optional[str] = None,
    phase: Optional[str] = None,
    citation_mode: Optional[str] = None,
) -> PaperContext:
    """
    2階層モデル (projects/<project_id>/papers/<paper_id>/) および
    従来のルート直下構造 (互換モード) から PaperContext を解決する。
    """
    repo_root = Path(repo_root).resolve()

    if project_id and paper_id:
        project_dir = repo_root / "projects" / project_id
        shared_dir = project_dir / "shared"
        paper_dir = project_dir / "papers" / paper_id

        project_cfg = _load_yaml_safe(project_dir / "project.yaml")
        cfg_candidate = paper_dir / (config_file or "paper.yaml")
        if not cfg_candidate.exists() and not config_file:
            alt_cfg = paper_dir / "config" / "target_conf.yaml"
            if alt_cfg.exists():
                cfg_candidate = alt_cfg
        config_path = cfg_candidate
        paper_cfg = _load_yaml_safe(config_path)

        if target_dir:
            cand_src = paper_dir / target_dir
            src_dir = cand_src if cand_src.exists() else (repo_root / target_dir)
        else:
            cfg_source = paper_cfg.get("source_dir")
            if isinstance(cfg_source, str) and cfg_source.strip() and (paper_dir / cfg_source.strip()).exists():
                src_dir = paper_dir / cfg_source.strip()
            elif (paper_dir / "manuscript").exists():
                src_dir = paper_dir / "manuscript"
            elif (paper_dir / "drafts").exists():
                src_dir = paper_dir / "drafts"
            else:
                src_dir = paper_dir / "src"

        outline_dir = paper_dir / "outline"

        anchor_path = (paper_dir / anchor_file) if anchor_file else (paper_dir / "anchor.json")
        if not anchor_path.exists() and (paper_dir / "context" / "anchor.json").exists():
            anchor_path = paper_dir / "context" / "anchor.json"

        raw_ctx_mode = paper_cfg.get("context_mode")
        if isinstance(raw_ctx_mode, str) and raw_ctx_mode.strip() in {"outline_only", "shared"}:
            context_mode = raw_ctx_mode.strip()
        else:
            context_mode = "outline_only" if outline_dir.exists() else "shared"

        shared_cfg = project_cfg.get("shared", {}) if isinstance(project_cfg.get("shared"), dict) else {}
        if context_mode == "outline_only":
            local_notes = paper_dir / "survey_notes"
            survey_notes_dir = local_notes if local_notes.exists() else None
            local_db = paper_dir / "experiments.db"
            experiments_db_path = local_db if local_db.exists() else None
        else:
            notes_rel = shared_cfg.get("survey_notes_dir", "shared/survey_notes")
            survey_notes_dir = project_dir / notes_rel

            db_rel = shared_cfg.get("experiments_db", "shared/experiments.db")
            experiments_db_path = (paper_dir / "experiments.db") if (paper_dir / "experiments.db").exists() else (project_dir / db_rel)

        paper_bib_dir = paper_dir / "bib"
        shared_bib_dir = shared_dir / "bib"
        active_bib_dir = paper_bib_dir if paper_bib_dir.exists() else shared_bib_dir
        verified_bib_path = active_bib_dir / "verified_references.bib"
        default_llm_bib = active_bib_dir / "references.bib"

        dist_dir = paper_dir / "dist"
        assets_dir = paper_dir / "assets"
    else:
        project_dir = repo_root
        shared_dir = repo_root
        paper_dir = repo_root

        project_cfg = _load_yaml_safe(repo_root / "project.yaml")
        config_path = repo_root / (config_file or "config/target_conf.yaml")
        paper_cfg = _load_yaml_safe(config_path)

        resolved_target = target_dir or "src"
        src_dir = repo_root / resolved_target

        if anchor_file:
            anchor_path = repo_root / anchor_file
        else:
            sample_anchor = repo_root / "context" / "anchor.sample.json"
            real_anchor = repo_root / "context" / "anchor.json"
            if resolved_target == "sample_src" and sample_anchor.exists():
                anchor_path = sample_anchor
            elif real_anchor.exists():
                anchor_path = real_anchor
            else:
                anchor_path = sample_anchor

        survey_notes_dir = repo_root / "context" / "survey_notes"
        experiments_db_path = repo_root / "data" / "experiments.db"
        verified_bib_path = repo_root / "bib" / "verified_references.bib"
        default_llm_bib = repo_root / "bib" / "references.bib"
        dist_dir = repo_root / "dist"
        assets_dir = repo_root / "assets"
        outline_dir = repo_root / "outline"
        context_mode = "shared"

    fc = paper_cfg.get("format_constraints", {}) if isinstance(paper_cfg.get("format_constraints"), dict) else {}
    resolved_phase = str(phase or fc.get("writing_phase") or "ideation").lower().strip()
    resolved_citation_mode = str(citation_mode or fc.get("citation_mode") or "llm_assisted").lower().strip()
    max_pages = int(fc.get("max_pages", 6)) if isinstance(fc.get("max_pages"), int) and fc.get("max_pages", 0) > 0 else 6

    target_meta = paper_cfg.get("target", {}) if isinstance(paper_cfg.get("target"), dict) else {}
    society = str(target_meta.get("society") or "IPSJ")

    if bib_file:
        bib_path = (paper_dir / bib_file) if (paper_dir / bib_file).exists() else (repo_root / bib_file)
    elif resolved_citation_mode == "verified_only":
        bib_path = verified_bib_path
    else:
        bib_path = default_llm_bib

    source_repos: List[Dict[str, str]] = []
    sc = project_cfg.get("source_code", {}) if isinstance(project_cfg.get("source_code"), dict) else {}
    if isinstance(sc.get("repos"), list):
        for r in sc["repos"]:
            if isinstance(r, dict):
                source_repos.append({str(k): str(v) for k, v in r.items()})

    chapters = discover_chapters(src_dir, paper_cfg)

    return PaperContext(
        repo_root=repo_root,
        project_id=project_id,
        paper_id=paper_id,
        project_dir=project_dir,
        paper_dir=paper_dir,
        shared_dir=shared_dir,
        src_dir=src_dir,
        config_path=config_path,
        anchor_path=anchor_path,
        bib_path=bib_path,
        verified_bib_path=verified_bib_path,
        survey_notes_dir=survey_notes_dir,
        experiments_db_path=experiments_db_path,
        dist_dir=dist_dir,
        assets_dir=assets_dir,
        outline_dir=outline_dir,
        context_mode=context_mode,
        writing_phase=resolved_phase,
        citation_mode=resolved_citation_mode,
        max_pages=max_pages,
        society=society,
        source_code_repos=source_repos,
        chapters=chapters,
    )


def resolve_target_code_repo(
    repo_root: Path,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    cli_path: Optional[str] = None,
    repo_name: Optional[str] = None,
) -> Path:
    """
    実装対象リポジトリのパスを優先順位に従って決定論的に解決する:
      1. cli_path (明示指定)
      2. TARGET_CODE_REPO 環境変数 (汎用)
      3. project.yaml の source_code.repos[]
      4. 後方互換フォールバック (COURSE_NAVIGATOR_REPO / external/course-navigator 等)
    """
    repo_root = Path(repo_root).resolve()
    candidates: List[Path] = []

    if cli_path:
        candidates.append(Path(cli_path).expanduser().resolve())

    env_generic = os.environ.get("TARGET_CODE_REPO")
    if env_generic:
        candidates.append(Path(env_generic).expanduser().resolve())

    # project.yaml から解決 (project_id 指定時 -> ルート project.yaml)
    proj_cfg_paths: List[Path] = []
    if project_id:
        proj_cfg_paths.append(repo_root / "projects" / project_id / "project.yaml")
    proj_cfg_paths.append(repo_root / "project.yaml")

    for cfg_path in proj_cfg_paths:
        cfg = _load_yaml_safe(cfg_path)
        sc = cfg.get("source_code", {}) if isinstance(cfg.get("source_code"), dict) else {}
        repos = sc.get("repos")
        if isinstance(repos, list):
            for entry in repos:
                if not isinstance(entry, dict) or not entry.get("path"):
                    continue
                if repo_name and entry.get("name") != repo_name:
                    continue
                p = Path(str(entry["path"])).expanduser()
                if not p.is_absolute():
                    p = (cfg_path.parent / p).resolve()
                candidates.append(p)

    # 互換環境変数フォールバック
    env_legacy = os.environ.get("COURSE_NAVIGATOR_REPO")
    if env_legacy:
        candidates.append(Path(env_legacy).expanduser().resolve())

    candidates.append(repo_root / "external" / "target-repo")
    candidates.append(repo_root / "external" / "course-navigator")
    candidates.append(repo_root.parent / "course-navigator")

    for c in candidates:
        if c.exists() and (c / ".git").exists():
            return c

    return candidates[0] if candidates else repo_root / "external" / "target-repo"


def get_default_paper_ids(repo_root: Path) -> Tuple[Optional[str], Optional[str]]:
    """
    デフォルトの (project_id, paper_id) を解決する。
    1. 環境変数 DEFAULT_PROJECT_ID / DEFAULT_PAPER_ID
    2. projects/ 配下の実プロジェクト（sample-project 以外を優先し、なければ sample-project）
    """
    env_proj = os.environ.get("DEFAULT_PROJECT_ID", "").strip()
    env_paper = os.environ.get("DEFAULT_PAPER_ID", "").strip()
    if env_proj and env_paper:
        return env_proj, env_paper

    projects_dir = Path(repo_root).resolve() / "projects"
    if not projects_dir.exists():
        return None, None

    candidates = [p for p in sorted(projects_dir.iterdir()) if p.is_dir() and (p / "papers").exists()]
    # 1. sample-project 以外で drafts/src と shared/experiments.db を持つプロジェクトを優先
    # 2. なければ sample-project を優先
    def _sort_key(p: Path) -> tuple[int, int, str]:
        is_sample = 1 if p.name == "sample-project" else 0
        has_db = 0 if (p / "shared" / "experiments.db").exists() else 1
        return (has_db, is_sample, p.name)

    candidates.sort(key=_sort_key)

    for proj_dir in candidates:
        papers_dir = proj_dir / "papers"
        papers = [pap for pap in sorted(papers_dir.iterdir()) if pap.is_dir()]
        for pap in papers:
            if (pap / "drafts").exists():
                return proj_dir.name, pap.name
        for pap in papers:
            if (pap / "src").exists():
                return proj_dir.name, pap.name
        if papers:
            return proj_dir.name, papers[0].name

    return None, None
