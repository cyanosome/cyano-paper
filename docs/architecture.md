# システムアーキテクチャ概要 (cyano-paper: reserch_course_navi)

本書は、情報処理学会（IPSJ）DBS/IFAT合同研究会向け論文自動作成・協調執筆システム（コードネーム: `cyano-paper` / `reserch_course_navi`）の全体アーキテクチャ、コンポーネント構成、データパイプライン、および保守方針を定義するドキュメントです。

---

## 1. 背景と目的 (Background & Objective)

### 1.1 背景と課題
学術論文（特に情報処理学会の研究会原稿）の執筆においては、以下の課題が頻発します：
1. **フォーマット準拠と組版崩れ**: 学会指定のWordテンプレート（スタイル、余白、2段組）を直接手動編集すると、図表配置やスタイル指定のミスが発生しやすい。
2. **相互参照と文献管理の煩雑さ**: 図（`図1`）、表（`表1`）、数式（`式(1)`）、引用（`[1]`）の番号を手動更新すると、順序入替時に番号ズレや参照不整合が生じる。
3. **人間とAIエージェントの協調摩擦**: 複数エージェントや人間が同一原稿を同時編集すると競合破損（Race Condition）や文体揺れ・用語不一致が発生する。
4. **ページ制限（最大6ページ）の超過リスク**: 章ごとの分量配分を意識せずに執筆すると、最終段階で大幅な削減作業が必要になる。

### 1.2 本プロジェクトの目的とコアな主張
* **【目的】**: Obsidianをフロントエンド、GitHub/Pandocをバックエンドとし、人間とAIエージェントが協調して学術水準のWord原稿（最大6ページ厳守）を迅速・高精度に自動生成する執筆基盤を提供する。
* **【中心的な主張】**:
  - 原稿をプレーンMarkdownとして章ごとに分割管理し、ビルドパイプラインで統合・変換することで、バージョン管理性と組版品質を両立できる。
  - 単一真実源（SSOT）と排他制御カンバンを組み合わせることで、複数エージェントが自律的に整合性を保ちながら並行執筆できる。

### 1.3 コアアプローチ（3大要素）
1. **章分割Markdown & Pandoc自動組版**:
   - `src/` 配下の章別Markdownを連結し、`pandoc-crossref` と学会用スタイル（CSL, Reference Docx）を適用して完全準拠の `.docx` を一発生成。
2. **エージェント排他制御とInside-Out執筆**:
   - `context/task_board.md` によるファイル単位のロックプロトコル。
   - 提案手法・実装（コア）$\to$ 実験 $\to$ 関連研究 $\to$ 導入・結言 $\to$ 要旨の順で確定させる Inside-Out 執筆戦略。
3. **単一真実源（SSOT）と設定ファイルによるガバナンス**:
   - 研究の前提、3大貢献、用語集を `context/research_context.md` に一元化。
   - 学会制約（6P上限、各章バジェット）を `config/target_conf.yaml` で定義し、他学会（IEICE等）への切り替えも容易化。

---

## 2. システム全体構成図

システム全体のデータフローおよびコンポーネント連携は以下の通りです。

```mermaid
flowchart TD
    subgraph HumanAgent ["執筆・編集レイヤー (Human & Multi-Agent)"]
        HA_User["人間 (Obsidian / VSCode)"]
        HA_Agent["AIエージェント (Antigravity / Claude)"]
        TB["排他制御カンバン (context/task_board.md)"]
        SSOT["単一真実源 (context/research_context.md)"]
        Skills[".antigravity/skills (文体・記法規律)"]
    end

    subgraph SourceFiles ["原稿・素材レイヤー"]
        Src["src/*.md (本番章別原稿 00〜06)"]
        Sample["sample_src/*.md (学術記法リファレンス)"]
        Bib["bib/references.bib (BibTeX)"]
        Assets["assets/*.png (図表画像)"]
    end

    subgraph ConfigTemplate ["設定・テンプレートレイヤー"]
        TargetCfg["config/target_conf.yaml (ページ制約・学会設定)"]
        CrossrefCfg["config/crossref_config.yaml (図表番号日本語化)"]
        RefDocx["templates/ipsj_sig.docx (Reference Docx)"]
        CSL["bib/ipsj.csl (引用スタイル)"]
    end

    subgraph BuildEngine ["ビルド・組版エンジン"]
        ScriptLocal["PowerShell / Bash スクリプト (build.ps1 / build.sh)"]
        CI["GitHub Actions CI (Ubuntu 24.04 Runner)"]
        PandocCore["Pandoc 3.x Engine"]
        CrossrefFilter["pandoc-crossref フィルタ"]
        CiteFilter["pandoc --citeproc"]
    end

    subgraph OutputLayer ["成果物レイヤー"]
        WordDocx["dist/paper_draft.docx (提出用Word原稿)"]
        SampleDocx["dist/sample_draft.docx (検証用Word原稿)"]
        Artifacts["GitHub Actions Artifacts (.docx)"]
    end

    %% リレーション
    HA_User -->|排他ロック確認・更新| TB
    HA_Agent -->|排他ロック確認・更新| TB
    HA_User -->|原稿作成・編集| Src
    HA_Agent -->|原稿作成・編集| Src
    SSOT -.->|用語・貢献参照| HA_Agent
    Skills -.->|規律順守| HA_Agent

    Src --> ScriptLocal
    Sample --> ScriptLocal
    Bib --> ScriptLocal
    Assets --> ScriptLocal
    TargetCfg --> ScriptLocal
    CrossrefCfg --> ScriptLocal
    RefDocx --> ScriptLocal
    CSL --> ScriptLocal

    ScriptLocal --> PandocCore
    CI -->|Pushトリガー| PandocCore
    PandocCore --> CrossrefFilter
    CrossrefFilter --> CiteFilter
    CiteFilter --> WordDocx
    CiteFilter --> SampleDocx
    WordDocx --> Artifacts
```

