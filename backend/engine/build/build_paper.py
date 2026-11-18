"""scripts/build_paper.py - Cross-platform Pandoc build script for IPSJ paper.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parents[3]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from backend.engine.build.postprocess_docx import postprocess_docx
from backend.engine.build.render_mermaid import preprocess_markdown_files
from backend.mcp_hub.tools.bibtex_tool import resolve_active_bib_path


def build_paper(
    src_dir: str = "src",
    output_docx: str = "dist/paper_draft.docx",
    ref_docx: str = "templates/ipsj_sig.docx",
    bib_file: str | None = None,
    csl_file: str = "bib/ipsj.csl",
    crossref_yaml: str = "config/crossref_config.yaml",
) -> int:
    repo_root = Path(__file__).resolve().parents[3]
    dist_dir = repo_root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    # Ensure pandoc is available in PATH
    local_pandoc = Path.home() / "AppData" / "Local" / "Pandoc"
    if local_pandoc.exists():
        os.environ["PATH"] = str(local_pandoc) + os.pathsep + os.environ.get("PATH", "")

    pandoc_exe = shutil.which("pandoc")
    if not pandoc_exe:
        print("[build_paper] Error: pandoc not found in PATH.", file=sys.stderr)
        return 1

    src_files = [
        "00_abstract.md",
        "01_introduction.md",
        "02_related_work.md",
        "03_proposed_method.md",
        "04_implementation.md",
        "05_evaluation.md",
        "06_conclusion.md",
    ]

    input_path_objs = [repo_root / src_dir / f for f in src_files]
    for p in input_path_objs:
        if not p.exists():
            print(f"[build_paper] Error: source file not found: {p}", file=sys.stderr)
            return 1

    preproc_dir = dist_dir / f".preprocessed_docx_{Path(src_dir).name}"
    if preproc_dir.exists():
        shutil.rmtree(preproc_dir, ignore_errors=True)
    processed_objs = preprocess_markdown_files(input_path_objs, workspace_root=repo_root, temp_dir=preproc_dir)
    input_paths = [str(p) for p in processed_objs]

    output_path = repo_root / output_docx
    cmd = [
        pandoc_exe,
        *input_paths,
        "--from=markdown+east_asian_line_breaks+table_captions",
        "--to=docx",
        f"--output={output_path}",
        f"--reference-doc={repo_root / ref_docx}",
    ]

    has_crossref = shutil.which("pandoc-crossref") is not None
    if has_crossref:
        cmd.extend([
            "--filter=pandoc-crossref",
            "-M", f"crossrefYaml={repo_root / crossref_yaml}",
            "-M", "autoEqnLabels=true",
            "-M", "codeBlockCaptions=true",
        ])

    active_bib = (repo_root / bib_file) if bib_file else resolve_active_bib_path(repo_root)
    cmd.extend([
        "--citeproc",
        f"--bibliography={active_bib}",
        f"--csl={repo_root / csl_file}",
    ])

    print(f"[build_paper] Running Pandoc: {' '.join(cmd[:4])} ...")
    res = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[build_paper] Pandoc build failed:\n{res.stderr}", file=sys.stderr)
        return res.returncode

    print(f"[build_paper] Pandoc build succeeded -> {output_path}")

    # Post-process for 2-column continuous section break
    postprocess_docx(str(output_path))
    return 0


if __name__ == "__main__":
    sys.exit(build_paper())
