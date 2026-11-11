---
name: pandoc-rules
description: Pandoc crossrefおよびciteprocを用いた学術記法・相互参照・図表数式引用の出力ルールを強制するスキル
---

# Pandoc 学術構文・相互参照ルール (Pandoc Crossref Rules)

本プロジェクトでは Markdown から Word（.docx）を自動生成するため、エージェントは通常のMarkdown記法やHTMLタグではなく、以下の **pandoc-crossref / citeproc 記法** を厳格に出力しなければならない。

> [!IMPORTANT]
> **Pandoc フィルタの適用順序規律**
> ビルド実行時、必ず `--filter=pandoc-crossref` を `--citeproc` よりも **前** に適用すること。逆順にすると citeproc が `@fig:` や `@tbl:` を未解決の文献引用と誤認する。

---

## 1. 図（Figures）の記法
- **定義構文：**
  ```markdown
  ![提案システムの全体アーキテクチャ](assets/system_architecture.png){#fig:arch}
  ```
- **本文中の参照構文：**
  - **必ず `@fig:ラベル名` を用いること。**
  - 【良い例】提案アーキテクチャの概要を @fig:arch に示す。
  - 【禁止例】手書きの「図 1」や「[図1](#)」等のリンク。
- **Mermaid 図の直接埋め込み記法（自動 PNG 変換対象）：**
  組版パイプライン（`scripts/render_mermaid.py`）により Docker 上の `mmdc` で高解像度 PNG へ自動変換されるため、構造図・フロー図は直接記述できる。
  ````markdown
  ```mermaid {#fig:graph_schema caption="カリキュラム知識グラフの構造"}
  flowchart LR
      Course["科目ノード"] -->|REQUIRES| Course
  ```
  ````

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

## 4. プログラムリスト / アルゴリズム（Listings）の記法
- **定義構文：**
  コードフェンスに `{#lst:ラベル名 caption="キャプション"}` を指定する。
  ````markdown
  ```python {#lst:algo caption="協調探索アルゴリズムの疑似コード"}
  def search():
      pass
  ```
  ````
- **本文中の参照構文：**
  - **必ず `@lst:ラベル名` を用いること。**
  - 【良い例】アルゴリズムの詳細を @lst:algo に示す。

## 5. 脚注（Footnotes）の記法
- **構文：**
  本文中に `[^識別子]` を付与し、後続段落で注記を記述する。
  ```markdown
  従来の履修支援システム[^syllabus_note]では...

  [^syllabus_note]: 文部科学省大学設置基準および公開シラバスを参照。
  ```
- **印刷規律：** 青文字のハイパーリンクは学術印刷で不要・不自然なため、URLや注記は原則として脚注または参考文献として記述すること。

## 6. 定義・定理ブロックの記法
- **構文：**
  Blockquoteを用いて太字タイトルで記述する。
  ```markdown
  > **定義 1（有効ナビゲーションパス）：**
  > 開始ノードから目標ノードへの有向パス $P$ がすべての前提依存関係を満たすとき...
  ```

## 7. 番号なし見出し（謝辞・付録）の記法
- **構文：**
  `# 謝辞 {.unnumbered}` または `# 付録 {.unnumbered}` を用いる。

## 8. 参考文献引用（Citations）の記法
- **構文：**
  `[@文献キー]` または複数引用時は `[@キー1; @キー2]` を用いる。
  - 【良い例】従来のマルチエージェント協調モデル [@sample2026] では...
  - 文献情報は `bib/references.bib` 内に必ず存在すること。
