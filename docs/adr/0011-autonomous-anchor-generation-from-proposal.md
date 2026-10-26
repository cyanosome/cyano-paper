# [ADR-0011] 企画書・初期ドラフトからの対話的アンカー自律生成プロトコルとAgentツール化の採用方針

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-24
- **改訂日**: 2026-10-25 (実装完了に伴う承認)
- **決定者 / 起票者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [0005-4-agent-architecture-and-mcp-infrastructure.md](0005-4-agent-architecture-and-mcp-infrastructure.md), [0007-immutable-core-anchor-and-triangular-alignment.md](0007-immutable-core-anchor-and-triangular-alignment.md), [task_board.md](../../context/task_board.md)

---

## 1. 背景と課題 (Context & Problem Statement)

学術論文執筆における最上流工程（アイディエーション、企画立案、粗いドラフト作成）において、研究者が保持している初期情報は、断片的な研究メモ、数行の構想文、または初期的な実験結果ログであることが多い。

[ADR-0007](0007-immutable-core-anchor-and-triangular-alignment.md) において、論文全体の論理的整合性を担保する「不変コアアンカー（`anchor.json`）」とそのスキーマ（`anchor.schema.json`）を導入したが、以下の課題が新たに浮上した：

1. **初期アンカー策定の認知的負荷**:
   - 研究者（人間）が最初から厳格な JSON Schema に準拠した `anchor.json` を手作業でゼロから設計・記述することは負担が大きく、構文エラーや型不整合を引き起こしやすい。
2. **静的抽出エンジンの限界**:
   - 既存原稿を正規表現等で静的にパースするだけの決定論的スクリプトでは、曖昧で表現揺れに富む初期企画書や断片ドラフトから、研究者の真意を反映した「3大貢献（$C_1, C_2, C_3$）」や「構造化要旨の5要素」を過不足なく抽出することが困難である。
3. **ハルシネーションと研究意図の乖離**:
   - 逆に、LLMにすべてを丸投げして非構造的にアンカーを作らせると、研究者が意図していない過大な主張や存在しない実験結果がアンカーに混入し、後続の全章執筆が歪められるリスクがある。

## 2. 決定の判断基準 (Decision Drivers)

- **対話型インターフェース (Human-in-the-Loop Collaboration)**: 研究者が持つ粗い企画書やドラフトから、AIエージェントが対話を通じて意図を引き出し、段階的にアンカーを洗練できること。
- **Agentファーストなツール化 (MCP Tool / Agent-operable Tool)**: 将来的に Lead Architect エージェント（または Writing Agent）が自律的あるいはユーザーとのチャットセッション内でツールとして呼び出し、アンカーを段階的に構築・更新・自己検証できること。
- **データ契約（スキーマ）と初期構築プロセスの関心分離**:
   - **Phase 3 (基盤整備)**: まずはデータ契約としての「形式（JSON Schema, バリデータ, 監査CI）」を堅牢に確立し、アンカーデータ自体は形式確認用のサンプル（`anchor.sample.json`）を配置する。
   - **Phase 4/5 (エージェント実装)**: エージェントが対話的に企画書からアンカーを決定・生成するツール（`init_anchor` / Anchor Tool）を FastMCP サービスとして統合する。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: 人間による手動 JSON 編集（現状維持）**
   - 研究者がテキストエディタで `anchor.json` を手書きし、バリデータでエラーが出なくなるまで手動修正する。
2. **選択肢 B: 静的ルールベースの自動抽出スクリプト（Phase 3での即時作成）**
   - Markdown原稿の特定見出しや構文を機械的にパースするPythonスクリプトをPhase 3で実装する。
3. **選択肢 C: 対話的アンカー自律生成プロトコルとFastMCPツール化（提案案）**
   - Phase 3では「スキーマと検証形式の確立」に集中し、初期アンカーはサンプル用データで形式適合を担保する。
   - 企画書やドラフトからアンカーを決定するプロセスは、将来LLM（Lead Architect）がツールとして呼び出せる FastMCP ツール（`paper_init_anchor` 等）として設計し、対話型で洗練・確定する方針とする。

## 4. 決定事項と選定理由 (Decision & Rationale)

**提案**: **選択肢 C (対話的アンカー自律生成プロトコルとFastMCPツール化)**