---

## 3. コンポーネント構成と技術スタック

| レイヤー | 主要コンポーネント | 技術・仕様 | 役割・責務 |
| :--- | :--- | :--- | :--- |
| **執筆環境** | Obsidian / VS Code | Markdown, Frontmatter | 人間およびエージェントの作業フロントエンド |
| **エージェント統制** | `.antigravity/skills/` | Markdown ガイド | 文体統制（である調）、相互参照記法、エージェント協調規律の強制 |
| **コンテキスト管理** | `context/` | Markdown | `research_context.md` (SSOT) と `task_board.md` (排他制御カンバン) |
| **原稿ソース** | `src/` (全7ファイル) | GFM + LaTeX Math | 00_abstract 〜 06_conclusion までの章別原稿（合計約10,000字/5.5P） |
| **検証リファレンス**| `sample_src/` | GFM + Math + Code | 脚注、比較表、数式証明、疑似コード等を網羅した構文検証用原稿 |
| **ビルドエンジン** | Pandoc | v3.10+ (CI: 3.1.11.1) | Markdown $\to$ docx 変換エンジン本体 |
| **相互参照** | pandoc-crossref | v0.3.17+ | 図表・数式の自動採番（`@fig:`, `@tbl:`, `@eq:`）と日本語キャプション |
| **文献引用** | citeproc / CSL | CSL 1.0 (ipsj.csl) | BibTeX (`references.bib`) から学会指定形式の文献リスト自動生成 |
| **Wordスタイル** | Reference Docx | `templates/ipsj_sig.docx` | 情報処理学会公式テンプレート（`sig-ms2023.dot`）由来の段組み・フォント |
| **CI/CD 自動化** | GitHub Actions | `ubuntu-24.04`, Node 24 | リポジトリPush時のヘッドレスビルド・検証・成果物（Word）保管 |

---

## 4. データパイプライン詳細

### 4.1 入力ファイルのマージ順序
`build.ps1` および `build.sh` は、以下の順序でファイルを結合して Pandoc に渡します：
1. `src/00_abstract.md`（YAMLメタデータ：タイトル、著者、所属、要旨、キーワード）
2. `src/01_introduction.md`
3. `src/02_related_work.md`
4. `src/03_proposed_method.md`
5. `src/04_implementation.md`
6. `src/05_evaluation.md`
7. `src/06_conclusion.md`

### 4.2 Pandoc 変換コマンドライン仕様
```bash
pandoc \
  -s \
  --filter pandoc-crossref \
  --citeproc \
  --bibliography=bib/references.bib \
  --csl=bib/ipsj.csl \
  --reference-doc=templates/ipsj_sig.docx \
  -M "crossrefYaml=config/crossref_config.yaml" \
  -o dist/paper_draft.docx \
  src/00_abstract.md src/01_introduction.md ... src/06_conclusion.md
```

### 4.3 相互参照・文献管理仕様
* **図の定義**: `![図のキャプション](assets/filename.png){#fig:label}`
* **表の定義**: `Table: 表のキャプション {#tbl:label}`
* **数式の定義**: `$$ E = mc^2 $${#eq:label}`
* **本文中の参照**: `@fig:label`、`@tbl:label`、`@eq:label`
* **文献引用**: `[@vaswani2017attention]` または `[@citekey1; @citekey2]`
* `config/crossref_config.yaml` により、出力時は自動的に「図1」「表1」「式(1)」と展開されます。

---

## 5. ドキュメントの保守方針と記録方式

本システムは、人間とAIエージェントの反復作業によって進化します。記録の精度と更新頻度を維持するため、以下の方式で情報を管理します：

1. **アーキテクチャの変更**:
   - パイプラインやコンポーネントの追加・仕様変更時は本ドキュメント (`docs/architecture.md`) を更新します。
2. **開発フェーズ・実験計画**:
   - 締切までのマイルストーンや実験の進捗は `docs/roadmap.md` で追跡します。
3. **重要な設計上の意思決定 (ADR)**:
   - 技術選定や方針変更は `docs/adr/` 配下に Architecture Decision Record として起票します。
4. **運用ガバナンスと記録プロトコル**:
   - 日常の更新ルール、文字数・ページ数バジェットの記録、コミット規約は `docs/governance.md` に準拠します。
