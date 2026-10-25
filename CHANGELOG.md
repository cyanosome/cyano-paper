# Changelog

All notable changes to the `cyano-paper: reserch_course_navi` project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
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
