# 人間のための論文執筆・システム利用総合ガイド (Researcher's Guide)
## 〜初期構築からコンテキスト投入・AI仮執筆・人間による本番原稿化・検証ツール活用までの完全ワークフロー〜

本書は，研究者（人間）が本システム（`cyano-paper: reserch_course_navi`）を活用し，初期環境構築から論文全体の設計，AIによる仮執筆，人間による本番原稿への吟味・転記，そして決定論的ツール群による徹底的な品質検証・収束に至る全工程を円滑に遂行するための**実践的総合運用ガイド**である．

4つの専門AIエージェント，決定論的 FastMCP ツール群，不変コアアンカー（SSOT），および収束オーケストレーターと協調し，**「引用ハルシネーション0%」「実験数値捏造ゼロ」「章間論理乖離ゼロ」「最大6ページ厳格遵守」** を達成する手順と設計思想を解説する．

---

## 目次

1. [全体アーキテクチャと5段階コアワークフロー](#1-全体アーキテクチャと5段階コアワークフロー)
2. [Stage 1: 初期環境構築（Docker & FastMCP & Antigravity IDE 連携）](#stage-1-初期環境構築docker--fastmcp--antigravity-ide-連携)
3. [Stage 2: コンテキスト投入と不変コアアンカー（SSOT）策定](#stage-2-コンテキスト投入と不変コアアンカーssot策定)
4. [Stage 3: AIエージェント群による仮ドラフト執筆（sample_src/）](#stage-3-aiエージェント群による仮ドラフト執筆sample_src)
5. [Stage 4: 人間による吟味・採択と本番原稿執筆（src/ への Human-in-the-Loop 転記）](#stage-4-人間による吟味採択と本番原稿執筆src-への-human-in-the-loop-転記)
6. [Stage 5: 高度な検証・監査ツールのフル活用](#stage-5-高度な検証監査ツールのフル活用)
   - [5.1 新規性監査ツール（Novelty Radar & Triage）](#51-新規性監査ツールnovelty-radar--triage)
   - [5.2 2段階 BibTeX ガバナンス（Literature & BibTeX）](#52-2段階-bibtex-ガバナンスliterature--bibtex)
   - [5.3 数理・実験値整合性監査（Metrics & Anchor Validation）](#53-数理実験値整合性監査metrics--anchor-validation)
   - [5.4 三角論理突合と自律収束ループ（Peer Reviewer & Area Chair）](#54-三角論理突合と自律収束ループpeer-reviewer--area-chair)
   - [5.5 自動組版と幾何学的6Pバジェット監査](#55-自動組版と幾何学的6pバジェット監査)
7. [実践Tips集・トラブルシューティング FAQ](#7-実践tips集トラブルシューティング-faq)

---

## 1. 全体アーキテクチャと5段階コアワークフロー

本システムは，AIの創造性と探索速度を活かしつつ，学術的正確性と人間の最終責任を完全に両立させるため，以下の**5段階コアワークフロー**に厳格に基づいて運用される．

```mermaid
flowchart TD
    subgraph ST1 ["Stage 1: 初期構築 (Docker & FastMCP)"]
        S1_Docker["Traefik & FastMCP Hub 起動<br/>(docker compose up -d)"]
        S1_IDE["Antigravity IDE マウント<br/>(http://localhost/mcp)"]
    end

    subgraph ST2 ["Stage 2: コンテキスト投入 & Anchor策定"]
        S2_Ctx["研究構想・確定仕様投入<br/>(context/ 配下)"]
        S2_Anchor["不変コアアンカー確定 (anchor.json)<br/>＆ 要旨固定 (00_abstract.md)"]
    end

    subgraph ST3 ["Stage 3: sample_src/ へのAI仮執筆"]
        S3_InsideOut["Inside-Out順序執筆<br/>(3章・4章 コア $\to$ 5章 評価 $\to$ 外殻章)"]
        S3_Draft["sample_src/ に仮ドラフト生成<br/>(Mode A 数理 / Mode B 実測・4レジーム)"]
    end

    subgraph ST4 ["Stage 4: 人間による吟味・src/ 本番化"]
        S4_Review["人間 (研究者) による精読・評価<br/>(論旨・技術的深みのチェック)"]
        S4_Promote["気に入った段落・章を src/ へ転記<br/>(※ src/ はAI直接編集不可の保護パス)"]
        S4_Commit["著者によるローカル Git Commit<br/>(リモート push は人間専管)"]
    end

    subgraph ST5 ["Stage 5: 高度検証ツールのフル活用"]
        S5_Novelty["新規性・脅威度監査 (novelty_*)"]
        S5_Bib["2段階文献検証・引用突合 (literature_* / bibtex_*)"]
        S5_Tri["三角論理突合 (1章 ↔ 5章 ↔ 6章)"]
        S5_Audit["6P幾何学バジェット・LaTeX自動組版"]
    end

    S1_Docker --> S1_IDE --> S2_Ctx --> S2_Anchor
    S2_Anchor --> S3_InsideOut --> S3_Draft
    S3_Draft --> S4_Review --> S4_Promote --> S4_Commit
    S3_Draft -.-> S5_Novelty
    S3_Draft -.-> S5_Bib
    S4_Promote -.-> S5_Tri
    S4_Promote -.-> S5_Audit
```

---

## Stage 1: 初期環境構築（Docker & FastMCP & Antigravity IDE 連携）

本システムのツール群は，独立したコンテナインフラ（Docker Compose）上で常駐稼働し，Antigravity IDE と Streamable HTTP（SSE）通信でシームレスに結合する．

### 1. ネットワークおよび FastMCP Hub の起動
```bash
# 1. 外部ゲートウェイネットワークと Traefik リバースプロキシの起動
docker compose -f proxy/compose.yaml up -d

# 2. FastMCP Hub サーバー群の起動
docker compose up -d

# 3. インフラ稼働状態の自動検査（Fail-Fast 診断スクリプト）
uv run python scripts/check_infra.py
```

> **正常応答例:**
> ```text
> ========================================================================
>   cyano-paper: Docker Compose インフラ状態検査 (SSOT)
> ========================================================================
> [OK] Docker デーモン: 稼働中
>   - traefik コンテナステータス: running
>   - cyano_mcp_hub コンテナステータス: running
> [OK] FastMCP Hub (http://localhost/mcp/health): 正常応答 (HTTP 200 OK)
> ========================================================================
> ```

### 2. Antigravity IDE へのマウント
Antigravity IDE は起動時に `.agents/mcp_config.json` を参照し，Traefik ゲートウェイ（`http://localhost/mcp`）経由で以下の FastMCP ツール群を自動的にロードする：
- **`anchor_*`**: 不変コアアンカーの生成・構文検証・コミット
- **`literature_*`**: OpenAlex / Crossref / arXiv 横断探索・2段階 BibTeX ステージング
- **`bibtex_*`**: ローカル書誌突合・本文内未解決引用キー（`[?]`）検知
- **`metrics_*`**: 実験データベース（`data/experiments.db`）の読み取り・数値照合
- **`pandoc_*`**: LaTeX/PDF組版，ページ数バジェット計算，執筆フェーズ切替
- **`patch_*`**: Aider 形式 SEARCH/REPLACE 差分プレビューと安全なロールバック
- **`novelty_*`**: 潜在的競合論文の脅威度判定と Reading Triage Matrix 生成

> [!TIP]
> **Docker 未起動時の安全策（Fail-Fast）**
> Docker が停止している場合，FastMCP ツール群は推測や異常終了を起こさず，ただちに `docker compose -f proxy/compose.yaml up -d && docker compose up -d` の実行を案内して処理を一時停止する設計となっている．

---

## Stage 2: コンテキスト投入と不変コアアンカー（SSOT）策定

AIエージェントのハルシネーション（勝手な仕様捏造や過大主張）を根絶するため，論文全体の単一真実源（Single Source of Truth: SSOT）となる**「不変コアアンカー（`context/anchor.json`）」**を最初に策定する．

### 1. コンテキスト情報の投入
`context/` ディレクトリ配下に，研究構想，システム確定仕様，および開発背景を配置する：
- `context/research_context.md`: 研究構想，社会的課題，背景理論メモ，確定版アブストラクト
- `context/system_overview.md`: 実装コードベースの定量的確定事実（データ規模，スキーマ，API契約，計測値）
- `context/architecture.md`: システム全体構成，データフロー，計算量設計

### 2. アンカー自動作成ツールの実行
```bash
# 企画書から自動抽出してプレビュー (Dry-run)
uv run python scripts/init_anchor.py --from-proposal context/research_context.md --dry-run

# 企画書から抽出してファイルへ確定保存
uv run python scripts/init_anchor.py --from-proposal context/research_context.md --output context/anchor.json
```

### 3. 不変コアアンカーの確定（anchor.json）
`context/anchor.json` には以下の必須要素が厳格に記録される：
- **メタデータ**: 和文・英文タイトル，著者・所属，投稿先（IPSJ DBS/IFAT），最大ページ数（6P）
- **5要素構造化要旨**: 背景（Background），課題（Problem），提案手法（Proposed Approach），主要結果（Key Results），結言（Conclusion）
- **結果不変な貢献定義（C1, C2）**: 実験結果の数値に依存せず，アーキテクチャ設計や比較枠組みとして成立する主張
- **グローバル数式記号表（`global_notation_table`）**: $G, V, E, C, \mathbf{v}_q, S_{\text{rrf}}$ 等の型・定義・初出章の統一定義

### 4. 第0章 アブストラクトの完成版拘束ルール（Abstract SSOT）
`context/anchor.json` の `structured_abstract` および `context/research_context.md` の和文アブストラクト確定版は，すでに合意形成された**完成版**として位置付けられる．
- **0章再執筆の禁止**: AIエージェントが `00_abstract.md` を勝手にリライトしたり，再生成することは禁止される．
- **全章の方向性アンカー**: 第1章から第6章までのすべての原稿は，この確定版アブストラクトが示す研究の方向性を前提として執筆・監査される．

---

## Stage 3: AIエージェント群による仮ドラフト執筆（sample_src/）

確定したアンカーとコンテキストの拘束下で，4大専門エージェントを協調させ，検証用ディレクトリ `sample_src/` に仮ドラフトを執筆させる．

### 1. 4-Agent 協調体制と役割分担
- **Lead Architect / Area Chair（親エージェント）**: 全体統轄，章別タスク配分，収束判定，異常検知時の強制介入．
- **Section Drafter（執筆サブエージェント）**:
  - **Mode A（提案・実装）**: 数理モデル形式化，システム確定仕様の記述（第3章，第4章）．
  - **Mode B（実験・考察）**: 型付きプレースホルダ（`[SLOT:*]`）を用いた結果不変骨格，4レジーム事前コミット，両極性定性分析（第5章）．
- **Survey Specialist（文献調査サブエージェント）**: 実在検証済み文献の収集，2段階ステージング，4軸差分マトリクス構築（第2章）．
- **Peer Reviewer（査読サブエージェント）**: 三角論理突合（1章 ↔ 5章 ↔ 6章），IPSJ/IEICE 4大基準採点，重大度付き弱点箇条書き出力．

### 2. Inside-Out 執筆順序の実践
論理の破綻を防ぐため，内側のコア章から外殻章へと向かう順序で執筆する：
1. **第3章（提案手法）＆ 第4章（実装）**: 具体的な数理モデルと確定事実を固定．
2. **第5章（評価実験）**: 結果不変な `[SLOT:*]` 骨格と4レジーム分岐を先行配置．
3. **第2章（関連研究）**: 確定した提案手法の差分に基づき，4軸比較表で客観的境界を記述．
4. **第1章（はじめに）**: アンカーの C1/C2 と完全一致する主貢献を宣言．
5. **第6章（むすび）**: 1章の問いと5章の知見を総括し，今後の展望を述べる．

### 3. 執筆フェーズ制御（Writing Phase）
- **`ideation` フェーズ（デフォルト）**:
  - ドラフト初期〜中期．表現の切り詰めを行わず，数理形式化，論拠補強，詳細記述を最優先とする．
  - 文字数やページ予算を超過しても **`INFO`（減点対象外）**．
- **`strict` フェーズ**:
  - 提出直前の最終調整時．文字数・ページ数超過は **`MAJOR` 欠陥（採択ゲート阻止対象）** となる．
  - 切り替えコマンド: `pandoc_set_writing_phase(phase="strict")`

---

## Stage 4: 人間による吟味・採択と本番原稿執筆（src/ への Human-in-the-Loop 転記）

AIが生成した原稿を無批判に本番採用することは絶対にせず，研究者自身が批判的に査読し，優れた部分のみを本番原稿へ取り込む **Human-in-the-Loop 原則** を適用する．

### 1. 本番原稿 `src/` の物理保護ガードレール
本システムでは，AIエージェントによる `src/` 配下への直接ファイル書き込みやパッチ適用が物理的に遮断されている（書き込みを試みると `ProtectedPathViolationError` が発生）．すべての自律生成物は必ず `sample_src/` に出力される．

### 2. 人間による吟味と転記ワークフロー
1. **Diff の確認**: `sample_src/` の出力と既存原稿の差異を比較ツール（VS Code Diff 等）で確認する．
2. **論旨・技術的深みの精査**:
   - 提案手法の数理記述が正確か．
   - 先行研究との差別化が客観的かつフェアに記述されているか．
   - 実装のパラメータやデータ規模に齟齬がないか．
3. **`src/` への選択的転記**:
   - 気に入った段落，数式定義，比較表，考察ブロックを研究者自身の手で `src/` の対応ファイルへコピー＆ペーストし，必要に応じて微調整・推敲を加える．
4. **ローカル Git コミットの実行**:
   - エージェントによるリモート `git push` は永久に禁止されている．
   - テストおよび総合監査の合格を確認した後，研究者本人がローカルコミットを実行する：
     ```bash
     git add src/
     git commit -m "docs(paper): integrate refined proposed method and related work from sample_src"
     ```

---

## Stage 5: 高度な検証・監査ツールのフル活用

ドラフトの品質を最高水準に引き上げるため，新設された決定論的 MCP ツール群をフル活用する．

### 5.1 新規性監査ツール（Novelty Radar & Triage）
提案手法の新規性が既存研究に対して過大主張（Overclaiming）になっていないかを機械的に監査する．

- **`novelty_search_candidates(query=...)`**: arXiv / OpenAlex 等から近接先行研究を探索．
- **`novelty_assess_threats(candidates=...)`**: 提案手法のアンカー（C1/C2）と候補論文を比較し，脅威度スコア（0.0〜1.0）と新規性関係（`INCREMENTAL`, `COMBINATORIAL`, `DISTINCT_GAP`）を判定．
- **`novelty_generate_triage_report()`**: 人間が精読すべき先行研究チェックリスト（`reports/reading_triage_matrix.md`）を出力．

### 5.2 2段階 BibTeX ガバナンス（Literature & BibTeX）
架空の論文を引用するハルシネーションを 0% に抑え込むため，文献の探索から引用までを2段階のゲートで管理する．

```mermaid
sequenceDiagram
    autonumber
    participant Agent as Survey Specialist
    participant MCP as Literature MCP
    participant Cand as bib/candidates.bib (Stage 1)
    participant Ref as bib/references.bib (Stage 2)
    participant AC as Area Chair / 人間

    Agent->>MCP: literature_search_for_chapters(theme=...)
    MCP-->>Agent: 実在検証済み文献候補
    Agent->>MCP: literature_stage_candidate(identifier=...)
    MCP->>Cand: 候補としてステージング保存
    AC->>MCP: literature_list_candidates()
    Note over AC: 候補一覧の妥当性を確認
    AC->>MCP: literature_promote_candidates(citation_keys=[...])
    MCP->>Ref: 重複検査を経て正式追加
    Note over Agent: 本文で [@key] として引用可能
```

1. **Stage 1 (探索・ステージング)**:
   - `literature_search_for_chapters`: テーマ別（選択過負荷，探索摩擦，GraphRAG，RRF等）に外部APIとローカルキャッシュを横断検索．
   - `literature_resolve_bibtex`: DOI / arXiv ID から実在性を確認し，DOI Content Negotiation により正確な BibTeX を取得．
   - `literature_stage_candidate`: 検証済み文献を `bib/candidates.bib` にステージング（`references.bib` は直接変更しない）．
2. **Stage 2 (承認・昇格)**:
   - `literature_list_candidates`: ステージング一覧と重複状態を表示．
   - `literature_promote_candidates`: 採用文献のみを `bib/references.bib` へ正式昇格．
3. **整合性検証**:
   - `bibtex_validate_citations_in_text(text=...)`: 原稿内の全引用キーを抽出し，未解決キー `[?]` が 0 件であることを機械的に証明．

### 5.3 数理・実験値整合性監査（Metrics & Anchor Validation）
- **`metrics_query_readonly(query=...)`**: 実験データベース（`data/experiments.db`）から実測値を参照．
- **`metrics_verify_claim_value(claim_id=..., expected_value=...)`**: 本文中の主張値がデータベースの実測値と一致しているかを自動突合．
- **`anchor_validate_draft(draft_path=...)`**: 原稿内の数式記号が `context/anchor.json` のグローバル記号表と一致しているか，主貢献 C1/C2 が宣言通り記述されているかを検証．

### 5.4 三角論理突合と自律収束ループ（Peer Reviewer & Area Chair）
原稿全体を通じた論理の整合性を以下の三角関係で機械的に突合する：
$$\text{第1章 主貢献宣言 } C \iff \text{第5章 実証データ } E \iff \text{第6章 結言総括 } S$$

- **監査される欠陥種別**:
  - `UNBACKED_CLAIM` (BLOCKER): 第1章の主貢献に対応する実証データが第5章にない．
  - `SCOPE_INFLATION` (BLOCKER): 実験条件を超えた過大な主張（「完全に解決した」等）．
  - `CONCLUSION_DRIFT` (MAJOR): 第6章の総括が第1章の貢献と乖離している．
- **重大度欠陥スコア $U(t)$ 判定**:
  $$U(t) = 10.0 \times N_{\text{BLOCKER}}(t) + 3.0 \times N_{\text{MAJOR}}(t) + 0.5 \times N_{\text{MINOR}}(t)$$
  $N_{\text{BLOCKER}} = 0 \land N_{\text{MAJOR}} = 0 \land U(t) \le 1.5$ で採択合格．
- **Scope Calibration（強制裁定）**:
  自律ループ（$T_{\max}=3$）において改善の停滞・振動・悪化が検知された場合，Area Chair が介入し，過大主張表現を客観的事実の範囲へ引き下げるトーン引下げパッチを自動適用して安全に収束させる．

### 5.5 自動組版と幾何学的6Pバジェット監査
情報処理学会（IPSJ）公式LaTeX（`ipsj.cls` v4.1）に完全準拠した組版と，ページ数超過を防止する幾何学的監査を行う．

```bash
# 1. LaTeX 統合ビルド (Markdown -> 中間.tex -> 公式準拠PDF)
uv run python scripts/build_latex.py --target sample

# 2. 幾何学的行数バジェット監査 (ADR-0012 準拠: 1段27字×48行×2段＝1P96行，上限576行)
uv run python scripts/audit_budget.py --target sample

# 3. 総合品質診断 (文字数 / 日本語学術文体 / Pandoc相互参照)
uv run python scripts/audit_paper.py --target-dir sample_src
```

---

## 7. 実践Tips集・トラブルシューティング FAQ

### Q1. エージェントが `src/` 配下を直接変更しようとしてエラーになります．
**A**: これは正常な保護動作です．AIエージェントによる本番原稿の破壊を防ぐため，`src/` 配下は書き込み禁止になっています．AIには `sample_src/` にドラフトを出力させ，人間が内容を精査した上で `src/` に転記してください．

### Q2. 引用したい論文の BibTeX は手動で `references.bib` に追加しても良いですか？
**A**: 原則として推奨されません．手動追加では実在性（DOI / arXiv ID）の検証やキーの重複チェックが漏れ，引用ハルシネーションの原因になります．必ず `literature_resolve_bibtex` $\to$ `literature_stage_candidate` $\to$ `literature_promote_candidates` の正規フローを通してください．

### Q3. 実験結果が出る前に論文を書き進めるコツはありますか？
**A**: 第5章に導入された **型付きプレースホルダ（`[SLOT:*]`）** と **事前コミット型4レジームテンプレート（S1〜S4）** を活用してください．「全面優位（S1）」「トレードオフ（S2）」「クエリ類型別特化（S3）」「機能価値（S4）」の4つの考察文面が HTML コメントとして用意されており，実験完了時に確定値をスロットに一括代入し，該当レジームを1つ選ぶだけで論理破綻なく第5章を完成させることができます．

### Q4. 6ページ制限（バジェット）をオーバーしそうな場合の対処法は？
**A**:
1. `uv run python scripts/audit_budget.py` を実行し，どの章が目標行数配分を超過しているかを特定します．
2. 冗長なサ変表現（「〜を行うことが可能である」 $\to$ 「〜できる」）を簡潔化します．
3. 図表の幅指定を見直し，`width=wide`（2段抜き）から1段幅へ変更するか，類似図表を統合します．
4. `pandoc_set_writing_phase(phase="strict")` に設定し，リンターの MAJOR 指摘箇所を優先的に要約・圧縮します．

### Q5. Docker Desktop が起動していない環境でビルドするとどうなりますか？
**A**: Fail-Fast 設計により，中間生成物である LaTeX ソース（`dist/sample_draft.tex`）は確実に生成・検証されます．その上で，独自PDFレンダラーによる不完全な出力を避け，Docker起動を促す明確なガイダンスメッセージを表示して安全に停止します．PDFが必要な場合は Docker を起動して再実行してください．

---
*本書は cyano-paper プロジェクトの運用標準ドキュメント（SSOT）です．システム改訂時はドキュメントの鮮度を維持してください．*
