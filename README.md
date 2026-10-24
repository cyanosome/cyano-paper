# 研究論文執筆プロジェクト：reserach_course_navi

本リポジトリは，情報処理学会（IPSJ）DBS/IFAT合同研究会（最大6ページ，締切 2026年11月13日）への論文投稿を目的とし，Obsidian配下でマルチエージェント（Antigravity）と人間が協調して執筆・ビルドを行うための統合環境です．

---

## 1. プロジェクト基本要件

- **対象研究会：** 第184回 データベースシステム研究会（SIG-DBS） / 第165回 情報基礎とアクセス技術研究会（SIG-IFAT） 合同研究会
- **開催日：** 2026年12月18日(金) 〜 19日(土)
- **原稿締切：** **2026年11月13日(金) 23:59（厳守）**
- **ページ制限：** **6ページ以内（推奨 5.5ページ前後）**
- **成果物形式：** 学会指定Word（`.docx`）形式（Pandoc自動生成）
- **リモートリポジトリ：** `https://github.com/cyanosome/reserch_course_navi`

---

## 2. ディレクトリ構成

```text
reserch_course_navi/
├── .gitignore                      # Git除外設定（dist/、キャッシュ等）
├── README.md                       # 本ドキュメント
├── CHANGELOG.md                    # 変更履歴・更新追跡ログ (Keep a Changelog)
├── compose.yaml                    # [Phase 2/3] アプリケーション層 Compose (Pandoc & MCP Hub)
├── pyproject.toml                  # [Phase 2] Pythonツール・MCP・監査依存管理 (uv)
│
├── .github/workflows/
│   ├── build-paper.yml             # GitHub Actions CI（プッシュ時にWord自動生成）
│   └── audit-paper.yml             # 静的品質・引用検査CI
│
├── .antigravity/skills/            # [IDE層] Antigravity共通執筆・構文規律スキル
│   ├── academic-style.md           # 学術文体（Rule R1〜R3・常体・「提案手法」統一）
│   ├── pandoc-rules.md             # 相互参照記法（@fig, @tbl, @eq, [@cite]）
│   └── agent-coordination.md       # Task Board 排他制御・6Pバジェット・局所化
│
├── proxy/                          # [Phase 2] Traefik L7 リバースプロキシ基盤
│   ├── compose.yaml                # Traefik本体のコンテナ定義 (network: rcn-edge-net, socket-proxy-net)
│   ├── traefik.yaml                # ルーティング・ログ・ダッシュボード設定
│   └── .env.sample                 # 環境変数サンプル
│
├── docker/                         # [Phase 2] 各種バックエンドの Dockerfile 群
│   ├── pandoc/                     # 学術組版コンテナ (Pandoc 3.x + crossref + 日本語フォント)
│   └── mcp-hub/                    # [Phase 3] FastMCP 統合実行コンテナ
│
├── services/                       # [Phase 3] FastMCP サーバー実装
│   └── mcp_hub/tools/              # 文献突合、実測値参照、Pandocビルド、差分パッチ
│
├── orchestrator/                   # [Phase 4] 収束制御・ステートマシンエンジン
├── agents/                         # [Phase 5] 4-Agent 定義と権限ポリシー (RBAC)
│
├── context/                        # プロジェクト単一真実源 (SSOT)
│   ├── schema/                     # [Phase 3] anchor.schema.json (SSOTデータ契約)
│   ├── anchor.json                 # [Phase 3] 不変コア（タイトル/3大貢献/記号表）機械可読版
│   ├── research_context.md         # 単一真実源（研究概要・3大貢献・用語統一集）
│   └── task_board.md               # 執筆カンバン・章排他制御ボード
│
├── src/                            # 本番用：章別ソースMarkdown（全6章＋要旨）
│   ├── 00_abstract.md              # アブストラクト（目標0.5P）
│   ├── 01_introduction.md          # 第1章：はじめに（目標1.0P）
│   ├── 02_related_work.md          # 第2章：関連研究（目標0.8P）
│   ├── 03_proposed_method.md       # 第3章：提案手法（目標1.5P・コア）
│   ├── 04_implementation.md        # 第4章：実装（目標0.7P）
│   ├── 05_evaluation.md            # 第5章：実験と考察（目標1.5P・ダミーデータ駆動）
│   └── 06_conclusion.md            # 第6章：おわりに（目標0.5P）
│
├── sample_src/                     # 検証用：学術要素完全網羅サンプル原稿（リファレンス）
│   └── 00_abstract.md 〜 08_appendix.md
│
├── assets/                         # 図表画像ディレクトリ
├── bib/                            # 書誌情報データベース・引用スタイル
├── config/                         # 組版・バジェット設定
├── templates/                      # 学会公式Wordテンプレート・Reference Docx
│
├── scripts/                        # 決定論的ツール・監査スクリプト群
│   ├── audit_paper.py              # [Phase 2] Python版総合監査 (文字数/学術文体/引用突合)
│   ├── validate_mermaid.py         # Mermaid静的構文リンター
│   └── legacy/                     # ホスト直接実行用レガシースクリプト
│       ├── build.ps1               # Windowsローカル用ビルド (本番原稿)
│       ├── build.sh                # Linux/CI用ビルド (本番原稿)
│       ├── build_sample.ps1        # Windowsローカル用ビルド (サンプル原稿)
│       ├── build_sample.sh         # Linux/CI用ビルド (サンプル原稿)
│       └── audit_paper.ps1         # 旧PowerShell版監査スクリプト
│
└── docs/                           # システム設計・運用ガバナンスドキュメント
    ├── README.md                   # ドキュメントポータル (全体マップ)
    ├── architecture.md             # システムアーキテクチャ・パイプライン詳細
    ├── roadmap.md                  # 研究開発ロードマップ・締切フェーズ計画
    ├── governance.md               # 3層記録方式・6Pバジェット監査基準
    ├── reports/                    # 先行研究・自律執筆アーキテクチャ調査レポート
    └── adr/                        # Architecture Decision Records (意思決定記録)
```

