# 執筆タスクボード・エージェント排他制御カンバン (Task Board)

> [!IMPORTANT]
> **原稿保護ガードレールおよび排他制御プロトコル (AGENTS.md 準拠)**
> 1. **本番原稿 `src/` の絶対保護**: `src/` へのファイル直接書き込み・パッチ適用は物理遮断（`ProtectedPathViolationError`）。すべての自律執筆・改稿は `sample_src/` に対して行うこと。
> 2. **確定版アブストラクトの固定**: `00_abstract.md` は完成版（SSOT）であり、再執筆・リライトは永久に禁止する。
> 3. **インタビュー調査結果（未完了領域）の境界線**:
>    - 第3章（提案手法）、第4章（システム実装）、第5章 5.1/5.2（DB定量評価）は確定データ・実装資産に基づき**即座に執筆可能**。
>    - 第5章 5.3（予備的利用者評価・インタビュー調査）は結果未定のため、**数値・発言の推測・捏造は厳禁**。プレースホルダ（`[SLOT:INTERVIEW_*]`）として配置すること。
> 4. **ページ予算厳守**: 全章の合計ページ数は **最大 6 ページ（推奨 5.5 ページ以内）** を厳守すること。

---

## 1. 章別ステータス一覧 (Chapter Status Board)

| 章番号 | 章タイトル | 作業ファイル (`sample_src/`) | 目標P | 目標字数 | 執筆可能区分 | ステータス | 担当 (Assignee) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **00** | アブストラクト | `sample_src/00_abstract.md` | 0.5 P | 400〜600字 | **確定固定 (SSOT)** | `Approved` | Anchor SSOT |
| **01** | はじめに | `sample_src/01_introduction.md` | 1.0 P | 1,500〜2,000字 | 執筆可能 | `Todo` | - |
| **02** | 関連研究 | `sample_src/02_related_work.md` | 0.8 P | 1,200〜1,600字 | 執筆可能 | `Todo` | - |
| **03** | 提案手法 | `sample_src/03_proposed_method.md` | 1.5 P | 2,500〜3,200字 | **即時執筆可能 (Mode A)** | `Ready` | Section Drafter |
| **04** | システム実装 | `sample_src/04_implementation.md` | 0.7 P | 1,000〜1,400字 | **即時執筆可能 (Mode A)** | `Ready` | Section Drafter |
| **05** | 実験と考察 | `sample_src/05_evaluation.md` | 1.5 P | 2,000〜2,800字 | **5.1/5.2即時執筆 (Mode B)**<br>*(5.3は [SLOT] 保留)* | `Ready` | Section Drafter |
| **06** | むすび・今後の課題 | `sample_src/06_conclusion.md` | 0.5 P | 800〜1,000字 | 執筆可能 | `Todo` | - |
| **-** | **合計** | - | **5.5 P (最大6P)** | **約 10,000 字** | - | - | - |

*ステータス定義：*
* `Todo`: 未着手
* `Ready`: 前提データ・コンテキスト整備完了（執筆開始可能）
* `In Progress (AgentID)`: エージェント作業中（ファイルロック中）
* `Draft Completed`: ドラフト執筆完了（レビュー待ち）
* `Reviewing (AgentID)`: 校閲・整合性検証中
* `Approved`: 校閲完了・確定

---

## 2. 執筆順序（Inside-Out法）ロードマップ

```text
[Step 1] 第3章（提案手法） ＆ 第4章（システム実装）
    │    ※Mode A: 数理定式化、FastAPI/Cypher 3モード検索、React 19 2ペインUI、Ingestion
    ▼
[Step 2] 第5章（実験と考察）
    │    ※Mode B: 5.1/5.2 DB比較実験（experiments.db 実測値引用）、5.3 利用者評価（[SLOT] 保留）
    ▼
[Step 3] 第2章（関連研究）
    │    ※Survey Specialist: 4軸差分マトリクス・引用ハルシネーションゼロ
    ▼
[Step 4] 第1章（はじめに）
    │    ※確定した 2 大貢献（C1, C2）および学生の 4 大探索摩擦の提起
    ▼
[Step 5] 第6章（むすび・今後の課題）
    │    ※動的意図ルーティング・AI協調探索の提言、1章の問いの回収
    ▼
[Step 6] 全体監査・フォーマット確認
    │    ※Peer Reviewer 三角論理突合（1章↔5章↔6章）および Pandoc PDF ビルド
```

---

## 3. 現在のブロッカー・執筆ガードレール (Blockers & Guidelines)

1. **データ準備完了領域**:
   - `context/system_overview.md`（React 19 UI, FastAPI Dual-prefix, Cypher 3モード検索, Ingestion）
   - `context/implementation_history.md`（271 コミット開発変遷）
   - `context/vector-vs-graph-evaluation-report.md` および `context/database_evaluation_report.md`
   - `data/experiments.db`（`metrics_query_readonly` による実測値照会完備）
   - `context/user_study_protocol.md`（Study 1 利用者評価プロトコル確定）
2. **執筆時の保留・スロット規約（捏造厳禁）**:
   - 第5章 5.3 節（利用者評価結果）は、実施結果が未定であるため以下のスロットタグを用いて骨格のみを記述し、数値を推測で書かないこと：
     - `[SLOT:INTERVIEW_FEASIBILITY_RESULTS]`（F1〜F5 実施可能性）
     - `[SLOT:INTERVIEW_ACHIEVEMENT_RESULTS]`（課題達成度・時間）
     - `[SLOT:INTERVIEW_VERIFICATION_BEHAVIOR]`（確かめる行動 $B_1 \sim B_5$）
     - `[SLOT:INTERVIEW_SUS_PREFERENCE]`（SUS スコア・二択選好）
     - `[SLOT:INTERVIEW_QUALITATIVE_VOICES]`（定性インタビュー代表発言）
