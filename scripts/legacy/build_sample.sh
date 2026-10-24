#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}"

OUTPUT_DIR="dist"
OUTPUT_FILE="${OUTPUT_DIR}/sample_draft.docx"
mkdir -p "${OUTPUT_DIR}"

SAMPLE_FILES=(
    "sample_src/00_abstract.md"
    "sample_src/01_introduction.md"
    "sample_src/02_related_work.md"
    "sample_src/03_proposed_method.md"
    "sample_src/04_implementation.md"
    "sample_src/05_evaluation.md"
    "sample_src/06_conclusion.md"
    "sample_src/07_acknowledgements.md"
    "sample_src/08_appendix.md"
)

echo "sample_src の Pandoc ビルドを開始します..."

PANDOC_ARGS=(
    "${SAMPLE_FILES[@]}"
    --from=markdown+east_asian_line_breaks+table_captions
    --to=docx
    --output="${OUTPUT_FILE}"
    --reference-doc="templates/ipsj_sig.docx"
)

# 重要: pandoc-crossref は citeproc よりも前に配置すること
if command -v pandoc-crossref &> /dev/null; then
    PANDOC_ARGS+=(
        --filter=pandoc-crossref
        -M crossrefYaml="config/crossref_config.yaml"
        -M autoEqnLabels=true
        -M codeBlockCaptions=true
    )
else
    echo "[WARNING] pandoc-crossref が見つからないため、標準機能のみでビルドします。"
fi

PANDOC_ARGS+=(
    --citeproc
    --bibliography="bib/references.bib"
    --csl="bib/ipsj.csl"
)

pandoc "${PANDOC_ARGS[@]}"

echo "サンプル原稿のビルド成功！ 成果物: ${OUTPUT_FILE}"
