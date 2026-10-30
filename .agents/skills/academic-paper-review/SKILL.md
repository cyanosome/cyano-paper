---
name: academic-paper-review
description: >-
  論文ドラフトに対する三角論理突合（1章↔5章↔6章）、IPSJ/IEICE 4大基準（新規性・有効性・信頼性・了解性）採点、および重大度付き弱点箇条書き（Weakness Bullets）を完全読取専用で出力する際に使用する。
---

# academic-paper-review スキル定義書

## 概要
`academic-paper-review` スキルは、論文ドラフトに対する三角論理突合（1章 ↔ 5章 ↔ 6章）、IPSJ/IEICE 4大基準（新規性・有効性・信頼性・了解性）の定量的減点監査、および重大度付き弱点箇条書き（Weakness Bullets）の生成を行うための専門ワークフローを提供します。

## 対象ロール
- **Peer Reviewer & Style Guard** (`peer_reviewer`)

## 利用可能な MCP ツール
- `verify_citations` / `bibtex_validate_citations_in_text`: 未解決引用 [?] 検知
- `query_experiment_metrics` / `metrics_query_readonly`: 実測値裏付け照合
- `verify_claim_metric` / `metrics_verify_claim_value`: クレーム数値検証
- `estimate_page_budget` / `pandoc_check_page_budget`: 6P制限バジェット検査
- `system_info`: サーバー稼働状態確認

## 実行ワークフロー

### Step 1: 三角論理突合監査 (Triangular Logical Alignment)
1. 第1章（`01_*.md`）の貢献リスト $C$ を抽出する。
2. 第5章（`05_*.md`）の実測クレーム $E$ を抽出し、SQLite 実測値と照合する。
3. 第6章（`06_*.md`）の結言 $S$ を抽出する。
4. 以下の論理ギャップを特定する：
   - `UNBACKED_CLAIM`: 第5章に実験的裏付けのない貢献
   - `SCOPE_INFLATION`: 実験範囲を超過した過大主張
   - `CONCLUSION_DRIFT`: 1章・5章にない新しい論点の混入

### Step 2: 4大基準採点と減点チェック
1.0〜5.0 スケールで採点を行う：
- **新規性**: 2章の4軸差分に基づく技術的優位性の明確さ
- **有効性**: 実用的価値とトレードオフ分析の有無
- **信頼性**: 数理的厳密性、未解決引用ゼロ、実測値完全一致
- **了解性**: 「である調」常体統一、主観表現排除、図表参照の完備

### Step 3: 重大度付き弱点箇条書き (DIAGPaper 形式) の出力
すべての欠陥をアトミックに分解し、以下を明記したリストを出力する：
- `weakness_id`: 例 `W-01`
- `target_file`: 対象ファイルパス
- `line_range`: 対象行範囲
- `severity`: `BLOCKER`, `MAJOR`, `MINOR`
- `critique_ja`: 指摘内容の客観的説明
- `concrete_fix_instruction`: Section Drafter に対する具体的修正指示

### Step 4: 判定書の発行
- 全 BLOCKER/MAJOR がゼロかつ欠陥スコア $U(t) \le 1.5$ の場合のみ `ACCEPT_AND_COMPILE` を発行。
- 欠陥が存在する場合は `REVISE_TARGET_SECTIONS` または `ESCALATE_TO_AREA_CHAIR` を発行。
- 原稿ファイルを直接修正してはならず、指摘のみを返却する。
