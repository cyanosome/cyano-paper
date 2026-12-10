# tests/test_phase3_abstraction.py - Phase 3 学会プラグイン化 & サーベイ/新規性プロファイル外出しのテスト
from __future__ import annotations

import json
import shutil
from pathlib import Path

from backend.engine.audit.audit_budget import audit_budget
from backend.engine.build.build_latex import build_intermediate_latex
from backend.engine.context.society_profile import load_society_profile
from backend.engine.context.survey_profiles import load_survey_profiles
from backend.mcp_hub.tools.novelty_tool import NoveltyTool


def test_society_profile_loading_and_budget_switching(tmp_path: Path):
    """学会プロファイル (ipsj_techrep / ieice_techrep / カスタム) に応じて幾何学予算が切り替わること"""
    real_repo = Path(__file__).resolve().parent.parent
    ipsj = load_society_profile(real_repo, society_id="ipsj_techrep")
    assert ipsj.bib_style == "ipsjsort"
    assert ipsj.lines_per_page == 94.0

    ieice = load_society_profile(real_repo, society_id="ieice_techrep")
    assert ieice.bib_style == "ipsjunsrt"
    assert ieice.lines_per_page == 96.0

    # カスタム4ページ学会プロファイルをテスト用ワークスペースに配置
    ws = tmp_path / "ws"
    soc_dir = ws / "templates" / "societies" / "short_conf"
    soc_dir.mkdir(parents=True)
    (soc_dir / "society.yaml").write_text(
        "society_id: short_conf\n"
        "bib_style: plain\n"
        "geometry:\n"
        "  chars_per_line: 20.0\n"
        "  lines_per_page: 80.0\n"
        "  max_pages: 4\n"
        "  min_recommended_pages: 3.0\n",
        encoding="utf-8",
    )
    proj = ws / "projects" / "robotics" / "papers" / "p1"
    (proj / "src").mkdir(parents=True)
    (proj / "paper.yaml").write_text(
        "target:\n  society_profile: short_conf\nformat_constraints:\n  max_pages: 4\n",
        encoding="utf-8",
    )
    (proj / "src" / "01_introduction.md").write_text("# 1. Intro\n\n" + ("あ" * 1000) + "\n", encoding="utf-8")

    res = audit_budget(project_id="robotics", paper_id="p1", workspace_root=ws)
    assert res["society_id"] == "short_conf"
    assert res["max_pages"] == 4
    assert res["max_lines"] == 320.0


def test_survey_profiles_dynamic_generation_from_anchor_and_novelty_report(tmp_path: Path):
    """survey_profiles.yaml が無い別分野プロジェクトで anchor.json から動的生成され、course-navi 語彙が混入しないこと"""
    ws = tmp_path / "ws"
    (ws / "context").mkdir(parents=True)
    (ws / "data").mkdir(parents=True)
    (ws / "reports").mkdir(parents=True)

    anchor_data = {
        "paper_metadata": {"title_ja": "自律移動ロボットの分散協調経路計画"},
        "structured_abstract": {
            "background": "倉庫内ロボットの衝突回避が重要である。",
            "problem": "中央集権型計画は計算量が爆発する。",
            "proposed_approach": "分散ポテンシャル場と強化学習のハイブリッド経路計画",
            "key_results": "衝突率0.2%・スループット1.4倍",
        },
        "contributions": [
            {
                "id": "C1",
                "title": "分散協調衝突回避アルゴリズム",
                "claim_ja": "局所通信のみでデッドロックを回避する。",
            }
        ],
    }
    (ws / "context" / "anchor.json").write_text(json.dumps(anchor_data, ensure_ascii=False), encoding="utf-8")

    pset = load_survey_profiles(ws, anchor_data=anchor_data)
    assert "anchor_background" in pset.theme_profiles
    assert "anchor_method" in pset.theme_profiles
    assert "contrib_c1" in pset.theme_profiles
    assert "分散ポテンシャル場" in pset.our_position["retrieval_arch"]

    ntool = NoveltyTool(workspace_root=ws)
    ntool.save_papers_to_cache(
        [
            {
                "paper_id": "p_rob_1",
                "source": "arxiv",
                "title": "Decentralized Multi-Robot Path Planning via Graph Attention",
                "year": 2025,
                "authors": "Alice",
                "venue": "ICRA",
                "abstract": "Graph based multi-robot path planning with reinforcement learning.",
                "tldr": "Multi-robot path planning.",
                "citation_count": 12,
                "url": "https://arxiv.org/abs/2501.00001",
            }
        ]
    )
    report_path = ntool.generate_triage_report()
    report_text = report_path.read_text(encoding="utf-8")
    assert "履修系統図" not in report_text
    assert "シラバス知識グラフ" not in report_text
    assert "分散ポテンシャル場" in report_text or "分散協調衝突回避" in report_text


