---
name: academic-paper-outline
description: outline/（構成・事実・優先度の SSOT）と manuscript/（LLM 執筆・ビルド対象）の 2 層執筆ワークフローを実行・同期・可視化する際に使用する。
---

# Academic Paper Outline & Manuscript Workflow (`outline/` → `manuscript/`)

新規論文プロジェクトにおいて、人間による骨子・優先度管理（`outline/`）と LLM による執筆・改稿（`manuscript/`）を分離して運用するための標準プロトコルです。

## 0. コンテキスト隔離原則（方針 A：論文間汚染の防止）

- **`outline/` モードの論文（`context_mode: outline_only`）では、`shared/context/` および `shared/experiments.db` を執筆フェーズで一切参照しない。**
- 論文ごとの唯一の正（SSOT）は `papers/<paper_id>/outline/`、`papers/<paper_id>/assets/`、および `papers/<paper_id>/anchor.json` に限定する（`shared/bib/references.bib` は書誌辞書としてのみ参照する）。
- 実験結果の数値や比較表は、人間が監査済みの値を `outline/` に直接記載するか、`assets/` に配置して `outline/` から参照する。

---

## 1. 書式仕様（案 A：インライン記号形式）

`outline/*.md` の各箇条書き項目は以下の形式で管理する：

```markdown
- [P0][x] 提案システムは Docker Compose を用いる [@docker_compose_docs] <!-- id: impl-01 -->
- [P1][!] 補助的なログ収集エンドポイントの詳細 <!-- id: impl-02 --> <!-- reason: strict phase により紙面制約のため省略 -->
```

- **優先度タグ**：`[P0]`（必須）、`[P1]`（推奨、既定）、`[P2]`（紙面余裕時のみ）
- **状態記号**：
  - `[ ]` (`pending`): 未執筆・未確認
  - `[x]` (`covered`): `manuscript/` に記載済み
  - `[~]` (`compressed`): 要約・圧縮して記載
  - `[!]` (`omitted`): 紙面制約等により省略（`<!-- reason: ... -->` で理由を可視化）
  - `[+]` (`discovered`): `manuscript/` から逆抽出された新規知見

---

## 2. 5 段階の実行ワークフロー

1. **Step 1（人間）**：`outline/` に章・節の見出しと粗いメモを記載する。
2. **Step 2（LLM 整形・検証）**：
   - `shared/bib/references.bib` と `assets/` を確認し、1 項目 = 1 事実へ原子化・整形する。
   - `python -m cli.outline format --project <id> --paper <id>` で安定 ID を付与し、`python -m cli.outline validate --project <id> --paper <id>` で引用キー・図表参照の実在を検証する。
3. **Step 3（`ideation` フェーズ執筆）**：
   - `writing_phase: ideation` の間は文字数上限を気にせず、`outline/` の全項目を `manuscript/` へ学術文体（常体・`academic-paper-draft` 規約）で展開する。
   - 追跡精度を高めるため、各段落末尾またはブロックに `<!-- ref: <item_id> -->` を付与することが望ましい。
4. **Step 4（`manuscript/` → `outline/` 同期）**：
   - `python -m cli.outline sync --project <id> --paper <id>` を実行し、`manuscript/` に反映済みの項目を `[x]` に更新する。`manuscript/` にのみ存在する新たな知見は `[+]` として `outline/` へ切り分ける。
5. **Step 5（`strict` フェーズ再執筆・省略可視化）**：
   - 人間が `outline/` に `[P0]` / `[P1]` / `[P2]` を付与する。
   - LLM は `[P0]` を必ず保持しつつ、`[P1]` / `[P2]` を取捨選択・圧縮して `manuscript/` を再執筆し、`python -m cli.audit --project <id> --paper <id> --phase strict` で目標ページ・文字数内に収束させる。
   - `python -m cli.outline sync --project <id> --paper <id> --strict` および `status` を実行し、紙面制約で記載できなかった項目を `[!]` として `outline/` 上に可視化する。
