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
| [0005](0005-4-agent-architecture-and-mcp-infrastructure.md) | 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用 | **Accepted** | 2026-10-24 | 4専門エージェント分離、最小権限RBAC、Traefikパスルーティング基盤 |
| [0006](0006-academic-rewrite-rules-and-citation-verification.md) | 客観的学術表現リライト規則（Rule R1〜R3）の採用と引用キー実在性検査 | **Accepted** | 2026-10-24 | 主観・感情表現排除、定量的数値化、未解決引用[?]の機械的ブロック |
| [0007](0007-immutable-core-anchor-and-triangular-alignment.md) | 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用 | **Accepted** | 2026-10-24 | 3大貢献・記号表のスキーマ化、1章↔5章↔6章の三角論理突合プロトコル |
| [0008](0008-empirical-grounding-and-threats-to-validity.md) | 実験数値の捏造防止（Zero-Hallucination）と「妥当性への脅威」必須配置 | **Proposed** | 2026-10-24 | 実測DB完全一致、妥当性への脅威（内的・外的・構成概念・統計的）4部構成 |
| [0009](0009-severity-score-and-area-chair-calibration.md) | 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定 | **Proposed** | 2026-10-24 | 修正無限ループ防止、欠陥スコア単調減少、振動検知、Scope Calibration |
| [0010](0010-aider-search-replace-patching-and-git-rollback.md) | Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の採用 | **Proposed** | 2026-10-24 | 文脈省略事故のゼロ化、一意完全一致差分適用、git revert自動復元 |
| [0011](0011-autonomous-anchor-generation-from-proposal.md) | 企画書・初期ドラフトからの対話的アンカー自律生成プロトコルとAgentツール化の採用方針 | **Proposed** | 2026-10-24 | 対話的アンカー抽出、スキーマ自己検証、Human-in-the-Loop承認ゲート |
| [0012](0012-preserve-budget-constraints-and-document-latex-geometry.md) | 論文執筆期間中における既存バジェット制約コードの保持とLaTeX幾何学文字数モデルの参考値採用 | **Accepted** | 2026-10-28 | 執筆中のコード変更を禁止し、13Q/21H幾何学モデルと3パターンの文字数目安を参考値として運用 |
| [0013](0013-adopt-latex-migration-pipeline.md) | 情報処理学会(IPSJ) LaTeX自動組版パイプライン(LaTeX Migration Pipeline)の正式採用 | **Accepted** | 2026-10-28 | Markdown執筆維持とipsj.cls(v4.1)テンプレート自動注入による2段組PDF完全自動生成 |
