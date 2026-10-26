# システムアーキテクチャ設計書 (cyano-paper: reserch_course_navi)

本書は、情報処理学会（IPSJ）および電子情報通信学会（IEICE）の査読付き論文・研究会技術報告（4〜8ページ規模）を対象とした学術論文自動作成・自律協調執筆システム（コードネーム: `cyano-paper` / `reserch_course_navi`）の全体アーキテクチャ、完成形設計図、コンポーネント構成、データパイプライン、および保守方針を定義するドキュメントです。

---

## 1. 背景と目的 (Background & Objective)

### 1.1 背景と学術執筆の構造的課題
コンピュータサイエンス（CS）分野における学術原稿の執筆・自動化においては、汎用テキスト生成パイプラインでは対応できない以下の4つの本質的課題が存在します：

1. **文献引用のハルシネーションと不正確さ**:
   - LLMの内部パラメトリック記憶に依存した引用生成は40〜90%の確率で架空文献を捏造するか、文脈と無関係な引用を行う。
2. **長文協調執筆における章間の論理的乖離（Context Drift）**:
   - 原稿全文を常に投入すると注意機構（Attention）が分散し、第1章（はじめに）で宣言した「主貢献（Contributions）」が、第5章（実験評価）の数値と乖離し、第6章（むすび）で別個の結論へと変質する。
3. **文体・表記揺れと修正無限ループ（Oscillation）**:
   - 日本語学術文体（「である調」、主観表現排除、サ変名詞冗長排除）の維持をLLMのプロンプトのみに委ねると修正のたびに文体違反が再発し、査読と執筆の間で無限ループに陥る。
4. **学会規定（最大6ページ等）の厳格な組版・バジェット制約**:
   - 2段組レイアウト、図表配置、相互参照（図・表・式）、ページ数上限の厳守には、決定論的な組版・カウントエンジンが不可欠。

### 1.2 本システムのコアな主張
* **【中心的な主張】**:
  - **「LLMの認知・推論スキル（思考）」** と **「決定論的ツール群（外部計算・静的解析・組版・文献DB）」** を **Model Context Protocol（MCP）** で物理的に分離・統合し、
  - **「単一真実源（SSOT / 不変コアアンカー）」** と **「厳格なコンテキスト局所化（Context Isolation）」** を適用することで、
  - 人間と自律エージェント群が協調して、非実在引用0%・論理矛盾ゼロ・学会規格完全準拠の学術論文（Word / PDF）を自律協調生成できる。

---

## 2. システム完成形態の全体構成図 (Target Autonomous Architecture)

本システムが目指す完成形態は、**4層アーキテクチャ（4-Layer Architecture）**、**6種の標準MCPサーバー群**、および **エージェント間のフィードバック・収束制御ループ** により構成されます。

### 2.1 完成形システム全体アーキテクチャ俯瞰図

