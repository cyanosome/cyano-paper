#!/bin/bash
set -e

mkdir -p dist

export TEXINPUTS=".:/workspace:/workspace/templates/ipsj//:/workspace/assets//:"
export BSTINPUTS=".:/workspace:/workspace/templates/ipsj//:"
export BIBINPUTS=".:/workspace:/workspace/bib//:"

compile_latex() {
  local target_name="$1" # paper_draft or sample_draft
  echo "[pandoc-container] LaTeX 組版コンパイルを開始します: dist/${target_name}.tex -> dist/${target_name}.pdf"
  
  # Mermaid キャッシュ画像が存在する場合、platex + dvipdfmx 用に BoundingBox (.xbb) を生成
  if ls /workspace/assets/mermaid_cache/*.png >/dev/null 2>&1; then
    extractbb /workspace/assets/mermaid_cache/*.png >/dev/null 2>&1 || true
  fi
  if ls /workspace/assets/*.png >/dev/null 2>&1; then
    extractbb /workspace/assets/*.png >/dev/null 2>&1 || true
  fi

  cd dist
  
  # 情報処理学会 ipsj.cls (v4.1) は platex (JY1/JT1) を前提としているため platex / pbibtex を使用
  local tex_engine="platex"
  local bib_engine="pbibtex"

  echo "[pandoc-container] 使用エンジン: ${tex_engine} / ${bib_engine}"

  # 1回目のコンパイル
  ${tex_engine} -kanji=utf8 -interaction=nonstopmode -halt-on-error "${target_name}.tex" || {
    echo "[ERROR] 1回目の ${tex_engine} に失敗しました。ログを確認してください:"
    tail -n 40 "${target_name}.log" || true
    cd /workspace
    return 1
  }
  
  # BibTeX文献解決
  if [ -f "${target_name}.aux" ]; then
    ${bib_engine} -kanji=utf8 "${target_name}" || echo "[WARNING] ${bib_engine} 実行警告 (文献未参照またはフォーマット警告)"
  fi
  
  # 相互参照解決のための2回目コンパイル
  ${tex_engine} -kanji=utf8 -interaction=nonstopmode -halt-on-error "${target_name}.tex" || true
  
  # ページ番号・参照確定のための3回目コンパイル
  ${tex_engine} -kanji=utf8 -interaction=nonstopmode -halt-on-error "${target_name}.tex" || true
  
  # DVI から PDF 変換
  dvipdfmx "${target_name}.dvi" || {
    echo "[ERROR] dvipdfmx による PDF 変換に失敗しました。"
    cd /workspace
    return 1
  }
  
  cd /workspace
  echo "[pandoc-container] [OK] LaTeX 組版完了: dist/${target_name}.pdf"
}

case "$1" in
  build)
    echo "[pandoc-container] 本番原稿 (src/) の LaTeX Migration ビルドを開始します..."
    BIB_FILE="bib/references.bib"
    if [ -f "config/target_conf.yaml" ] && grep -qE "citation_mode:[[:space:]]*['\"]?verified_only" config/target_conf.yaml; then
      BIB_FILE="bib/verified_references.bib"
    fi
    target_src_dir="src"
    if [ -d "dist/.preprocessed_paper" ] && [ -f "dist/.preprocessed_paper/00_abstract.md" ]; then
      echo "[pandoc-container] Mermaid 前処理済み一時ファイルを検出: dist/.preprocessed_paper"
      target_src_dir="dist/.preprocessed_paper"
    fi

    SRC_FILES=(
      "${target_src_dir}/00_abstract.md"
      "${target_src_dir}/01_introduction.md"
      "${target_src_dir}/02_related_work.md"
      "${target_src_dir}/03_proposed_method.md"
    )
    if [ -f "${target_src_dir}/04_evaluation.md" ]; then
      SRC_FILES+=("${target_src_dir}/04_evaluation.md")
    elif [ -f "${target_src_dir}/04_implementation.md" ]; then
      SRC_FILES+=("${target_src_dir}/04_implementation.md")
      SRC_FILES+=("${target_src_dir}/05_evaluation.md")
    elif [ -f "${target_src_dir}/05_evaluation.md" ]; then
      SRC_FILES+=("${target_src_dir}/05_evaluation.md")
    fi

    if [ -f "${target_src_dir}/05_conclusion.md" ]; then
      SRC_FILES+=("${target_src_dir}/05_conclusion.md")
    elif [ -f "${target_src_dir}/06_conclusion.md" ]; then
      SRC_FILES+=("${target_src_dir}/06_conclusion.md")
    fi

    # 1. 中間 LaTeX 生成
    pandoc "${SRC_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=latex \
      --natbib \
      --output="dist/paper_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="${BIB_FILE}"
    
    # 2段組学会仕様最適化 (longtable -> table*)
    python3 -c "from scripts.build_latex import postprocess_latex_file; postprocess_latex_file('dist/paper_draft.tex')"
    echo "[pandoc-container] 中間 LaTeX 生成・最適化完了: dist/paper_draft.tex"

    # 2. LaTeX -> PDF コンパイル
    compile_latex "paper_draft"
    ;;

  build-sample)
    echo "[pandoc-container] サンプル原稿 (sample_src/) の LaTeX Migration ビルドを開始します..."
    BIB_FILE="bib/references.bib"
    if [ -f "config/target_conf.yaml" ] && grep -qE "citation_mode:[[:space:]]*['\"]?verified_only" config/target_conf.yaml; then
      BIB_FILE="bib/verified_references.bib"
    fi
    target_src_dir="sample_src"
    if [ -d "dist/.preprocessed_sample" ] && [ -f "dist/.preprocessed_sample/00_abstract.md" ]; then
      echo "[pandoc-container] Mermaid 前処理済み一時ファイルを検出: dist/.preprocessed_sample"
      target_src_dir="dist/.preprocessed_sample"
    fi

    SAMPLE_FILES=(
      "${target_src_dir}/00_abstract.md"
      "${target_src_dir}/01_introduction.md"
      "${target_src_dir}/02_related_work.md"
      "${target_src_dir}/03_proposed_method.md"
    )
    if [ -f "${target_src_dir}/04_evaluation.md" ]; then
      SAMPLE_FILES+=("${target_src_dir}/04_evaluation.md")
    elif [ -f "${target_src_dir}/04_implementation.md" ]; then
      SAMPLE_FILES+=("${target_src_dir}/04_implementation.md")
      SAMPLE_FILES+=("${target_src_dir}/05_evaluation.md")
    elif [ -f "${target_src_dir}/05_evaluation.md" ]; then
      SAMPLE_FILES+=("${target_src_dir}/05_evaluation.md")
    fi

    if [ -f "${target_src_dir}/05_conclusion.md" ]; then
      SAMPLE_FILES+=("${target_src_dir}/05_conclusion.md")
    elif [ -f "${target_src_dir}/06_conclusion.md" ]; then
      SAMPLE_FILES+=("${target_src_dir}/06_conclusion.md")
    fi

    # 1. 中間 LaTeX 生成
    pandoc "${SAMPLE_FILES[@]}" \
      --from=markdown+east_asian_line_breaks+table_captions \
      --to=latex \
      --natbib \
      --output="dist/sample_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="${BIB_FILE}"

    # 2段組学会仕様最適化 (longtable -> table*)
    python3 -c "from scripts.build_latex import postprocess_latex_file; postprocess_latex_file('dist/sample_draft.tex')"
    echo "[pandoc-container] 中間 LaTeX 生成・最適化完了: dist/sample_draft.tex"

    # 2. LaTeX -> PDF コンパイル
    compile_latex "sample_draft"
    ;;

  *)
    # 任意の pandoc コマンド引数をそのまま実行
    exec pandoc "$@"
    ;;
esac
