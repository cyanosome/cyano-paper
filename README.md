# cyano-paper：汎用学術論文自律執筆・レビュー基盤
## 〜Antigravity & Docker FastMCP による人間・AI協調論文執筆環境〜

本リポジトリは，4大専門AIエージェントと人間（研究者）が協調して学術論文の執筆・論理検証・学会公式LaTeX組版・Webレビューを行うための汎用執筆基盤です．

**「引用ハルシネーション0%」「実験数値捏造ゼロ」「章間論理乖離ゼロ」「学会フォーマット厳格遵守」** を工学的に保証し，AIの探索速度と人間の査読・意思決定を融合したワークフローを提供します．

---

## 1. 主な特徴と対応フォーマット

- **マルチ学会・論文テンプレート対応：** 情報処理学会（IPSJ）・DEIM・卒業論文など，`templates/societies/` 配下のプロファイルにより動的に組版・章構成・ページ制限を切り替え可能
- **執筆ソース形式：** Markdown（章別分割管理・Pandoc + Docker TeX Live による学会完全準拠PDF/TeX生成）
- **Web レビュー・コメント機能：** FastAPI + React による論文専用 URL（`/p/<project_id>/<paper_id>`）でのプレビュー・行アンカー付きコメント・ForwardAuth (`X-Auth-Request-Email`) 論文単位アクセス制御
- **Public / Private 分離運用：** システム本体（本リポジトリ）と論文実データ（`projects/`）を疎結合に分離しており，外部ディレクトリを環境変数 `PROJECTS_DIR` でマウントして運用可能（`.gitignore` により `projects/sample-project/` 以外の実論文は除外）

---

## 2. 5段階コア執筆ワークフロー (Core Workflow)

本リポジトリにおける論文執筆は，以下の**5つのフェーズ**に沿って進行します．詳細な操作方法は [docs/user_guide.md](docs/user_guide.md) を参照してください．

```mermaid
flowchart LR
    S1["1. 初期構築<br/>(Docker & MCP)"] --> S2["2. コンテキスト投入<br/>＆ Anchor策定"]
    S2 --> S3["3. AI仮執筆<br/>(sample_src/)"]
    S3 --> S4["4. 人間による吟味<br/>＆ 本番化 (src/)"]
    S4 --> S5["5. 高度検証ツール<br/>(新規性・文献・論理)"]
```

### Stage 1: 初期構築（Docker & FastMCP 起動）
- FastMCP ツール群と Traefik リバースプロキシを起動し，Antigravity IDE に Streamable HTTP（SSE）経由で接続します．
```bash
docker compose -f proxy/compose.yaml up -d && docker compose up -d
uv run python scripts/check_infra.py
```

### Stage 2: コンテキスト投入と不変コアアンカー（SSOT）策定
- `context/` 配下に研究構想（`research_context.md`）や確定実装仕様（`system_overview.md`）を投入．
- `init_anchor.py` により，タイトル・5要素構造化要旨・主貢献（C1, C2）・グローバル数式記号表を不変アンカー（`context/anchor.json`）として確定．
- **Abstract SSOT**: `00_abstract.md` は完成版として固定され，AIによるリライトは禁止されます．

### Stage 3: AIエージェント群による仮執筆（`sample_src/`）
- 4つの専門ロール（Area Chair, Section Drafter, Survey Specialist, Peer Reviewer）が協調し，検証用ディレクトリ `sample_src/` に仮ドラフトを執筆．
- **Inside-Out順序**: 第3章・第4章（数理・確定実装） $\to$ 第5章（結果不変 `[SLOT:*]` 骨格と4レジーム分岐） $\to$ 第2章・第1章・第6章（外殻章）．
- **執筆フェーズ制御**: 初期は `ideation`（文字数減点なし），提出前は `strict`（6P超過を厳格判定）．

### Stage 4: 人間による吟味・採択と本番原稿執筆（`src/` への転記）
- **原稿保護ガードレール**: 本番原稿 `src/` は AI による書き込みが物理遮断（`ProtectedPathViolationError`）されています．
- 研究者本人が `sample_src/` の生成物をレビューし，優れた段落や数理展開を `src/` へ吟味・転記・推敲します（Human-in-the-Loop）．
- Git コミットは研究者自身がローカルで実施（リモートへの push は人間専管）．

### Stage 5: 高度な検証ツールのフル活用
- **新規性監査**: `novelty_*` による競合先行研究の脅威度スコアリングと過大主張抑止．
- **2段階 BibTeX ガバナンス**: `literature_*`（ステージング $\to$ 昇格）と `bibtex_*` による引用ハルシネーション 0 件の証明．
- **三角論理突合**: 1章 貢献 $C \iff$ 5章 実証 $E \iff$ 6章 結言 $S$ の論理突合と Scope Calibration（過大主張のトーン引下げ）．
- **自動組版と幾何学監査**: `audit_budget.py` による物理行数推計と `build_latex.py` による学会公式PDF生成．

