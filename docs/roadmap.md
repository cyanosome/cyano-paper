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
    P5 -.-> P6["Phase 6〜<br/>本番論文執筆・投稿<br/>(次期)"]
```

| フェーズ | 主な目標 | 主成果物 | ステータス | 関連ADR |
| :--- | :--- | :--- | :---: | :--- |
| **Phase 1** | 決定論的検証基盤・ドキュメント体系の確立（現行実装） | `build.ps1`, `audit_paper.ps1`, `templates/ipsj_sig.docx`, ADR-0001〜0010 | **完了 (Done)** | [ADR-0001](adr/0001-adopt-pandoc-word-pipeline.md)〜[0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 2** | インフラ層・ビルド基盤のコンテナ化 | `docker/pandoc/Dockerfile`, `compose.yaml`, `proxy/`, `scripts/audit_paper.py` | **完了 (Done)** | [ADR-0003](adr/0003-pin-github-actions-ubuntu2404-runner.md), [ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md) |
| **Phase 3** | データ契約とMCPツールの実装 | `schema/anchor.schema.json`, FastMCPサーバー (`mcp-hub`), 各種ツール群 | **完了 (Done)** | [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md), [ADR-0008](adr/0008-empirical-grounding-and-threats-to-validity.md), [ADR-0010](adr/0010-aider-search-replace-patching-and-git-rollback.md) |
| **Phase 4** | 収束制御・オーケストレーション基盤 | 収束スコア $U(t)$ 計算器, 三角論理突合機, Scope Calibration, オーケストレーターCLI | **完了 (Done)** | [ADR-0007](adr/0007-immutable-core-anchor-and-triangular-alignment.md), [ADR-0009](adr/0009-severity-score-and-area-chair-calibration.md) |
| **Phase 5** | エージェント定義とAntigravity連携 | 4エージェント定義, 宣言的RBAC, Antigravityプラグイン (`rcn-academic-suite`), 自律改善ループ | **完了 (Done)** | [ADR-0005](adr/0005-4-agent-architecture-and-mcp-infrastructure.md), [ADR-0006](adr/0006-academic-rewrite-rules-and-citation-verification.md) |
| **Phase 6〜** | 論文執筆・評価実験・組版収束・研究会発表 | `src/*.md`, `dist/paper_draft.docx`, 発表スライド | **次期 (Next)** | [ADR-0002](adr/0002-inside-out-writing-and-task-lock.md), [ADR-0004](adr/0004-ssot-context-and-terminology-governance.md) |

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

### Phase 6以降: 論文執筆・評価・投稿（詳細未決定）
- **概要**:
  - 情報処理学会（IPSJ）DBS/IFAT合同研究会（2026年11月13日締切、最大6ページ）に向けた本番原稿の執筆・実験・推敲・組版収束。
  - Phase 5 で完成した自律型マルチエージェント基盤を活用し、実データ・実実験に基づく章別Inside-Out執筆を実施します。
- **主な実施予定項目（詳細未決定）**:
  - [ ] コア章（第3章 提案手法、第4章 実装）の本番執筆と実測値連携
  - [ ] 評価章（第5章 実験と考察、妥当性への脅威）のデータ集計と図表作成
  - [ ] 導入（第1章）、関連研究（第2章）、結言（第6章）の三角論理突合
  - [ ] アブストラクト作成・6ページ厳格組版収束・最終提出
  - [ ] 研究会発表準備（スライド作成・発表練習）
- **備考**: 具体的なスケジュール、章別バジェット配分、タスク割り当ては Phase 5 完了後に策定します。

---

## 3. 進捗・タスク管理方針

- **全体マイルストーン**: 本ドキュメント (`docs/roadmap.md`) にて各Phaseの進捗およびExit Criteriaの達成を確認します。
- **日常の変更履歴**: `CHANGELOG.md` の `[Unreleased]` セクションおよび Git Conventional Commits にて記録します。
- **アーキテクチャの変更**: 新規ツールの追加や方針転換が生じた際は `docs/adr/` に ADR を起票します。
