#!/bin/bash
set -e

mkdir -p dist

export TEXINPUTS=".:/workspace:/workspace/templates/ipsj//:/workspace/assets//:"
export BSTINPUTS=".:/workspace:/workspace/templates/ipsj//:"
export BIBINPUTS=".:/workspace:/workspace/bib//:"

compile_latex() {
  local target_name="$1" # paper_draft or sample_draft
  echo "[pandoc-container] LaTeX 組版コンパイルを開始します: dist/${target_name}.tex -> dist/${target_name}.pdf"
  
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
      --natbib \
      --output="dist/paper_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="bib/references.bib"
    
    # 2段組学会仕様最適化 (longtable -> table*)
    python3 -c "from scripts.build_latex import postprocess_latex_file; postprocess_latex_file('dist/paper_draft.tex')"
    echo "[pandoc-container] 中間 LaTeX 生成・最適化完了: dist/paper_draft.tex"

    # 2. LaTeX -> PDF コンパイル
    compile_latex "paper_draft"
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
      --natbib \
      --output="dist/sample_draft.tex" \
      --template="templates/ipsj_template.latex" \
      --filter=pandoc-crossref \
      -M crossrefYaml="config/crossref_config.yaml" \
      --bibliography="bib/references.bib"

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
