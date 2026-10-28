# 研究論文執筆プロジェクト：reserach_course_navi

本リポジトリは，情報処理学会（IPSJ）DBS/IFAT合同研究会（最大6ページ，締切 2026年11月13日）への論文投稿を目的とし，Obsidian配下でマルチエージェント（Antigravity）と人間が協調して執筆・ビルドを行うための統合環境です．

---

## 1. プロジェクト基本要件

- **対象研究会：** 第184回 データベースシステム研究会（SIG-DBS） / 第165回 情報基礎とアクセス技術研究会（SIG-IFAT） 合同研究会
- **開催日：** 2026年12月18日(金) 〜 19日(土)
- **原稿締切：** **2026年11月13日(金) 23:59（厳守）**
- **ページ制限：** **6ページ以内（推奨 5.5ページ前後）**
- **成果物形式：** 情報処理学会公式LaTeX（`ipsj.cls` v4.1）準拠 2段組PDF（`dist/paper_draft.pdf`）および中間LaTeX（`dist/paper_draft.tex`）
- **執筆ソース形式：** Markdown（章別分割管理・Pandoc + Docker TeX Liveによる学会完全準拠組版）
- **リモートリポジトリ：** `https://github.com/cyanosome/reserch_course_navi`

---

## 2. ディレクトリ構成

```text
reserch_course_navi/
├── .gitignore                      # Git除外設定（dist/、キャッシュ等）
├── README.md                       # 本ドキュメント
├── CHANGELOG.md                    # 変更履歴・更新追跡ログ (Keep a Changelog)
├── compose.yaml                    # アプリケーション層 Compose (Pandoc & TeX Live組版環境)
├── pyproject.toml                  # Pythonツール・MCP・監査依存管理 (uv)
│
├── .antigravity/skills/            # [IDE層] Antigravity共通執筆・構文規律スキル
│   ├── academic-style.md           # 学術文体（Rule R1〜R3・常体・「提案手法」統一）
│   ├── pandoc-rules.md             # 相互参照記法（@fig, @tbl, @eq, [@cite]）
│   └── agent-coordination.md       # Task Board 排他制御・6Pバジェット・局所化
│
├── docker/                         # 各種バックエンドの Dockerfile 群
│   └── pandoc/                     # 学術組版コンテナ (Pandoc 3.x + crossref + TeX Live + 日本語フォント)
│
├── services/                       # FastMCP サーバー実装
│   └── mcp_hub/tools/              # 文献突合、実測値参照、Pandoc/LaTeXビルド、差分パッチ
│
├── context/                        # プロジェクト単一真実源 (SSOT)
│   ├── schema/                     # anchor.schema.json (SSOTデータ契約)
│   ├── anchor.json                 # 不変コア（タイトル/3大貢献/記号表）機械可読版
│   ├── research_context.md         # 単一真実源（研究概要・3大貢献・用語統一集）
│   └── task_board.md               # 執筆カンバン・章排他制御ボード
│
├── src/                            # 本番用：章別ソースMarkdown（全6章＋要旨）
│   ├── 00_abstract.md              # アブストラクト（目標0.5P）
│   ├── 01_introduction.md          # 第1章：はじめに（目標1.0P）
│   ├── 02_related_work.md          # 第2章：関連研究（目標0.8P）
│   ├── 03_proposed_method.md       # 第3章：提案手法（目標1.5P・コア）
│   ├── 04_implementation.md        # 第4章：実装（目標0.7P）
│   ├── 05_evaluation.md            # 第5章：実験と考察（目標1.5P）
│   └── 06_conclusion.md            # 第6章：おわりに（目標0.5P）
│
├── sample_src/                     # 検証用：学術要素完全網羅サンプル原稿（リファレンス）
│   └── 00_abstract.md 〜 08_appendix.md
│
├── assets/                         # 図表画像ディレクトリ
├── bib/                            # 書誌情報データベース・引用スタイル
├── config/                         # 組版・バジェット設定
├── templates/                      # 学会公式組版テンプレート
│   ├── ipsj/                       # 情報処理学会公式 LaTeX スタイルファイル群（ipsj.cls v4.1, ipsjcommon.sty等）
│   ├── ipsj_template.latex         # Pandoc用 学会準拠 LaTeX テンプレート
│   └── reference.docx              # 旧Word用リファレンステンプレート（互換用）
│
├── scripts/                        # 決定論的ツール・監査スクリプト群
│   ├── build_latex.py              # [推奨] LaTeX 統合ビルドツール (Markdown -> 中間.tex -> 公式準拠PDF)
│   ├── audit_budget.py             # 幾何学的行数バジェット監査 (ADR-0012 準拠の6P超過予測)
│   ├── audit_paper.py              # Python版総合監査 (文字数/学術文体/引用突合)
│   └── validate_mermaid.py         # Mermaid静的構文リンター
│
└── docs/                           # システム設計・運用ガバナンスドキュメント
    ├── README.md                   # ドキュメントポータル (全体マップ)
    ├── architecture.md             # システムアーキテクチャ・パイプライン詳細
    ├── roadmap.md                  # 研究開発ロードマップ・締切フェーズ計画
    ├── governance.md               # 3層記録方式・6Pバジェット監査基準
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

本プロジェクトでは，執筆体験に優れたMarkdownによる章別執筆を維持しつつ，Pandocと情報処理学会公式LaTeXテンプレート（`ipsj.cls` v4.1）を組み合わせて学会完全準拠の2段組PDF（`dist/paper_draft.pdf`）および中間LaTeX（`dist/paper_draft.tex`）を生成します．

### 方法A: Python 統合ビルドツール（推奨・Fail-Fast設計）

ホスト側のPandoc（Markdown $\to$ LaTeX変換）とDockerコンテナ内のTeX Live（LaTeX $\to$ PDF組版）をシームレスに自動連携します：

```bash
# 本番原稿 (src/) のビルド -> dist/paper_draft.tex および dist/paper_draft.pdf
uv run python scripts/build_latex.py --target paper