```mermaid
flowchart TD
    %% ==========================================
    %% Layer 1: オーケストレーション・状態管理層
    %% ==========================================
    subgraph L1 ["Layer 1: オーケストレーション・状態管理層 (Orchestration & State)"]
        User["人間研究者 (Obsidian / Web UI)"]
        Orchestrator["Lead Architect / Orchestrator<br/>(LangGraph / DSPy State Machine)"]
        Anchor["不変コアアンカー (context/anchor.json)<br/>・確定タイトル / 構造化要旨<br/>・3大貢献リスト (C1〜C3)<br/>・グローバル数式記号表"]
        TraceGraph["主張・証拠双方向トレースグラフ<br/>(1章貢献 ↔ 3章数理 ↔ 5章実験 ↔ 6章結言)"]
        BudgetManager["ページバジェット & トークン配分管理<br/>(4〜8P配分 / 各章文字数上限)"]
        AC_Judge["Area Chair (AC) 強制裁定エンジン<br/>(Scope Calibration / 最良候補選定)"]
    end

    %% ==========================================
    %% Layer 2: 専門認知エージェント層
    %% ==========================================
    subgraph L2 ["Layer 2: 専門認知エージェント層 (Specialized Cognitive Agents)"]
        Agent_Survey["Survey & Citation Specialist<br/>・7サブクエリ探索 / 引用トラバーサル<br/>・4軸差分マトリクス抽出<br/>・第2章 (関連研究) 執筆"]
        Agent_DraftA["Section Drafter (Mode A: 提案・実装)<br/>・グローバル記号表完全準拠<br/>・第3章 (数理形式化 / アルゴリズム)<br/>・第4章 (システム実装 / 再現性)"]
        Agent_DraftB["Section Drafter (Mode B: 実験・考察)<br/>・実測DB直結 (数値捏造ゼロ)<br/>・第5章 (実験結果 / 考察4部構成)<br/>・妥当性への脅威 (Threats to Validity)"]
        Agent_Review["Peer Reviewer & Style Guard<br/>・三角論理突合 (1章 ↔ 5章 ↔ 6章)<br/>・IPSJ/IEICE 4大基準監査 (1.0〜5.0)<br/>・DIAGPaper弱点重大度分類 (BLOCKER/MAJOR/MINOR)"]
    end

    %% ==========================================
    %% Layer 3: MCPゲートウェイ & 権限フィルタ層
    %% ==========================================
    subgraph L3 ["Layer 3: MCPゲートウェイ & 権限フィルタ層 (MCP Router & RBAC)"]
        MCP_Router["MCP Client Router & Bridge"]
        RBAC_Filter["最小権限アクセス制御 (RBAC Filter)<br/>・エージェント別ツール遮断<br/>・トークン長制御 (常時 ≦ 7,800 tokens)"]
    end

    %% ==========================================
    %% Layer 4: 決定論的MCPサーバー実行層
    %% ==========================================
    subgraph L4 ["Layer 4: 決定論的MCPサーバー実行層 (Deterministic Tool Services)"]
        MCP_Zotero["Zotero MCP (zotero-mcp)<br/>・ローカル書誌DB (SSOT)<br/>・改変なし文識別子 (evidence_id)"]
        MCP_ArXiv["arXiv / Semantic Scholar MCP<br/>・類似研究網羅検索<br/>・引用グラフ・LaTeX数式抽出"]
        MCP_SQLite["SQLite / Python MCP (@mcp/sqlite)<br/>・実験生ログ集計 / SQLクエリ<br/>・有意差検定 / p値算出"]
        MCP_Git["GitHub & Filesystem MCP<br/>・章別ブランチ排他制御<br/>・Aider互換 SEARCH/REPLACE 差分"]
        MCP_Textlint["Textlint MCP (textlint --mcp)<br/>・技術文書プリセット / 常体統一<br/>・推量・感情的副詞・冗長サ変排除"]
        MCP_Pandoc["Pandoc / LaTeX MCP (mcp-pandoc)<br/>・pandoc-crossref / citeproc<br/>・未解決参照[?] / ページ超過検知"]
    end

    %% ==========================================
    %% データストア・リポジトリ層
    %% ==========================================
    subgraph DataStore ["データストア & リポジトリ層 (Repository & Storage)"]
        Repo_Meta["metadata.yaml / crossref_config.yaml"]
        Repo_Bib["references.bib / evidence_pool.json"]
        Repo_Exp["experiments/benchmark_results.db"]
        Repo_Sections["src/00_abstract.md 〜 06_conclusion.md"]
        Repo_Reviews["reviews/review_sec0X_iterY.json"]
        Repo_Template["templates/ipsj_sig.docx / ipsj.cls"]
    end

    %% ==========================================
    %% 成果物レイヤー
    %% ==========================================
    subgraph OutputLayer ["成果物レイヤー (Final Deliverables)"]
        Dist_Word["dist/paper_draft.docx (提出用Word原稿)"]
        Dist_PDF["dist/paper_draft.pdf (提出用LaTeX PDF)"]
        Dist_Report["dist/audit_report.json (品質監査レポート)"]
    end

    %% ==========================================
    %% リレーション・データフロー
    %% ==========================================
    User <-->|"研究シード投入 / 最終承認"| Orchestrator
    Orchestrator -->|"生成・管理"| Anchor
    Orchestrator -->|"整合性監視"| TraceGraph
    Orchestrator -->|"バジェット指示"| BudgetManager

    %% コンテキスト局所化ディスパッチ (直和入力 C_k)
    Anchor -.->|"不変コアアンカー"| L2
    Orchestrator -->|"局所化ディスパッチ"| Agent_Survey
    Orchestrator -->|"局所化ディスパッチ"| Agent_DraftA
    Orchestrator -->|"局所化ディスパッチ"| Agent_DraftB
    Orchestrator -->|"監査ディスパッチ"| Agent_Review

    %% エージェントからMCPへの呼出
    Agent_Survey -->|"tools/call"| MCP_Router
    Agent_DraftA -->|"tools/call"| MCP_Router
    Agent_DraftB -->|"tools/call"| MCP_Router
    Agent_Review -->|"tools/call"| MCP_Router

    MCP_Router --> RBAC_Filter
    RBAC_Filter -->|"文献検索・文抽出"| MCP_Zotero
    RBAC_Filter -->|"外部探索"| MCP_ArXiv
    RBAC_Filter -->|"実測集計"| MCP_SQLite
    RBAC_Filter -->|"差分パッチ適用"| MCP_Git
    RBAC_Filter -->|"文体検査・自動fix"| MCP_Textlint
    RBAC_Filter -->|"組版ビルド・検査"| MCP_Pandoc

    %% MCPとデータストアの連携
    MCP_Zotero <--> Repo_Bib
    MCP_SQLite <--> Repo_Exp
    MCP_Git <--> Repo_Sections
    MCP_Git <--> Repo_Reviews
    MCP_Pandoc <--> Repo_Sections
    MCP_Pandoc <--> Repo_Template

    %% 査読フィードバックループ & 収束制御
    Agent_Review -->|"重大度弱点リスト W_k"| Orchestrator
    Orchestrator -->|"単調減少判定 U_t ≦ 1.5"| AC_Judge
    AC_Judge -->|"停滞・振動時 / T_max=3"| Orchestrator
    AC_Judge -.->|"Scope Calibration (主張トーン引下げ)"| Anchor

    %% 最終コンパイル
    MCP_Pandoc --> Dist_Word
    MCP_Pandoc --> Dist_PDF
    Agent_Review --> Dist_Report
```

### 2.2 完成形リポジトリ・ディレクトリ構成図 (Target Directory Architecture)

完成形アーキテクチャ（4層モデルおよび各フェーズの成果物）を物理ファイルシステム上に過不足なくマッピングしたディレクトリ構成図です。SSOTデータ契約（`anchor.schema.json`）を `context/schema/` に内包して凝集度を高め、ルート直下のレガシースクリプトを `scripts/legacy/` に隔離することで、人間とAIエージェントの双方にとって見通しの良い構造を規定しています。

