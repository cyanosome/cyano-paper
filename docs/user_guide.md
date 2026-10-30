# 人間のための論文執筆・システム利用総合ガイド (Researcher's Guide)
## 〜アイディエーションから最終組版・収束までの完全時系列ワークフロー〜

本書は、研究者（人間）が本システム（`cyano-paper: reserch_course_navi`）を活用し、アイデア立案（企画）から学会提出用原稿の完成・収束に至る全工程を円滑に遂行するための**網羅的かつ時系列的な利用ガイド**です。

4つの専門AIエージェント、決定論的FastMCPツール群、不変コアアンカー（SSOT）、および収束オーケストレーターと協調し、**「引用ハルシネーション0%」「実験数値捏造ゼロ」「章間論理乖離ゼロ」「最大6ページ厳格遵守」** を達成する実践的な手順を解説します。

---

## 目次

1. [全体アーキテクチャと時系列ワークフロー概要](#1-全体アーキテクチャと時系列ワークフロー概要)
2. [Step 0: 事前準備・コンテナインフラ起動](#step-0-事前準備コンテナインフラ起動)
3. [Step 1: 企画・アイディエーション（不変コアアンカーの自律構築）](#step-1-企画アイディエーション不変コアアンカーの自律構築)
4. [Step 2: コア章のInside-Out執筆（第3章 提案手法 / 第4章 実装）](#step-2-コア章のinside-out執筆第3章-提案手法--第4章-実装)
5. [Step 3: 実験結果と考察の執筆（第5章 評価実験と妥当性への脅威）](#step-3-実験結果と考察の執筆第5章-評価実験と妥当性への脅威)
6. [Step 4: 外殻章の執筆（第1章 はじめに / 第2章 関連研究 / 第6章 むすび）](#step-4-外殻章の執筆第1章-はじめに--第2章-関連研究--第6章-むすび)
7. [Step 5: 査読監査・三角論理突合・自律収束ループ（T_max=3）](#step-5-査読監査三角論理突合自律収束ループt_max3)
8. [Step 6: アブストラクト確定・文体・6Pバジェット最終監査](#step-6-アブストラクト確定文体6pバジェット最終監査)
9. [Step 7: 提出用Word/PDFビルドとGitコミット確定](#step-7-提出用wordpdfビルドとgitコミット確定)
10. [付録・トラブルシューティング / FAQ](#10-付録トラブルシューティング--faq)

---

## 1. 全体アーキテクチャと時系列ワークフロー概要

本システムは、人間の認知的負荷を最小化しつつ、論理破綻やハルシネーションを構造的に排除するため、**「Inside-Out執筆順序」** と **「不変コアアンカー（SSOT）拘束」** に基づく7つの時系列ステップで動作します。

```mermaid
flowchart TD
    subgraph S0 ["Step 0: インフラ起動"]
        S0_Env["Docker Compose 起動<br/>(Traefik + FastMCP Hub)"]
    end

    subgraph S1 ["Step 1: 企画・アンカー構築 (ADR-0011)"]
        S1_Input["研究メモ / 企画書<br/>(context/research_context.md)"]
        S1_Tool["init_anchor.py / AnchorTool<br/>・5要素要旨 / C1-C3 / 記号表"]
        S1_Anchor["不変コアアンカー確定<br/>(context/anchor.json)"]
    end

    subgraph S2 ["Step 2: コア執筆 (Mode A / ADR-0002)"]
        S2_Sec3["第3章 提案手法 (数理モデル)"]
        S2_Sec4["第4章 実装 (システム詳細)"]
        S2_Check["記号表準拠 & 相互参照 (@eq, @fig)"]
    end

    subgraph S3 ["Step 3: 実験・考察 (Mode B / ADR-0008)"]
        S3_DB["SQLite実験DB (experiments.db)"]
        S3_Sec5["第5章 実験・考察<br/>・数値直結 & 考察4部構成<br/>・妥当性への脅威 (Threats to Validity)"]
    end

    subgraph S4 ["Step 4: 外殻章執筆 (ADR-0006)"]
        S4_Sec2["第2章 関連研究 (4軸差分マトリクス)"]
        S4_Sec1["第1章 はじめに (C1-C3 主貢献宣言)"]
        S4_Sec6["第6章 むすび (主貢献の総括)"]
    end

    subgraph S5 ["Step 5: 収束制御 (ADR-0009 / ADR-0007)"]
        S5_Review["Peer Reviewer 4大基準採点<br/>& 三角論理突合 (1章 ↔ 5章 ↔ 6章)"]
        S5_Score["欠陥スコア U(t) 算出"]
        S5_Loop{"U(t) ≦ 1.5 ?<br/>(BLOCKER/MAJOR=0)"}
        S5_Revise["Section Drafter パッチ修正"]
        S5_AC["Area Chair 強制裁定<br/>(Scope Calibration トーン引下げ)"]
    end

    subgraph S6 ["Step 6: 最終品質・バジェット監査"]
        S6_Audit["audit_paper.py<br/>・6P厳格バジェット<br/>・文体・禁則表現ゼロ"]
        S6_Abs["第0章 要旨 (5要素構造化)"]
    end

    subgraph S7 ["Step 7: ビルド・提出"]
        S7_Build["Pandoc / Word 自動組版<br/>(dist/paper_preview.docx)"]
        S7_Commit["著者による Git Commit"]
    end

    S0_Env --> S1_Input
    S1_Input --> S1_Tool --> S1_Anchor
    S1_Anchor --> S2_Sec3 --> S2_Sec4 --> S2_Check
    S2_Check --> S3_DB --> S3_Sec5
    S3_Sec5 --> S4_Sec2 --> S4_Sec1 --> S4_Sec6
    S4_Sec6 --> S5_Review --> S5_Score --> S5_Loop
    S5_Loop -- "No (t < 3)" --> S5_Revise --> S5_Review
    S5_Loop -- "No (停滞/振動/t=3)" --> S5_AC --> S6_Audit
    S5_Loop -- "Yes (合格)" --> S6_Audit
    S6_Audit --> S6_Abs --> S7_Build --> S7_Commit
```

---

## Step 0: 事前準備・コンテナインフラ起動

執筆セッションを開始する前に、Docker環境およびPython仮想環境を起動します。

### 1. FastMCP サーバーおよび Traefik ゲートウェイの起動 (SSOT)
本システムの中核ツール群は Docker Compose インフラ内で常駐稼働し、Traefik リバースプロキシ経由（ポート 80）で Streamable HTTP 通信（`http://localhost/mcp`）を行います。

```bash
# 1. ネットワークおよび Traefik ゲートウェイの起動
docker compose -f proxy/compose.yaml up -d

# 2. FastMCP Hub サーバーの起動
docker compose up -d

# 3. インフラ稼働状態の自動検査 (Fail-Fast ガイダンス付き)
uv run python scripts/check_infra.py
```

> **正常応答例:**
> ```
> ========================================================================
>   cyano-paper: Docker Compose インフラ状態検査 (SSOT)
> ========================================================================
> [OK] Docker デーモン: 稼働中
>   - traefik コンテナステータス: running
>   - cyano_mcp_hub コンテナステータス: running
> [OK] FastMCP Hub (http://localhost/mcp/health): 正常応答 (HTTP 200 OK)
> ========================================================================
> ```

### 2. Antigravity IDE 統合環境の起動
Antigravity IDE は、プロジェクトルートの `.agents/` ディレクトリを自動走査し、以下のコンポーネントを即座にマウントします：
- **MCP サーバー (`.agents/mcp_config.json`)**: Traefik ゲートウェイ (`http://localhost/mcp`) 経由で FastMCP ツール群を IDE に直接注入。
- **常時適用ルール (`AGENTS.md` / `GEMINI.md`)**: 学術文体規則、本番原稿保護、Docker 起動必須ルールを全エージェントに常時強制。
- **専門サブエージェント (`.agents/subagents.json`)**: Lead Architect (Area Chair)、Section Drafter、Peer Reviewer、Survey Specialist の4大エージェント仕様。
- **専門スキル群 (`.agents/skills/`)**: 収束制御、章執筆、査読監査、文献調査、フェーズ切り替えの各ワークフロー。

```bash
# サブエージェント仕様の検証と最新定義のエクスポート
uv run python scripts/setup_subagents.py --verify --export
```

> **正常応答例:**
> ```json
> {
>   "status": "ok",
>   "server": "rcn-mcp-hub",
>   "transport": "sse",
>   "tools_count": 6
> }
> ```

### 2. Python 開発環境の同期
```bash
# uv による仮想環境パッケージ同期
uv sync

# 全自動テストスイート (115件) の合格確認
uv run pytest
```

---

## Step 1: 企画・アイディエーション（不変コアアンカーの自律構築）

論文の執筆を始める前に、論文全体の設計図となる**「不変コアアンカー（`anchor.json`）」**を確定します（ADR-0011）。

### 1. 企画書・メモの準備
研究メモや企画書を `context/research_context.md`（または任意のテキストファイル）に記載します。
記載すべき基本要素：
- 和文・英文タイトル、著者・所属、投稿対象学会名、提出締切、最大ページ数（6P）
- アブストラクトの粗い下書き（背景、課題、提案、結果、結言）
- 主張したい3つの主貢献（$C_1, C_2, C_3$）と検証メトリクス名
- 想定する数式記号（$C, E$ 等）

### 2. アンカー自動作成ツールの実行
CLI または Antigravity チャットからアンカーを生成します。

```bash
# A. 企画書ファイルから自動抽出してプレビュー (Dry-run)
uv run python scripts/init_anchor.py --from-proposal context/research_context.md --dry-run

# B. 企画書から抽出してファイルへ確定保存
uv run python scripts/init_anchor.py --from-proposal context/research_context.md --output context/anchor.json

# C. 対話型ウィザード（Q&Aプロンプト）で一問一答形式で構築する場合
uv run python scripts/init_anchor.py --interactive --output context/anchor.json
```

### 3. Antigravity チャットでの対話的共創
Antigravity IDE / Desktop 2.0 では、専門スキル `academic-paper-init-anchor` を呼び出してエージェントと対話できます：

> **プロンプト例:**
> 「`context/research_context.md` の内容から不変コアアンカーを構築してください。特に主貢献3点（C1〜C3）の定量的指標と数式記号表の整合性を厳密に確認してください。」

### 4. 機械的検証の確認
生成された `context/anchor.json` が厳格な JSON Schema Draft-07 およびセマンティック規則にパスしていることを確認します：
```bash
uv run python scripts/validate_anchor.py context/anchor.json
```

> [!IMPORTANT]
> 一度確定した `context/anchor.json` は全エージェントにとって不変の真実源（SSOT）となります。以降の全セクションは本アンカーの宣言に厳格に束縛されます。

---

## Step 2: コア章のInside-Out執筆（第3章 提案手法 / 第4章 実装）

論文執筆は第1章から順に書くのではなく、**「第3章 提案手法」および「第4章 実装詳細」から着手**します（ADR-0002 Inside-Out執筆順序）。

### 1. 第3章 提案手法（数理形式化とアルゴリズム）
- **担当ロール**: Section Drafter (Mode A: 提案・数理モデル)
- **執筆規律**:
  1. `anchor.json` のグローバル数式記号表（`global_notation_table`）に定義されていない記号を絶対に使用しないこと。
  2. 入力空間 $\mathcal{X}$、出力空間 $\mathcal{Y}$、目的関数、状態遷移ルールを明確に数式化すること。
  3. 数式には必ず Pandoc 記法 `{#eq:ラベル名}` を付与し、本文中からは `@eq:ラベル名` で参照すること。

> **数式定義の例:**
> ```markdown
> $$
> S(P) = \alpha \cdot \text{Rel}(P) + \beta \cdot \text{Div}(P) - \gamma \cdot \text{Cost}(P)
> $${#eq:score}
> 
> 総合適合度スコア $S(P)$ は @eq:score によって算出される。
> ```

### 2. 第4章 システム実装と再現性
- **担当ロール**: Section Drafter (Mode A: システム実装)
- **執筆規律**:
  1. ソフトウェアのバージョン、通信プロトコル、データ構造、キャッシュ戦略を客観的に記述する。
  2. プログラムリストには `{#lst:ラベル名 caption="..."}` を付与し、本文中からは `@lst:ラベル名` で参照する。
  3. 図には `![キャプション](assets/...){#fig:ラベル名}` を付与し、本文中からは `@fig:ラベル名` で参照する。

---

## Step 3: 実験結果と考察の執筆（第5章 評価実験と妥当性への脅威）

第5章は、論文の信頼性を左右する最も厳密なセクションです。**「数値の捏造ゼロ（Zero-Hallucination）」** と **「義務的考察4部構成」** を徹底します（ADR-0008）。

### 1. 実験データベースへの実測値登録とクエリ
本システムでは、すべての実験結果を SQLite データベース（`data/experiments.db`）で一元管理しています。

```bash
# 実験データベースの初期化・確認
uv run python scripts/init_experiments_db.py
```

エージェントは `MetricsTool`（`metrics_query_readonly`）を経由して実測値を取得し、本文の数値を1文字たりとも推測で記述しません。

### 2. 義務的考察4部構成の配置
第5章末尾には、以下の4つの小節を必ず配置します：
1. **優位性と要因分析 (Superiority & Ablation)**: 提案手法がベースラインを上回った理由を第3章のメカニズムと結びつけて説明する。
2. **トレードオフ分析 (Trade-offs)**: 精度向上に伴って生じた計算コストやレイテンシのオーバーヘッドを定量的に開示する。
3. **限界と失敗事例 (Limitations & Failure Cases)**: 提案手法が劣化するワークロードや前提条件を率直に分析する。
4. **妥当性への脅威 (Threats to Validity)**:
   - **内的妥当性 (Internal Validity)**: パラメータ設定のバイアスや実装上の交絡因子。
   - **外的妥当性 (External Validity)**: 別ドメインや大規模実環境への一般化可能性。
   - **構成概念・統計的妥当性 (Construct & Statistical Validity)**: 評価指標の妥当性と統計的有意性（$p$ 値）。

> **表の記述例:**
> ```markdown
> Table: 従来手法と提案手法における処理時間および制約充足率の比較 {#tbl:eval_results}
> 
> | 手法 | 処理時間 [ms] | 制約充足率 [%] |
> | :--- | :---: | :---: |
> | 従来手法 (Exhaustive) | 1,240 | 84.2 |
> | 提案手法 (Ours) | **546** | **98.4** |
> 
> 評価結果を @tbl:eval_results に示す。提案手法は処理時間を約56%短縮した。
> ```

---

## Step 4: 外殻章の執筆（第1章 はじめに / 第2章 関連研究 / 第6章 むすび）

コア章と実験結果が確定した後、それらを包み込む「外殻章」を執筆します。

### 1. 第2章 関連研究（4軸差分マトリクスと決定論的引用）
- **担当ロール**: Survey & Citation Specialist (`survey_specialist`)
- **執筆規律**:
  1. `bib/references.bib` に存在しない文献の引用（非実在引用）を完全禁止。
  2. 単なる年代順カタログ列挙を排し、以下の4軸で提案手法との差異を論じる：
     - **Axis 1 (手法・アーキテクチャ)** / **Axis 2 (対象データセット)**
     - **Axis 3 (評価指標)** / **Axis 4 (既存手法の制約条件・未解決課題)**
  3. 各小節の末尾で、提案手法が先行研究の「Axis 4の制約」をどのように解決するかを論述する。
  4. 引用は Pandoc 記法 `[@citation_key]` を使用する。

### 2. 第1章 はじめに（主貢献 C1〜C3 の厳密宣言）
- **執筆規律**:
  - 章末で宣言する「本論文の貢献」は、`context/anchor.json` の $C_1, C_2, C_3$ の文言と完全に一致させること。
  - 実験で検証していない誇大な一般化（Overclaiming）を排除すること。

### 3. 第6章 おわりに（結言）
- **執筆規律**:
  - 第1章で宣言した主貢献 $C$ と、第5章で実証された実験事実 $E$ に基づいて総括を行うこと。
  - 第1章および第5章に登場していない新しい指標や主張を唐突に持ち出さないこと（Conclusion Drift の排除）。

---

## 執筆フェーズ制御 (Writing Phase: Ideation vs. Strict)

本システムでは、執筆段階に応じて文字数制限の判定基準を切り替える**「フェーズ制御」**を導入しています。

### 1. 2つのフェーズの役割
- **`ideation` (アイデア発散フェーズ / デフォルト)**:
  - 論文の初期〜中期ドラフト作成時。
  - アイデアの具体化、数理形式化、実験考察の肉付けを最優先とし、文字数・ページ予算を超過しても **`INFO`（減点なし）** として扱います。
  - バジェット超過による採択ブロック（`MAJOR`判定）が発生しないため、エージェントは文章を無理に削ることなく論理整合性の改善に専念できます。
- **`strict` (厳格文字数制限フェーズ)**:
  - 投稿直前の最終調整・提出準備時。
  - 文字数上限（規定の最大文字数・ページ数）の超過を **`MAJOR` 欠陥（採択ゲート阻止対象）** として厳格に判定します。
  - エージェントおよび研究者は、贅肉表現の徹底的な削ぎ落としや要約を行い、規定フォーマット内に収めます。

### 2. フェーズの設定と切り替え方法

#### (A) 設定ファイルによる恒久指定 (SSOT)
`config/target_conf.yaml` の `format_constraints.writing_phase` にて指定します（デフォルトは `ideation`）：
```yaml
format_constraints:
  writing_phase: "ideation"  # または "strict"
```

#### (B) CLI実行時の動的切り替え
監査スクリプトおよびオーケストレーター実行時に `--phase` 引数を渡すことで、設定ファイルの設定を一時的にオーバーライドできます：
```bash
# 発散フェーズ（文字数警告のみ、減点なし）
uv run python scripts/audit_paper.py --phase ideation
uv run python -m orchestrator.cli --phase ideation --agent-mode

# 提出直前フェーズ（文字数超過を MAJOR 欠陥として厳格判定）
uv run python scripts/audit_paper.py --phase strict
uv run python -m orchestrator.cli --phase strict --agent-mode
```

#### (C) MCPツールによるエージェントからの動的切り替え
AIエージェント群は以下の FastMCP ツールを通じて現在のフェーズを取得・変更できます：
- `pandoc_get_writing_phase`: 現在の執筆フェーズ（`ideation` または `strict`）を確認。
- `pandoc_set_writing_phase(phase="strict")`: フェーズを動的に切り替え。
- `pandoc_check_page_budget(file_path=...)`: フェーズに応じたバジェット判定結果を取得。

---

## Step 5: 査読監査・三角論理突合・自律収束ループ（T_max=3）

全章の下書きが揃ったら、査読エージェント（Peer Reviewer）による多面監査と、オーケストレーターによる自律収束ループ（ADR-0009）を実行します。

### 1. 三角論理突合プロトコル (Triangular Alignment)
システムは以下の3者間の論理的一致を機械的に突合します：
$$\text{第1章 貢献宣言 } C \iff \text{第5章 実測値 } E \iff \text{第6章 結言総括 } S$$

- **`UNBACKED_CLAIM` (BLOCKER)**: 主貢献に対応する実証データが第5章に存在しない。
- **`SCOPE_INFLATION` (BLOCKER)**: 実験条件を超えた過大な主張（「あらゆる環境で」「完全に解決」等）。
- **`CONCLUSION_DRIFT` (MAJOR)**: 結言で主張された内容が第1章の貢献と乖離している。

### 2. 重大度欠陥スコア $U(t)$ 判定
$$U(t) = 10.0 \times N_{\text{BLOCKER}}(t) + 3.0 \times N_{\text{MAJOR}}(t) + 0.5 \times N_{\text{MINOR}}(t)$$
- **採択基準**: $N_{\text{BLOCKER}} = 0 \land N_{\text{MAJOR}} = 0 \land U(t) \le 1.5$（軽微なMINOR指摘3件以下で合格）。

### 3. 自律収束ステートマシンの実行
```bash
# サンプル原稿または対象ディレクトリに対する自律改善ループの実行
uv run python -m orchestrator.cli --target-dir sample_src --anchor context/anchor.json --max-iter 3 --agent-mode
```

- **正常改善時**: Section Drafter が Aider SEARCH/REPLACE 差分パッチを生成して適用し、スコアを改善。
- **異常検知時（停滞・振動・スコア悪化）**:
  - Area Chair が強制介入を発火。
  - 過去イテレーションから最良候補ドラフト（$\arg\min U(j)$）をスナップショット復元。
  - **Scope Calibration エンジン**が、過大主張表現を客観的な実験事実の範囲へ引き下げるトーン引下げパッチ（例: 「完全に克服した」 $\to$ 「〜の条件下で有効性を確認した」）を適用して安全に収束。
- **実行テレメトリ**: `dist/iteration_history.json` にすべてのスコア推移と判定記録が保存されます。

---

## Step 6: アブストラクト確定・文体・6Pバジェット最終監査

収束後、原稿全体が学会の提出規定に合致しているかを静的リンターおよび総合監査スクリプトでチェックします。

### 1. 第0章 アブストラクトの確定（context完成版のアンカー拘束・再執筆不要）
本システムでは、`context`（`context/anchor.json` の `structured_abstract` および `context/research_context.md` の和文アブストラクト確定版）で作成したアブストラクトが**完成版**として位置付けられます。
- **再執筆不要**: 第0章（`00_abstract.md`）をエージェントが自律的に書き直したり、再生成する必要はありません。`context` の内容がそのまま正本（SSOT）として固定されます。
- **本文執筆の方向性アンカー**: 論文の本文各章（第1章「はじめに」から第6章「むすび」まで）は、この確定版アブストラクトが示す研究の方向性（「シラバスと履修系統図の知識グラフ構築」「LLM対話探索システムの試作」「プロトタイプ試用とインタビュー調査による質的評価」）を絶対的前提として執筆・監査・収束します。

構造化要旨の5要素（不変コアアンカー定義）：
1. **背景 (Background)**: 社会的・学術的文脈（公開シラバスの断片性とカリキュラム俯瞰の困難さ）
2. **課題 (Problem)**: 専門知識の非対称性と探索摩擦による防衛的選択
3. **提案手法 (Proposed Approach)**: 知識グラフ構築とLLM対話による履修探索システム試作
4. **主要結果 (Key Results)**: ハイブリッド探索の技術的比較とインタビュー調査による科目選択影響の検証
5. **結言 (Conclusion)**: カリキュラム構造把握および主体的選択への変容に対する有効性の総括

### 2. 総合論文監査スクリプトの実行
```bash
uv run python scripts/audit_paper.py --target-dir sample_src --anchor-file context/anchor.json
```

**監査される項目:**
- **文字数・ページ数バジェット（最大6ページ厳守）**:
  - 各章の目標配分（はじめに 15%, 関連研究 15%, 提案 25%, 実装 10%, 評価 25%, 結言 10%）と超過警告。
- **日本語学術文体（Rule R1〜R3）**:
  - 「である調」の徹底（「です・ます」調の禁止）。
  - 主観的推量（「思われる」「考えられる」の単独使用禁止）。
  - 自己呼称の統一（「提案手法」「提案システム」に統一。「我々の手法」「本システム」の禁止）。
  - 感情的副詞（「極めて」「圧倒的に」）や冗長なサ変名詞の排除。
- **Pandoc 相互参照・引用の完全性**:
  - 未解決参照 `[?]` のゼロ件確認。
  - 図表・数式ラベルの定義と本文参照の一致確認。

---

## Step 7: 提出用Word/PDFビルドとGitコミット確定

すべての監査をパスしたら、提出用フォーマットへの組版とバージョン管理を行います。

### 1. 提出用 Word（.docx）のビルド
```bash
# Pandoc コンテナ経由での Word 原稿生成
docker compose run --rm pandoc
```
生成された `dist/paper_preview.docx` を Word で開き、レイアウト、段落配置、図表の収まり（6ページ以内）を目視確認します。

### 2. 提出前TODOチェックリスト（Pre-submission Checklist）
学会への最終提出またはレビュー提出を行う前に、以下の項目を目視・確認してください：
- [ ] **提出用PDFのコピーライト表示確認・更新**: 1ページ目最下部の著作権フッター（`\copyright {年度} Information Processing Society of Japan` 等）の年度表記や学会指定要件が最新かつ正確になっているか確認・修正する。
- [ ] **著者・所属情報**: 査読用提出（匿名化）の場合は著者・所属が適切に省略され不要な脚注がないこと、採録後最終原稿の場合は正当な和文著者・所属が記載されていることを確認する。
- [ ] **ページ数制限厳格遵守**: 規定ページ数（最大6ページ等）に過不足なく収まっていること。

### 3. 著者（人間）による Git コミット確定
本システムでは、ユーザーの管理権限を尊重し、エージェントによる自動 Git コミットを禁止しています（*「gitへの進捗の入力は私が行います。」*）。

研究者本人が変更差分を確認し、Conventional Commits 形式でコミットを行います：

```bash
# 変更状態の確認 (src/ が保護され、意図した差分のみが存在することを確認)
git status

# 変更のステージングとコミット
git add sample_src/ context/anchor.json dist/
git commit -m "docs(paper): complete manuscript draft adhering to anchor SSOT and 6P budget"
```

---

## 10. 付録・トラブルシューティング / FAQ

### Q1. エージェントが `src/` 配下のファイルを直接編集しようとしてエラーになります。
**A**: これはシステムの正常なセキュリティ動作です。Phase 6 の本番執筆開始までは `src/` 配下は物理保護されており、書き込みを試みると `ProtectedPathViolationError` が発生します。すべてのドラフト執筆・検証は `sample_src/` または一時ディレクトリで行ってください。

### Q2. 収束ループでスコアが改善せず停滞（Stagnation）します。
**A**: 執筆エージェントが微修正を繰り返して進捗が $1.5\%$ 未満になると、Area Chair が自動介入して強制裁定を下します。手動で方針を修正したい場合は、`context/anchor.json` の主張内容を見直すか、`sample_src/` の該当箇所を直接編集して再度 `orchestrator.cli` を実行してください。

### Q3. 新しい論文テーマでゼロから本システムを使いたい場合は？
**A**:
1. `context/research_context.md` に新しい論文の構想を記述します。
2. `uv run python scripts/init_anchor.py --from-proposal context/research_context.md --output context/anchor.json --overwrite` を実行します。
3. `data/experiments.db` に新しいテーマのベンチマークデータを投入します。
4. Step 2 から順に執筆パイプラインを実行してください。

---
*本書は cyano-paper プロジェクトの運用標準ドキュメントです。改訂時は ADR を起票し、ドキュメントの鮮度を維持してください。*
