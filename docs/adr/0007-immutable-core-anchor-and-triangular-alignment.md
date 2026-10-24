# [ADR-0007] 不変コアアンカー（anchor.json）スキーマの定義と三角論理突合プロトコルの採用

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-24
- **決定者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [調査レポート](../reports/autonomous_writing_architecture_report.md), [research_context.md](../../context/research_context.md), [governance.md](../governance.md)

---

## 1. 背景と課題 (Context & Problem Statement)

長文学術論文の協調執筆や自律生成プロセスにおいて、最も頻発する構造的欠陥は**章間の論理的乖離（Context Drift）**である。

1. **主張と実証の乖離（Overclaiming / Unbacked Claim）**:
   - 第1章（はじめに）で宣言した「本研究の主貢献（Contributions: C1〜C3）」が、第5章（評価実験）の数値結果によって裏付けられず、第6章（おわりに）で宣言と異なる別個の結論へと変質・膨張する事象が多発する。
2. **Markdown SSOTの機械可読性の限界**:
   - これまで単一真実源（SSOT）として運用してきた [`context/research_context.md`](../../context/research_context.md) は人間には読みやすいものの、自由記述テキストであるため、AIエージェントや検証スクリプトが「どの貢献がどの実験値と対応しているか」を機械的に照合・解析することが困難であった。
3. **数式記号の不一致（Notation Overloading）**:
   - 第3章（提案手法）で定義した変数や集合記号が、第5章や第1章で異なる意味で再定義されたり、記号の表記揺れが発生する。

## 2. 決定の判断基準 (Decision Drivers)

- **論理的一貫性の機械的担保 (Structural Integrity)**: 1章の貢献宣言と5章の実証データ、6章の結言が1対1で整合しているかを決定論的に検証可能にすること。
- **コンテキスト局所化における共通アンカー**: 各章の執筆エージェントがコンテキストを局所化（常時8,000トークン以下）しながらも、論文全体の中心的主張を見失わないための「不変の基準点」を定義すること。
- **数式表現のグローバル統一**: 論文全体で単一の数式記号表を共有し、未定義変数や記号衝突を根絶すること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: Markdown形式のSSOT（research_context.md）の手動目視照合（現状維持）**
   - 人間やエージェントがMarkdownテキストを都度読み込んでプロンプト内で解釈する。
2. **選択肢 B: 各章の先頭コメントに都度ローカルな前提を記述する分散管理**
   - 章ファイルごとに独立して貢献や記号を記述する。
3. **選択肢 C: 不変コアアンカー（anchor.json）のスキーマ化 ＋ 三角論理突合プロトコルの必須化 (採用案)**
   - `research_context.md` のコア情報を機械可読な `anchor.json` に構造化し、査読・校閲時に「1章 ↔ 5章 ↔ 6章」の三角突合チェックを必須ゲートとする。

## 4. 決定事項と選定理由 (Decision & Rationale)

**採用**: **選択肢 C (不変コアアンカーのスキーマ化 ＋ 三角論理突合プロトコル)**

### 選定理由

- 調査レポート [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md)（設計判断2および第4.1節/第5.3節）が実証している通り、主貢献項目 $C = \{c_1, c_2, c_3\}$ をJSONデータとして固定し、各セクションの執筆タスクへ注入することで、エージェントによる過大主張（Scope Inflation）を未然に防止できる。
- 「第1章貢献 $C$ ↔ 第5章実測値 $E$ ↔ 第6章結言 $S$」を双方向ポインタで結ぶ**三角論理突合（Triangular Logical Alignment）**を査読プロトコルに組み込むことで、査読者から「タイトルや導入の主張と実験結果が合っていない」と批判されるリスクを構造的に排除できる。

---

## 5. 詳細仕様

### 5.1 不変コアアンカー（anchor.json）のデータスキーマ

