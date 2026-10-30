---
name: academic-paper-phase
description: >-
  論文執筆フェーズ（ideation: アイデア発散・減点なし / strict: 厳格文字数・ページ制限）の確認および切り替えを迅速かつ安全に行う際に使用する。
---

# academic-paper-phase スキル定義書

## 概要
`academic-paper-phase` スキルは、論文執筆における進行段階（`ideation` / `strict`）の確認および切り替えを迅速かつ安全に行うための専門ワークフローを提供します。

## 対象ロール
- **Lead Architect / Area Chair** (`area_chair`)
- 全エージェントおよびユーザー対話

## 利用可能な MCP ツール
- `pandoc_get_writing_phase`: 現在の執筆フェーズ（`ideation` または `strict`）を取得
- `pandoc_set_writing_phase`: 執筆フェーズを切り替え（`phase="ideation"` または `phase="strict"`）
- `pandoc_check_page_budget`: 指定したフェーズ基準に基づいて原稿の文字数・ページバジェットを算出

## 実行ワークフロー

### 1. 現在の執筆フェーズの確認
ユーザーが「現在のフェーズは？」「バジェットはどうなっている？」と質問した場合：
1. `pandoc_get_writing_phase()` を実行し、現在アクティブなフェーズを取得する。
2. `pandoc_check_page_budget()` を実行し、推定ページ数と現在の判定基準（`is_strictly_enforced`）を報告する。

### 2. 執筆フェーズの切り替え
ユーザーが「発散フェーズにして」「提出直前の厳格判定に切り替えて」と指示した場合：
1. `pandoc_set_writing_phase(phase="ideation")` または `pandoc_set_writing_phase(phase="strict")` を実行する。
2. 設定ファイル（`config/target_conf.yaml`）への永続化を確認する。
3. `pandoc_check_page_budget()` を再実行し、切り替え後のバジェット判定結果（`INFO` または `MAJOR`）をユーザーへ提示する。
