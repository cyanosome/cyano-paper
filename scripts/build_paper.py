"""scripts/build_paper.py - Cross-platform Pandoc build script for IPSJ paper.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from scripts.postprocess_docx import postprocess_docx


def build_paper(
    src_dir: str = "src",
    output_docx: str = "dist/paper_draft.docx",
    ref_docx: str = "templates/ipsj_sig.docx",
    bib_file: str = "bib/references.bib",
    csl_file: str = "bib/ipsj.csl",
    crossref_yaml: str = "config/crossref_config.yaml",
) -> int:
    repo_root = Path(__file__).resolve().parent.parent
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

    input_paths = [str(repo_root / src_dir / f) for f in src_files]
    for p in input_paths:
        if not Path(p).exists():
            print(f"[build_paper] Error: source file not found: {p}", file=sys.stderr)
            return 1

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

    cmd.extend([
        "--citeproc",
        f"--bibliography={repo_root / bib_file}",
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
