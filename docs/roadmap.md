# 研究・開発ロードマップ (cyano-paper: reserch_course_navi)

本書は、自律型マルチエージェント学術論文執筆基盤の構築、および情報処理学会（IPSJ）DBS/IFAT合同研究会（2026年11月13日原稿締切）に向けた開発フェーズ計画、マイルストーン、および Exit Criteria を定義するドキュメントです。

---

## 1. プロジェクト基本方針とタイムライン全体像

* **全体方針**: 
  - **決定論的基盤先行の原則**: LLM（エージェント）の導入に先立ち、Dockerコンテナ、Traefikリバースプロキシ、FastMCP、不変コアデータ契約（`anchor.json`）、差分パッチエンジン、決定論的監査スクリプト（Python）を確立します。
  - **4-Agent協調と多層防御**: Research / Writing / Review / Area Chair による最小権限アクセス制御（RBAC）と、重大度欠陥スコア $U(t) \le 1.5$、最大3反復（$T_{\max} = 3$）による強制収束制御を適用します。
  - **Inside-Out執筆と6ページ厳格遵守**: 提案手法・実装・評価実験から順に固め、最大6ページ（推奨5.5ページ前後 / 約10,000字）のページバジェット内に収めます。

### フェーズ別タイムライン (Timeline & Milestones)

```mermaid
flowchart LR
    P1["Phase 1<br/>決定論的検証基盤<br/>(完了)"] --> P2["Phase 2<br/>インフラ & コンテナ化<br/>(完了)"]
    P2 --> P3["Phase 3<br/>データ契約 & FastMCP<br/>(完了)"]
    P3 --> P4["Phase 4<br/>収束制御 & オーケストレーション<br/>(完了)"]
    P4 --> P5["Phase 5<br/>4-Agent & 自律ループ検証<br/>(完了)"]
    P5 --> P6["Phase 6<br/>論文骨格・全章ドラフト<br/>(進行中)"]
    P6 --> P7["Phase 7<br/>実験完了・最終収束<br/>(次期)"]
```