```text
reserch_course_navi/
├── .github/                       # CI/CD パイプライン定義
│   └── workflows/
│       ├── build-paper.yml        # PR/Push時のWord自動組版・Artifacts出力
│       └── audit-paper.yml        # 引用・禁則・スキーマ静的監査CI
│
├── .antigravity/                  # [IDE層] Antigravity 共通執筆・構文規律スキル
│   └── skills/
│       ├── academic-style.md      # 日本語学術文体 (Rule R1〜R3・常体・「提案手法」統一)
│       ├── pandoc-rules.md        # pandoc-crossref 相互参照構文 (@fig, @tbl, @eq, [@cite])
│       └── agent-coordination.md  # Task Board 排他制御・6Pバジェット・コンテキスト局所化
│
├── proxy/                         # [Phase 2] Traefik L7 リバースプロキシ基盤
│   ├── compose.yaml               # Traefik本体のコンテナ定義 (network: rcn-edge-net, socket-proxy-net)
│   ├── traefik.yaml               # ルーティング・ログ・ダッシュボード設定
│   └── .env.sample                # ドメイン・タイムゾーン・認証設定サンプル
│
├── docker/                        # [Phase 2] 各種バックエンドの Dockerfile 群
│   ├── pandoc/                    # 学術組版コンテナ
│   │   ├── Dockerfile             # Pandoc 3.x + crossref + 日本語フォント (IPAex/原ノ味)
│   │   └── entrypoint.sh          # コンテナ起動スクリプト
│   └── mcp-hub/                   # [Phase 3] FastMCP 統合実行コンテナ
│       ├── Dockerfile             # Python 3.11+ / uv / git / sqlite3 環境
│       └── requirements.txt       # fastmcp, pydantic, httpx, gitpython 等
│
├── compose.yaml                   # [Phase 2/3] アプリ層 Compose (Pandoc & MCP Hub)
├── pyproject.toml                 # [Phase 2] Pythonツール・MCP・監査の依存管理 (uv)
│
├── services/                      # [Phase 3] FastMCP サーバー実装 (ビジネスロジック)
│   └── mcp_hub/
│       ├── __init__.py
│       ├── config.py              # サーバー環境設定 (Pydantic Settings: host, port, path)
│       ├── registry.py            # 動的ツールローダー・プラグインレジストリ
│       ├── server.py              # Traefik と SSE で通信する FastMCP メインサーバー (/health 内蔵)
│       └── tools/                 # エージェントに提供する最小権限ツール群
│           ├── __init__.py
│           ├── base.py            # ツール共通基底クラス (BaseTool 抽象仕様)
│           ├── bibtex_tool.py     # [Phase 3] 文献検索・references.bib 突合 (ADR-0006)
│           ├── metrics_tool.py    # [Phase 3] SQLite/CSV 実測値参照 (ADR-0008)
│           ├── pandoc_tool.py     # [Phase 3] コンテナ内 Word ビルド・P数監査 (ADR-0001)
│           └── patch_tool.py      # [Phase 3] Aider互換 SEARCH/REPLACE 差分パッチ (ADR-0010)
│
├── orchestrator/                  # [Phase 4/5] 収束制御・ステートマシン・エージェント連携
│   ├── __init__.py                # パッケージ公開シンボル定義
│   ├── cli.py                     # オーケストレーター実行エントリーポイント (--agent-mode 対応)
│   ├── state_machine.py           # 反復ループ制御 (最大3反復 T_max=3, 最良ドラフト復元, テレメトリ)
│   ├── scorer.py                  # 重大度欠陥スコア U(t) 算出機 (ADR-0009)
│   ├── triangular_aligner.py      # 三角論理突合機 (1章 ↔ 5章 ↔ 6章 / ADR-0007, ADR-0008)
│   ├── scope_calibrator.py        # 貢献トーン引下げパッチ生成 (Area Chair 裁定)
│   └── agent_runner.py            # [Phase 5] 自律エージェントリビジョン実行機 (AgentReviser)
│
├── agents/                        # [Phase 5] 4-Agent 定義と権限ポリシー
│   ├── __init__.py                # RBAC およびサブエージェント公開シンボル
│   ├── rbac.py                    # 最小権限アクセス制御エンジン (RBACEnforcer / src 保護)
│   ├── rbac_matrix.yaml           # エージェントごとのツール・パス権限マトリクス (SSOT)
│   ├── subagents.py               # Antigravity サブエージェント仕様定義
│   └── prompts/                   # 各ロールのシステムプロンプト (RBAC準拠)
│       ├── survey_specialist.md   # Research Agent: 外部探索・文献整理 (本文書込禁止)
│       ├── section_drafter.md     # Writing Agent: anchor拘束章執筆 (差分出力のみ)
│       ├── peer_reviewer.md       # Review Agent: 重大度別指摘採点 (本文書込禁止)
│       └── area_chair.md          # AC Agent: 収束強制裁定・Scope Calibration
│
├── plugins/                       # [Phase 5] Antigravity 拡張プラグインスイート
│   └── rcn-academic-suite/        # 学術論文執筆・査読カスタムパッケージ
│       ├── plugin.json            # プラグインマニフェスト (v1.0.0)
│       ├── mcp_config.json        # Traefik MCP ゲートウェイ接続設定 (http://localhost/mcp/sse)
│       ├── rules/
│       │   └── AGENTS.md          # 全エージェント共通執筆・協調ルール (日本語学術文体/SSOT)
│       └── skills/                # 4大専門スキルワークフロー
│           ├── academic-paper-survey/SKILL.md
│           ├── academic-paper-draft/SKILL.md
│           ├── academic-paper-review/SKILL.md
│           └── academic-paper-orchestrate/SKILL.md
│
├── context/                       # プロジェクト単一真実源 (SSOT)
│   ├── schema/                    # [Phase 3] SSOTデータ契約
│   │   └── anchor.schema.json     # 不変コアアンカーの JSON Schema (ADR-0007 / ADR-0011)
│   ├── anchor.sample.json         # [Phase 3] 形式確認用サンプル正本データ
│   ├── anchor.json                # [Phase 6] 本番論文コア機械可読データ (同一スキーマ待機)
│   ├── research_context.md        # 人間・エージェント向け総合研究文脈 (SSOT解説)
│   └── task_board.md              # 章別排他ロック・リアルタイム進行カンバン
│
├── src/                           # 本番学術論文ソース (Markdown)
│   ├── 00_abstract.md             # タイトル・著者・要旨・キーワード
│   ├── 01_introduction.md         # はじめに (3大貢献 C1〜C3)
│   ├── 02_related_work.md         # 関連研究 (ポジショニング比較表)
│   ├── 03_proposed_method.md      # 提案手法 (アーキテクチャ・数式)
│   ├── 04_implementation.md       # 実装 (疑似コード・技術スタック)
│   ├── 05_evaluation.md           # 実験と考察 (妥当性への脅威を含む / ADR-0008)
│   └── 06_conclusion.md           # おわりに (総括と今後の展望)
│
├── sample_src/                    # パイプライン検証用サンプル原稿 (数式/表/図/引用網羅)
│   └── 00_abstract.md 〜 06_conclusion.md
│
├── assets/                        # 論文掲載用の図表・グラフ画像 (.png, .svg)
├── bib/                           # 書誌情報データベース・引用スタイル
│   ├── references.bib             # BibTeX 文献データベース
│   └── ipsj.csl                   # 情報処理学会 引用スタイル定義
│
├── config/                        # 組版・バジェット設定
│   ├── crossref_config.yaml       # pandoc-crossref 日本語化設定
│   └── target_conf.yaml           # DBS/IFAT 6ページ制限ターゲット定義
│
├── templates/                     # 組版テンプレート
│   ├── ipsj_sig.docx              # 学会公式 Reference Docx (スタイル正本)
│   └── README.md                  # テンプレート抽出・更新手順
│
├── scripts/                       # 決定論的ツール・監査スクリプト群
│   ├── audit_paper.py             # [Phase 2/3] Python版総合監査 (文字数/学術文体/引用突合/アンカー契約)
│   ├── validate_anchor.py         # [Phase 3] 不変コアアンカー・スキーマ/整合性バリデータ
│   ├── validate_mermaid.py        # Mermaid静的構文リンター
│   └── legacy/                    # [整理対象] ホスト直接実行用レガシースクリプト
│       ├── build.ps1              # Windowsホスト用手動ビルド
│       ├── build.sh               # Linuxホスト用手動ビルド
│       ├── build_sample.ps1
│       ├── build_sample.sh
│       └── audit_paper.ps1        # 旧PowerShell版監査スクリプト
│
├── tests/                         # [Phase 2/3/4/5] pytest 自動テストスイート (全91+件)
│   ├── test_audit_paper.py        # 論文監査・文体・引用ゲートテスト
│   ├── test_anchor_schema.py      # [Phase 3] アンカーJSON Schema・整合性テスト
│   ├── test_mcp_hub_server.py     # [Phase 3] FastMCP サーバー基盤・レジストリ・ヘルスチェックテスト
│   ├── test_patch_tool.py         # [Phase 3] Aider互換差分パッチ・ロールバックテスト
│   ├── test_orchestrator_scorer.py       # [Phase 4] U(t)重大度スコア・編集距離・進行度テスト
│   ├── test_triangular_aligner.py        # [Phase 4] 三角論理突合・実証欠落・過大主張・論点乖離テスト
│   ├── test_scope_calibrator.py          # [Phase 4] Scope Calibrationパッチ抽出・適用テスト
│   ├── test_orchestrator_state_machine.py # [Phase 4] 収束ステートマシン・AC介入・最良ドラフトテスト
│   ├── test_agent_rbac.py         # [Phase 5] RBAC権限分離・src保護・サブエージェントスペックテスト
│   └── test_multi_agent_loop.py   # [Phase 5] マルチエージェント自律改善ループ・収束テスト
│
├── docs/                          # ドキュメント体系ポータル
│   ├── README.md                  # ドキュメント全体目次
│   ├── architecture.md            # システム全体設計書 (4層モデル・データフロー)
│   ├── governance.md              # 運用ガバナンス・3層記録プロトコル・6P管理基準
│   ├── roadmap.md                 # 段階的開発ロードマップ (Phase 1〜6)
│   ├── adr/                       # 意思決定記録 (ADR-0001 〜 ADR-0011)
│   └── reports/                   # 先行研究・自律執筆アーキテクチャ調査レポート
│
├── dist/                          # [gitignored] ビルド成果物出力先 (.docx, .pdf)
├── CHANGELOG.md                   # 変更履歴 (Keep a Changelog 形式)
├── .gitignore                     # Git 除外設定
└── README.md                      # プロジェクト概要・環境構築手順
```

