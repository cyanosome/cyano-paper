---
name: academic-paper-orchestrate
description: >-
  自律収束ループ（T_max=3）の進行監視、重大度欠陥スコア U(t) 判定、異常検知（停滞・振動・悪化）、および Area Chair 強制裁定（Scope Calibration）を発動・統括する際に使用する。
---

# academic-paper-orchestrate スキル定義書

## 概要
`academic-paper-orchestrate` スキルは、自律収束ループ（$T_{\max}=3$）の全体進行管理、重大度欠陥スコア $U(t)$ の推移監視、異常検知（停滞・振動・スコア悪化）、および Area Chair 強制裁定（Scope Calibration / 最良ドラフト復元）を統括するための専門ワークフローを提供します。

## 対象ロール
- **Lead Architect / Area Chair** (`area_chair`)

## 利用可能な MCP ツール
- `search_bibtex` / `bibtex_search_citations`: 書誌検索
- `get_bibtex_entry` / `bibtex_get_citation`: 書誌情報取得
- `verify_citations` / `bibtex_validate_citations_in_text`: 引用検証
- `query_experiment_metrics` / `metrics_query_readonly`: 実験クエリ
- `get_experiment_summary` / `metrics_get_experiment_summary`: 実験サマリ取得
- `verify_claim_metric` / `metrics_verify_claim_value`: クレーム検証
- `estimate_page_budget` / `pandoc_check_page_budget`: バジェット検査
- `inspect_draft` / `pandoc_inspect_draft`: 生成物状態検査
- `build_paper_word` / `pandoc_build_draft`: Word 組版ビルドトリガー
- `preview_patch` / `patch_preview`: パッチプレビュー
- `apply_patch` / `patch_apply_search_replace`: Scope Calibration パッチ適用
- `rollback_patch` / `patch_rollback_last`: 直前コミットロールバック
- `system_info`: サーバー稼働状態確認

## 実行ワークフロー

### Step 1: 収束ステートマシンの監視
1. イテレーション $t \in \{1, \dots, T_{\max}\}$ ごとに、現ドラフトのスナップショットを保存する。
2. 静的監査および三角論理突合の結果から、重大度欠陥スコア $U(t)$ を算出する。
3. 過去最良スコア $\arg\min_j U(j)$ およびスナップショットを追跡する。

### Step 2: 収束判定
- $N_{\text{BLOCKER}} = 0 \land N_{\text{MAJOR}} = 0 \land U(t) \le 1.5$ であれば `ACCEPTED` を宣言し、`build_paper_word` で組版生成を行って正常終了する。

### Step 3: 異常検知と Area Chair 強制裁定
以下の条件のいずれかを検知した場合、`AC_INTERVENTION` を発動する：
1. **上限到達**: $t = 3$ に達しても採録基準未達。
2. **停滞**: $t \ge 2$ で編集距離変化率 $\Delta_{\text{edit}} < 1.5\%$。
3. **振動**: $t \ge 3$ でドラフトまたはスコアが循環。
4. **悪化**: $t \ge 2$ で $U(t) > U(t-1)$。

### 強制裁定の手順:
1. 最良イテレーション $t^*$ のスナップショットへ原稿を復元する。
2. `ScopeCalibrator` を用いて、過大主張や未実証クレームの適用範囲を実測値の範囲へ抑制するキャリブレーションパッチを生成・適用する。
3. 再監査を実行し、改善結果を記録したテレメトリログ（`dist/iteration_history.json`）を出力する。
4. 本番原稿 `src/` は永久に保護されているため、いかなる場合も操作対象外とする。
