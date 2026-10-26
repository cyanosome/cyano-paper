# Changelog

All notable changes to the `cyano-paper: reserch_course_navi` project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- **Human Researcher's User Guide (docs/user_guide.md)**:
  - `docs/user_guide.md`: 論文の企画・アイディエーションからコア章執筆、実験結果考察、外殻章執筆、自律収束ループ、Word組版ビルド、最終Gitコミットに至る全工程を時系列で網羅解説した人間のための利用ガイドドキュメント。Mermaidワークフロー図、CLI実行コマンド例、Antigravityスキル連携プロンプト、およびFAQを完備。
  - `docs/README.md`: ドキュメントポータル一覧に `user_guide.md` を追加。

- **Autonomous Anchor Generation Tools & ADR-0011 Acceptance**:
  - `services/mcp_hub/tools/anchor_tool.py`: 不変コアアンカー自律生成・検証・確定 FastMCP ツール `AnchorTool`。`anchor_validate_draft`, `anchor_generate_scaffold`, `anchor_extract_from_proposal`, `anchor_commit_immutable` をマウント。企画書からのメタデータ・5要素構造化要旨・貢献C1〜C3・記号表の自動抽出、連番・最小長・余剰プロパティの自動修復 (Auto-healing)、および `src/` 書き込みを絶対拒絶する事前検証付きアトミック確定保存を実装。
  - `services/mcp_hub/registry.py`: `ToolRegistry` に `AnchorTool` を登録し、計6ツールクラス（18個の公開MCPツール関数）へ拡張。
  - `scripts/init_anchor.py`: ターミナルから直接実行可能なスタンドアロン CLI ツール。企画書抽出（`--from-proposal`）、足場生成（`--scaffold`）、対話型Q&Aウィザード（`--interactive`）、即時検証（`--validate`）、安全プレビュー（`--dry-run`）を完備。
  - `plugins/rcn-academic-suite/skills/academic-paper-init-anchor/`: Antigravity 専用カスタムスキル。研究者とのチャット対話を通じて企画書を洗練し、`AnchorTool` と連携して不変コアアンカーを共創・確定するワークフローを定義。
  - `agents/rbac_matrix.yaml` & `agents/rbac.py`: `AnchorTool` ツール群の権限管理を統合。`area_chair` へのアンカー生成・確定権限付与、他ロールの読取専用制約、およびコミット操作における `src/` 絶対防護を強化。
  - `docs/adr/0011-autonomous-anchor-generation-from-proposal.md`: ステータスを `提案中 (Proposed)` から `承認済 (Accepted)` へ正式に更新。