#### 4層アーキテクチャとディレクトリの対応関係

| アーキテクチャ階層 | 主なディレクトリ | 役割と責務 |
| :--- | :--- | :--- |
| **Layer 1: 状態管理・オーケストレーション** | `orchestrator/`, `context/` | 反復収束ループ制御 ($T_{\max}=3$)、重大度スコア $U(t)$ 判定、SSOTアンカー保持 |
| **Layer 2: 専門認知エージェント** | `agents/` | 4-Agent (Research, Writing, Review, Area Chair) のプロンプトおよびRBAC制約定義 |
| **IDE Layer & 共通執筆スキル** | `plugins/rcn-academic-suite/` | Antigravity IDE共通執筆スキル（学術文体Rule R1〜R3、Pandoc相互参照構文、タスク排他制御） |
| **Layer 3: ゲートウェイ & プロキシ** | `proxy/`, `compose.yaml` | Traefik v3 による L7 リバースプロキシ、単一ポート集約、SSE ストリーミング中継 |
| **Layer 4: 決定論的MCPツール群** | `docker/`, `services/mcp_hub/` | FastMCP サーバー (BibTeX突合、SQLite実測値参照、Pandocビルド、Git差分パッチ、不変コアアンカー自律生成) |
| **DataStore & Deliverables** | `src/`, `bib/`, `assets/`, `dist/` | 論文Markdown原稿、書誌情報、図表、組版設定、最終提出用Word/PDF成果物 |
| **Governance & Tooling** | `docs/`, `scripts/`, `.github/` | ADR・ロードマップ等の設計書、Python監査スクリプト、CI/CDワークフロー |

