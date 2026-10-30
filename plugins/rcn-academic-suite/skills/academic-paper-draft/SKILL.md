---
name: academic-paper-draft
description: >-
  不変コアアンカー拘束下での章別執筆、数理形式化（Mode A）、実測DB直結の実験結果・義務的考察4部構成（Mode B）を展開し、Aider SEARCH/REPLACE 差分パッチを生成・適用する際に使用する。
---

# academic-paper-draft スキル定義書

## 概要
`academic-paper-draft` スキルは、不変コアアンカー（`anchor.json`）拘束下での章別執筆、数理モデル・システム実装の形式化（Mode A）、および実測DB直結の実験結果・義務的考察4部構成（Mode B）を展開し、Aider SEARCH/REPLACE 差分パッチを出力するための専門ワークフローを提供します。

## 対象ロール
- **Section Drafter** (`section_drafter`)

## 利用可能な MCP ツール
- `query_experiment_metrics` / `metrics_query_readonly`: 安全な SELECT クエリ実行
- `get_experiment_summary` / `metrics_get_experiment_summary`: 実験評価サマリ取得
- `verify_claim_metric` / `metrics_verify_claim_value`: 本文主張数値の許容誤差突合
- `search_bibtex` / `bibtex_search_citations`: 書誌検索
- `get_bibtex_entry` / `bibtex_get_citation`: 書誌情報取得
- `estimate_page_budget` / `pandoc_check_page_budget`: ページ数バジェット健全度判定
- `preview_patch` / `patch_preview`: Aider 差分の一意一致検証
- `apply_patch` / `patch_apply_search_replace`: Aider 差分の安全適用
- `system_info`: サーバー稼働状態確認

## 実行ワークフロー

### Mode A: 提案手法・実装 (第3・4章)
1. **記号表の確認**: `paper://core/notation_table.md`（またはアンカー定義）の数理記号・集合定義を読み込む。
2. **数理形式化**: 入出力空間、目的関数、アルゴリズムの擬似コードを LaTeX 数式（`$$...$$`）で展開する。計算量（時間・空間）を明記する。
3. **実装分離**: 第4章において、言語、ライブラリ、インデックス構造、通信プロトコル等の工学的再現情報を記述する。

### Mode B: 評価実験と考察 (第5章)
1. **実測値の取得**: `query_experiment_metrics` または `get_experiment_summary` を実行し、SQLite から正確な数値を抽出する。
2. **数値クレーム突合**: `verify_claim_metric` で本文中の記述値と実測値が合致していることを検証する。
3. **考察4部構成の展開**:
   - (a) 優位性と要因分析 (第3章のメカニズムと紐付け)
   - (b) トレードオフ分析 (レイテンシ、メモリ、APIコスト等の代償)
   - (c) 限界と失敗事例 (性能が劣化するエッジケース)
   - (d) 妥当性への脅威 (内的・外的・構成概念・統計的妥当性)

### SEARCH/REPLACE パッチの生成と適用
1. 修正対象箇所を `preview_patch` で検証し、`match_count == 1`（一意一致）であることを確認する。
2. RBAC ガードレールの下で `apply_patch` を実行し、担当章（`sample_src/0[1-6]_*.md`）にのみパッチを適用する。
3. `src/` への書き込みは永久に拒絶されるため、絶対に指定しないこと。
