# Changelog

All notable changes to the `cyano-paper: reserch_course_navi` project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- **Docs & Architecture**:
  - `docs/architecture.md`: システムアーキテクチャ概要、Pandoc組版パイプライン、コンポーネント図（Mermaid）を策定。
  - `docs/roadmap.md`: 2026年11月13日原稿締切に向けたフェーズ計画（Phase 0〜Phase 5）と章別タスクを策定。
  - `docs/governance.md`: 更新精度を高める「3層記録方式」、ページ数バジェット（最大6ページ）監視基準、更新時チェックリストを制定。
  - `docs/README.md`: ドキュメントポータルおよび執筆・改訂参照フローを整備。
  - `docs/adr/0001-adopt-pandoc-word-pipeline.md`: Pandocと学会公式Wordテンプレートによる自動組版の採用決定。
  - `docs/adr/0002-inside-out-writing-and-task-lock.md`: Inside-Out執筆順序とTask Board排他制御の採用決定。
  - `docs/adr/0003-pin-github-actions-ubuntu2404-runner.md`: GitHub Actions CI環境におけるUbuntu 24.04およびツールバージョン固定決定。
  - `docs/adr/0004-ssot-context-and-terminology-governance.md`: research_context.mdによる単一真実源管理と用語統制ルールの採用決定。
- **Tooling**:
  - `audit_paper.ps1`: 各章の文字数、行数、目標バジェット達成度、相互参照整合性をワンクリックで診断・記録する監査スクリプトを新規作成。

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