#### 2.3 ネットワーク分離トポロジー (Network Isolation Topology: Pattern A)

本システムでは、開発・実行環境におけるセキュリティ堅牢性と同一ホスト上の他プロジェクトとの干渉・ポート衝突を防止するため、グローバル共有ネットワーク（例: `gateway`）ではなく、**プロジェクト固有の完全分離ネットワーク（パターンA）** を採用しています。

```mermaid
flowchart TD
    subgraph Host ["ホスト環境 (Docker Host)"]
        DockerSock["/var/run/docker.sock<br/>(Docker Daemon API)"]
        Browser["ブラウザ / クライアント<br/>(http://app.localhost / traefik.app.localhost)"]
    end

    subgraph NetEdge ["プロジェクト専用 L7 エッジネットワーク (rcn-edge-net)"]
        Traefik["Traefik v3 (L7 リバースプロキシ)<br/>Ports: 80, 443<br/>BasicAuth 認証保護"]
        MCP_Container["[Phase 3] FastMCP サーバー群<br/>(mcp-hub: literature, sqlite, git, pandoc)"]
    end

    subgraph NetSocket ["内部閉鎖ネットワーク (socket-proxy-net / internal: true)"]
        SocketProxy["docker-socket-proxy (Tecnativa)<br/>・read-only docker.sock<br/>・POST=0 (書込遮断)<br/>・cap_drop: ALL"]
    end

    Browser -->|"HTTP (Port 80/443)"| Traefik
    Traefik <-->|"SSE / HTTP"| MCP_Container
    Traefik -->|"TCP:2375 (API読取専用)"| SocketProxy
    SocketProxy -->|"ro volume"| DockerSock
```

* **`rcn-edge-net` (プロジェクト専用 L7 エッジネットワーク)**:
  - Docker Compose 起動時に自動生成される専用ブリッジネットワーク。同一ホスト上の他プロジェクトや別コンテナからの水平移動（Lateral Movement）攻撃を防御。
  - Traefik および外部公開・ルーティング対象となるアプリケーションコンテナ（Phase 3 の FastMCP サーバー等）が接続。
* **`socket-proxy-net` (内部閉鎖ネットワーク / `internal: true`)**:
  - 外部ネットワークおよびインターネットから物理遮断された完全内部ネットワーク。
  - `tecnativa/docker-socket-proxy` と Traefik のみで共有。
  - Docker ソケット（`/var/run/docker.sock`）への書き込みAPI（コンテナ作成・削除等）を `POST=0` で遮断し、万一 Traefik が侵害された場合でもホスト権限昇格を防止。

---

## 3. 完成形アーキテクチャの4大コアサブシステム詳細

### 3.1 決定論的引用束縛サブシステム (Deterministic Citation Grounding)
* **目的**: 非実在文献の引用（引用ハルシネーション率40〜90%）をシステムレベルで完全根絶（0%）する。
* **主要メカニズム**:
  1. **LLMの直接BibTeX生成禁止**: LLMが記憶からBibTeXエントリを作成することを厳禁とし、`zotero-mcp` または `arXiv MCP` から取得した検証済みメタデータのみを登録。
  2. **LIBRARIAN型「改変なし文識別子抽出（Verbatim Sentence ID Extraction）」**:
     - 文献全文（PDF/テキスト）からLLMに自由要約をさせず、原文の完全一致パッセージ（Verbatim Excerpt）を選択させて一意の `evidence_id` を付与。
     - 書誌鍵 `citation_key` と `evidence_id` のペアを `evidence_pool.json` に固定。
  3. **4軸差分マトリクス（4-Axis Differentiation Matrix）**:
     - 第2章（関連研究）において、先行研究と本研究の差分を「①手法・機構」「②データセット・ドメイン」「③評価指標・規模」「④既存手法の制約・限界」の4軸で構造化対比。
  4. **ビルド前静的検査**: 本文中の `[@citation_key]` と `evidence_id` の対応が破綻しているドラフトは、Pandocコンパイル前に即座に棄却。

---

