<!-- GEMINI.md: Antigravity IDE ルールエントリーポイント -->
<!-- 詳細な全エージェント協調規約は AGENTS.md を参照 -->

# cyano-paper (reserch_course_navi) 統合ルール

本ワークスペースにおける開発・執筆セッションでは、以下のルールを常時適用します：

1. **インフラ必須 (Docker Compose SSOT)**:
   - MCP ツール群は Docker Compose (`proxy/compose.yaml` + `compose.yaml`) の Traefik (`http://localhost/mcp`) 経由で稼働します。
   - Docker 未起動時は `docker compose -f proxy/compose.yaml up -d && docker compose up -d` の起動を最優先で案内してください。

2. **4-Agent 協調アーキテクチャ**:
   - 親エージェントは **Area Chair**（全体統轄・収束判定）。
   - 各工程で `invoke_subagent` により **Survey Specialist**, **Section Drafter**, **Peer Reviewer** を起動・協調させてください。

3. **日本語学術文体 & 原稿保護**:
   - 常体（である調）厳守、主観推量・感情副詞の排除。
   - 本番原稿 `src/` の編集は永久禁止（`sample_src/` のみを編集）。

4. **執筆フェーズ制御**:
   - デフォルトは `ideation`（文字数超過は減点なし）。提出前は `strict`（文字数超過は MAJOR 欠陥）。

5. **確定版アブストラクトのアンカー拘束**:
   - `context/anchor.json` および `context/research_context.md` のアブストラクトが完成版（SSOT）。
   - 第0章の再執筆・リライトは不要（禁止）。全エージェントはこのアブストラクトの方向性を前提として第1〜6章を執筆・監査する。

6. **Git コミット方針**:
   - リモートへの push は禁止（ユーザー専管）。テスト完了後にローカルコミットのみ実施。

詳細規約は [AGENTS.md](file:///c:/dev/reserch_course_navi/AGENTS.md) を参照してください。