def test_build_latex_uses_society_profile_bib_style(tmp_path: Path):
    """build_intermediate_latex が paper.yaml の society_profile に応じて bib_style を切り替えること"""
    real_repo = Path(__file__).resolve().parent.parent
    ws = tmp_path / "ws"
    (ws / "templates" / "ipsj").mkdir(parents=True)
    shutil.copy2(real_repo / "templates" / "ipsj_template.latex", ws / "templates" / "ipsj_template.latex")
    for f in (real_repo / "templates" / "ipsj").glob("*"):
        if f.is_file():
            shutil.copy2(f, ws / "templates" / "ipsj" / f.name)

    shutil.copytree(real_repo / "templates" / "societies", ws / "templates" / "societies")
    (ws / "projects" / "demo" / "shared" / "bib").mkdir(parents=True)
    (ws / "projects" / "demo" / "shared" / "bib" / "references.bib").write_text(
        "@article{k1, author={A}, title={T}, year={2026}}\n", encoding="utf-8"
    )

    p_dir = ws / "projects" / "demo" / "papers" / "p1"
    (p_dir / "src").mkdir(parents=True)
    (p_dir / "paper.yaml").write_text("target:\n  society_profile: ieice_techrep\n", encoding="utf-8")
    (p_dir / "src" / "00_abstract.md").write_text("---\ntitle: Demo\nabstract: |\n  要旨。\n---\n", encoding="utf-8")
    (p_dir / "src" / "01_introduction.md").write_text("# 1. はじめに\n\n本文 [@k1]．\n", encoding="utf-8")

    # pandoc がホストに無い環境でも _collect_source_files / society_profile 解決まで到達できるか、
    # もしくは pandoc あり環境なら main.tex の \bibliographystyle{ipsjunsrt} を検証する
    try:
        main_tex = build_intermediate_latex(
            target="paper", workspace_root=ws, project_id="demo", paper_id="p1"
        )
        tex_content = main_tex.read_text(encoding="utf-8")
        assert r"\bibliographystyle{ipsjunsrt}" in tex_content
    except (FileNotFoundError, RuntimeError) as e:
        # pandoc 未導入環境の場合はここをスキップ
        assert "pandoc" in str(e).lower()


def test_docker_compose_base_prefers_infra_compose(tmp_path: Path):
    """_docker_compose_base が infra/compose.yaml 存在時に -f infra/compose.yaml を返すこと"""
    from backend.engine.build.build_latex import _docker_compose_base

    ws = tmp_path / "ws"
    (ws / "infra").mkdir(parents=True)
    (ws / "infra" / "compose.yaml").write_text("services: {}\n", encoding="utf-8")

    cmd = _docker_compose_base(ws)
    assert cmd == ["docker", "compose", "-f", str(ws / "infra" / "compose.yaml")]


def test_society_profile_engine_fields_and_postprocess_mode():
    """SocietyProfile が tex_engine / bib_engine / postprocess_mode を保持し、postprocess_latex_content が分岐できること"""
    from backend.engine.build.build_latex import postprocess_latex_content

    real_repo = Path(__file__).resolve().parent.parent
    ipsj = load_society_profile(real_repo, society_id="ipsj_techrep")
    assert ipsj.tex_engine == "platex"
    assert ipsj.bib_engine == "pbibtex"
    assert ipsj.postprocess_mode == "ipsj_twocolumn"

    sample_tex = r"\begin{figure}\includegraphics{assets/a.png}\caption{cap}\end{figure}"
    out_twocol = postprocess_latex_content(sample_tex, mode="ipsj_twocolumn")
    assert r"\begin{figure}[tb]" in out_twocol
    out_none = postprocess_latex_content(sample_tex, mode="none")
    assert r"\begin{figure}[tb]" not in out_none