- **4-Agent Role Definition, Declarative RBAC & Antigravity Integration (Phase 5)**:
  - `agents/rbac_matrix.yaml`: 4大専門ロール（`survey_specialist`, `section_drafter`, `peer_reviewer`, `area_chair`）のツール許可・拒絶リスト、書込可能パス、禁止パスを宣言的に定義する単一真実源（SSOT）設定ファイル（ADR-0005）。
  - `agents/rbac.py`: 最小権限アクセス制御エンジン `RBACEnforcer`。ツールエイリアス解決、ロール表記揺れ正規化（kebab/Title/snake）、パッチ引数検証、tools/call 要求の事前権限照合、および本番原稿ディレクトリ `src/` へのあらゆる書き込み試行を即時遮断する `ProtectedPathViolationError` ガードレール（トラバーサル・大文字小文字耐性）の配備。
  - `agents/prompts/`: 4大専門エージェントの公式システムプロンプト群（`survey_specialist.md`, `section_drafter.md`, `peer_reviewer.md`, `area_chair.md`）。LIBRARIAN型グラウンディングプロトコル、数理/実装分離（Mode A）、実測DB直結・考察4部構成（Mode B）、三角論理突合監査、DIAGPaper弱点重大度分類、Area Chair 裁定プロトコルを定義。
  - `plugins/rcn-academic-suite/`: Antigravity プラグインパッケージ。プラグインマニフェスト (`plugin.json`)、Traefik MCP 接続設定 (`mcp_config.json`)、全エージェント共通執筆・協調ルール (`rules/AGENTS.md`)、および4つの専門スキル（`academic-paper-survey`, `academic-paper-draft`, `academic-paper-review`, `academic-paper-orchestrate`）を配備。
  - `agents/subagents.py`: Antigravity サブエージェント連携インターフェース。4つのサブエージェントスペックの自動ロードと定義データ構造生成ヘルパーを実装。
  - `orchestrator/agent_runner.py`: 自律エージェントリビジョン実行モジュール `AgentReviser`。監査指摘事項に基づく文体違反（禁止呼称・敬体・推量・感情副詞・冗長サ変名詞）および Threats to Validity（ADR-0008）の Aider 互換 SEARCH/REPLACE 自動パッチ生成・適用。末尾空行耐性、重複行のコンテキスト動的拡張、行ズレ追跡、および `model_fn` 連携に対応。
  - `orchestrator/cli.py`: `--agent-mode` オプションを追加し、`AgentReviser` による自律改善ループの CLI 実行に対応（`auto_commit=False` によるメインリポジトリコミット抑止）。
  - `tests/test_agent_rbac.py` & `tests/test_multi_agent_loop.py`: RBAC権限分離、ロール正規化、パッチ引数検証、`src/` 恒久保護、およびモック原稿に対する $T_{\max} \le 3$ 自律収束ループ・model_fn の新規 pytest テスト計41件を追加配備（既存62件と合わせ全103件オールパス）。

- **Convergence Control & Orchestration Infrastructure (Phase 4)**:
  - `orchestrator/scorer.py`: `DefectScorer` による重大度欠陥スコア $U(t) = 10.0 \times N_{\text{BLOCKER}} + 3.0 \times N_{\text{MAJOR}} + 0.5 \times N_{\text{MINOR}}$（ADR-0009）および採択判定（$N_{\text{BLOCKER}}=0 \land N_{\text{MAJOR}}=0 \land U(t) \le 1.5$）の実装。大文字小文字・空白正規化、None入力安全化。`difflib.SequenceMatcher(autojunk=False)` による正規化編集非類似度計算、停滞（$\Delta_{\text{edit}} < 1.5\% \land U(t) > 1.5$）、先祖返り・振動（$\Delta(t, t-2) < \Delta(t, t-1) \times 0.3$）、スコア悪化（$U(t) \ge U(t-1)$）の決定論的異常検知。
  - `orchestrator/triangular_aligner.py`: ADR-0007 / ADR-0008 に準拠した三角論理突合機 `TriangularAligner`。第1章貢献宣言 $C$、第5章実証・SQLite実験DB $E$、第6章結言 $S$ の三者間突合による `UNBACKED_CLAIM` (BLOCKER)、`SCOPE_INFLATION` (BLOCKER)、`CONCLUSION_DRIFT` (MAJOR) の自動検知。タイトル分割正規表現の漢字切断バグ修正、SQLite実験DBの実測値メトリック存在照合（ADR-0008）、過大主張章別ターゲティング、および複数章欠陥の同時報告を強化。
  - `orchestrator/scope_calibrator.py`: Area Chair 裁定による主張トーン引下げエンジン `ScopeCalibrator`（ADR-0009）。インメモリ逐次シミュレートによるディスク適用時のSEARCHブロック100%完全一致保証、同一行内複数過大主張・重複フレーズの完全置換、UTF-8エンコーディング例外耐性を実装。
  - `orchestrator/state_machine.py`: 最大3反復（$T_{\max}=3$）の自律収束ステートマシン `ConvergenceOrchestrator`。最良候補ドラフト追跡（$F_{\text{best}} = \arg\min_j U(j)$）、上限到達・停滞・振動・悪化時の Area Chair 介入発火、`anchor.json` を含めた完全スナップショット復元（イテレーション中の余剰不正ファイルのクリーンアップ機構付き）、パッチ適用、およびテレメトリ（`dist/iteration_history.json`）の記録。
  - `orchestrator/cli.py`: オーケストレーターCLIエントリーポイント（`--target-dir`, `--anchor`, `--max-iter`, `--output-log`, `--db-path` オプション対応、存在しない対象ディレクトリの即時検証）。
  - `services/mcp_hub/tools/patch_tool.py`: `PatchTool` クラスに直接呼び出し可能なインスタンスメソッド（`apply_patch`, `preview_patch`, `rollback_last_patch`）および `auto_commit` 引数を配備し、メインリポジトリ保護ガード（ユーザー管理コミットの不可侵化）と Windows 環境における UTF-8 サブプロセスエンコーディングの堅牢化を実施。
  - `tests/test_orchestrator_scorer.py`, `tests/test_triangular_aligner.py`, `tests/test_scope_calibrator.py`, `tests/test_orchestrator_state_machine.py`: 4大テストスイート計30件の新規 pytest テストを追加配備（既存32件と合わせ全62件オールパス）。

