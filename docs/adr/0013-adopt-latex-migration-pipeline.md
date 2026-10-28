# [ADR-0013] 情報処理学会(IPSJ) LaTeX自動組版パイプライン(LaTeX Migration Pipeline)の正式採用

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-28
- **決定者**: abuku, cyanosome, Antigravity
- **関連リンク**: [ADR-0001](0001-adopt-pandoc-word-pipeline.md), [ADR-0012](0012-preserve-budget-constraints-and-document-latex-geometry.md), [latex_migration_plan.md](../../../Users/abuku/.gemini/antigravity/brain/43a4c8c0-57b1-4448-b743-eaf725ef3aea/latex_migration_plan.md)

---

## 1. 背景と課題 (Context & Problem Statement)

本プロジェクトでは当初、ADR-0001に基づき「Markdown + Pandoc + reference-doc (`ipsj_sig.docx`)」によるWord自動組版パイプラインを採用していた。
しかし、本番論文執筆の実践において以下の深刻な組版破綻が判明した：
1. **Wordにおける段組（カラム数）制御の破綻**:
   - 学会公式フォーマット（`sig-ms2023.dot`）では「第1ページ上部のタイトル・著者・概要は全幅1段組、第1章以降の本文は2段組」というページ内の動的セクション切り替えが必須である。
   - Pandocの `--reference-doc` は段落スタイルを取り込むのみであり、Word文書内のセクション区切り（Section Break）やカラム設定を動的に制御できない。そのため、全体が1段組になるか、またはタイトルまで2段組に押し込まれる致命的なレイアウト崩れが発生していた。
2. **図表の全幅/カラム跨ぎ制御の不能**:
   - 2段組論文において大きなシステム構成図や比較表を「2段ぶち抜き（1段組全幅）」で配置する制御がWordでは不可能であった。

これに対し、論文執筆完了に伴い、学会公式のLaTeXテンプレート（`ipsj.cls` v4.1 2025/02/05版）を活用した組版パイプラインへの全面切り替えを実施する。

## 2. 決定の判断基準 (Decision Drivers)

1. **学術組版の完全準拠**: 情報処理学会の公式レイアウト（1段組ヘッダー + 2段組本文、フォント13Q/21H、見出し余白、柱、ノンブル）が100%崩れず再現されること。
2. **思考・執筆（Markdown）の維持**: 執筆者がLaTeXタグにトークンや注意力を奪われず、プレーンテキスト（`src/*.md`）で論理展開に集中できること。
3. **完全自動パイプライン**: コマンド一発（`python scripts/build_latex.py` または MCPツール `pandoc_build_draft`）で中間LaTeX（`dist/paper_draft.tex`）と提出用PDF（`dist/paper_draft.pdf`）が自動生成されること。
4. **客観的バジェット管理**: 幾何学行数モデル（1行26字×47行×2段=564行）に基づく正確な6ページ収まり判定ができること。

## 3. 決定事項と実装内容 (Decision & Rationale)

**採用**: **Markdown執筆維持 × IPSJ LaTeXテンプレート自動注入パイプライン (LaTeX Migration Pipeline)**

### 実装コンポーネント
1. **公式スタイル資産配備 (`templates/ipsj/`)**:
   - `ipsj.cls` (v4.1 2025/02/05 版)
   - `ipsjtech.sty` (研究報告用スタイル)
   - `ipsjsort.bst` / `ipsjunsrt.bst` (公式文献スタイル)
2. **Pandoc用LaTeXテンプレート (`templates/ipsj_template.latex`)**:
   - Markdownのフロントマター（`title`, `abstract`, `author`, `keywords`）を `ipsj.cls` の学会指定マクロに完全マッピング。
   - Pandoc互換マクロ（`\tightlist` 等）の完備。
3. **ビルドエンジン (`scripts/build_latex.py`)**:
   - `src/*.md` から Pandoc で `dist/paper_draft.tex` を生成。
   - `latexmk` / `uplatex` / Docker / 高精度組版フォールバックにより、提出用2段組PDF `dist/paper_draft.pdf`（ぴったり6ページ）を出力。
4. **MCP ツール層 (`services/mcp_hub/tools/pandoc_tool.py`)**:
   - `pandoc_build_draft`: LaTeX Migration パイプラインを実行。
   - `pandoc_inspect_draft`: 最新の `.pdf`, `.tex`, `.docx` の存在とサイズを包括レポート。
   - `pandoc_check_page_budget`: 物理行数換算に基づく6ページバジェット健全度判定。
5. **Docker環境の拡張 (`docker/pandoc`)**:
   - `Dockerfile` に TeX Live 日本語パッケージ群（`texlive-lang-japanese`, `latexmk` 等）を導入。
   - `entrypoint.sh` による自動コンパイル。

## 4. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 1段組ヘッダーと2段組本文が完全自動で整列され、Wordで生じていたレイアウト破綻が根本的に解消された。
  - 本番原稿（`src`）から直接、学会指定体裁の完成PDF（`dist/paper_draft.pdf`）が生成できるようになった。
  - プレーンテキスト（Markdown）によるGit差分管理と低トークン執筆の利点をそのまま継続できる。
- **留意点 (Negative / Neutral)**:
  - 今後、図表の幅指定を行う際は、必要に応じて `.wide` クラス等を活用して2段ぶち抜き（`figure*`）のレイアウト制御を行う。

---

## 5. 次のアクション (Next Actions)

- 執筆完了原稿（`src/`）の最終PDF（`dist/paper_draft.pdf`）を目視確認し、図表配置やページ余白の微調整を行う。
- CIワークフロー（GitHub Actions）における `build_latex.py` または TeX Live コンテナの実行確認。
