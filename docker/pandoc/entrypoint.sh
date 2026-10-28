#!/bin/bash
set -e

mkdir -p dist

case "$1" in
  build)
    echo "[pandoc-container] 本番原稿 (src/) の LaTeX Migration ビルドを開始します..."
    SRC_FILES=(
      "src/00_abstract.md"
      "src/01_introduction.md"
      "src/02_related_work.md"
      "src/03_proposed_method.md"
      "src/04_implementation.md"
      "src/05_evaluation.md"
      "src/06_conclusion.md"
    )

    # 1. 中間 LaTeX 生成
    pandoc "${SRC_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=latex \
      --output="dist/paper_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="bib/references.bib"
    echo "[pandoc-container] 中間 LaTeX 生成完了: dist/paper_draft.tex"

    # 2. latexmk による学会準拠 2段組 PDF コンパイル
    if command -v latexmk &> /dev/null; then
      echo "[pandoc-container] latexmk による PDF 組版中..."
      latexmk -uplatex -pdfdvi -output-directory=dist dist/paper_draft.tex
      echo "[pandoc-container] ビルド完了: dist/paper_draft.pdf"
    elif [ -f "scripts/build_latex.py" ]; then
      python3 scripts/build_latex.py --target paper
    fi
    ;;

  build-sample)
    echo "[pandoc-container] サンプル原稿 (sample_src/) の LaTeX Migration ビルドを開始します..."
    SAMPLE_FILES=(
      "sample_src/00_abstract.md"
      "sample_src/01_introduction.md"
      "sample_src/02_related_work.md"
      "sample_src/03_proposed_method.md"
      "sample_src/04_implementation.md"
      "sample_src/05_evaluation.md"
      "sample_src/06_conclusion.md"
    )

    # 1. 中間 LaTeX 生成
    pandoc "${SAMPLE_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=latex \
      --output="dist/sample_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="bib/references.bib"
    echo "[pandoc-container] 中間 LaTeX 生成完了: dist/sample_draft.tex"

    # 2. latexmk による学会準拠 2段組 PDF コンパイル
    if command -v latexmk &> /dev/null; then
      echo "[pandoc-container] latexmk による PDF 組版中..."
      latexmk -uplatex -pdfdvi -output-directory=dist dist/sample_draft.tex
      echo "[pandoc-container] ビルド完了: dist/sample_draft.pdf"
    elif [ -f "scripts/build_latex.py" ]; then
      python3 scripts/build_latex.py --target sample
    fi
    ;;

  *)
    # 任意の pandoc コマンド引数をそのまま実行
    exec pandoc "$@"
    ;;
esac