# サンプル原稿 (sample_src/) のビルド -> dist/sample_draft.tex および dist/sample_draft.pdf
uv run python scripts/build_latex.py --target sample
```

> [!NOTE]
> **Docker環境のFail-Fast通知について**
> 組版環境（TeX Live）はDockerコンテナを標準としています．Docker Desktopが起動していない場合でも，中間生成物であるLaTeXソース（`dist/paper_draft.tex`）は確実に生成・検証されます．その上で，独自PDFレンダラー等による冗長なフォールバックを行わず，Docker起動を促す明確なガイダンスメッセージを出力して安全に処理を停止（Fail-Fast）します．

### 方法B: Docker Compose 直接実行

Dockerコンテナ内ですべてのPandoc変換およびLaTeX組版を完結させる方法です：

```bash
# 初回イメージビルド
docker compose build pandoc

# 本番原稿 (src/) のビルド
docker compose run --rm pandoc build

# サンプル原稿 (sample_src/) のビルド
docker compose run --rm pandoc build-sample
```

---

## 5. ガバナンス・更新記録・バジェット監査

本システムでは、人間と複数エージェントが協調して原稿の品質を担保するため、[docs/governance.md](docs/governance.md) に基づく「3層記録方式」を運用しています。

### 5.1 幾何学的行数バジェット監査（ADR-0012準拠）

学会2段組組版における物理的制約（1段27字×48行×2段＝1ページ96行）に基づき、本文・見出し・図表（ダミー/画像高換算）・参考文献の物理行数を推計し、6ページ制限（許容上限576行）に対する超過や過不足を早期に警告します：

```bash
# 本番原稿 (src/) の幾何学バジェット・ページ数推計監査
uv run python scripts/audit_budget.py --target src

# サンプル原稿 (sample_src/) の幾何学バジェット監査
uv run python scripts/audit_budget.py --target sample
```

### 5.2 文字数・学術文体・相互参照の自動監査

各章の文字数進捗、未解決引用（`[?]`）、未定義参照、学術禁則表現（Rule R1〜R4、禁止呼称、敬体）の混入を以下のスクリプトで即座に総合診断できます：

```bash
# Python 総合監査（クロスプラットフォーム）
uv run python scripts/audit_paper.py

# JSON 出力（エージェント・ツール連携用）
uv run python scripts/audit_paper.py --json

# 単体テストの実行（全121件以上）
uv run pytest -v
```

### 5.3 ドキュメント体系とADR（意思決定記録）

- **全体アーキテクチャ**: [docs/architecture.md](docs/architecture.md)
- **締切ロードマップ**: [docs/roadmap.md](docs/roadmap.md)
- **運用ガバナンス規律**: [docs/governance.md](docs/governance.md)
- **ADR (設計意思決定記録)**: [docs/adr/README.md](docs/adr/README.md)
  - [ADR-0012: 論文執筆期間中における既存バジェット制約コードの保持とLaTeX幾何学文字数モデルの参考値採用](docs/adr/0012-preserve-budget-constraints-and-document-latex-geometry.md)
  - [ADR-0013: 情報処理学会(IPSJ) LaTeX自動組版パイプライン(LaTeX Migration Pipeline)の正式採用](docs/adr/0013-adopt-latex-migration-pipeline.md)
- **変更履歴**: [CHANGELOG.md](CHANGELOG.md)

---