`context/core/anchor.json` として以下のJSONスキーマに基づき正本を管理する（MCP Resources URI: `paper://core/anchor.json`）。

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ImmutableCoreAnchor",
  "type": "object",
  "required": ["paper_metadata", "contributions", "global_notation_table"],
  "properties": {
    "paper_metadata": {
      "type": "object",
      "required": [
        "title_ja",
        "title_en",
        "target_venue",
        "structured_abstract"
      ],
      "properties": {
        "title_ja": { "type": "string" },
        "title_en": { "type": "string" },
        "target_venue": { "type": "string" },
        "structured_abstract": {
          "type": "object",
          "required": [
            "background",
            "problem",
            "proposed_approach",
            "key_results",
            "conclusion"
          ],
          "properties": {
            "background": { "type": "string" },
            "problem": { "type": "string" },
            "proposed_approach": { "type": "string" },
            "key_results": { "type": "string" },
            "conclusion": { "type": "string" }
          }
        }
      }
    },
    "contributions": {
      "type": "array",
      "minItems": 2,
      "maxItems": 4,
      "items": {
        "type": "object",
        "required": [
          "id",
          "claim_ja",
          "claim_en",
          "target_section_method",
          "target_section_eval"
        ],
        "properties": {
          "id": { "type": "string", "pattern": "^C[1-4]$" },
          "claim_ja": { "type": "string" },
          "claim_en": { "type": "string" },
          "target_section_method": { "type": "string" },
          "target_section_eval": { "type": "string" },
          "expected_metric": { "type": "string" }
        }
      }
    },
    "global_notation_table": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "symbol",
          "latex_cmd",
          "definition",
          "type_or_domain",
          "first_introduced_section"
        ],
        "properties": {
          "symbol": { "type": "string" },
          "latex_cmd": { "type": "string" },
          "definition": { "type": "string" },
          "type_or_domain": { "type": "string" },
          "first_introduced_section": { "type": "string" }
        }
      }
    }
  }
}
```

### 5.2 三角論理突合アルゴリズム（Triangular Logical Alignment）

校閲・査読フェーズ（`audit_paper.ps1` 拡張または Peer Reviewer 呼出時）において、以下の突合ロジックを実行する。

```mermaid
flowchart TD
    C["第1章: 宣言された主貢献<br/>C = {c_1, c_2, c_3} (01_intro.md)"]
    E["第5章: 実証された実験主張<br/>E = {e_1, e_2, ...} (05_eval.md)"]
    S["第6章: 総括・結言の主張<br/>S = {s_1, s_2, ...} (06_conclusion.md)"]

    C <-->|"突合 ①: 裏付け検証<br/>(Unbacked Claim Check)"| E
    E <-->|"突合 ②: 結論適合性<br/>(Scope Inflation Check)"| S
    S <-->|"突合 ③: 論点一貫性<br/>(Conclusion Drift Check)"| C

    style C fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#01579b
    style E fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px,color:#1b5e20
    style S fill:#fff3e0,stroke:#e65100,stroke-width:2px,color:#e65100
```

1. **裏付けのない貢献（UNBACKED_CLAIM - 重大度 BLOCKER）**:
   - $\exists c_i \in C$ に対し、第5章の実証データ $e_j \in E$ に定量的検証が存在しない場合、即時差し戻し（または貢献のトーン引き下げ）。
2. **過大主張・適用範囲の肥大化（SCOPE_INFLATION - 重大度 BLOCKER）**:
   - $c_i$ または $s_k \in S$ で主張された効果や適用条件が、実験 $e_j$ で検証されたデータセットや制約範囲を超過している場合、記述を客観的事実の範囲へ限定させる。
3. **結論の論点ズレ（CONCLUSION_DRIFT - 重大度 MAJOR）**:
   - $s_k \in S$ において、第1章の貢献 $C$ や第5章の実験 $E$ に存在しなかった新たな評価軸や主張が唐突に導入されている場合、削除または今後の課題へ移動させる。

---

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 「1章の貢献」「3章の数式」「5章のグラフ」「6章のむすび」が強固な論理的チェーンで結ばれ、査読耐性が飛躍的に向上する。
  - 数式記号表が確定するため、章を跨いだ数式・アルゴリズムの表記ブレがゼロになる。
  - エージェントは全章を読まなくても `anchor.json` を見るだけで論文の骨子を完璧に把握できる。
- **留意点・トレードオフ (Negative / Neutral)**:
  - 研究方針や実験結果に変更が生じた場合、原稿テキストよりも先に `anchor.json` を更新・整合させる規律（SSOTファースト運用）が必要となる。
- **次のアクション (Next Actions)**:
  - `context/core/anchor.json` の初期ひな形の配置。
  - `docs/governance.md` の更新時チェックリストに「三角論理突合チェック」を明記。
  - `context/research_context.md` と `anchor.json` の同期。

---

## 7. 参考資料 (References)

- [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md): 第1章（設計判断2: コンテキスト局所化と主張・証拠トレースグラフ）、第4.1節（Lead Architectシステムプロンプト）、第5.1節（査読基準マトリクス: 信頼性）
- AutoSurvey: Chunked Outline & Hierarchical Consolidation (NeurIPS 2024)
- DIAGPaper: Weakness-Bullet Level Rebuttal & Multi-Criteria Verification (arXiv:2601.07611)