---

## 3. ディレクトリ構成

```text
reserch_course_navi/
├── .agents/                        # [IDE層] Antigravity 統合エージェント設定・MCP接続定義
│   ├── mcp_config.json             # FastMCP Hub (http://localhost/mcp) 接続設定
│   ├── subagents.json              # 4大専門サブエージェント定義
│   └── skills/                     # 専門スキル群 (survey, draft, review, orchestrate, phase)
│
├── compose.yaml                    # FastMCP Hub および Pandoc 組版コンテナ Compose
├── proxy/compose.yaml              # Traefik L7 リバースプロキシ Compose (ポート 80)
├── pyproject.toml                  # Python ツール・MCP・監査依存管理 (uv)
│
├── context/                        # プロジェクト単一真実源 (SSOT)
│   ├── anchor.json                 # 不変コアアンカー（タイトル/主貢献C1・C2/数式記号表）
│   ├── research_context.md         # 研究概要・確定版アブストラクト・用語集
│   ├── system_overview.md          # 実装確定仕様（データ規模・PDF座標解析・DBスキーマ）
│   └── architecture.md             # アーキテクチャ全体設計・計算量導出
│
├── src/                            # 【本番原稿】人間専管・AI書き込み禁止保護パス
│   ├── 00_abstract.md              # 第0章：要旨（確定版SSOT・再執筆不要）
│   ├── 01_introduction.md 〜 06_conclusion.md
│
├── sample_src/                     # 【仮ドラフト】AIエージェント自律執筆・実験用検証原稿
│   ├── 00_abstract.md 〜 06_conclusion.md
│
├── bib/                            # 書誌情報データベース (2段階ガバナンス)
│   ├── candidates.bib              # Stage 1: 外部検索済み候補文献 (ステージング)
│   └── references.bib              # Stage 2: 承認・昇格済み正式文献 (本文引用対象)
│
├── data/                           # 実験DB・文献キャッシュ
│   ├── experiments.db              # 実測メトリクス SQLite データベース
│   └── literature_cache.db         # 文献メタデータローカルキャッシュ
│
├── dist/                           # 生成成果物 (中間.tex, 公式準拠.pdf, 判定ログ)
├── templates/                      # 情報処理学会公式 LaTeX スタイルファイル群 (ipsj.cls v4.1等)
├── scripts/                        # 決定論的ツール・監査スクリプト群
└── docs/                           # システム設計・運用ガバナンスドキュメント
    ├── user_guide.md               # 人間のための論文執筆・システム利用総合ガイド (完全版)
    ├── architecture.md             # システムアーキテクチャ詳細
    └── roadmap.md                  # 研究開発ロードマップ
```

---

## 4. 4-Agent 協調体制と主要 FastMCP ツール群

| ロール名 | Antigravity 役割 | 権限範囲 | 主な責務・使用ツール |
| :--- | :--- | :--- | :--- |
| **Lead Architect / Area Chair** | 親エージェント | 統轄・裁定 | 論文骨子管理，収束ループ（$T_{\max}=3$）統轄，異常検知時の Scope Calibration 強制裁定 |
| **Survey Specialist** | サブエージェント | 完全読取専用 | `literature_search_for_chapters`, `literature_stage_candidate`, `bibtex_validate_citations_in_text` |
| **Section Drafter** | サブエージェント | `sample_src/` のみ | Mode A (数理形式化) / Mode B (実測直結・4レジーム骨格) の執筆，SEARCH/REPLACE 差分生成 |
| **Peer Reviewer** | サブエージェント | 完全読取専用 | 三角論理突合（1章 ↔ 5章 ↔ 6章），IPSJ/IEICE 4大基準採点，重大度付き弱点箇条書き出力 |

### 主要 FastMCP ツール一覧
- **`literature_search_for_chapters`**: OpenAlex / Crossref / arXiv を章別テーマで横断検索．
- **`literature_stage_candidate`**: 検証済み文献を `bib/candidates.bib` へ安全にステージング．
- **`literature_promote_candidates`**: 重複検査を経て `bib/references.bib` へ正式昇格．
- **`bibtex_validate_citations_in_text`**: 原稿内の全引用キーを突合し，未解決 `[?]` を検知．
- **`metrics_query_readonly` / `metrics_verify_claim_value`**: 実験DB（`data/experiments.db`）の実測値突合．
- **`novelty_assess_threats`**: 先行研究との脅威度判定および Reading Triage Matrix 生成．
- **`pandoc_build_draft`**: 中間 LaTeX および学会公式準拠 2段組PDF の自動コンパイル．

