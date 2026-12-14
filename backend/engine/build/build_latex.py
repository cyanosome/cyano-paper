# scripts/build_latex.py
"""
LaTeX Migration Pipeline 自動ビルドスクリプト

機能:
1. Markdown 原稿 (src/ または sample_src/) から Pandoc + カスタムテンプレートにより
   IPSJ公式準拠の中間LaTeX (dist/paper_draft.tex, dist/sample_draft.tex) を生成
2. 公式 TeX Live (uplatex + pbibtex + dvipdfmx) による組版:
   - ローカル TeX または Docker Desktop により提出用学会準拠 2段組PDF を生成
   - Docker / TeX が利用できない場合は、明確な通知とガイダンスを表示した上で安全に停止 (Fail-Fast)
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import os
import shutil
import subprocess
import sys
import re
import zipfile
from pathlib import Path

repo_root = Path(__file__).resolve().parents[3]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from backend.engine.build.render_mermaid import preprocess_markdown_files

def resolve_active_bib_path(workspace_root: Path) -> Path:
    """現在の citation_mode に応じた有効な BibTeX ファイルパスを解決する"""
    try:
        import yaml
        config_path = workspace_root / "config" / "target_conf.yaml"
        if config_path.exists():
            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            mode = str(data.get("format_constraints", {}).get("citation_mode", "llm_assisted")).strip().lower()
            if mode == "verified_only":
                return workspace_root / "bib" / "verified_references.bib"
    except Exception:
        pass
    return workspace_root / "bib" / "references.bib"


def get_workspace_root() -> Path:
    return Path(__file__).resolve().parents[3]


def postprocess_latex_content(tex: str, mode: str = "ipsj_twocolumn") -> str:
    """Pandoc が生成した LaTeX ソースを学会テンプレート仕様に最適化する"""
    def repl_table(m):
        full = m.group(0)
        # 1. 2段組全幅 (wide) か 1段組 (single) かの判定
        is_wide = bool(
            re.search(r'\{[^\}]*width=[^\}]*wide[^\}]*\}', full, re.IGNORECASE) or
            'wide' in full.lower() or
            'table*' in full.lower()
        )

        # \begin{longtable}[]{...} の中身（列定義全体）を取得
        col_match = re.search(r'\\begin\{longtable\}\[\]\{(.*?)\}\s*\\caption', full, re.DOTALL)
        if not col_match:
            return full
        cols = col_match.group(1).replace(r'\columnwidth', r'\linewidth').strip()

        cap_match = re.search(r'\\caption\{(?:\\label\{([^}]+)\})?(.*?)\}(?:\\label\{([^}]+)\})?\s*\\tabularnewline', full, re.DOTALL)
        label_str = ''
        caption_text = ''
        if cap_match:
            lbl = cap_match.group(1) or cap_match.group(3) or ''
            label_str = f'\\label{{{lbl}}}' if lbl else ''
            caption_text = cap_match.group(2).strip()

        if r'\endlastfoot' in full:
            parts = full.split(r'\endlastfoot', 1)
            body_and_footer = parts[1]
            header_match = re.search(r'\\toprule\\noalign\{\}(.*?)\\midrule\\noalign\{\}', parts[0], re.DOTALL)
            header_content = header_match.group(1) if header_match else ''
        else:
            return full

        # 本文部分
        body = body_and_footer.replace(r'\bottomrule\noalign{}', r'\bottomrule').replace(r'\end{longtable}', '').strip()

        if is_wide:
            env_open = r'\begin{table*}[t]'
            env_close = r'\end{table*}'
            size_cmds = []
        else:
            env_open = r'\begin{table}[!htb]'
            env_close = r'\end{table}'
            size_cmds = [r'\small', r'\setlength{\tabcolsep}{3.2pt}', r'\vspace{-1mm}']

        res = [
            env_open,
            r'\centering',
            *size_cmds,
            f'\\caption{{{caption_text}}}{label_str}',
            f'\\begin{{tabular}}{{{cols}}}',
            r'\toprule',
            header_content.strip(),
            r'\midrule',
            body,
            r'\end{tabular}',
            env_close
        ]
        return '\n'.join(res)

    if mode == "ipsj_twocolumn":
        # 1. longtable を 2段組用 table* に変換
        pattern = re.compile(r'\\begin\{longtable\}\[\]\{@\{.*?\\end\{longtable\}', re.DOTALL)
        tex = pattern.sub(repl_table, tex)

    # 2. セクション見出しの先頭に手動採番が残存している場合の防衛的除去
    def repl_heading(m):
        cmd = m.group(1)       # section, subsection, subsubsection, paragraph
        content = m.group(2)   # タイトル文字列（改行を含む可能性あり）
        # 先頭の "1.1 ", "1.1\n", "5.4.1\n" 等の採番パターンを除去 (直後の2-Phase等は維持)
        cleaned = re.sub(r'^\s*\d+(\.\d+)*\s+', '', content)
        return f'\\{cmd}{{{cleaned}}}'

    heading_pattern = re.compile(
        r'\\(section|subsection|subsubsection|paragraph)\{(.*?)\}',
        re.DOTALL
    )
    tex = heading_pattern.sub(repl_heading, tex)

    # 3. 図（Figure）の2段組最適化および用紙はみ出し防止
    def repl_figure(m):
        full = m.group(0)
        # wide 属性、ラベル/ID、または横長大型図の検出
        is_wide = bool(
            re.search(r'\{[^\}]*width=[^\}]*wide[^\}]*\}', full, re.IGNORECASE) or
            'wide' in full.lower() or
            'fig:arch' in full or
            'system_architecture' in full or
            'eval_retrieval_comparison' in full
        )

        img_match = re.search(r'\\includegraphics(?:\[(.*?)\])?\{([^}]+)\}', full)
        if not img_match:
            return full
        existing_opts = img_match.group(1) or ''
        img_path = img_match.group(2).strip()

        cap_match = re.search(r'\\caption\{(.*?)\}(?:\\label\{([^}]+)\})?', full, re.DOTALL)
        caption = cap_match.group(1).strip() if cap_match else ''
        label = cap_match.group(2).strip() if (cap_match and cap_match.group(2)) else ''
        label_str = f'\\label{{{label}}}' if label else ''

        if is_wide:
            return (
                '\\begin{figure*}[t]\n'
                '\\centering\n'
                f'\\includegraphics[width=0.95\\textwidth,keepaspectratio]{{{img_path}}}\n'
                f'\\caption{{{caption}}}{label_str}\n'
                '\\end{figure*}'
            )
        else:
            opt_str = 'width=0.95\\columnwidth,keepaspectratio' if not existing_opts else f'{existing_opts},keepaspectratio'
            return (
                '\\begin{figure}[tb]\n'
                '\\centering\n'
                f'\\includegraphics[{opt_str}]{{{img_path}}}\n'
                f'\\caption{{{caption}}}{label_str}\n'
                '\\end{figure}'
            )

    if mode == "ipsj_twocolumn":
        figure_pattern = re.compile(r'\\begin\{figure\}.*?\\end\{figure\}', re.DOTALL)
        tex = figure_pattern.sub(repl_figure, tex)
    else:
        # 1列テンプレート等ではオプション無しの \begin{figure} に [!htbp] を付与して単独フロートページ化を防止
        tex = re.sub(r'\\begin\{figure\}(?!\[)', r'\\begin{figure}[!htbp]', tex)

    # 5. \text{...} 内の裸のアンダースコアのエスケープ
    def repl_text_underscore(m):
        inner = m.group(1)
        if '_' in inner and '\\_' not in inner:
            return r'\text{' + inner.replace('_', r'\_') + '}'
        return m.group(0)
    tex = re.sub(r'\\text\{([^}]+)\}', repl_text_underscore, tex)

    # 4. platex が直接処理できない Unicode 特殊文字 (ローマ数字・丸数字等) のサニタイズ
    unicode_replacements = {
        'Ⅰ': 'I', 'Ⅱ': 'II', 'Ⅲ': 'III', 'Ⅳ': 'IV', 'Ⅴ': 'V',
        'Ⅵ': 'VI', 'Ⅶ': 'VII', 'Ⅷ': 'VIII', 'Ⅸ': 'IX', 'Ⅹ': 'X',
        'ⅰ': 'i', 'ⅱ': 'ii', 'ⅲ': 'iii', 'ⅳ': 'iv', 'ⅴ': 'v',
        'ⅵ': 'vi', 'ⅶ': 'vii', 'ⅷ': 'viii', 'ⅸ': 'ix', 'ⅹ': 'x',
        '①': '(1)', '②': '(2)', '③': '(3)', '④': '(4)', '⑤': '(5)',
        '⑥': '(6)', '⑦': '(7)', '⑧': '(8)', '⑨': '(9)', '⑩': '(10)',
        '⑪': '(11)', '⑫': '(12)', '⑬': '(13)', '⑭': '(14)', '⑮': '(15)',
        '⑯': '(16)', '⑰': '(17)', '⑱': '(18)', '⑲': '(19)', '⑳': '(20)',
        '､': '，', '｡': '．', '｢': '「', '｣': '」', '･': '・',
    }
    for char, rep in unicode_replacements.items():
        if char in tex:
            tex = tex.replace(char, rep)

    return tex


def postprocess_latex_file(tex_file: Path | str, mode: str = "ipsj_twocolumn") -> None:
    path = Path(tex_file)
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    processed = postprocess_latex_content(text, mode=mode)
    path.write_text(processed, encoding="utf-8")


def _collect_source_files(
    src_dir: Path,
    chapter_specs: list[Any] | None = None,
) -> tuple[Path, list[Path], Path | None, Path | None]:
    """原稿ディレクトリから要旨・本文・謝辞・付録の Markdown パスを動的に収集する。"""
    abstract_file = src_dir / "00_abstract.md"
    body_files: list[Path] = []
    ack_file: Path | None = None
    appendix_file: Path | None = None

    if chapter_specs:
        candidates = [src_dir / c.file_name for c in chapter_specs if (src_dir / c.file_name).exists()]
    else:
        candidates = sorted(p for p in src_dir.glob("*.md") if re.match(r"^\d{2}_", p.name))

    for p in candidates:
        low = p.name.lower()
        if low.startswith("00_") or "abstract" in low:
            abstract_file = p
        elif "ack" in low:
            ack_file = p
        elif "appendix" in low:
            appendix_file = p
        else:
            body_files.append(p)

    if not abstract_file.exists():
        raise FileNotFoundError(f"Source markdown not found: {abstract_file}")
    if not body_files:
        raise FileNotFoundError(f"No body chapter markdowns found in: {src_dir}")

    return abstract_file, body_files, ack_file, appendix_file


def _stage_preprocessed_files(preprocessed_files: list[Path], preproc_dir: Path) -> list[Path]:
    """前処理済みファイルを必ず preproc_dir へ配置し、元原稿 (src/drafts) への書き込みを防止する。"""
    preproc_dir.mkdir(parents=True, exist_ok=True)
    staged: list[Path] = []
    for p in preprocessed_files:
        dest = preproc_dir / p.name
        if p.resolve() != dest.resolve():
            shutil.copy2(p, dest)
        staged.append(dest)
    return staged


def _inject_section_markers(preprocessed_files: list[Path], chapter_stems: list[str]) -> None:
    """Pandoc 出力から sections/<stem>.tex へ分離できるよう章先頭へ生 LaTeX マーカーを挿入する。"""
    for fpath, stem in zip(preprocessed_files[1:], chapter_stems):
        content = fpath.read_text(encoding="utf-8")
        marker = f"```{{=latex}}\n%% === SECTION_SPLIT:{stem} ===\n```\n\n"
        fpath.write_text(marker + content, encoding="utf-8")


def _write_overleaf_project(
    combined_tex: str,
    project_dir: Path,
    body_stems: list[str],
    ack_stem: str | None,
    appendix_stem: str | None,
    bib_file: Path,
    workspace_root: Path,
    bib_style: str = "ipsjsort",
    society_assets_dir: str = "templates/ipsj",
    tex_engine: str = "platex",
    bib_engine: str = "pbibtex",
    paper_base: Path | None = None,
) -> Path:
    """単一 LaTeX 文字列を Overleaf 互換構成 (main.tex + sections/*.tex + 補助一式) へ展開する。"""
    sections_dir = project_dir / "sections"
    if sections_dir.exists():
        shutil.rmtree(sections_dir, ignore_errors=True)
        if sections_dir.exists():
            for old_f in sections_dir.glob("*.tex"):
                try:
                    old_f.unlink()
                except OSError:
                    pass
    sections_dir.mkdir(parents=True, exist_ok=True)

    # 参考文献ブロック以前を抽出し、末尾の \bibliographystyle / \end{document} を分離
    bib_marker = r"\bibliographystyle{"
    if bib_marker in combined_tex:
        before_bib, _ = combined_tex.split(bib_marker, 1)
    else:
        before_bib = combined_tex.replace(r"\end{document}", "")

    split_pattern = re.compile(r"^%% === SECTION_SPLIT:([^\s]+) ===\s*$", re.MULTILINE)
    matches = list(split_pattern.finditer(before_bib))
    if not matches:
        raise RuntimeError("Pandoc 出力から章分割マーカー (SECTION_SPLIT) を検出できませんでした。")

    preamble_and_frontmatter = before_bib[: matches[0].start()].rstrip()
    referenced_images: set[str] = set()

    for idx, m in enumerate(matches):
        stem = m.group(1)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(before_bib)
        section_body = before_bib[start:end].strip() + "\n"
        (sections_dir / f"{stem}.tex").write_text(section_body, encoding="utf-8")
        referenced_images.update(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", section_body))

    # main.tex には章本文を一切記載せず、\input{sections/...} のみを配置
    input_lines = [
        "% 各章の本文（Overleaf 左メニュー sections/ 以下のファイルを個別に編集可能）",
        *[f"\\input{{sections/{stem}}}" for stem in body_stems],
    ]
    if ack_stem:
        input_lines.extend([
            "",
            "% 謝辞（査読提出時は必要に応じてコメントアウトしてください）",
            f"\\input{{sections/{ack_stem}}}",
        ])
    input_lines.extend([
        "",
        "%% 参考文献",
        f"\\bibliographystyle{{{bib_style}}}",
        r"\bibliography{references}",
    ])
    if appendix_stem:
        input_lines.extend([
            "",
            "%% 付録",
            r"\appendix",
            f"\\input{{sections/{appendix_stem}}}",
        ])
    input_lines.extend(["", r"\end{document}", ""])

    main_tex_path = project_dir / "main.tex"
    main_tex_path.write_text(preamble_and_frontmatter + "\n" + "\n".join(input_lines), encoding="utf-8")

    # 学会クラス・スタイル・BibTeX スタイルを動的に配置
    assets_dir = workspace_root / society_assets_dir
    if assets_dir.exists():
        for src_asset in assets_dir.iterdir():
            if src_asset.is_file() and src_asset.suffix.lower() in {".cls", ".sty", ".bst"}:
                shutil.copy2(src_asset, project_dir / src_asset.name)

    # pbibtex がエラー終了する著者末尾カンマ ("Prabhas, ") を出力側コピーのみ補正
    bib_text = bib_file.read_text(encoding="utf-8").replace("author = {Prabhas, },", "author = {Prabhas},")
    (project_dir / "references.bib").write_text(bib_text, encoding="utf-8")

    # Overleaf 用 latexmkrc（SocietyProfile の tex_engine / bib_engine に準拠）
    if tex_engine in {"lualatex", "xelatex"}:
        pdf_mode = 4 if tex_engine == "lualatex" else 5
        latexmk_content = (
            f"$pdflatex = '{tex_engine} -synctex=1 -interaction=nonstopmode %O %S';\n"
            f"$bibtex = '{bib_engine} %O %B';\n"
            f"$pdf_mode = {pdf_mode};\n"
        )
    else:
        latexmk_content = (
            f"$latex = '{tex_engine} -kanji=utf8 -synctex=1 -interaction=nonstopmode %O %S';\n"
            f"$bibtex = '{bib_engine} -kanji=utf8 %O %B';\n"
            "$dvipdf = 'dvipdfmx %O -o %D %S';\n"
            "$makeindex = 'mendex -U %O -o %D %S';\n"
            "$pdf_mode = 3;\n"
        )
    (project_dir / "latexmkrc").write_text(latexmk_content, encoding="utf-8")

    # 参照画像を相対パス維持でコピー（workspace_root と paper_base の双方を探索）
    for rel_img in sorted(referenced_images):
        candidates = [workspace_root / rel_img]
        if paper_base is not None:
            candidates.append(paper_base / rel_img)
        src_img = next((c for c in candidates if c.exists()), None)
        if src_img is not None:
            dst_img = project_dir / rel_img
            dst_img.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_img, dst_img)

    # Overleaf ガイドを配置
    section_list_md = "\n".join(f"- `sections/{s}.tex`" for s in [*body_stems, *([ack_stem] if ack_stem else []), *([appendix_stem] if appendix_stem else [])])
    (project_dir / "README_OVERLEAF.md").write_text(
        "# Overleaf インポート & 編集ガイド\n\n"
        "## 1. インポート手順\n"
        "1. Overleaf のダッシュボードで **New Project** → **Upload Project** を選択します。\n"
        "2. プロジェクト ZIP をアップロードします。\n"
        "3. 左上 **Menu** → **Compiler** が **LaTeX** になっていることを確認してください（`latexmkrc` により `platex` + `pbibtex` + `dvipdfmx` が自動実行されます）。\n\n"
        "## 2. ファイル構成\n"
        "- `main.tex`: 論文全体のエントリポイント（タイトル・著者・要旨・キーワード・各章の `\\input`）\n"
        f"{section_list_md}\n"
        "- `references.bib`: 参考文献データベース\n"
        "- `assets/`: 図表画像および BoundingBox (`.xbb`)\n",
        encoding="utf-8",
    )

    return main_tex_path


def package_overleaf_zip(project_dir: Path, zip_path: Path) -> Path:
    """Overleaf インポート用 ZIP を生成する（中間ビルド生成物は除外）。"""
    excluded_suffixes = {".aux", ".bbl", ".blg", ".dvi", ".fls", ".fdb_latexmk", ".log", ".pdf", ".out"}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(project_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() not in excluded_suffixes and not p.name.endswith(".synctex.gz"):
                zf.write(p, p.relative_to(project_dir).as_posix())
    return zip_path


def _docker_compose_base(workspace_root: Path) -> list[str]:
    """infra/compose.yaml を指す Docker Compose ベースコマンドを返す。"""
    infra_compose = workspace_root / "infra" / "compose.yaml"
    if infra_compose.exists():
        return ["docker", "compose", "-f", str(infra_compose)]
    return ["docker", "compose"]


def _is_docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        ping = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        return ping.returncode == 0
    except Exception:
        return False


def _run_pandoc_via_docker(
    workspace_root: Path,
    preprocessed_files: list[Path],
    combined_tmp: Path,
    template_path: Path,
    crossref_config: Path,
    bib_file: Path,
) -> subprocess.CompletedProcess[str]:
    """infra/compose.yaml の pandoc コンテナ上で Markdown -> LaTeX 変換を実行する。"""
    import shlex

    def _rel(p: Path) -> str:
        return f"/workspace/{p.resolve().relative_to(workspace_root.resolve()).as_posix()}"

    pandoc_args = [
        "pandoc",
        *[_rel(f) for f in preprocessed_files],
        "--from=markdown+east_asian_line_breaks+table_captions",
        "--to=latex",
        "--natbib",
        f"--output={_rel(combined_tmp)}",
        f"--template={_rel(template_path)}",
        "--filter=pandoc-crossref",
        f"-McrossrefYaml={_rel(crossref_config)}",
        f"--bibliography={_rel(bib_file)}",
    ]
    container_cmd = " ".join(shlex.quote(a) for a in pandoc_args)
    cmd = [*_docker_compose_base(workspace_root), "run", "--rm", "--entrypoint", "/bin/sh", "pandoc", "-c", container_cmd]
    return subprocess.run(
        cmd,
        cwd=str(workspace_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )


def build_intermediate_latex(
    target: str = "paper",
    workspace_root: Path | None = None,
    project_id: str | None = None,
    paper_id: str | None = None,
    runner: str = "auto",
    source_dir: str | None = None,
) -> Path:
    root = workspace_root or get_workspace_root()
    from backend.engine.context.society_profile import load_society_profile
    society_profile = load_society_profile(root, project_id=project_id, paper_id=paper_id)
    bib_style = society_profile.bib_style
    society_assets_dir = society_profile.assets_dir
    tex_engine = society_profile.tex_engine
    bib_engine = society_profile.bib_engine
    postprocess_mode = society_profile.postprocess_mode

    ctx = None
    chapter_specs = None
    if project_id and paper_id:
        from backend.engine.context.project_context import resolve_paper_context
        resolved_target_dir = source_dir or ("drafts" if target == "sample" else None)
        ctx = resolve_paper_context(
            repo_root=root,
            project_id=project_id,
            paper_id=paper_id,
            target_dir=resolved_target_dir,
        )
        dist_dir = ctx.dist_dir
        src_dir = ctx.src_dir
        chapter_specs = ctx.chapters
    else:
        is_sample = target == "sample"
        cand_src = root / ("sample_src" if is_sample else "src")
        if cand_src.exists():
            dist_dir = root / "dist"
            src_dir = cand_src
        else:
            default_paper = root / "projects" / "course-navi-syllabus" / "papers" / "sig-dbs-2026"
            sub = "drafts" if is_sample else "src"
            if (default_paper / sub).exists():
                project_id = "course-navi-syllabus"
                paper_id = "sig-dbs-2026"
                from backend.engine.context.project_context import resolve_paper_context
                ctx = resolve_paper_context(
                    repo_root=root,
                    project_id=project_id,
                    paper_id=paper_id,
                    target_dir=sub,
                )
                dist_dir = ctx.dist_dir
                src_dir = ctx.src_dir
                chapter_specs = ctx.chapters
            else:
                dist_dir = root / "dist"
                src_dir = cand_src

    dist_dir.mkdir(parents=True, exist_ok=True)

    project_dir = dist_dir / f"overleaf_{target}"
    project_dir.mkdir(parents=True, exist_ok=True)
    main_tex = project_dir / "main.tex"

    abstract_file, body_files, ack_file, appendix_file = _collect_source_files(src_dir, chapter_specs=chapter_specs)
    chapter_files = [*body_files, *([ack_file] if ack_file else []), *([appendix_file] if appendix_file else [])]
    all_files = [abstract_file, *chapter_files]
    chapter_stems = [p.stem for p in chapter_files]

    # 古い前処理済みディレクトリがあれば削除して最新状態を担保
    preproc_dir = dist_dir / f".preprocessed_{target}"
    if preproc_dir.exists():
        shutil.rmtree(preproc_dir, ignore_errors=True)
    # 評価実験グラフの自動生成 (DB更新追従)
    paper_base = src_dir.parent if (project_id and paper_id) else root
    eval_fig = paper_base / "assets" / "eval_retrieval_comparison.png"
    db_file = ctx.experiments_db_path if ctx is not None else (root / "data" / "experiments.db")
    if db_file is not None and db_file.exists() and (not eval_fig.exists() or db_file.stat().st_mtime > eval_fig.stat().st_mtime):
        try:
            from backend.engine.build.generate_eval_figures import generate_evaluation_figures
            generate_evaluation_figures(str(db_file), str(eval_fig))
        except Exception as e:
            print(f"[build_latex] [WARN] Evaluation figure generation failed: {e}")

    mermaid_cache_dir = (ctx.assets_dir / "mermaid_cache") if ctx is not None else (root / "assets" / "mermaid_cache")
    preprocessed_files = preprocess_markdown_files(
        all_files,
        workspace_root=root,
        temp_dir=preproc_dir,
        cache_dir=mermaid_cache_dir,
    )
    preprocessed_files = _stage_preprocessed_files(preprocessed_files, preproc_dir)
    _inject_section_markers(preprocessed_files, chapter_stems)

    template_path = root / society_profile.template_latex
    if not template_path.exists():
        raise FileNotFoundError(f"LaTeX template not found: {template_path}")

    crossref_config = (
        paper_base / "crossref_config.yaml"
        if (paper_base / "crossref_config.yaml").exists()
        else (root / "config" / "crossref_config.yaml")
    )
    bib_file = ctx.bib_path if ctx is not None else resolve_active_bib_path(root)

    env = os.environ.copy()
    local_app_pandoc_dir = os.path.expandvars(r"%LOCALAPPDATA%\Pandoc")
    if local_app_pandoc_dir not in env.get("PATH", ""):
        env["PATH"] = f"{local_app_pandoc_dir};" + env.get("PATH", "")

    pandoc_bin = None if runner == "docker" else shutil.which("pandoc", path=env["PATH"])
    if runner != "docker" and not pandoc_bin and os.path.exists(os.path.join(local_app_pandoc_dir, "pandoc.exe")):
        pandoc_bin = os.path.join(local_app_pandoc_dir, "pandoc.exe")

    combined_tmp = preproc_dir / "_combined.tex"
    if pandoc_bin:
        has_crossref = (
            shutil.which("pandoc-crossref", path=env.get("PATH", "")) is not None
            or shutil.which("pandoc-crossref") is not None
        )
        cmd = [
            str(pandoc_bin),
            *[str(f) for f in preprocessed_files],
            "--from=markdown+east_asian_line_breaks+table_captions",
            "--to=latex",
            "--natbib",
            f"--output={combined_tmp}",
            f"--template={template_path}",
        ]
        if has_crossref:
            cmd.extend([
                "--filter=pandoc-crossref",
                f"-McrossrefYaml={crossref_config}",
            ])
        else:
            print("[build_latex] [WARN] Host pandoc-crossref not found in PATH; running pandoc without filter for intermediate LaTeX generation.")
        cmd.append(f"--bibliography={bib_file}")

        print(f"[build_latex] Generating Overleaf modular LaTeX ({target}): {project_dir.name}/main.tex + sections/*.tex ...")
        result = subprocess.run(
            cmd, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
        )
    elif runner in {"auto", "docker"} and _is_docker_available():
        print(f"[build_latex] Generating Overleaf modular LaTeX via Docker ({target}): {project_dir.name}/main.tex + sections/*.tex ...")
        result = _run_pandoc_via_docker(
            workspace_root=root,
            preprocessed_files=preprocessed_files,
            combined_tmp=combined_tmp,
            template_path=template_path,
            crossref_config=crossref_config,
            bib_file=bib_file,
        )
    else:
        if main_tex.exists():
            print(f"[build_latex] [INFO] Host pandoc not found and Docker unavailable. Utilizing existing Overleaf project: {main_tex}")
            return main_tex
        raise RuntimeError(
            "pandoc がホスト環境に見つからず、Docker も利用できないため中間 LaTeX を生成できません。"
            "Docker Desktop を起動して再実行するか、pandoc をインストールしてください。"
        )

    if result.returncode != 0:
        if main_tex.exists():
            print(f"[build_latex] [WARN] Pandoc execution failed ({result.stderr.strip()}). Falling back to existing {main_tex}")
            return main_tex
        print(f"[build_latex] Pandoc Error:\n{result.stderr}", file=sys.stderr)
        raise RuntimeError(f"Pandoc failed with code {result.returncode}")

    processed_tex = postprocess_latex_content(combined_tmp.read_text(encoding="utf-8"), mode=postprocess_mode)
    main_tex = _write_overleaf_project(
        combined_tex=processed_tex,
        project_dir=project_dir,
        body_stems=[p.stem for p in body_files],
        ack_stem=ack_file.stem if ack_file else None,
        appendix_stem=appendix_file.stem if appendix_file else None,
        bib_file=bib_file,
        workspace_root=root,
        bib_style=bib_style,
        society_assets_dir=society_assets_dir,
        tex_engine=tex_engine,
        bib_engine=bib_engine,
        paper_base=paper_base,
    )
    print(f"[build_latex] [OK] Overleaf project generated: {project_dir} ({len(chapter_stems)} sections)")
    return main_tex


def compile_latex_to_pdf(
    tex_path: Path,
    workspace_root: Path | None = None,
    target: str = "paper",
    tex_engine: str = "platex",
    runner: str = "auto",
) -> Path:
    root = workspace_root or get_workspace_root()
    project_dir = tex_path.parent
    dist_dir = project_dir.parent
    local_pdf = project_dir / "main.pdf"
    out_pdf = dist_dir / ("sample_draft.pdf" if target == "sample" else "paper_draft.pdf")

    # 1. ローカル latexmk + tex_engine が利用可能な場合のみローカルコンパイルを試行
    if runner != "docker" and shutil.which("latexmk") is not None and shutil.which(tex_engine) is not None:
        print(f"[build_latex] Compiling Overleaf project via local latexmk ({tex_engine}) ...")
        extractbb_bin = shutil.which("extractbb")
        if extractbb_bin and (project_dir / "assets").exists():
            imgs = [str(p) for p in (project_dir / "assets").rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf"}]
            if imgs:
                subprocess.run([extractbb_bin, *imgs], cwd=str(project_dir), capture_output=True, text=True, encoding="utf-8", errors="replace")
        res = subprocess.run(
            ["latexmk", tex_path.name],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode == 0 and local_pdf.exists():
            shutil.copy2(local_pdf, out_pdf)
            print(f"[build_latex] [OK] PDF successfully compiled via local TeX: {out_pdf}")
            return out_pdf
        if runner == "local":
            raise RuntimeError(f"ローカル latexmk ({tex_engine}) でのコンパイルに失敗しました (Exit Code {res.returncode})")

    # 2. Docker Compose (infra/compose.yaml) によるコンテナ内ビルドの試行 (latexmkrc 準拠 + .xbb 生成)
    if runner != "local" and _is_docker_available():
        try:
            print(f"[build_latex] Attempting compilation via Docker Compose ({project_dir.name}) ...")
            rel_proj = project_dir.relative_to(root).as_posix()
            container_cmd = (
                f"cd /workspace/{rel_proj} && "
                "find . -type f \\( -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.pdf' \\) "
                "-not -name 'main.pdf' -exec extractbb {} + 2>/dev/null || true && "
                f"latexmk {tex_path.name}"
            )
            d_res = subprocess.run(
                [*_docker_compose_base(root), "run", "--rm", "--entrypoint", "/bin/sh", "pandoc", "-c", container_cmd],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            if d_res.returncode == 0 and local_pdf.exists():
                shutil.copy2(local_pdf, out_pdf)
                print(f"[build_latex] [OK] PDF successfully compiled via Docker: {out_pdf}")
                return out_pdf
            else:
                print(f"[build_latex] Docker compilation stdout:\n{d_res.stdout}")
                if d_res.stderr:
                    print(f"[build_latex] Docker compilation stderr:\n{d_res.stderr}", file=sys.stderr)
                err_tail = (d_res.stderr or d_res.stdout or "").strip()
                err_summary = "\n".join(err_tail.splitlines()[-25:])
                raise RuntimeError(
                    f"Dockerコンテナ内でのLaTeX組版コンパイルに失敗しました (Exit Code {d_res.returncode})。\n"
                    f"【エラー詳細】\n{err_summary}\n"
                    f"詳細は {project_dir / 'main.log'} を確認してください。"
                )
        except RuntimeError:
            raise
        except Exception as e:
            print(f"[build_latex] Docker execution failed: {e}")
            raise RuntimeError(f"Dockerコマンド実行中に例外が発生しました: {e}")

    # 3. TeX / Docker いずれも利用できない場合: 明確なエラー通知を行って停止 (Fail-Fast)
    border = "=" * 72
    error_msg = (
        f"\n{border}\n"
        f"❌ [ERROR] LaTeX コンパイル環境 (Docker Desktop または TeX Live) が利用できません！\n"
        f"● Overleaf 用 LaTeX プロジェクト: {project_dir} は正常に生成されました。\n"
        f"● 学会公式スタイルによる PDF 生成には Docker Desktop またはローカル TeX Live が必要です。\n\n"
        f"【対処方法】\n"
        f"1. Docker Desktop を起動してください。\n"
        f"2. 起動後、再度以下のコマンドを実行してください：\n"
        f"   uv run python -m cli.build --target {target}\n"
        f"{border}\n"
    )
    print(error_msg, file=sys.stderr)
    raise RuntimeError(
        f"Docker Desktop または TeX Live が起動していません。Overleaf プロジェクト ({project_dir}) は生成完了しています。PDF生成にはDockerを起動してください。"
    )


def build_pipeline(
    target: str = "paper",
    project_id: str | None = None,
    paper_id: str | None = None,
    build_format: str = "pdf",
    runner: str = "auto",
    source_dir: str | None = None,
) -> dict:
    root = get_workspace_root()
    from backend.engine.context.society_profile import load_society_profile
    society_profile = load_society_profile(root, project_id=project_id, paper_id=paper_id)

    tex_file = build_intermediate_latex(
        target, root, project_id=project_id, paper_id=paper_id, runner=runner, source_dir=source_dir
    )
    project_dir = tex_file.parent
    zip_file = project_dir.parent / f"{target}_overleaf.zip"

    if build_format in {"tex", "overleaf"}:
        if build_format == "overleaf":
            package_overleaf_zip(project_dir, zip_file)
        return {
            "success": True,
            "target": target,
            "format": build_format,
            "tex_path": str(tex_file),
            "sections_dir": str(project_dir / "sections"),
            "overleaf_dir": str(project_dir),
            "overleaf_zip": str(zip_file) if build_format == "overleaf" else None,
            "pdf_path": None,
            "size_kb": 0.0,
            "docker_active": False,
            "message": f"中間 LaTeX ({tex_file.name}) の生成が完了しました。",
        }

    try:
        pdf_file = compile_latex_to_pdf(
            tex_file,
            root,
            target=target,
            tex_engine=society_profile.tex_engine,
            runner=runner,
        )
        package_overleaf_zip(project_dir, zip_file)
        stat = pdf_file.stat()
        return {
            "success": True,
            "target": target,
            "format": build_format,
            "tex_path": str(tex_file),
            "sections_dir": str(project_dir / "sections"),
            "overleaf_dir": str(project_dir),
            "overleaf_zip": str(zip_file),
            "pdf_path": str(pdf_file),
            "size_kb": round(stat.st_size / 1024, 2),
            "docker_active": True,
            "message": f"LaTeX 組版ビルドが正常完了しました: {pdf_file.name} ({round(stat.st_size / 1024, 2)} KB)",
        }
    except RuntimeError as ex:
        package_overleaf_zip(project_dir, zip_file)
        return {
            "success": False,
            "target": target,
            "format": build_format,
            "tex_path": str(tex_file),
            "sections_dir": str(project_dir / "sections"),
            "overleaf_dir": str(project_dir),
            "overleaf_zip": str(zip_file),
            "pdf_path": None,
            "size_kb": 0.0,
            "docker_active": False,
            "error": str(ex),
            "message": str(ex),
        }


def main():
    parser = argparse.ArgumentParser(description="LaTeX / PDF Build Pipeline")
    parser.add_argument("--project", default="course-navi-syllabus", help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--paper", default="sig-dbs-2026", help="論文ID (papers/<paper_id>/)")
    parser.add_argument(
        "--source",
        default=None,
        choices=["manuscript", "drafts", "src"],
        help="ビルド元ディレクトリ (manuscript, drafts, または src)",
    )
    parser.add_argument("--target", default="paper", choices=["paper", "sample"], help="[後方互換] ビルド対象 (paper=src, sample=drafts)")
    parser.add_argument("--format", dest="build_format", default="pdf", choices=["pdf", "tex", "overleaf", "all"], help="出力形式")
    parser.add_argument("--runner", default="auto", choices=["auto", "local", "docker"], help="実行バックエンド")
    args = parser.parse_args()

    resolved_target = args.target
    if args.source is not None:
        resolved_target = "sample" if args.source == "drafts" else "paper"

    res = build_pipeline(
        resolved_target,
        project_id=args.project,
        paper_id=args.paper,
        build_format=args.build_format,
        runner=args.runner,
        source_dir=args.source,
    )
    if res["success"]:
        print("=" * 60)
        print(f"  LaTeX Build Pipeline: {resolved_target.upper()} ({args.build_format.upper()}) SUCCESS")
        print("=" * 60)
        print(f"● Overleaf 構成 : {res['overleaf_dir']} (main.tex + sections/)")
        if res.get("overleaf_zip"):
            print(f"● Overleaf ZIP  : {res['overleaf_zip']}")
        if res.get("pdf_path"):
            print(f"● 成果物 PDF    : {res['pdf_path']} ({res['size_kb']} KB)")
        print("=" * 60)
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