- **4 Deterministic FastMCP Tools Implementation & SSE Gateway Verification (Phase 3.3 & Phase 3.4)**:
  - `services/mcp_hub/tools/bibtex_tool.py`: `BibTeXTool` による文献検索・書誌詳細取得・本文内引用突合バリデーション（ADR-0006）。`sample_src/bib/references.bib` に基づく決定論的検証を提供。
  - `services/mcp_hub/tools/metrics_tool.py`: `MetricsTool` による読取専用クエリ (`PRAGMA query_only = ON`、正規表現による破壊的SQLの二重遮断)、実験サマリ取得、主張数値の裏付け自動検証（ADR-0008）。`scripts/init_experiments_db.py` により初期化された SQLite 実験データベース (`data/experiments.db`) と接続。
  - `services/mcp_hub/tools/pandoc_tool.py`: `PandocTool` による中間ドラフト検査、文字数・図表要素に基づくページ数バジェット（4〜8P、6P上限）高速推計、Docker Compose 経由での Word ビルド実行（ADR-0001）。
  - `services/mcp_hub/tools/patch_tool.py`: `PatchTool` による Aider 互換 `<<<<<<< SEARCH ... ======= ... >>>>>>> REPLACE` 形式のピンポイント差分プレビュー、適用、および自動コミット（ADR-0010）。厳格な一意一致規則（Unique Exact Match Rule）、パッチ適用失敗・構文破壊検知時の `git revert HEAD --no-edit` 自動ロールバック、パス走査防御を実装。
  - `services/mcp_hub/registry.py`: `ToolRegistry` に上記4つの具象ツールクラスをマウントし、計5クラス（14個の公開MCPツール関数）を自動ロード。
  - `tests/test_bibtex_tool.py`, `tests/test_metrics_tool.py`, `tests/test_pandoc_tool.py`, `tests/test_patch_tool.py`, `tests/test_mcp_tools_integration.py`: 計13件の新規 pytest 単体テストスイートを追加（全32件オールパス）。
  - Traefik リバースプロキシとの連携検証: Dockerネットワーク `rcn-edge-net` 経由での `http://localhost/mcp/health`（HTTP 200 OK, 稼働ツール数 5）および `http://localhost/mcp/sse`（SSE ストリーム接続確立・セッションID発行）の完全疎通を確認。