---

## 5. ビルド方法と品質監査

### 5.1 LaTeX 統合ビルドツール (推奨)
```bash
# サンプル原稿 (sample_src/) のビルド -> dist/sample_draft.tex および dist/sample_draft.pdf
uv run python scripts/build_latex.py --target sample

# 本番原稿 (src/) のビルド -> dist/paper_draft.tex および dist/paper_draft.pdf
uv run python scripts/build_latex.py --target paper
```

> [!NOTE]
> **Fail-Fast 設計**: Docker デーモンが停止している場合でも，中間生成物（LaTeXソース）は確実に生成・検証されます．独自レンダラーへのフォールバックを行わず，Docker起動を案内して安全に停止します．

### 5.2 幾何学的行数バジェット監査（ADR-0012 準拠）
学会2段組の幾何学モデル（1段27字×48行×2段＝1ページ96行，6P上限576行）に基づき，物理行数を推計して早期警告します：
```bash
uv run python scripts/audit_budget.py --target sample
```

### 5.3 総合論文監査スクリプト
```bash
# 文字数・日本語学術文体・Pandoc相互参照の総合診断
uv run python scripts/audit_paper.py --target-dir sample_src
```

---

## 6. 実践Tipsとクイックコマンド集

```bash
# 1. インフラの起動と状態診断
docker compose -f proxy/compose.yaml up -d && docker compose up -d
uv run python scripts/check_infra.py

# 2. 執筆フェーズの切り替え (ideation: 発散 / strict: 提出前厳格)
# MCPツール経由: pandoc_set_writing_phase(phase="strict")
uv run python scripts/audit_paper.py --phase strict

# 3. 自律収束ループの実行 (最大3反復)
uv run python -m orchestrator.cli --target-dir sample_src --anchor context/anchor.json --max-iter 3 --agent-mode

# 4. 単体テストスイートの実行 (全121件以上)
uv run pytest -v
```

---

## 7. 関連ドキュメント

- **[docs/user_guide.md](docs/user_guide.md)**: 人間のための論文執筆・システム利用総合ガイド（完全版）
- **[docs/architecture.md](docs/architecture.md)**: システムアーキテクチャ詳細設計書
- **[docs/governance.md](docs/governance.md)**: 運用ガバナンスと記録プロトコル
- **[docs/roadmap.md](docs/roadmap.md)**: 研究開発ロードマップ
- **[docs/adr/](docs/adr/)**: アーキテクチャ意思決定記録（ADR）

---

## 8. トラブルシューティング（`rcn-mcp-hub` が Gateway Timeout になる場合）

### 症状
- Antigravity IDE で MCP サーバー `rcn-mcp-hub` の起動に失敗し，以下のエラーが表示される：
  ```text
  calling "initialize": rejected by transport: sending "initialize": Gateway Timeout
  ```
- または `uv run python scripts/check_infra.py` 実行時に，`traefik` と `cyano_mcp_hub` がどちらも `running` なのに `[FAIL] FastMCP Hub への接続に失敗しました` となる。

### 原因
別プロジェクト（例：`C:\dev\proxy\compose.yaml` 等の共通リバースプロキシ）で起動された `traefik` コンテナがホストの `80` / `443` 番ポートを占有しており，その `traefik` コンテナが本リポジトリ用の Docker ネットワーク **`rcn-edge-net` に接続されていない**ため発生する。

`traefik` は Docker ソケット経由で `cyano_mcp_hub`（`/mcp` ルート）を検出するものの，`rcn-edge-net` へ到達できないため接続タイムアウト（Gateway Timeout）となる。

### 対処法（他プロジェクトを止めずに即時復旧する手順・推奨）
1. 稼働中の `traefik` コンテナを `rcn-edge-net` に接続する：
   ```bash
   docker network connect rcn-edge-net traefik
   ```
2. 疎通を確認する（`HTTP 200 OK` になれば復旧完了）：
   ```bash
   uv run python scripts/check_infra.py
   ```
3. Antigravity IDE の **Customizations** タブから `rcn-mcp-hub` を再起動（Restart）する。

### 再発防止（恒久対策）
- **共有 Traefik（例：`C:\dev\proxy\compose.yaml`）を併用している場合**：共有側の `compose.yaml` の `networks:` および `traefik` サービスの `networks:` に外部ネットワーク `rcn-edge-net`（`external: true`）を追加しておくと，プロキシ再作成時にも接続が維持される。
- **本リポジトリ単独の Traefik へ切り替える場合**（他プロジェクトのローカルプロキシを停止してよい場合）：既存の `traefik` / `docker-socket-proxy` を停止したうえで以下を実行する：
  ```bash
  docker compose -f proxy/compose.yaml up -d && docker compose up -d
  ```

