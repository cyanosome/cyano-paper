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

import argparse
import os
import shutil
import subprocess
import sys
import re
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from scripts.render_mermaid import preprocess_markdown_files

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
    return Path(__file__).resolve().parent.parent


def postprocess_latex_content(tex: str) -> str:
    """Pandoc が生成した LaTeX ソースを情報処理学会 2段組仕様に最適化する"""
    def repl_table(m):
        full = m.group(0)
        # \begin{longtable}[]{...} の中身（列定義全体）を取得
        col_match = re.search(r'\\begin\{longtable\}\[\]\{(.*?)\}\s*\\caption', full, re.DOTALL)
        if not col_match:
            return full
        cols = col_match.group(1).replace(r'\columnwidth', r'\linewidth').strip()

        cap_match = re.search(r'\\caption\{(\\label\{[^}]+\})?(.*?)\}\\tabularnewline', full)
        label_str = ''
        caption_text = ''
        if cap_match:
            label_str = cap_match.group(1) or ''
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

        res = [
            r'\begin{table*}[t]',
            r'\centering',
            f'\\caption{{{caption_text}}}{label_str}',
            f'\\begin{{tabular}}{{{cols}}}',
            r'\toprule',
            header_content.strip(),
            r'\midrule',
            body,
            r'\end{tabular}',
            r'\end{table*}'
        ]
        return '\n'.join(res)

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
            'system_architecture' in full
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

    figure_pattern = re.compile(r'\\begin\{figure\}.*?\\end\{figure\}', re.DOTALL)
    tex = figure_pattern.sub(repl_figure, tex)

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
    }
    for char, rep in unicode_replacements.items():
        if char in tex:
            tex = tex.replace(char, rep)

    return tex


def postprocess_latex_file(tex_file: Path | str) -> None:
    path = Path(tex_file)
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    processed = postprocess_latex_content(text)
    path.write_text(processed, encoding="utf-8")