---

## 3. 執筆戦略とエージェント協調規律

### 3.1 Inside-Out執筆順序

1. **第3章（提案手法）＆ 第4章（実装）：** 最も具体物があるコアを固定し、開発スコープを画定。
2. **第5章（実験と考察）：** ダミー図表を先行配置し、検証できたこと／限界の境界線を確定。
3. **第2章（関連研究）：** 提案手法の差分に基づき、既存研究とのポジショニングを明確化。
4. **第1章（はじめに）：** 実証された貢献（3点）のみを宣言。
5. **第6章（おわりに）：** 1章の問いに答え、5章の限界を今後の課題へ昇華。
6. **要旨・推敲：** 全体の最終照合。

### 3.2 排他制御プロトコル

複数エージェントが作業する際は、`context/task_board.md` で対象章のステータスを `In Progress` に設定し、他エージェントとの重複編集を禁止します。

### 3.3 記法規律

- **図の参照：** `![説明](assets/fig.png){#fig:label}` $\to$ 本文中 `@fig:label`
- **表の参照：** `Table: 説明 {#tbl:label}` $\to$ 本文中 `@tbl:label`
- **式の参照：** `$$ 式 $${#eq:label}` $\to$ 本文中 `@eq:label`
- **文献引用：** `[@key]` または `[@key1; @key2]`

---

## 4. ビルド方法

### 方法A: Docker コンテナビルド（推奨・環境完全一致）

ホスト環境（PowerShell/Bash）の文字コードやバージョン差異に依存せず、CI環境（Ubuntu 24.04）と100%同一のバイナリ・フォント環境でWord原稿を決定論的に生成します：

```bash
# 初回イメージビルド
docker compose build pandoc

# 本番原稿 (src/) のビルド -> dist/paper_draft.docx
docker compose run --rm pandoc build

# サンプル原稿 (sample_src/) のビルド -> dist/sample_draft.docx
docker compose run --rm pandoc build-sample

# 任意の pandoc 引数のパススルー実行（例: バージョン確認）
docker compose run --rm pandoc --version
```

### 方法B: GitHub Actions CI（リモート自動ビルド）

本リポジトリに `git push` すると、GitHub Actions が自動起動して Ubuntu 上で Pandoc + pandoc-crossref を実行し、Word原稿を生成します。

- **成果物の取得方法：**
  1. GitHubリポジトリの **「Actions」** タブを開く。
  2. 実行されたワークフロー（`Build Paper Draft (.docx)`）をクリック。
  3. 最下部の **「Artifacts」** から `paper_drafts_docx` をダウンロード（Wordファイルが同梱されています）。

### 方法C: Windowsローカル直接実行（レガシー互換）

ホストマシンに Pandoc + pandoc-crossref が直接導入されている場合、スクリプトでビルド可能です：

```powershell
# サンプル原稿のビルド -> dist/sample_draft.docx
powershell -ExecutionPolicy Bypass -File .\scripts\legacy\build_sample.ps1

# 本番原稿のビルド -> dist/paper_draft.docx
powershell -ExecutionPolicy Bypass -File .\scripts\legacy\build.ps1
```

---

## 5. ガバナンス・更新記録・文字数監査

本システムでは、人間と複数エージェントが協調して原稿の品質を担保するため、[docs/governance.md](docs/governance.md) に基づく「3層記録方式」を運用しています。

### 5.1 文字数・バジェット・相互参照の自動監査

各章の文字数や6ページ制限に対する進捗、未解決引用（`[?]`）、未定義参照、学術禁則表現（Rule R1〜R4、禁止呼称、敬体）の混入を以下のスクリプトで即座に総合診断できます：

```bash
# Python 総合監査（推奨・クロスプラットフォーム）
uv run python scripts/audit_paper.py

# JSON 出力（CI・エージェント連携用）
uv run python scripts/audit_paper.py --json

# 単体テストの実行
uv run pytest -v

# Windows PowerShell レガシー実行
powershell -ExecutionPolicy Bypass -File .\scripts\legacy\audit_paper.ps1
```

### 5.2 ドキュメント体系とADR（意思決定記録）

- **全体アーキテクチャ**: [docs/architecture.md](docs/architecture.md)
- **締切ロードマップ**: [docs/roadmap.md](docs/roadmap.md)
- **運用ガバナンス規律**: [docs/governance.md](docs/governance.md)
- **ADR (設計意思決定記録)**: [docs/adr/README.md](docs/adr/README.md)
- **変更履歴**: [CHANGELOG.md](CHANGELOG.md)

---
