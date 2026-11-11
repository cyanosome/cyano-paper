# cyano-paper (reserch_course_navi) 統合エージェント規約 (AGENTS.md)

本ドキュメントは、Antigravity IDE 上で動作するすべてのエージェント（親エージェントおよびサブエージェント群）が常時遵守すべき最高位のシステム規約（SSOT）です。

---

## 1. インフラ環境規約 (Docker Compose SSOT)

1. **MCP サーバーの稼働前提**:
   - 本システムの FastMCP ツール群（`anchor_tool`, `metrics_tool`, `patch_tool`, `pandoc_tool`, `bibtex_tool`）は、Docker Compose 経由（Traefik: `http://localhost/mcp`）で稼働します。
2. **Docker 未起動時の必須ガイダンス**:
   - Docker デーモンまたはコンテナが起動していない場合は、他のツール実行や推測による作業を行わず、ただちにユーザーへ以下のコマンド実行を案内して起動を促してください：
     ```bash
     # 1. ネットワークと Traefik ゲートウェイの起動
     docker compose -f proxy/compose.yaml up -d
     # 2. FastMCP Hub の起動
     docker compose up -d
     ```

---

## 2. 4-Agent 役割分担と協調プロトコル

本システムは 4 つの専門ロールが責務を分離して協調します：

| ロール名 | Antigravity 役割 | 権限範囲 | 主な責務 |
| :--- | :--- | :--- | :--- |
| **Lead Architect / Area Chair** | 親エージェント (オーケストレーター) | 統轄・裁定 | 論文骨子管理、収束ループ ($T_{\max}=3$) 統轄、異常検知時の Scope Calibration 強制裁定 |
| **Survey Specialist** | サブエージェント (`survey_specialist`) | 完全読取専用 | `bib/references.bib` のみを用いた決定論的引用、4軸差分マトリクス検証、架空引用ゼロ |
| **Technical Section Drafter** | サブエージェント (`section_drafter`) | `sample_src/` のみ | Mode A (数理形式化・開発変遷SSOT準拠) / Mode B (実測直結・考察4部構成) の執筆、Aider SEARCH/REPLACE 差分パッチ生成 |
| **Peer Reviewer & Style Guard** | サブエージェント (`peer_reviewer`) | 完全読取専用 | 三角論理突合（1章 ↔ 5章 ↔ 6章）、IPSJ/IEICE 4大基準採点、重大度付き弱点箇条書き出力 |

- **サブエージェントの召喚**: 親エージェントは各工程において `invoke_subagent` を用い、必要な専門サブエージェントにタスクを委譲して結果を回収してください。
- **実装変遷・開発履歴 SSOT 準拠**: Section Drafter (Mode A) は、第4章（システム実装）執筆時に `context/system_overview.md`（静的コード構造）だけでなく `context/implementation_history.md`（Git開発変遷）を参照し、コンポーネントが開発・拡張された論理的経緯を客観的事実に基づいて記述してください。

---

## 3. 日本語学術文体規約 (IPSJ / IEICE 基準)

1. **常体（「である調」）の絶対統一**:
   - 本文・図表キャプション・箇条書きは「である」「だ」「した」で統一（敬体「です」「ます」は BLOCKER 欠陥）。
2. **主観・自己呼称の排除 (Rule R1)**:
   - 「本システム」「自作ツール」「我々」「筆者ら」は禁止。「提案手法」「提案システム」「本研究」を用いる。
   - 「と思われる」「かもしれない」「と考える」などの主観推量を排除し、「〜と推察される」「〜を示す」と記述する。
3. **感情的強調副詞の定量数値化 (Rule R2)**:
   - 「劇的に」「圧倒的に」「驚異的な」「非常に」「明らかに」は禁止。実測倍率（「1.85倍」）や有意水準（「$p < 0.01$」）を明記する。
4. **冗長サ変名詞の簡潔化 (Rule R3)**:
   - 「〜を行うことが可能である」 $\to$ 「〜できる」