def build_intermediate_latex(target: str = "paper", workspace_root: Path | None = None) -> Path:
    root = workspace_root or get_workspace_root()
    dist_dir = root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    is_sample = target == "sample"
    src_dir = root / ("sample_src" if is_sample else "src")
    out_tex = dist_dir / ("sample_draft.tex" if is_sample else "paper_draft.tex")

    files = [
        src_dir / "00_abstract.md",
        src_dir / "01_introduction.md",
        src_dir / "02_related_work.md",
        src_dir / "03_proposed_method.md",
    ]

    # 新5章構成 (04_evaluation.md, 05_conclusion.md) と 旧6章構成 (04_implementation.md, 05_evaluation.md, 06_conclusion.md) の双方に対応
    if (src_dir / "04_evaluation.md").exists():
        files.append(src_dir / "04_evaluation.md")
    elif (src_dir / "04_implementation.md").exists():
        files.append(src_dir / "04_implementation.md")
        files.append(src_dir / "05_evaluation.md")
    elif (src_dir / "05_evaluation.md").exists():
        files.append(src_dir / "05_evaluation.md")

    if (src_dir / "05_conclusion.md").exists():
        files.append(src_dir / "05_conclusion.md")
    elif (src_dir / "06_conclusion.md").exists():
        files.append(src_dir / "06_conclusion.md")

    for f in files:
        if not f.exists():
            raise FileNotFoundError(f"Source markdown not found: {f}")

    # 古い前処理済みディレクトリがあれば削除して最新状態を担保
    preproc_dir = dist_dir / f".preprocessed_{target}"
    if preproc_dir.exists():
        shutil.rmtree(preproc_dir, ignore_errors=True)
    files = preprocess_markdown_files(files, workspace_root=root, temp_dir=preproc_dir)

    template_path = root / "templates" / "ipsj_template.latex"
    if not template_path.exists():
        raise FileNotFoundError(f"LaTeX template not found: {template_path}")

    crossref_config = root / "config" / "crossref_config.yaml"
    bib_file = resolve_active_bib_path(root)

    env = os.environ.copy()
    local_app_pandoc_dir = os.path.expandvars(r"%LOCALAPPDATA%\Pandoc")
    if local_app_pandoc_dir not in env.get("PATH", ""):
        env["PATH"] = f"{local_app_pandoc_dir};" + env.get("PATH", "")

    pandoc_bin = shutil.which("pandoc", path=env["PATH"])
    if not pandoc_bin and os.path.exists(os.path.join(local_app_pandoc_dir, "pandoc.exe")):
        pandoc_bin = os.path.join(local_app_pandoc_dir, "pandoc.exe")

    if not pandoc_bin:
        # ホスト環境に pandoc が直接導入されていない場合
        if out_tex.exists():
            print(f"[build_latex] [INFO] Host pandoc not found. Utilizing existing intermediate LaTeX: {out_tex.name}")
            return out_tex
        raise RuntimeError(
            "pandoc がホスト環境に見つからず、既存の中間LaTeXも存在しません。"
            "Docker Desktop を起動してコンテナビルドを実行するか、pandoc をインストールしてください。"
        )

    has_crossref = (
        shutil.which("pandoc-crossref", path=env.get("PATH", "")) is not None
        or shutil.which("pandoc-crossref") is not None
    )

    cmd = [
        str(pandoc_bin),
        *[str(f) for f in files],
        "--from=markdown+east_asian_line_breaks+table_captions",
        "--to=latex",
        "--natbib",
        f"--output={out_tex}",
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

    print(f"[build_latex] Generating intermediate LaTeX ({target}): {out_tex.name} ...")
    result = subprocess.run(
        cmd, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
    )
    if result.returncode != 0:
        if out_tex.exists():
            postprocess_latex_file(out_tex)
            print(f"[build_latex] [WARN] Pandoc execution failed ({result.stderr.strip()}). Falling back to existing {out_tex.name}")
            return out_tex
        print(f"[build_latex] Pandoc Error:\n{result.stderr}", file=sys.stderr)
        raise RuntimeError(f"Pandoc failed with code {result.returncode}")

    postprocess_latex_file(out_tex)
    print(f"[build_latex] [OK] Intermediate LaTeX generated & optimized: {out_tex} ({out_tex.stat().st_size} bytes)")
    return out_tex


def compile_latex_to_pdf(tex_path: Path, workspace_root: Path | None = None) -> Path:
    root = workspace_root or get_workspace_root()
    dist_dir = root / "dist"
    pdf_path = tex_path.with_suffix(".pdf")

    # 1. ローカル latexmk / uplatex の検出
    has_latexmk = shutil.which("latexmk") is not None
    has_uplatex = shutil.which("uplatex") is not None

    if has_latexmk or has_uplatex:
        print(f"[build_latex] Compiling LaTeX via local TeX engine ...")
        tex_cmd = [
            "latexmk",
            "-uplatex",
            "-pdfdvi",
            f"-output-directory={dist_dir}",
            str(tex_path),
        ] if has_latexmk else [
            "uplatex",
            "-kanji=utf8",
            f"-output-directory={dist_dir}",
            str(tex_path),
        ]
        res = subprocess.run(tex_cmd, cwd=str(root), capture_output=True, text=True)
        if res.returncode == 0 and pdf_path.exists():
            print(f"[build_latex] [OK] PDF successfully compiled via local TeX: {pdf_path}")
            return pdf_path

    # 2. Docker Compose によるコンテナ内ビルドの試行
    has_docker = shutil.which("docker") is not None
    docker_active = False

    if has_docker:
        try:
            ping_res = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if ping_res.returncode == 0:
                docker_active = True
                print(f"[build_latex] Attempting compilation via Docker Compose ...")
                target_arg = "build-sample" if "sample" in tex_path.name else "build"
                d_res = subprocess.run(
                    ["docker", "compose", "run", "--rm", "pandoc", target_arg],
                    cwd=str(root),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=180,
                )
                if d_res.returncode == 0 and pdf_path.exists():
                    print(f"[build_latex] [OK] PDF successfully compiled via Docker: {pdf_path}")
                    return pdf_path
                else:
                    print(f"[build_latex] Docker compilation stdout:\n{d_res.stdout}")
                    if d_res.stderr:
                        print(f"[build_latex] Docker compilation stderr:\n{d_res.stderr}", file=sys.stderr)
                    err_tail = (d_res.stderr or d_res.stdout or "").strip()
                    err_lines = err_tail.splitlines()[-25:]
                    err_summary = "\n".join(err_lines)
                    raise RuntimeError(
                        f"Dockerコンテナ内でのLaTeX組版コンパイルに失敗しました (Exit Code {d_res.returncode})。\n"
                        f"【エラー詳細】\n{err_summary}\n"
                        f"詳細は dist/{tex_path.stem}.log を確認してください。"
                    )
        except RuntimeError:
            raise
        except Exception as e:
            print(f"[build_latex] Docker execution failed: {e}")
            raise RuntimeError(f"Dockerコマンド実行中に例外が発生しました: {e}")

    # 3. TeX / Docker いずれも利用できない場合: 明確なエラー通知を行って停止 (Fail-Fast)
    border = "=" * 72
    target_name = "sample" if "sample" in tex_path.name else "paper"
    error_msg = (
        f"\n{border}\n"
        f"❌ [ERROR] LaTeX コンパイル環境 (Docker Desktop または TeX Live) が利用できません！\n"
        f"● 中間 LaTeX ソース: {tex_path} は正常に生成されました。\n"
        f"● 学会公式 (ipsj.cls) による 2段組 PDF の生成には Docker Desktop またはローカル TeX Live が必要です。\n\n"
        f"【対処方法】\n"
        f"1. Docker Desktop を起動してください。\n"
        f"2. 起動後、再度以下のいずれかのコマンドを実行してください：\n"
        f"   uv run python scripts/build_latex.py --target {target_name}\n"
        f"   (または: docker compose run --rm pandoc {'build-sample' if target_name == 'sample' else 'build'})\n"
        f"{border}\n"
    )
    print(error_msg, file=sys.stderr)
    raise RuntimeError(
        f"Docker Desktop または TeX Live が起動していません。中間LaTeX ({tex_path.name}) は生成完了しています。PDF生成にはDockerを起動してください。"
    )


def build_pipeline(target: str = "paper") -> dict:
    root = get_workspace_root()
    tex_file = build_intermediate_latex(target, root)

    try:
        pdf_file = compile_latex_to_pdf(tex_file, root)
        stat = pdf_file.stat()
        return {
            "success": True,
            "target": target,
            "tex_path": str(tex_file),
            "pdf_path": str(pdf_file),
            "size_kb": round(stat.st_size / 1024, 2),
            "docker_active": True,
            "message": f"LaTeX 組版ビルドが正常完了しました: {pdf_file.name} ({round(stat.st_size / 1024, 2)} KB)",
        }
    except RuntimeError as ex:
        return {
            "success": False,
            "target": target,
            "tex_path": str(tex_file),
            "pdf_path": None,
            "size_kb": 0.0,
            "docker_active": False,
            "error": str(ex),
            "message": str(ex),
        }


def main():
    parser = argparse.ArgumentParser(description="IPSJ LaTeX Migration Build Pipeline")
    parser.add_argument("--target", default="paper", choices=["paper", "sample"], help="ビルド対象 (paper または sample)")
    args = parser.parse_args()

    res = build_pipeline(args.target)
    if res["success"]:
        print("=" * 60)
        print(f"  LaTeX Migration Pipeline: {args.target.upper()} BUILD SUCCESS")
        print("=" * 60)
        print(f"● 中間 LaTeX : {res['tex_path']}")
        print(f"● 成果物 PDF : {res['pdf_path']} ({res['size_kb']} KB)")
        print("=" * 60)
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