### 3.2 コンテキスト局所化 & 双方向トレーサビリティ (Context Isolation & Traceability)
* **目的**: APIトークン消費の90%削減と、注意機構分散による章間論理乖離（Context Drift）の完全抑止。
* **入力コンテキスト直和モデル**:
  - セクション $k$ 担当エージェントへの入力コンテキスト $C_k$ を、以下の厳密な直和に制限し、**常時約7,800トークン以下（定数オーダー $O(1)$）** に固定。
  $$C_k = I_{\text{system}}^{(k)} \oplus R_{\text{anchor}} \oplus S_{k-1} \oplus D_k \oplus E_k^{\text{local}} \oplus W_k^{(t)}$$
  - $I_{\text{system}}^{(k)}$: 当該章専用スキルプロンプト（Mode A / Mode B等：1,200 tok）
  - $R_{\text{anchor}}$: 不変コアアンカー（確定タイトル、アブストラクト、3大貢献 $C_1 \dots C_m$、記号表：1,000 tok）
  - $S_{k-1}$: 直前章の構造化圧縮要約（300 tok）
  - $D_k$: 対象章の現在ドラフトまたはアウトライン（2,500 tok）
  - $E_k^{\text{local}}$: 当該章に割り当てられた検証済スニペットまたはSQL集計結果（2,000 tok）
  - $W_k^{(t)}$: 査読エージェントが発行した当該章の弱点リスト（800 tok）
* **双方向トレーサビリティ（Triangular Traceability）**:
  - 第1章の主貢献項目（$C_1, C_2, C_3$）は、第3章の定式化数式・アルゴリズム、第5章の実験テーブル・SQLクエリ、第6章の結言と双方向ポインタで1対1結合され、Orchestratorが論理的一致を監視。

---

### 3.3 決定論的静的解析 & 学術リライトサブシステム (Deterministic Lint & Objective Style)
* **目的**: 日本語学術文体（である調、主観表現排除、サ変冗長排除）の維持をプロンプト任せにせず、冪等性のある静的解析と構造化置換で収束させる。
* **主要メカニズム**:
  1. **Textlint MCP の決定論的ゲート**:
     - `preset-ja-technical-writing`（一文95文字以内、読点最大3個）
     - `no-mix-dearu-desumasu`（厳格な常体統一）
     - `ja-no-weak-phrase`（「思われる」「〜かもしれない」等の推測排除）
     - `ja-no-redundant-expression`（「〜を行う」「〜することが可能」等の冗長排除）
  2. **決定論的検知とLLM定量的リライトのハイブリッド分離**:
     - *主観的推測表現*: textlintで検知後、実験根拠がある場合は「事実の断定（〜を示す）」、考察の場合は「根拠付き論理的推察（〜に起因すると推察される）」へ変換。
     - *感情的強調副詞（「劇的に」「明らかに」等）*: 正規表現で検知後、SQLiteから差分倍率・有意差（$p < 0.01$）を取得して定量的表現へ置換。
     - *サ変名詞構文*: `textlint --fix` により機械的に簡潔化（「最適化を行う」$\to$「最適化する」）。

---

### 3.4 査読合議 & 修正ループ収束制御サブシステム (Peer Review Consensus & Oscillation Control)
* **目的**: 執筆者と査読者の間での「修正ピンポン（Oscillation / 振動現象）」を数学的に防ぎ、有限ステップ（最大3反復）で高品質に収束させる。
* **3段階収束アルゴリズム**:
  1. **重大度重み付き残存欠陥スコア $U(t)$ の単調減少制約**:
     $$U(t) = 10.0 \times N_{\text{BLOCKER}}(t) + 3.0 \times N_{\text{MAJOR}}(t) + 0.5 \times N_{\text{MINOR}}(t)$$
     - 正常収束条件: $N_{\text{BLOCKER}} = 0 \land N_{\text{MAJOR}} = 0 \land U(t) \le 1.5$（軽微な指摘3点以下で即時採択）。
  2. **停滞および振動（先祖返り）の機械的検知**:
     - 編集距離 $\Delta_{\text{edit}} < 1.5\%$ なのにスコアが改善しない場合を「停滞」、2世代前のテキストへ戻る変更を「振動」と判定。
  3. **最大反復回数（$T_{\max} = 3$）と Area Chair（AC）強制裁定**:
     - $t = 3$ 到達時や振動検知時、Orchestrator（AC）が介入し、過去の候補から最小スコアのドラフト（$F_{\text{best}} = \arg\min U(j)$）を強制選択。
     - 実験数値が第1章の貢献にわずかに及ばない場合、第5章を捏造・改変させるのではなく、**不変コアアンカー側の第1章貢献・第6章結論の表現トーンを控えめに引き下げる（Scope Calibration）** パッチを発行して単一パスで収束。

---

## 4. エージェント別 最小権限アクセス制御 (RBAC Matrix)

各エージェントのコンテキスト消費抑制と、役割逸脱（Reviewerによる勝手な本文書き換え、Drafterによる未検証文献の直接検索など）を物理遮断するための権限マトリクスです。

