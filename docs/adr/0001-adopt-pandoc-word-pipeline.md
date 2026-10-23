# [ADR-0001] Pandocと学会公式Wordテンプレートによる自動組版パイプラインの採用

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-23
- **決定者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [build.ps1](../../build.ps1), [build.sh](../../build.sh)

---

## 1. 背景と課題 (Context & Problem Statement)

情報処理学会（IPSJ）DBS/IFAT合同研究会における論文原稿の最終提出形式は、学会指定のWord（`.docx`）形式である。
しかし、人間や複数のAIエージェントがWordファイルを直接手動編集・共同編集すると、以下の課題が生じる：

- バイナリファイル（`.docx`）であるため、Gitによる差分管理やプルリクエストによるレビューが困難。
- 図表の配置崩れ、フォントスタイルの不統一、2段組レイアウトの破綻が発生しやすい。
- 図表番号（`図1`）や文献参照番号（`[1]`）の挿入・更新を手動で行うと、章の入れ替えや加筆時に番号の整合性が崩れる。

## 2. 決定の判断基準 (Decision Drivers)

- **バージョン管理性**: Git上でプレーンテキストとして差分が追跡できること。
- **学会フォーマット完全準拠**: 情報処理学会の公式Wordテンプレート（`sig-ms2023.dot`）のフォント、段組、余白、見出しスタイルを維持できること。
- **自動化と再現性**: コマンド一発およびCI/CD環境で誰でも同一の成果物を生成できること。
- **AIエージェント親和性**: LLMが直接読み書きしやすいMarkdown形式であること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: Markdown + Pandoc + pandoc-crossref + Reference Docx (採用案)**
   - 各章をMarkdownで記述し、Pandocの `--reference-doc` 機能を用いて公式テンプレートのスタイルを適用したWordを自動生成する。
2. **選択肢 B: Microsoft Word 直接編集 + OneDrive 共同編集**
   - 公式テンプレートをWordで開き、人間とエージェントがGUI/API経由で編集する。
3. **選択肢 C: LaTeX による組版 + Pandoc または TeX4ht による Word 逆変換**
   - LaTeXで原稿を記述し、最終段階でWordに変換する。

## 4. 決定事項と選定理由 (Decision & Rationale)

**採用**: **選択肢 A (Markdown + Pandoc + pandoc-crossref + Reference Docx)**

### 選定理由

- MarkdownはAIエージェントが最も高速かつ低トークンで編集でき、Gitとの親和性が極めて高い。
- Pandocの `--reference-doc` に公式テンプレートからスタイル抽出した `ipsj_sig.docx` を渡すことで、学会指定のフォント・見出し・余白を忠実に再現できる。
- `pandoc-crossref` により、日本語の「図1」「表1」「式(1)」の相互参照が自動解決される。
- CSL（`ipsj.csl`）とBibTeX（`references.bib`）を組み合わせることで、引用番号のソートと末尾の参考文献リストが完全に自動整列される。

## 5. 各選択肢の評価 (Pros & Cons)

### 選択肢 A: [採用案] Markdown + Pandoc パイプライン

- **メリット (+)**:
  - プレーンテキストでGit管理が完璧に行える。
  - 相互参照（`@fig:`, `@tbl:`, `@eq:`, `[@cite]`）が完全自動化され、番号ズレが原理的に発生しない。
  - GitHub Actions等のCIでヘッドレス自動生成が可能。
- **デメリット・受容するリスク (-)**:
  - ローカル実行時に Pandoc および `pandoc-crossref` の環境構築が必要（CI環境を併用することでカバー）。
  - Word独自の高度な装飾マクロの直接実行はできない（学術論文としては標準スタイルで十分）。

### 選択肢 B: [見送り案] Word 直接編集

- **メリット (+)**:
  - 最終見た目をGUIで常に確認できる。
- **デメリット・見送り理由 (-)**:
  - Gitで差分が取れず、複数エージェントによる並行編集でファイル競合や破損が多発する。

### 選択肢 C: [見送り案] LaTeX からの Word 変換

- **メリット (+)**:
  - 数式や組版の表現力が高い。
- **デメリット・見送り理由 (-)**:
  - LaTeXからWordへの変換精度は不安定であり、特に2段組や学会固有スタイルの崩れが発生しやすい。
  - LaTeXは文章よりも飾り文字が多く､LLMにおけるTokenの消費量が多い｡

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 原稿の変更履歴がコミットログとして明確になり、執筆の自動化が容易になった。
  - フォーマット崩れのストレスなく、文章と内容の推敲に集中できる。
- **留意点・トレードオフ (Negative / Neutral)**:
  - 執筆者はMarkdown拡張記法（`{#fig:label}`, `{#tbl:label}` 等）を遵守する必要がある（`.antigravity/skills/pandoc-rules.md` でルールを定式化）。
- **次のアクション (Next Actions)**:
  - Windows環境・Linux環境向けのビルドスクリプト（`build.ps1`, `build.sh`）を維持する。
  - 相互参照設定ファイル（`config/crossref_config.yaml`）を保守する。
