# Architecture Decision Records (ADR)

本ディレクトリは、「cyano-paper（reserch_course_navi）」プロジェクトにおける重要な **アーキテクチャ上の意思決定（技術選定、設計方針、パイプライン変更等）の背景・理由・トレードオフ** を記録・管理する場所です。

---

## 1. ADR を導入する目的

- **「なぜその設計・技術を選んだのか」のブラックボックス化を防ぐ**
  - 執筆が進む過程や締切直前に「なぜこのビルド方法なのか」「なぜこの章立て順序なのか」を迷わず理解できるようにします。
- **AI エージェント（Antigravity / Claude 等）のコンテキスト理解向上**
  - エージェントが過去の設計判断や制約事項（6ページ制限、排他制御など）を正確に把握した上で適切なコード・原稿変更を提案できるようにします。
- **不毛な議論の蒸し返しを防ぐ**
  - 過去に検討・却下された選択肢（Pros/Cons）が記録されているため、同じ検討をゼロから繰り返す無駄を省きます。

---

## 2. ADR の作成ルールと運用フロー

### ① ファイル命名規則

```text
docs/adr/XXXX-kebab-case-title.md
```

- `XXXX` は 4 桁の連番（`0001`, `0002`, ...）
- タイトルは英語のケバブケース（ハイフン区切り）
- 例:
  - `0001-adopt-pandoc-word-pipeline.md`
  - `0002-inside-out-writing-and-task-lock.md`

### ② 作成手順

1. [`template.md`](template.md) をコピーして `XXXX-your-title.md` を作成する。
2. 背景、判断基準、検討した選択肢（Pros/Cons）、決定事項を記入する。
3. PR またはチーム内での合意を経てステータスを `Accepted` に設定し、本インデックス一覧（§4）に追加する。

### ③ 不変の原則 (Immutability)

- **一度 Accepted（承認済）になった ADR は、原則として過去の決定内容を直接書き換えてはいけません。**
- 方針を変更・撤回する場合は、**新しい ADR を起票** し、古い ADR のステータスを `Superseded by ADR-XXXX`（後続の ADR により置換）に更新します。

---

## 3. ステータス一覧

| ステータス | 意味 |
| :--- | :--- |
| **Proposed** (提案中) | 議論・レビュー中。まだ正式決定していない状態。 |
| **Accepted** (承認済) | 正式に合意・決定され、実装基準として有効な状態。 |
| **Superseded** (置換済) | 後続の新しい ADR によって方針が上書き・変更された状態。 |
| **Deprecated** (廃止) | 技術や方針が不要となり、使われなくなった状態。 |

---

## 4. ADR 一覧 (Index)

| 番号 | タイトル | ステータス | 決定日 | 概要 |
| :---: | :--- | :---: | :---: | :--- |
| [0000](template.md) | (テンプレート) | - | - | ADR 作成用テンプレート |
| [0001](0001-adopt-pandoc-word-pipeline.md) | Pandocと学会公式Wordテンプレートによる自動組版パイプラインの採用 | **Accepted** | 2026-10-23 | Markdownから学会指定Word（`.docx`）への完全自動組版の選定 |
| [0002](0002-inside-out-writing-and-task-lock.md) | Inside-Out執筆戦略とカンバン式排他制御（Task Board）の採用 | **Accepted** | 2026-10-23 | コア（手法・実験）先行の執筆順序とファイルロック協調 |
| [0003](0003-pin-github-actions-ubuntu2404-runner.md) | GitHub Actions CI環境におけるUbuntu 24.04およびツールバージョンの明示的固定 | **Accepted** | 2026-10-23 | CI環境の非互換破壊防止とPandoc/crossrefの安定性確保 |
| [0004](0004-ssot-context-and-terminology-governance.md) | research_context.md による単一真実源（SSOT）と用語統制ルールの採用 | **Accepted** | 2026-10-23 | 表記揺れ・過大主張・コンテキスト爆発を防ぐ統制手法 |