| MCPサーバー / ツール群 | Lead Orchestrator | Survey Specialist | Section Drafter | Peer Reviewer & Style Guard | 遮断・権限分離の根拠 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Zotero MCP**<br>(`search`, `metadata`, `fulltext`) | 読取専用<br>(metadata) | **フルアクセス**<br>(検索・全文・登録) | 読取専用<br>(検証済スニペット) | 読取専用<br>(書誌突合) | Drafterによる未検証文献の直接混入を物理遮断するため。 |
| **arXiv / Semantic Scholar MCP**<br>(`search_arxiv`, `citation_traversal`) | ✕ (非公開) | **フルアクセス**<br>(外部探索・グラフ追跡) | ✕ (非公開) | ✕ (非公開) | 外部探索の窓口をSurvey Specialistに一元化しインジェクションを防御。 |
| **SQLite / Python MCP**<br>(`read_query`, `execute_stat`) | 読取専用<br>(サマリテーブル) | ✕ (非公開) | **フルアクセス**<br>(実測値クエリ・検定) | 読取専用<br>(数値裏付け監査) | 本文中の全数値とDB実測値の完全一致を担保するため。 |
| **Git / Filesystem MCP**<br>(`read_file`, `diff`, `commit`) | **フルアクセス**<br>(ブランチ管理・マージ) | `bib/`, `matrix` のみ書込可 | **担当章のみ書込可**<br>(src/0X_*.md) | 読取専用<br>(reviews/ のみ書込可) | レビュアーによる本文の無断改変や同時編集競合を防止するため。 |
| **Textlint MCP**<br>(`lint_file`, `fix_file`) | ✕ (非公開) | ✕ (非公開) | **フルアクセス**<br>(提出前自己解決) | **フルアクセス**<br>(文体減点監査) | 提出前に決定論的エラーをゼロに収束させるため。 |
| **Pandoc / LaTeX MCP**<br>(`convert`, `compile_and_check`) | **フルアクセス**<br>(全体組版・P数検査) | ✕ (非公開) | 担当章単体テストのみ | **フルアクセス**<br>(未解決引用[?]検査) | ページ数バジェット（4〜8P）と組版整合性を統括管理するため。 |

---

## 5. 現行実装パイプライン (Current Implementation: Phase 0/1)

完成形アーキテクチャの受入基盤として、現在リポジトリ上で実際に稼働している実装パイプライン（Phase 0完了・Phase 1執筆中）の仕様です。

```mermaid
flowchart TD
    subgraph HumanAgent ["執筆・編集レイヤー (Human & Agent Co-Pilot)"]
        HA_User["人間研究者 (Obsidian / VS Code)"]
        HA_Agent["AIエージェント (Antigravity)"]
        TB["排他制御カンバン (context/task_board.md)"]
        SSOT["単一真実源 (context/research_context.md)"]
        Skills[".antigravity/skills/* (文体・協調・組版規律)"]
    end

    subgraph SourceFiles ["原稿・素材レイヤー"]
        Src["src/*.md (本番章別原稿 00〜06)"]
        Bib["bib/references.bib (BibTeX)"]
        Assets["assets/*.png (図表画像)"]
    end

    subgraph ConfigTemplate ["設定・テンプレートレイヤー"]
        TargetCfg["config/target_conf.yaml (ページ制約・配分)"]
        CrossrefCfg["config/crossref_config.yaml (図表番号日本語化)"]
        RefDocx["templates/ipsj_sig.docx (Reference Docx)"]
        CSL["bib/ipsj.csl (引用スタイル)"]
    end

    subgraph BuildAuditEngine ["ビルド・監査エンジン"]
        ScriptAudit["PowerShell監査スクリプト (audit_paper.ps1)"]
        ScriptBuild["PowerShell / Bash ビルド (build.ps1 / build.sh)"]
        CI["GitHub Actions CI (Ubuntu 24.04 Runner)"]
        PandocCore["Pandoc 3.x Engine + pandoc-crossref + citeproc"]
    end

    subgraph OutputLayer ["成果物レイヤー"]
        WordDocx["dist/paper_draft.docx (提出用Word原稿)"]
        CI_Artifacts["GitHub Actions Artifacts (.docx)"]
    end

    %% リレーション
    HA_User <-->|"進捗更新・ロック取得"| TB
    HA_Agent <-->|"進捗更新・ロック取得"| TB
    SSOT -.->|"3大貢献・用語参照"| HA_Agent
    Skills -.->|"文体・規律順守"| HA_Agent
    HA_Agent -->|"章別執筆 (Inside-Out順序)"| Src
    HA_User -->|"校閲・修正"| Src

    Src --> ScriptAudit
    ScriptAudit -->|"文字数・未定義ラベル・常体警告"| HA_Agent

    Src --> ScriptBuild
    Bib --> ScriptBuild
    Assets --> ScriptBuild
    TargetCfg --> ScriptBuild
    CrossrefCfg --> ScriptBuild
    RefDocx --> ScriptBuild
    CSL --> ScriptBuild

    ScriptBuild --> PandocCore
    CI -->|"Pushトリガー"| PandocCore
    PandocCore --> WordDocx
    WordDocx --> CI_Artifacts
```

### 5.1 入力ファイルのマージ順序
`build.ps1` および GitHub Actions は、以下の順序で物理分割ファイルを結合して Pandoc に渡します：
1. `src/00_abstract.md`（YAMLメタデータ：タイトル、著者、所属、要旨、キーワード）
2. `src/01_introduction.md`
3. `src/02_related_work.md`
4. `src/03_proposed_method.md`
5. `src/04_implementation.md`
6. `src/05_evaluation.md`
7. `src/06_conclusion.md`

### 5.2 相互参照・文献管理仕様
* **図の定義**: `![図のキャプション](assets/filename.png){#fig:label}`
* **表の定義**: `Table: 表のキャプション {#tbl:label}`
* **数式の定義**: `$$ E = mc^2 $${#eq:label}`
* **本文中の参照**: `@fig:label`、`@tbl:label`、`@eq:label`
* **文献引用**: `[@citation_key]`（CSL `bib/ipsj.csl` により自動番号付け・文献一覧生成）

---

## 6. 完成形への段階的実装ロードマップ

本システムの完成形へ向けた実装・移行ロードマップです。詳細な仕様、タスク一覧、および Exit Criteria については **[roadmap.md](roadmap.md)** を参照してください。