- **FastMCP Server Infrastructure & Containerization (Phase 3.2)**:
  - `services/mcp_hub/server.py`: FastMCP (MCPServer 2.x) によるメインサーバーエントリーポイント。SSE / Streamable HTTP サーバー起動、死活監視用 `/health` エンドポイント、ライフサイクル管理を実装。
  - `services/mcp_hub/config.py`: Pydantic Settings による環境設定モジュール（`MCP_HOST`, `MCP_PORT`, `MCP_LOG_LEVEL`, `MCP_WORKSPACE_ROOT`, `MCP_TRANSPORT` 等の柔軟な環境変数オーバーライド）。
  - `services/mcp_hub/registry.py`: ツールのプラグインレジストリ（`ToolRegistry`）。組み込みシステム情報ツール `system_info` を搭載し、次フェーズでの具象ツール追加を疎結合化。
  - `services/mcp_hub/tools/base.py`: すべての決定論的ツールのインターフェース規約を定める抽象基底クラス `BaseTool` の定義。
  - `docker/mcp-hub/Dockerfile`: セキュリティハードニング版 Dockerfile（`python:3.12-slim`、非特権ユーザー `appuser:1000`、git/sqlite3/curl 同梱、コード内包と開発時ボリュームバインド双方のサポート）。
  - `docker/mcp-hub/requirements.txt`: コンテナ内用依存関係定義。
  - `compose.yaml`: `mcp-hub` サービスの定義、プロジェクト分離ネットワーク `rcn-edge-net` 連携、Traefik デュアルルーティング（パスベース `/mcp` + ホストベース `mcp.app.localhost`）、ヘルスチェック設定。
  - `tests/test_mcp_hub_server.py`: 設定ロード、レジストリ動的登録、サーバー初期化、`/health` エンドポイント応答の単体テスト群（4件全パス、累計19件全パス）。
- **SSOT Data Contract & Anchor Verification (Phase 3.1)**:
  - `context/schema/anchor.schema.json`: ADR-0007 / ADR-0011 に準拠した不変コアアンカーの厳格な JSON Schema Draft-07。論文メタデータ、5要素構造化アブストラクト（背景・課題・提案手法・主要結果・結言）、3大貢献 $C_1, C_2, C_3$、グローバル数式記号表を定義し、`additionalProperties: false` により未承認フィールドの混入を機械的にブロック。
  - `context/anchor.sample.json`: `sample_src/` の論文文脈を反映した形式確認用の正本サンプルデータ（タイトル、著者プレースホルダー、構造化要旨、3大貢献、数理モデル記号表）を配置。本番用 `src/` は同一処理待機として温存。
  - `scripts/validate_anchor.py`: 独立スキーマ・セマンティックバリデータ。JSON Schema Draft-07 適合性検証、貢献ID連番チェック（C1〜C4）、数式記号・LaTeXコマンドの重複定義検知を実行。
  - `scripts/audit_paper.py`: `--anchor-file` オプションを追加し、アンカーファイルの検証を総合論文監査パイプラインに統合。不整合検知時は重大度 `BLOCKER` として欠陥報告および終了コード 1 でブロック。
  - `tests/test_anchor_schema.py`: pytest 単体テストスイート（正当性検証、必須プロパティ欠損検知、追加プロパティ拒絶、貢献数境界値、貢献ID形式、数式記号重複、監査スクリプト統合テストの計7件）。
  - `docs/adr/0011-autonomous-anchor-generation-from-proposal.md`: 初期企画書・ドラフトからの対話的アンカー自律生成プロトコルと将来のAgentツール化（FastMCP化）方針を起票（Proposed）。
  - `.github/workflows/audit-paper.yml`: CIパイプラインにアンカー形式検証ステップ（`Validate Core Anchor Schema`）を追加。
