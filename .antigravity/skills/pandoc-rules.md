---
name: pandoc-rules
description: Pandoc crossrefおよびciteprocを用いた学術記法・相互参照・図表数式引用の出力ルールを強制するスキル
---

# Pandoc 学術構文・相互参照ルール (Pandoc Crossref Rules)

本プロジェクトでは Markdown から Word（.docx）を自動生成するため、エージェントは通常のMarkdown記法やHTMLタグではなく、以下の **pandoc-crossref / citeproc 記法** を厳格に出力しなければならない。

## 1. 図（Figures）の記法
- **定義構文：**
  ```markdown
  ![提案システムの全体アーキテクチャ](assets/system_architecture.png){#fig:arch}
  ```
- **本文中の参照構文：**
  - **必ず `@fig:ラベル名` を用いること。**
  - 【良い例】提案アーキテクチャの概要を @fig:arch に示す。
  - 【禁止例】`図 1`（手動採番）、`[図1](#fig:arch)`（HTMLアンカー）、`![図1]`（インライン画像）

## 2. 表（Tables）の記法
- **定義構文：**
  キャプション行に `Table: キャプション {#tbl:ラベル名}` を付与する。
  ```markdown
  Table: 実験環境および評価パラメータ {#tbl:env}

  | 項目 | 設定値 |
  | :--- | :--- |
  | CPU | AMD Ryzen 9 7950X (16 cores) |
  | メモリ | 64 GB DDR5 |
  | OS | Ubuntu 22.04 LTS |
  ```
- **本文中の参照構文：**
  - **必ず `@tbl:ラベル名` を用いること。**
  - 【良い例】評価に使用したハードウェア構成を @tbl:env に示す。
  - 【禁止例】手書きの「表1」や通常のリンク。

## 3. 数式（Equations）の記法
- **定義構文：**
  独立行数式の末尾に `{#eq:ラベル名}` を付与する。
  ```markdown
  $$
  S(x) = \sum_{i=1}^{N} w_i \cdot f_i(x)
  $${#eq:score}
  ```
- **本文中の参照構文：**
  - **必ず `@eq:ラベル名` を用いること。**
  - 【良い例】各特徴量の重み付けスコアは @eq:score によって算出される。

## 4. 参考文献引用（Citations）の記法
- **構文：**
  `[@文献キー]` または複数引用時は `[@キー1; @キー2]` を用いる。
  - 【良い例】従来のマルチエージェント協調モデル [@sample2026] では...
  - 【良い例】先行研究 [@vaswani2017attention; @sample2026] に基づき...
- 文献情報は `bib/references.bib` 内に必ず存在すること。未登録の文献を引用する場合は、BibTeXエントリを同時に `bib/references.bib` へ追記すること。

## 5. ダミー図表・プレースホルダーの記法
実験結果や未完成の図表を先行配置する場合は、以下のプレースホルダーコメントを明記し、ダミーの表またはASCII枠を配置すること。
```markdown
<!-- TODO: 実験結果の実測値グラフに差し替え予定 (担当: Drafting/Reviewer) -->
![評価シナリオにおける処理レイテンシの比較（ダミーデータ）](assets/dummy_latency.png){#fig:eval_latency}
```
