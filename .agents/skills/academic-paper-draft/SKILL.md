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

### Track A: 空欄スロット先行執筆（未確定引用・未実施事項の創作防止）
1. 第1・2章や実験結果のうち、外部調査基盤（Google Drive + Zotero）で精査・確定していない引用や未実施事項を勝手な推測で埋めないこと。
2. 未確定箇所は型付き空欄スロットとして明示的に残し、本文の論理骨格とページ配分を先に確定する：
   - `[CITE_SLOT: id=... | need="必要な背景・論拠"]`
   - `[SURVEY_SLOT: id=... | theme="比較軸" | max_chars=400]`
   - `[FACT_SLOT: id=... | need="未実施・計測待ちの実験事実"]`
3. 外部調査基盤の確定ノート（`context/survey_notes/` 等）および `bib/verified_references.bib` が揃った後、**Late Injection（遅延注入）** として各論文の「やったこと／やっていないこと」の境界を厳守した中立表現でスロットを置換する（1箇所に3件以上の文献を束ねる並列引用は禁止）。

### Mode A: 提案手法・実装 (第3・4章)
1. **記号表の確認**: アンカー定義の `global_notation_table` を読み込み、定量計算に必要な記号のみを参照する。
2. **構造の図表化と限定数式化**: 知識グラフ構造や探索・生成フローは Mermaid 図または Figure（`{#fig:...}`）で端的に可視化し、LaTeX 数式（`$$...$$`）は類似度演算など定量的な箇所に限定する。
3. **実装分離**: 第4章において、全体アーキテクチャ・入出力仕様・使用言語・MCP/Agent 連携・生成モデル等の具体的実装を記述する（結果数値は第5章へ分離）。

### Mode B: 評価実験と考察
1. **実測値の取得**: `metrics_get_experiment_summary` または `metrics_query_readonly` を実行し、対象論文の設定ファイル（`paper.yaml` / `config/target_conf.yaml`）が指すアクティブ実験から正確な数値を抽出する。
2. **数値クレーム突合**: `metrics_verify_claim_value` で本文中の記述値と実測値が合致していることを検証する。
3. **考察4部構成の展開**:
   - (a) 優位性と要因分析 (第3章のメカニズムと紐付け)
   - (b) トレードオフ分析 (レイテンシ、メモリ、APIコスト等の代償)
   - (c) 限界と失敗事例 (性能が劣化するエッジケース)
   - (d) 妥当性への脅威 (内的・外的・構成概念・統計的妥当性)

### SEARCH/REPLACE パッチの生成と適用
1. 作業前に `bibtex_get_citation_mode` で引用検証モードを確認すること。`verified_only` 時は人間検証済み `bib/verified_references.bib`（`bibtex_list_citations` の結果）のみから引用を作成すること。
2. 修正対象箇所を `preview_patch` で検証し、`match_count == 1`（一意一致）であることを確認する。
3. RBAC ガードレールの下で `apply_patch` を実行し、担当章（`sample_src/0[1-6]_*.md`）にのみパッチを適用する。
4. `src/` および `bib/verified_references.bib` への書き込みは永久に拒絶されるため、絶対に指定しないこと。

### `outline/` → `manuscript/` 2層構成への対応
- 対象論文に `outline/` ディレクトリが存在する場合（`context_mode: outline_only`）は、`academic-paper-outline` スキルの手順に従い、**`shared/context/` や `shared/experiments.db`（`metrics_*` ツール）を参照せず**、`outline/` の箇条書き項目（`[P0]` / `[P1]` / `[P2]`）と `assets/` のみを根拠として `manuscript/` へ執筆・再構成する。
- 執筆後に `python -m cli.outline sync` で記載状況と省略項目を同期・可視化すること。