- **Docs & Architecture**:
  - `docs/architecture.md`: システムアーキテクチャ概要、Pandoc組版パイプライン、コンポーネント図（Mermaid）、および完成形リポジトリ・ディレクトリ構成図（4層モデル対応）を策定。
  - `docs/roadmap.md`: 自律型学術論文執筆基盤への移行計画（Phase 1: 決定論的検証基盤、Phase 2: インフラ・コンテナ化、Phase 3: データ契約・FastMCP、Phase 4: 収束制御、Phase 5: 4-Agent連携、Phase 6〜: 本番論文執筆）を策定。
  - `docs/governance.md`: 更新精度を高める「3層記録方式」、ページ数バジェット（最大6ページ）監視基準、更新時チェックリストを制定。
  - `docs/README.md`: ドキュメントポータルおよび執筆・改訂参照フローを整備。
  - `docs/adr/0001-adopt-pandoc-word-pipeline.md`: Pandocと学会公式Wordテンプレートによる自動組版の採用決定。
  - `docs/adr/0002-inside-out-writing-and-task-lock.md`: Inside-Out執筆順序とTask Board排他制御の採用決定。
  - `docs/adr/0003-pin-github-actions-ubuntu2404-runner.md`: GitHub Actions CI環境におけるUbuntu 24.04およびツールバージョン固定決定。
  - `docs/adr/0004-ssot-context-and-terminology-governance.md`: research_context.mdによる単一真実源管理と用語統制ルールの採用決定。
  - `docs/adr/0005-4-agent-architecture-and-mcp-infrastructure.md`: 4-Agent役割分離構成およびTraefik/DockerによるMCPインフラ導入方針の採用決定。
  - `docs/adr/0006-academic-rewrite-rules-and-citation-verification.md`: 客観的学術表現リライト規則（Rule R1〜R3）の採用と引用キー実在性検査の決定。
  - `docs/adr/0007-immutable-core-anchor-and-triangular-alignment.md`: 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用決定。
  - `docs/adr/0008-empirical-grounding-and-threats-to-validity.md`: 実験数値捏造防止と「妥当性への脅威」必須配置の提案（Proposed）。
  - `docs/adr/0009-severity-score-and-area-chair-calibration.md`: 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定プロトコルの提案（Proposed）。
  - `docs/adr/0010-aider-search-replace-patching-and-git-rollback.md`: Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の提案（Proposed）。
- **Tooling & Auditing (Phase 2)**:
  - `scripts/audit_paper.py`: Python版学術論文総合監査スクリプト（文字数バジェット、未解決引用キー突合、未定義相互参照検査、学術文体Rule R1〜R4/禁止呼称/敬体検査、妥当性への脅威検査、重大度欠陥スコア $U(t)$ 算出、JSON出力対応）。
  - `pyproject.toml`: uv による Python ツール・依存関係・pytest 設定の管理。
  - `.github/workflows/audit-paper.yml`: GitHub Actions CI における論文品質・引用突合および単体テスト自動化ワークフロー。
  - `tests/test_audit_paper.py`: 未解決引用検知、禁則表現検知、相互参照検知、重大度スコア算出の pytest 単体テスト群。
  - `scripts/validate_mermaid.py`: Markdownドキュメント内のMermaid図を決定論的ルールで走査・検証するCLI静的リンターを配備。
  - `scripts/legacy/audit_paper.ps1`: 各章の文字数、行数、目標バジェット達成度、相互参照整合性をワンクリックで診断・記録する監査スクリプトを新規作成（scripts/legacy/ へ移行）。
- **Directory Structure & Placeholders**:
  - `docker/mcp-hub/`: コンテナDockerfile用ディレクトリ新設 (`.gitkeep`)。
  - `services/mcp_hub/tools/`: FastMCPツール実装用ディレクトリ新設 (`.gitkeep`)。
  - `orchestrator/`: 収束制御・ステートマシン実装用ディレクトリ新設 (`.gitkeep`)。
  - `agents/prompts/`: 4-Agentプロンプト・RBAC定義用ディレクトリ新設 (`.gitkeep`)。
  - `context/schema/`: SSOTデータ契約スキーマ用ディレクトリ新設 (`.gitkeep`)。
- **Build & Containerization (Phase 2)**:
  - `docker/pandoc/Dockerfile`: セキュリティハードニング版多段ビルド（Pandoc 3.1.11.1 + pandoc-crossref v0.3.17.1 + IPAex/Notoフォント、実測SHA256ハッシュ検証、非rootユーザー UID 1000 実行）。
  - `docker/pandoc/entrypoint.sh`: 本番原稿（`build`）、サンプル原稿（`build-sample`）、任意引数パススルーを切り替える決定論的エントリポイント。
  - `compose.yaml`: アプリケーション層 Compose 定義（Pandoc コンテナの単体・バッチ実行対応）。