---

## 4. 執筆フェーズ制御 (Writing Phase: Ideation vs. Strict)

1. **`ideation` (アイデア発散フェーズ / デフォルト)**:
   - 文字数・ページ予算を超過しても **`INFO`（減点対象外）**。
   - 表現の切り詰めを行わず、主張の肉付け・数理形式化・論拠補強を最優先とする。
2. **`strict` (厳格文字数制限フェーズ)**:
   - 文字数超過は **`MAJOR` 欠陥** となり採択ゲートでブロックされる。
   - 提出直前の削ぎ落とし・要約を行い、規定フォーマット内に収める。
3. **フェーズ切り替え**:
   - MCP ツール `pandoc_set_writing_phase(phase="strict")` または `pandoc_get_writing_phase()` を使用する。

---

## 5. 原稿保護ガードレールと Git コミット方針

1. **本番原稿 `src/` および人間検証済み BibTeX の絶対保護**:
   - `src/` および `bib/verified_references.bib` へのファイル直接書き込み・パッチ適用は物理的に遮断されています（`ProtectedPathViolationError`）。
   - すべての自律執筆・実験・改稿は `sample_src/` に対して行います。
2. **Git コミット・プッシュ方針**:
   - **リモートへの `git push` は永久に禁止**（ユーザー自身が行います）。
   - コミットはテスト通過確認後、日本語の明確なコミットメッセージでローカルのみ行います。

---

## 6. 確定版アブストラクトのアンカー拘束と0章再執筆禁止 (Abstract SSOT)

1. **アブストラクトの完成版拘束**:
   - 第0章（`00_abstract.md`）の内容は `context`（`context/anchor.json` の `structured_abstract` および `context/research_context.md` の和文アブストラクト確定版）にて作成されたものが**完成版**であり、不変コアアンカー（SSOT）として指定されています。
2. **0章の書き直し・再執筆の禁止**:
   - AIエージェントが第0章をわざわざ書き直したり、再生成・リライトすることは禁止します。
3. **アブストラクトの方向性を前提とした本文執筆**:
   - 論文の本文（第1章「はじめに」から第6章「むすび」まで）は、この確定版アブストラクトが示す研究の方向性（「公開シラバスと履修系統図の知識グラフ構築」「LLM対話による履修探索システム試作」「グラフ構造が科目選択に与える影響のプロトタイプ試用・インタビュー調査」）を絶対的前提として記述・監査・収束してください。

---

## 7. 2層 BibTeX ガバナンスと Verified-Only Agent Mode

1. **文献ファイルの責務分離**:
   - **`bib/references.bib`**: 日常執筆・LLM 探索用の作業プール（`llm_assisted` モード時に参照）。
   - **`bib/verified_references.bib`**: 研究者（人間）が一次文献と引用文脈を直接確認・承認した真の文献 SSOT（AI 書き込み・昇格禁止）。
2. **引用検証モード (`citation_mode`)**:
   - **`llm_assisted`（デフォルト）**: 普段のドラフト執筆用。`bib/references.bib` からの引用と `candidates.bib` からの昇格を許可。
   - **`verified_only`（Verified-Only Agent Mode）**: 人間検証済みの `bib/verified_references.bib` のみを引用許可ソースとしてロック。未承認文献が本文に残存すると `BLOCKER` 欠陥となる。
   - モード確認・切替には MCP ツール `bibtex_get_citation_mode()` / `bibtex_set_citation_mode(mode="verified_only")`（Area Chair 専用）を使用する。
3. **引用文脈監査と人間承認フロー**:
   - MCP ツール `bibtex_generate_citation_report`（または `scripts/audit_citations_report.py`）で「各引用論文が本文のどこでどう引用されているか」のレポート（`reports/citation_audit_report.md`）を出力する。
   - 人間はレポートを精読し、CLI ツール `scripts/verify_citations.py --approve <key>`（または `--interactive`）を用いて `bib/verified_references.bib` へ承認昇格する。