| フェーズ | 主な目標 | 主成果物 | ステータス | 関連ADR |
| :--- | :--- | :--- | :---: | :--- |
| **Phase 1** | 決定論的検証基盤・ドキュメント体系の確立（現行実装） | `build.ps1`, `audit_paper.ps1`, `templates/ipsj_sig.docx`, ADR-0001〜0010 | **完了 (Done)** | [ADR-0001](adr/0001-adopt-pandoc-word-pipeline.md)〜[0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 2** | インフラ層・ビルド基盤のコンテナ化 | `docker/pandoc/Dockerfile`, `compose.yaml`, `proxy/`, `scripts/audit_paper.py` | **完了 (Done)** | [ADR-0003](adr/0003-pin-github-actions-ubuntu2404-runner.md), [ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md) |
| **Phase 3** | データ契約とMCPツールの実装 | `schema/anchor.schema.json`, FastMCPサーバー (`mcp-hub`), 各種ツール群 | **完了 (Done)** | [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md), [ADR-0008](adr/0008-empirical-grounding-and-threats-to-validity.md), [ADR-0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 4** | 収束制御・オーケストレーション基盤 | 収束スコア $U(t)$ 計算器, 三角論理突合機, Scope Calibration, オーケストレーターCLI | **完了 (Done)** | [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md), [ADR-0009](adr/0009-severity-score-and-area-chair-calibration.md) |
| **Phase 5** | エージェント定義とAntigravity連携 | 4エージェント定義, 宣言的RBAC, Antigravityプラグイン (`rcn-academic-suite`), 自律改善ループ | **完了 (Done)** | [ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md), [ADR-0006](adr/0006-academic-rewrite-rules-and-citation-verification.md) |
| **Phase 6** | 実論文執筆（論文骨格・全章ドラフト完成） | `context/anchor.json`, `src/00〜06.md`（実験空枠骨格）, `dist/paper_draft.docx` | **進行中 (In Progress)** | [ADR-0002](adr/0002-inside-out-writing-and-task-lock.md), [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md), [ADR-0011](adr/0011-autonomous-anchor-generation-from-proposal.md) |
| **Phase 7** | システム・実験完了と最終収束・発表準備 | `data/experiments.db`（実測値注入）, 最終提出原稿, 発表スライド | **次期 (Next)** | [ADR-0008](adr/0008-empirical-grounding-and-threats-to-validity.md), [ADR-0009](adr/0009-severity-score-and-area-chair-calibration.md) |

---

## 2. 各フェーズの詳細仕様と実施項目

### Phase 1: 決定論的検証基盤・ドキュメント体系の確立（完了・現行実装）
- **目的**: Markdownから学会準拠Wordへの完全自動ビルドパイプライン、単一真実源（SSOT）、および自律執筆基盤の基本設計・ADRを確立する。
- **実施内容**:
  - [x] Pandoc + pandoc-crossref 変換パイプラインの構築 (`build.ps1`, `build.sh`)
  - [x] 情報処理学会Wordテンプレート（`sig-ms2023.dot`）からの Reference Docx (`templates/ipsj_sig.docx`) 抽出
  - [x] 日本語文献引用スタイル (`bib/ipsj.csl`) および相互参照設定 (`config/crossref_config.yaml`) の整備
  - [x] GitHub Actions CI によるUbuntu 24.04上での自動ビルド検証
  - [x] 学術要素（数式・表・疑似コード・図表）を含むサンプル原稿 (`sample_src/`) の検証通過
  - [x] 文字数・未定義ラベル検査スクリプト (`audit_paper.ps1`) の作成
  - [x] 自律論文執筆AI基盤の先行研究調査・差分分析レポート (`docs/reports/autonomous_writing_architecture_report.md`) の作成
  - [x] システムアーキテクチャ設計書 (`docs/architecture.md`) および ADR-0001〜ADR-0010 の策定
  - [x] Mermaid構文静的検証スクリプト (`scripts/validate_mermaid.py`) の配備
- **Exit Criteria (達成基準)**:
  - CLIおよびGitHub Actionsでエラーなく `dist/paper_draft.docx` および `sample_draft.docx` が生成されること。
  - ADR-0001〜0010が起票され、設計思想と権限分離（RBAC）が明文化されていること。

---

### Phase 2: インフラ層・ビルド基盤のコンテナ化（完了）
- **目的**: 実行環境差異（Windows/Linux、PowerShell文字エンコーディング等）を排除し、TraefikリバースプロキシおよびDockerコンテナによる再現可能なビルド・監査環境を構築する。
- **実施内容**:
  - [x] **Pandoc/Crossrefコンテナの作成**:
    - `pandoc` (3.1.11.1), `pandoc-crossref` (v0.3.17.1), 日本語フォント（IPAexフォント、Noto CJKフォント）を含むマルチステージ `Dockerfile`（実測SHA256ハッシュ検証、非root UID 1000 実行）の作成。
    - エントリポイントスクリプト (`docker/pandoc/entrypoint.sh`) による `build` / `build-sample` / 任意引数の決定論的ディスパッチ。
    - Windowsホストとの共有ボリュームマウント (`compose.yaml`) の設定。
  - [x] **Traefikプロキシ環境・ネットワーク分離の構築 (Pattern A)**:
    - プロジェクト専用ネットワーク `rcn-edge-net` による L7 エッジ分離（他プロジェクトとの干渉・水平移動攻撃の防御）。
    - `tecnativa/docker-socket-proxy` 導入と内部専用ネットワーク `socket-proxy-net` (`internal: true`) による Docker デーモン保護 (`POST=0`, 読取専用, `cap_drop: ALL`)。
    - Traefik v3 コンテナの最小権限ハードニング (`read_only: true`, `security_opt`, `cap_drop: ALL`, `tmpfs: /tmp`)。
    - Traefik ダッシュボードの BasicAuth 認証保護およびポート 8080 露出撤廃。
  - [x] **Python総合監査スクリプトの整備 (`scripts/audit_paper.py`)**:
    - `audit_paper.ps1` のロジックをクロスプラットフォーム（Python 3.11+, `uv`）に完全移植・拡張。
    - 本文内引用キー `[@citation_key]` と `bib/references.bib` の決定論的突合（ADR-0006）。
    - 相互参照ラベル（`@fig:`, `@tbl:`, `@eq:`）の未定義・重複検査。
    - 客観的学術表現リライト規則（Rule R1〜R4: 推量排除・感情的副詞数値化・サ変簡潔化・常体統一・禁止呼称検知）。
    - 妥当性への脅威（Threats to Validity / ADR-0008）の静的検出。
    - 重大度欠陥スコア $U(t)$ 算出（ADR-0009）および JSON 出力機能。
    - pytest による単体テスト群 (`tests/test_audit_paper.py` / 8件全パス) および GitHub Actions CI 連携 (`.github/workflows/audit-paper.yml`) の配備。
- **Exit Criteria (達成基準)**:
  - [x] `docker compose run --rm pandoc build` によりホスト環境非依存で学会準拠 `.docx` が生成されること。
  - [x] `uv run python scripts/audit_paper.py` が未登録引用キーおよび禁則表現を決定論的にブロックできること。
  - [x] Traefik + docker-socket-proxy + `rcn-edge-net` によるセキュアな L7 プロキシ環境が定義・検証されていること。

---

### Phase 3: データ契約とMCPツールの実装 (完了)
- **目的**: LLMのハルシネーションを構造的に排除するため、不変コアアンカー（SSOT）をスキーマ化し、各エージェントが必要な情報のみに最小権限でアクセスできる FastMCP ツール群を実装する。
- **実施内容**:
  - [x] **不変コアアンカー (`anchor.schema.json`) のスキーマ定義と実体化 (ADR-0007 / ADR-0011 / 完了)**:
    - JSON Schema (`context/schema/anchor.schema.json`) の策定（論文タイトル、5要素構造化要旨、3大貢献 C1〜C3、グローバル数式記号表、`additionalProperties: false` 厳格制約）。
    - 形式確認用正本サンプルデータ (`context/anchor.sample.json`) の配置と `context/research_context.md` の同期（本番 `src/` は同一処理待機として温存）。
    - 独立スキーマ・セマンティックバリデータ (`scripts/validate_anchor.py`) の配備。
    - 総合論文監査スクリプト (`scripts/audit_paper.py`) へのアンカー検証統合（`--anchor-file`、BLOCKER検知）。
    - 包括的単体テストスイート (`tests/test_anchor_schema.py` 7件全パス) の配備。
    - 企画書からの対話的アンカー自律生成プロトコルと将来のAgentツール化方針の策定（ADR-0011 起票）。
  - [x] **FastMCP サーバー基盤の構築とコンテナ化 (ADR-0005 / 完了)**:
    - `services/mcp_hub/` モジュール設計（`server.py`, `config.py`, `registry.py`, `tools/base.py` 抽象基底クラス）。
    - 組み込み `/health` エンドポイントによる死活監視・稼働ツール数モニタリング。
    - `docker/mcp-hub/Dockerfile`: セキュリティハードニング版コンテナ（非特権ユーザー UID 1000、`git`, `sqlite3`, `curl` 同梱、`python:3.12-slim`）。
    - `compose.yaml`: `mcp-hub` サービスの定義、`rcn-edge-net` ネットワーク連携、Traefik デュアルルーティング（パスベース `/mcp` + ホストベース `mcp.app.localhost`）、ヘルスチェック設定。
    - 単体テストスイート (`tests/test_mcp_hub_server.py` 4件全パス、全19件パス) の配備。
  - [x] **4大決定論的 FastMCP ツールの実装 (ADR-0006, ADR-0008, ADR-0010 / 完了)**:
    - **BibTeX/文献検索ツール (Literature MCP / ADR-0006)**: `services/mcp_hub/tools/bibtex_tool.py` によるキー検索・書誌詳細取得・本文内引用検証。
    - **SQLite実測値参照ツール (Metrics MCP / ADR-0008)**: `services/mcp_hub/tools/metrics_tool.py` による読取専用クエリ (`PRAGMA query_only = ON` + 破壊的SQLブロック)、実験サマリ取得、主張数値の裏付け自動検証 (`data/experiments.db`)。
    - **Pandocビルドツール (Build MCP / ADR-0001)**: `services/mcp_hub/tools/pandoc_tool.py` による中間章Wordビルド、文字数・図表要素に基づくページ数バジェット（4〜8P）高速推計。
    - **Aider互換 Git Patch適用ツール (Git/Patch MCP / ADR-0010)**:
      - `services/mcp_hub/tools/patch_tool.py` による `<<<<<<< SEARCH ... ======= ... >>>>>>> REPLACE` 形式のピンポイント差分プレビューおよび適用。
      - 一意マッチ検証（Unique Exact Match Rule）、自動コミット、構文破壊・誤パッチ検知時の `git revert HEAD --no-edit` 自動ロールバック。
    - 単体テストスイート (`tests/test_bibtex_tool.py`, `tests/test_metrics_tool.py`, `tests/test_pandoc_tool.py`, `tests/test_patch_tool.py`, `tests/test_mcp_tools_integration.py` 13件全パス、総合計32件全パス)。
  - [x] **Traefik 経由での MCP Streamable HTTP (SSE) 疎通確認 (完了)**:
    - Dockerネットワーク `rcn-edge-net` 連携のもと、Traefik 経由での `http://localhost/mcp/health` および `http://localhost/mcp/sse` の正常応答とセッション初期化を確認。
- **Exit Criteria (達成基準)**:
  - [x] `anchor.sample.json` がスキーマ検証をパスし、不正な変更（追加キー・制約違反・記号重複）を機械的に拒絶できること。
  - [x] FastMCP サーバーコンテナ (`mcp-hub`) がビルド可能で、`/health` エンドポイントが正常動作すること。
  - [x] Aider型差分パッチエンジンが意図しない不一致を検知して安全にロールバックできること。
  - [x] Traefik経由で全MCPエンドポイントが正常応答すること。

---

### Phase 4: 収束制御・オーケストレーション基盤 (完了)
- **目的**: 執筆エージェントと査読エージェントの無限修正ループ（振動現象）を防止し、決定論的に最良のドラフトへ収束させるオーケストレーション機構を実装する。
- **実施内容**:
  - [x] **重大度欠陥スコア $U(t)$ 算出ロジックの実装 (ADR-0009 / `orchestrator/scorer.py`)**:
    - 査読指摘を重み付け分類（BLOCKER=10.0, MAJOR=3.0, MINOR=0.5）。
    - 正常採択判定（$N_{\text{BLOCKER}} = 0 \land N_{\text{MAJOR}} = 0 \land U(t) \le 1.5$）の自動計算。
    - `difflib.SequenceMatcher(autojunk=False)` による正規化編集非類似度計算および停滞・振動・スコア悪化の異常検知。
  - [x] **三角論理突合プロトコルの実装 (ADR-0007 / ADR-0008 / `orchestrator/triangular_aligner.py`)**:
    - 「第1章貢献 $C$ ↔ 第5章実測値 $E$ ↔ 第6章結言 $S$」の相互整合性自動検証。
    - `UNBACKED_CLAIM` (BLOCKER), `SCOPE_INFLATION` (BLOCKER), `CONCLUSION_DRIFT` (MAJOR) の検出と実験DB照合。
  - [x] **Area Chair Scope Calibration エンジンの実装 (ADR-0009 / `orchestrator/scope_calibrator.py`)**:
    - 主張が実験事実に先行する箇所に対する過大表現スパン重複回避型の Aider 互換 SEARCH/REPLACE パッチ自動生成・適用。
  - [x] **オーケストレーターCLI & 状態遷移ステートマシンの作成 (`orchestrator/state_machine.py`, `orchestrator/cli.py`)**:
    - 最大反復回数 $T_{\max} = 3$ の強制打ち切り制御。
    - 編集停滞（$\Delta_{\text{edit}} < 1.5\%$）、先祖返り（振動）、スコア悪化時の Area Chair 強制裁定（最良ドラフト $F_{\text{best}} = \arg\min U(j)$ 復元選択）。
    - 実行テレメトリログ（`dist/iteration_history.json`）の出力。
  - [x] **包括的 pytest 単体テストスイートの配備 (計30件新規追加、全62件パス)**:
    - `tests/test_orchestrator_scorer.py`, `tests/test_triangular_aligner.py`, `tests/test_scope_calibrator.py`, `tests/test_orchestrator_state_machine.py`。
- **Exit Criteria (達成基準)**:
  - [x] 意図的な不整合や禁則を含むモック原稿が、3反復以内に正常収束またはAC強制裁定で終了すること。
  - [x] 修正ループの全メトリクス（スコア推移、編集距離、コミット履歴）がログ出力されること。

---

### Phase 5: エージェント定義とAntigravity連携 (完了)
- **目的**: 4つの専門エージェントを定義し、最小権限アクセス制御（RBAC）を適用した上で、Antigravity環境から対話的およびバッチ実行可能な自律協調執筆環境を完成させる。
- **実施内容**:
  - [x] **4-Agent プロンプトおよび権限定義 (ADR-0005 / 完了)**:
    - **Survey & Citation Specialist** (`agents/prompts/survey_specialist.md`): 先行研究探索・4軸差分マトリクス抽出・BibTeX整理。本文直接編集不可。
    - **Section Drafter** (`agents/prompts/section_drafter.md`): `anchor.json` 拘束下の章別ドラフト作成。Mode A（数理/実装分離）および Mode B（実測DB直結・考察4部構成）。Aider差分形式のみ出力。
    - **Peer Reviewer & Style Guard** (`agents/prompts/peer_reviewer.md`): 三角論理突合（1章 ↔ 5章 ↔ 6章）、4大査読基準減点監査、DIAGPaper弱点重大度別指摘出力。本文編集不可。
    - **Lead Architect / Area Chair** (`agents/prompts/area_chair.md`): 収束制御、異常検知（停滞・振動・悪化）、Scope Calibration、採択最終判定。
  - [x] **最小権限アクセス制御（RBAC）エンジンの実装 (`agents/rbac_matrix.yaml`, `agents/rbac.py`)**:
    - 宣言的権限マトリクス `rbac_matrix.yaml` によるツール・パスのロール別アクセス制御。
    - `RBACEnforcer` による tools/call 事前検証。
    - 本番原稿 `src/` への書き込みを恒久的に遮断する `ProtectedPathViolationError` ガードレールの配備。
  - [x] **Antigravity プラグインおよび専門スキルの整備 (`plugins/rcn-academic-suite/`)**:
    - プラグインマニフェスト (`plugin.json`) および Traefik MCP 接続設定 (`mcp_config.json`) の配備。
    - 全エージェント共通執筆・協調ルール (`rules/AGENTS.md`) の策定。
    - 4大専門スキル (`academic-paper-survey`, `academic-paper-draft`, `academic-paper-review`, `academic-paper-orchestrate`) の配備。
    - Antigravity サブエージェント連携インターフェース (`agents/subagents.py`) の実装。
  - [x] **オーケストレーター自律エージェント結合 (`orchestrator/agent_runner.py`, `orchestrator/cli.py`)**:
    - `AgentReviser` による文体違反（禁止呼称・敬体・推量・副詞・サ変名詞）および Threats to Validity の自動パッチ適用。
    - `orchestrator/cli.py` への `--agent-mode` オプション統合。
  - [x] **包括的単体・結合テストスイートの配備 (計41件新規追加、全103件パス)**:
    - `tests/test_agent_rbac.py` (33件全パス): RBAC権限分離、ロール表記正規化、引数検証、`src/` 保護ガードレールの検証。
    - `tests/test_multi_agent_loop.py` (8件全パス): 意図的欠陥ドラフトに対する自律改善ループ、末尾空行耐性、重複行コンテキスト拡張、model_fn連携、スコア改善、テレメトリ出力の検証。
- **Exit Criteria (達成基準)**:
  - [x] 4エージェントが各々のRBAC権限を逸脱せず、本番原稿 `src/` への書き込みが物理遮断されること。
  - [x] Antigravity プラグインマニフェストおよび4スキルが整備され、サブエージェントスペックが取得可能なこと。
  - [x] サンプル原稿の自律改善ループが走り、客観的学術表現および引用検証を満たした状態でスコアが改善・収束すること。

---

### Phase 6: 実論文執筆（論文骨格・全章ドラフト完成 / 進行中）
- **目的**: 
  - 情報処理学会（IPSJ）DBS/IFAT合同研究会（2026年11月13日締切、最大6ページ厳守）の本番論文執筆。
  - システム実装・実験実施と並行して進めるため、**実験データは空枠（プレースホルダー）とするが、各章で記述する論理展開・構成・数理モデル・関連研究・考察フレームを完全に確定した論文骨格ドラフトを完成**させる。
- **実施内容（全8マイルストーン / 2-Step執筆体制）**:
  - [x] **Milestone 6.1: 不変コアアンカーの正式確定 (完了)**
    - `context/research_context.md` から `scripts/init_anchor.py` を用いて 2大貢献（C1: 履修系統図データに対するグラフ×ベクトルハイブリッド検索の技術的優位性の実証、C2: インタビュー調査に基づく履修探索支援システムの質的有効性の実証）および数式記号表（$C, E_{\text{pre}}, E_{\text{rel}}, q, \mathbf{v}$ 等）を定義した公式 `context/anchor.json` を生成・検証。
  - [x] **Milestone 6.2.1: 実装資産 (`course-navigator`) の透過マウントとインデックス整備 (完了)**
    - 隣接リポジトリ `C:\dev\course-navigator` を Windows ディレクトリジャンクション（`mklink /J`）により `external/course-navigator` として透過マウント（`.gitignore` 登録により Git 汚染完全防止）。
    - 主要構成（PostgreSQL DDL, Neo4j APOC, FastAPI ルーター, Ingestion, `compose.yaml`）を要約した `context/system_overview.md` を配備。
    - `RBACEnforcer` による `external/` 配下の完全 Read-Only 保護。
  - [x] **Milestone 6.2-A: コア章ドラフト Step 1（Agentブランチ参照：第3章提案手法 & 第4章 4.1/4.3システム統合） (完了)**
    - `external/course-navigator` の `agent` ブランチを起点とし、第3章（2層データモデル、2-Phaseハイブリッド探索、RRF統合、決定論的根拠生成・事後DB照合）および第4章 4.1節（全体構成）・4.3節（Google ADK 2層エラー隔離、MCP連携、出典検証UI）を先行執筆。4.2節はインターフェース枠組みを配置（Mode A / バジェット・文体・引用監査完全合格）。
  - [x] **Milestone 6.2 Intermission: 手動ブランチ切替 & 再インデックス（完了）**
    - ユーザーによる `C:\dev\course-navigator` での `ingestion` ブランチへの手動 Git チェックアウト、および `scripts/index_system_assets.py` による `context/system_overview.md`（Pydanticスキーマ、4様式PDFパーサー、Neo4j `UNWIND` クエリ）の再同期。
  - [x] **Milestone 6.2-B: コア章ドラフト Step 2（Ingestionブランチ参照：第4章 4.2データパイプライン & 第3章 3.1突合）（完了）**
    - `ingestion` ブランチの実装（駒澤大学シラバス6,803科目・履修系統図23 PDF取得、`pypdf` 座標ベース4様式パーサー、NFKC＋ローマ数字名寄せ、Neo4j 1,000件単位 `UNWIND` バッチ投入）に基づき第4章 4.2節を完筆（1,399字 / 適正範疇）。第3章 3.1節の数理データモデルとの属性整合性を突合・同期（3,187字 / 適正範疇、Mode A監査完全合格）。
  - [x] **Milestone 6.3: 実験空枠・考察ドラフト（第5章 評価実験）（完了）**
    - 4手法技術比較の空テーブル枠（`{#tbl:eval_tech}`、`[EXPERIMENT_DATA_PENDING]`）、質的インタビュー調査の4観点評価枠組み（`{#tbl:eval_interview}`、`[INTERVIEW_DATA_PENDING]`）、義務的考察4部構成（優位性・トレードオフ・限界・妥当性への脅威）の完筆（2,799字 / 適正範疇、Mode B監査完全合格）。
  - [ ] **Milestone 6.4: 関連研究ドラフト（第2章 関連研究）**
    - `bib/references.bib` の実在文献群に基づき、2.1 シラバス検索・RAG、2.2 カリキュラムトポロジー・前提関係学習、2.3 XAI意思決定支援の3節構成で4軸差分マトリクスを執筆（`survey_specialist`）。
  - [ ] **Milestone 6.5: 外殻章ドラフト（第1章 はじめに / 第6章 おわりに / アブストラクト）**
    - 学生の「防衛的選択（楽単選び）」の動機付けから三角論理突合（1章 ↔ 5章 ↔ 6章）を満たす導入・結論・確定アブストラクトの執筆。
  - [ ] **Milestone 6.6: 全体統合・初期品質監査（Phase 6 完了ゲート）**
    - 6ページ以内バジェット検査（`scripts/audit_paper.py`）、未解決参照ゼロ確認、Pandoc による `dist/paper_draft.docx` の初期ビルド検証。
- **Exit Criteria (達成基準)**:
  - 全章（00〜06）の文章・数理モデル・関連研究・考察が隙間なく完筆していること。
  - 第5章のデータ枠がプレースホルダーとして整然と配置されていること。
  - 6ページ制限を逸脱しない分量配分であること。
  - Word原稿のビルドがエラーなく成功すること。

---

### Phase 7: システム・実験完了と最終収束・発表準備（次期）
- **目的**:
  - `course-navigator` におけるシステム実装および評価実験の完了。
  - 実測値・インタビュー結果の論文空データ枠への注入と、自動収束ループ（`orchestrator`）による最終採択品質原稿の生成。
- **主な実施予定項目**:
  - [ ] PostgreSQL + `pgvector` および Neo4j 上での4手法比較ベンチマーク実行と `data/experiments.db` への確定値登録
  - [ ] プロトタイプを用いた学生インタビュー調査の実施と定性評価データの抽出
  - [ ] `orchestrator`（Area Chair / Peer Reviewer / Agent Reviser）による自律改善ループの実行と三角論理突合・Scope Calibration
  - [ ] 最終提出用 Word 原稿 (`dist/paper_draft.docx`) のビルドおよび学会提出（2026年11月13日締切）
  - [ ] 研究会発表スライド作成（`context/research_context.md` のスライド構成案に基づく）

---

## 3. 進捗・タスク管理方針

- **全体マイルストーン**: 本ドキュメント (`docs/roadmap.md`) にて各Phaseの進捗およびExit Criteriaの達成を確認します。
- **日常の変更履歴**: `CHANGELOG.md` の `[Unreleased]` セクションおよび Git Conventional Commits にて記録します。
- **アーキテクチャの変更**: 新規ツールの追加や方針転換が生じた際は `docs/adr/` に ADR を起票します。
