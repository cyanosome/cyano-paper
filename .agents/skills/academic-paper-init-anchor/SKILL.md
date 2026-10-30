---
name: academic-paper-init-anchor
description: >-
  研究構想メモや企画書から、論文全体の論理的単一真実源（SSOT）となる「不変コアアンカー（anchor.json）」を対話的・決定論的に構築・検証・確定する際に使用する。
---

# academic-paper-init-anchor スキル定義書

## 概要
`academic-paper-init-anchor` スキルは、学術論文の初期構想・企画立案段階において、研究者の持つ粗い研究メモや企画書から、論文全体の論理的単一真実源（SSOT）となる「不変コアアンカー（`anchor.json`）」を対話的かつ決定論的に自律構築・確定するための専門ワークフローを提供します（ADR-0011 準拠）。

## 対象ロール
- **Lead Architect / Area Chair** (`area_chair`)

## 利用可能な MCP ツール
- `anchor_validate_draft`: アンカーJSONのスキーマ（Draft-07）およびセマンティック整合性（C1-C4連番、重複記号排除）の検証
- `anchor_generate_scaffold`: 対象学会・ページ数に準拠した正当な足場JSONテンプレートの高速生成
- `anchor_extract_from_proposal`: 自然言語・Markdown企画書（`context/research_context.md` 等）からのメタデータ・5要素要旨・主貢献項目の自動抽出
- `anchor_commit_immutable`: スキーマ事前検証を通過したデータの `context/anchor.json` への確定保存
- `system_info`: サーバー稼働状態確認

## 実行ワークフロー

### Step 1: 企画情報・シードのヒアリング
1. 研究者から数行のアイデアメモ、スライド構成案、関連研究との差異、または既存の企画書Markdownファイル（例: `context/research_context.md`）の提示を受ける。
2. 論文の基本枠組みを確認する：
   - 投稿対象学会・研究会（例: 情報処理学会 DBS/IFAT合同研究会）
   - 最大ページ制限（例: 6ページ）
   - 原稿提出締切日（例: 2026-11-13）

### Step 2: アンカー候補の抽出または足場生成
1. 企画書テキストが存在する場合:
   - `anchor_extract_from_proposal` を呼び出し、和文/英文タイトル、著者情報、キーワード、構造化要旨（5要素）、主貢献項目（C1〜C3）、および数理モデル記号を自動抽出する。
2. ゼロからの立案である場合:
   - `anchor_generate_scaffold` を呼び出し、学会規定に合わせた正当な初期足場JSONを生成する。

### Step 3: 機械的適合検査と自動修復 (Mechanical Verification Gate)
1. 生成された候補JSONを `anchor_validate_draft` に投入し、以下の厳格検証を行う：
   - JSON Schema Draft-07 適合性（`additionalProperties: false` 違反がないか）
   - 貢献IDの連番制約（$C_1, C_2, C_3$ の連番）
   - グローバル数式記号表におけるシンボルおよびLaTeXコマンドの一意性
   - 各フィールドの最小文字数制約
2. エラーが検出された場合は、`repair_anchor` ロジックまたは対話プロンプトを通じて構文エラー・型不整合を自動修正する。

### Step 4: 著者対話レビュー (Interactive Review)
1. スキーマ検証を通過した構造化アンカー案を、マークダウン表および構造化テキスト形式で研究者（ユーザー）に提示する：
   - タイトル・学会メタデータ
   - 構造化要旨5要素（背景、課題、提案、結果、結言）
   - 主貢献3点（手法、最適化、実証結果）と対応節・評価メトリクス
   - 数式記号表
2. 研究者からの修正指示（貢献の表現微調整、目標メトリクスの変更、記号定義の追加等）を反映し、再度 `anchor_validate_draft` を実行してPASSを確認する。

### Step 5: 不変コアアンカーの確定コミット (Author Approval Gate)
1. 研究者の明示的な承認（Approve）を得た後、`anchor_commit_immutable` を呼び出す：
   - 本番運用の場合は `context/anchor.json`
   - テスト・プレビュー運用の場合は `context/anchor.sample.json` または指定ファイル
2. ツール内部の書き込み前検証ゲートを通過し、アトミックに確定保存される。
3. 保存完了後、不変コアアンカーは確定・固定され、以降の章別執筆エージェント（Section Drafter）および査読エージェント（Peer Reviewer）にとって改変不可の絶対的真実源として運用される。