- **Network Isolation & Security Hardening (Phase 2)**:
  - `proxy/compose.yaml`, `proxy/traefik.yaml`: プロジェクト専用ネットワーク `rcn-edge-net` の導入（Pattern A: プロジェクト単位の完全ネットワーク分離）。同一ホスト上の他コンテナからの水平移動（Lateral Movement）攻撃の抑止。
  - `proxy/compose.yaml`: `tecnativa/docker-socket-proxy` による Docker ソケット保護（read-only `/var/run/docker.sock` マウント、`POST=0` による書き込みAPI遮断、`cap_drop: ALL`）。
  - `proxy/compose.yaml`: 内部閉鎖ネットワーク `socket-proxy-net` (`internal: true`) によるソケットプロキシと Traefik 間の完全閉域通信。
  - `proxy/compose.yaml`: Traefik コンテナの最小権限ハードニング（`read_only: true`, `security_opt: no-new-privileges:true`, `cap_drop: ALL`, `cap_add: NET_BIND_SERVICE`, `tmpfs: /tmp`）。
  - `proxy/compose.yaml`, `proxy/.env.sample`: Traefik ダッシュボードの BasicAuth 認証保護（`${DASHBOARD_AUTH}`）およびホストルールルーティング（`Host('traefik.app.localhost')`）。未保護ポート 8080 のホスト露出を完全撤廃。
  - `docs/architecture.md`: ネットワーク分離トポロジー図（Pattern A: `rcn-edge-net` と `socket-proxy-net`）および説明の追記。
  - `docs/roadmap.md`, `docs/architecture.md`: Phase 2（インフラ層・ビルド基盤のコンテナ化）の完了および Exit Criteria 充足の反映。Phase 3（データ契約・FastMCP）へのステータス更新。

### Changed
- **Repository Organization**:
  - ルート直下のレガシービルドスクリプト（`build.ps1`, `build.sh`, `build_sample.ps1`, `build_sample.sh`）および監査スクリプト（`audit_paper.ps1`）を `scripts/legacy/` へ移動。スクリプト実行時のリポジトリルート自動解決処理を追加。
  - `.github/workflows/build-paper.yml`: ビルドスクリプトの移動に伴いCI実行コマンドを `scripts/legacy/` 参照へ更新。
  - `README.md`, `docs/governance.md`, `docs/README.md`: ディレクトリ構成図およびスクリプト実行パスを整合更新。
  - `docs/architecture.md`, `README.md`: 完成形ディレクトリ構成図にIDE層（`.antigravity/skills/`）を正式追記し、共通執筆規律スキルとしての責務を明文化。

---

## [0.1.0] - 2026-10-23

### Added
- **Paper Writing Baseline**:
  - `src/` 配下に章別原稿テンプレート（00_abstract 〜 06_conclusion）を配置。
  - `sample_src/` 配下に学術要素網羅サンプル原稿（数式・比較表・疑似コード・相互参照）を配置。
  - `context/research_context.md`: 研究概要、3大貢献、用語統一辞書の単一真実源（SSOT）を策定。
  - `context/task_board.md`: 執筆カンバンおよびエージェント排他制御ボードを設置。
- **Build Pipeline**:
  - `build.ps1`, `build.sh`: 本番原稿ビルドスクリプト。
  - `build_sample.ps1`, `build_sample.sh`: サンプル原稿ビルドスクリプト。
  - `templates/ipsj_sig.docx`: 情報処理学会公式Wordテンプレートから抽出したReference Docx。
  - `bib/ipsj.csl`, `bib/references.bib`: 学会用引用スタイルおよび文献データベース。
  - `config/crossref_config.yaml`: pandoc-crossrefの日本語相互参照設定。
  - `config/target_conf.yaml`: DBS/IFAT 6ページ制限ターゲット設定。
- **CI/CD**:
  - `.github/workflows/build-paper.yml`: Ubuntu 24.04上でPandoc 3.1.11.1 + pandoc-crossref v0.3.17.1 を用いてWord原稿（`.docx`）を自動生成しArtifactsとして出力するワークフローを導入。