```mermaid
flowchart LR
    P1["Phase 1<br/>決定論的検証基盤<br/>(完了)"] --> P2["Phase 2<br/>インフラ & コンテナ化<br/>(完了)"]
    P2 --> P3["Phase 3<br/>データ契約 & FastMCP<br/>(完了)"]
    P3 --> P4["Phase 4<br/>収束制御 & オーケストレーション<br/>(完了)"]
    P4 --> P5["Phase 5<br/>4-Agent & 自律ループ検証<br/>(完了)"]
    P5 -.-> P6["Phase 6〜<br/>本番論文執筆・投稿<br/>(次期)"]
```

| フェーズ | 主な構築対象と技術スタック | 達成すべき Exit Criteria | 関連ADR |
| :--- | :--- | :--- | :--- |
| **Phase 1**<br>(完了済) | ・章別Markdown分割管理<br>・Pandoc + pandoc-crossref + Word自動組版<br>・GitHub Actions CI (Ubuntu 24.04)<br>・監査スクリプト (`audit_paper.ps1`, `scripts/validate_mermaid.py`)<br>・アーキテクチャ設計・ADR-0001〜0010策定 | ・CLIおよびCI経由で学会準拠Word原稿が正常出力されること。<br>・文字数バジェットと未定義図表参照が機械検知できること。<br>・4層アーキテクチャおよびADRが受理・起票されていること。 | [ADR-0001](adr/0001-adopt-pandoc-word-pipeline.md)〜[0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 2**<br>(完了済) | ・Pandoc / Crossref / 日本語フォント Dockerfile<br>・Traefik による L7 リバースプロキシ Compose (rcn-edge-net)<br>・docker-socket-proxy によるデーモン保護<br>・クロスプラットフォームPython総合監査スクリプト (`scripts/audit_paper.py`) | ・Docker環境から学会準拠Word原稿が再現ビルドできること。<br>・未登録引用キーおよび禁則表現の静的ブロックが動作すること。<br>・rcn-edge-net 分離および socket-proxy 閉鎖環境が確立していること。 | [ADR-0003](adr/0003-pin-github-actions-ubuntu2404-runner.md)<br>[ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md) |
| **Phase 3**<br>(完了済) | ・不変コアアンカー (`anchor.json`) スキーマ化 (SSOT)<br>・FastMCPサーバー (Dockerコンテナ)<br>・BibTeX検索, SQLite実測値参照, Pandocビルドツール<br>・Aider型 SEARCH/REPLACE 差分パッチエンジン & Gitロールバック | ・`anchor.json` のスキーマ検証によるハルシネーション遮断。<br>・第5章数値とSQLite実測値の100%一致。<br>・差分パッチ適用失敗時の安全な自動ロールバック。 | [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md)<br>[ADR-0008](adr/0008-empirical-grounding-and-threats-to-validity.md)<br>[ADR-0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 4**<br>(完了済) | ・重大度スコア $U(t)$ 算出ロジック (BLOCKER/MAJOR/MINOR)<br>・三角論理突合プロトコル（第1章貢献 ↔ 第5章実測値 ↔ 第6章結言）<br>・最大3反復 ($T_{\max}=3$) オーケストレーターCLI (ステートマシン)<br>・Scope Calibration (貢献トーン引き下げ裁定) | ・意図的な矛盾や架空引用を含むテスト原稿が3反復以内に正常収束またはAC強制裁定で終了すること。<br>・先祖返り・編集停滞時のAC強制裁定が動作すること。 | [ADR-0009](adr/0009-severity-score-and-area-chair-calibration.md) |
| **Phase 5**<br>(完了済) | ・4-Agent (survey_specialist, section_drafter, peer_reviewer, area_chair) 専門プロンプト & 宣言的RBAC (`agents/rbac_matrix.yaml`)<br>・`RBACEnforcer` による最小権限アクセス制御および本番原稿 `src/` の完全保護<br>・Antigravity プラグイン (`plugins/rcn-academic-suite/`) & 専門スキル4種<br>・`AgentReviser` ブリッジおよび CLI (`--agent-mode`) 統合 | ・4エージェントのRBAC権限制御および `src/` 書き込み遮断がテストで検証されていること。<br>・Antigravityプラグインマニフェストおよび4スキルの配備が完了していること。<br>・サンプル原稿に対する自律リビジョンと収束ループ ($T \le 3$) が正常動作すること。 | [ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md)<br>[ADR-0006](adr/0006-academic-rewrite-rules-and-citation-verification.md) |
| **Phase 6〜**<br>(次期予定) | ・本番論文執筆（IPSJ DBS/IFAT合同研究会 6ページ厳格遵守）<br>・実データ実験・Inside-Out執筆・査読収束・投稿・発表準備 | ・Phase 5完了後に詳細マイルストーンを策定。 | [ADR-0002](adr/0002-inside-out-writing-and-task-lock.md)<br>[ADR-0004](adr/0004-ssot-context-and-terminology-governance.md) |

---

## 7. ドキュメントの保守方針と記録方式

本システムは、「決定論的基盤先行の原則」に基づき段階的に進化します。保守・記録は以下の方式に準拠します：

1. **アーキテクチャの変更**:
   - システム全体のデータフローやMCP構成の変更時は、本書 (`docs/architecture.md`) を更新します。
2. **重要な設計上の意思決定 (ADR)**:
   - 新規ツール（textlint, MCP等）の導入や収束ルールの改訂時は `docs/adr/` 配下に ADR を起票します。
3. **日常の運用と進捗管理**:
   - 日常の章別排他ロックは `context/task_board.md`、論文メタ情報の正本は `context/research_context.md`、変更履歴は `CHANGELOG.md` で管理します。
