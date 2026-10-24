#!/bin/bash
set -e

mkdir -p dist

case "$1" in
  build)
    echo "[pandoc-container] 本番原稿 (src/) のビルドを開始します..."
    SRC_FILES=(
      "src/00_abstract.md"
      "src/01_introduction.md"
      "src/02_related_work.md"
      "src/03_proposed_method.md"
      "src/04_implementation.md"
      "src/05_evaluation.md"
      "src/06_conclusion.md"
    )
    pandoc "${SRC_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=docx \
      --output="dist/paper_draft.docx" \
      --reference-doc="templates/ipsj_sig.docx" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      -M autoEqnLabels=true \
      -M codeBlockCaptions=true \
      --citeproc \
      --bibliography="bib/references.bib" \
      --csl="bib/ipsj.csl"
    echo "[pandoc-container] ビルド完了: dist/paper_draft.docx"
    ;;

  build-sample)
    echo "[pandoc-container] サンプル原稿 (sample_src/) のビルドを開始します..."
    SAMPLE_FILES=(
      "sample_src/00_abstract.md"
      "sample_src/01_introduction.md"
      "sample_src/02_related_work.md"
      "sample_src/03_proposed_method.md"
      "sample_src/04_implementation.md"
      "sample_src/05_evaluation.md"
      "sample_src/06_conclusion.md"
    )
    pandoc "${SAMPLE_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=docx \
      --output="dist/sample_draft.docx" \
      --reference-doc="templates/ipsj_sig.docx" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      -M autoEqnLabels=true \
      -M codeBlockCaptions=true \
      --citeproc \
      --bibliography="bib/references.bib" \
      --csl="bib/ipsj.csl"
    echo "[pandoc-container] ビルド完了: dist/sample_draft.docx"
    ;;

  *)
    # 任意の pandoc コマンド引数をそのまま実行
    exec pandoc "$@"
    ;;
esac