### 選定理由
- 論文の初期企画段階では、決定論的な静的スクリプトよりも、LLMの文脈理解力と対話能力を活用する方が圧倒的に柔軟である。
- ただし、LLMの出力をそのまま信用するのではなく、**「LLMの対話生成 $\to$ 厳格なスキーマ検証（`anchor.schema.json`） $\to$ セマンティック検査（重複・連番・指標突合） $\to$ 人間（著者）の承認コミット」** という堅牢なパイプラインを確立することで、ハルシネーションを排除した信頼性の高いアンカーを自律構築できる。
- Phase 3では基盤となる「データ形式の制約（スキーマ）」と「検証・監査機能」を最優先で確立し、生成ロジック自体はエージェント実装フェーズでツールとして具現化するのが、最も健全な段階的アプローチである。

---

## 5. 詳細仕様（対話的アンカー自律生成プロトコル）

```mermaid
sequenceDiagram
    autonumber
    actor User as 研究者 (Author)
    participant Agent as Lead Architect Agent
    participant Tool as Anchor MCP Tool
    participant Schema as anchor.schema.json
    participant Repo as context/anchor.json

    User->>Agent: 論文企画書 / 粗いドラフト / 実験アイデアを提示
    Agent->>Agent: 構造化要旨(5要素)・3大貢献(C1-C3)・数式記号の初期ドラフトを構成
    Agent->>Tool: validate_draft_anchor(candidate_json)
    Tool->>Schema: スキーマ適合性・重複検証
    Schema-->>Tool: 検証結果 (PASS / ValidationError)
    
    alt 検証エラー発生時
        Tool-->>Agent: エラー詳細返却
        Agent->>Agent: スキーマ制約を満たすよう自動修正
    end

    Agent->>User: 構造化されたアンカー案の提示と対話レビュー
    User->>Agent: 修正指示または最終承認 (Approve)
    Agent->>Tool: commit_immutable_anchor(final_json)
    Tool->>Repo: context/anchor.json として書き込み & Git Commit
    Repo-->>User: 不変コアアンカー確定 (執筆開始可能)
```

### プロトコルの主要ステップ
1. **種情報 (Seed) の入力**:
   - 研究者は数行のメモ、企画書、または関連研究との差分リストをエージェントに提示する。
2. **対話的構造化 (Interactive Structuring)**:
   - エージェントは質問を通じて、研究の主貢献（手法新規性 $C_1$、最適化 $C_2$、実証優位性 $C_3$）を明確化し、主要な数式記号と定義域を合意する。
3. **機械的適合検証 (Mechanical Verification Gate)**:
   - エージェントは生成したJSONをMCPツール経由で `anchor.schema.json` およびセマンティック検査（記号重複、連番など）にかけ、構文エラーを自動修正する。
4. **著者承認コミット (Author Approval Gate)**:
   - 人間の明示的承認が得られた時点で、アンカーを確定（`context/anchor.json`）し、以降は全エージェントにとって不変の真実源として運用する。

---

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 研究者は複雑なJSONを直接書く必要がなく、エージェントとの対話を通じて自然言語から高品質な不変コアアンカーを構築できるようになる。
  - 生成されたアンカーは必ずスキーマ検証を通過するため、フォーマット崩れやフィールド欠落が後続フェーズに波及しない。
  - 本番テーマ（Phase 6）導入時や、将来の別学会向け論文執筆時にも、この対話型プロトコルを即座に再利用できる。
- **実装完了状況 (Implementation Status)**:
  - FastMCP ツール `AnchorTool` (`services/mcp_hub/tools/anchor_tool.py`) により、`anchor_validate_draft`, `anchor_generate_scaffold`, `anchor_extract_from_proposal`, `anchor_commit_immutable` をマウント。
  - スタンドアロン CLI `scripts/init_anchor.py` により、ターミナルからの対話型作成・企画書抽出・検証・プレビューを完備。
  - Antigravity カスタムスキル `plugins/rcn-academic-suite/skills/academic-paper-init-anchor/SKILL.md` を配備。

---

## 7. 参考資料 (References)

- [ADR-0005: 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用](0005-4-agent-architecture-and-mcp-infrastructure.md)
- [ADR-0007: 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用](0007-immutable-core-anchor-and-triangular-alignment.md)
