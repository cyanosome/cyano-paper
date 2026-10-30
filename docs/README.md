# ドキュメントポータル (Documentation Index)

本ディレクトリは、論文自動作成・協調執筆システム（`cyano-paper` / `reserch_course_navi`）の設計書、開発ロードマップ、意思決定記録（ADR）、および運用ガバナンスルールを体系的に管理するポータルです。

---

## 1. ドキュメント体系一覧

| ドキュメント | 概要 | 主な対象読者 |
| :--- | :--- | :--- |
| **[user_guide.md](user_guide.md)** | **人間のための論文執筆・システム利用総合ガイド**<br>企画・アイディエーションからコア章執筆、実験考察、自律収束ループ、Wordビルドまでの時系列完全ワークフロー | 研究者・著者・人間の共同作業者 |
| **[test_prompts.md](test_prompts.md)** | **Antigravity 動作検証用テストプロンプト集**<br>4-Agent、FastMCPツール、不変アンカー、執筆フェーズ制御、原稿保護ガードレールの健全性を実地検証する対話型プロンプト集 | 研究者・テスト実行者 |
| **[architecture.md](architecture.md)** | **システムアーキテクチャ概要**<br>Pandocパイプライン、コンポーネント構成、データフロー、設定ファイル連携、Mermaid構成図 | 全体設計者・エージェント |
| **[roadmap.md](roadmap.md)** | **研究・開発ロードマップ**<br>決定論的基盤（Phase 1）からコンテナ化（Phase 2）、MCPツール（Phase 3）、収束制御（Phase 4）、4-Agent（Phase 5）、論文執筆（Phase 6〜）への移行計画 | 全体設計者・執筆者・進捗管理者 |
| **[governance.md](governance.md)** | **運用ガバナンスと記録プロトコル**<br>更新精度を高める「3層記録方式」、ページバジェット（6P）管理基準、更新時チェックリスト | 全員（執筆・改訂時必読） |
| **[reports/README.md](reports/README.md)** | **先行研究・システムアーキテクチャ調査レポート**<br>自律論文執筆AI（The AI Scientist, STORM, PaperQA2等）の比較・MCP統合設計書 | 上級アーキテクト・研究開発 |
| **[adr/README.md](adr/README.md)** | **Architecture Decision Records (ADR)**<br>設計上の重要決定事項（パイプライン選定、執筆順序、CI固定、SSOT管理など）の記録一覧 | アーキテクト・エージェント |

---

## 2. 執筆・改訂時の参照フロー

```mermaid
flowchart TD
    Start["原稿の執筆・システム更新を開始"] --> CheckRoadmap["1. roadmap.md で現在のフェーズ・期日を確認"]
    CheckRoadmap --> CheckGov["2. governance.md で記録プロトコルとバジェットを確認"]
    CheckGov --> LockTask["3. context/task_board.md で章をロック (In Progress)"]
    LockTask --> CheckSSOT["4. context/research_context.md (SSOT) の用語・方針を参照"]
    CheckSSOT --> Work["5. 原稿執筆 / スクリプト改訂"]
    Work --> Audit["6. audit_paper (Python/PS) で文字数・バジェットを監査"]
    Audit --> Checklist["7. governance.md のチェックリストで検証"]
    Checklist --> Commit["8. CHANGELOG.md 記録 & Git コミット (Conventional Commits)"]
    Commit --> BuildCI["9. GitHub Actions CI で Word 自動生成確認"]
```

---

## 3. 保守・改訂ルール

- **ドキュメントの鮮度維持**: システム構成や執筆フェーズが進んだ際は、関連するドキュメント（`architecture.md` や `roadmap.md`）を即座に更新してください。
- **アーキテクチャの意思決定**: 方針転換を行う際は、口頭やコミットコメントで済ませず、必ず `docs/adr/template.md` を用いて ADR を追加してください。
