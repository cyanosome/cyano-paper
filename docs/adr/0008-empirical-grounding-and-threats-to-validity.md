# [ADR-0008] 実験数値の捏造防止（Zero-Hallucination）と「妥当性への脅威」必須配置

- **ステータス**: 提案中 (Proposed)
- **起票日**: 2026-10-24
- **決定者 / 起票者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [調査レポート](../reports/autonomous_writing_architecture_report.md), [src/05_evaluation.md](../../src/05_evaluation.md), [adr/0005-4-agent-architecture-and-mcp-infrastructure.md](0005-4-agent-architecture-and-mcp-infrastructure.md)

---

## 1. 背景と課題 (Context & Problem Statement)

情報工学分野の学術論文執筆において、第5章（評価実験と考察）は論文の採否を決定づける最重要セクションである。しかし、LLMによる原稿生成には以下の2つの致命的リスクが常に伴う：

1. **実験数値の丸め・暗算・捏造（Overclaiming）**:
   - LLMがドラフトを生成する際、実験テーブル（表）の数値と本文中の記述が食い違ったり（例: 表では精度91.2%なのに本文で「約95%」と誇張する）、ベースライン比の向上率を誤って暗算・捏造する事象が多発する。
   - 数値の不整合は査読者（Reviewer）に即座に見破られ、「データの信憑性に重大な疑義がある」として即時リジェクト（Reject）の対象となる。
2. **「妥当性への脅威（Threats to Validity）」の欠落**:
   - 国際会議（ICSE, EMNLP等）および国内査読（IPSJ論文誌等）において、提案手法が有効に機能する条件だけでなく、**「どのような条件下で失敗・劣化するか」「評価設定に潜むバイアスは何か」** を客観的に開示していない論文は、信頼性基準で重大な減点を受ける。

## 2. 決定の判断基準 (Decision Drivers)

- **数値データの絶対的完全一致 (Zero Numerical Hallucination)**: 表、図、本文中に登場するすべての数値が、実測ログと100%一致すること。
- **査読信頼性の最大化**: 提案手法の限界や評価のバイアスを自ら客観的に開示し、査読者からの批判を先回りして無力化すること。
- **再現性（Reproducibility）の担保**: 第三者が同一のデータセットと環境で検証可能な客観的記述水準を維持すること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: LLMによる実験数値の自由記述 ＋ 人間による目視照合（現状維持）**
   - LLMに大まかな結果をプロンプトで渡し、生成された本文中の数値を人間が手動でチェックする。
2. **選択肢 B: 実験数値のSQL/CSVツール直結 ＋ 「妥当性への脅威」4部構成の必須配置 (提案案)**
   - 本文中の全数値をSQLite/CSVツールからの取得値に限定し、第5章の構成に「妥当性への脅威」節を必須テンプレート化する。
3. **選択肢 C: 実験結果を静的画像（グラフ・表）としてのみ提示し、本文中では抽象的言及に留める**
   - 本文で具体的なパーセンテージに言及せず、「グラフに示す通り優位であった」とだけ述べる。

## 4. 決定事項と選定理由 (Decision & Rationale)

**提案**: **選択肢 B (実験数値のツール直結 ＋ 「妥当性への脅威」4部構成の必須配置)**

### 選定理由

- 調査レポート [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md)（第4.3節 Mode Bおよび第5.1節）が示す通り、実測値捏造を防ぐ唯一の決定論的解は、LLMに記憶から数値を書かせず、MCPツール（`@modelcontextprotocol/server-sqlite` 等）経由で実行ログ（`read_query`）から直接数値を引かせることである。
- 「妥当性への脅威」を形式的に必須化することで、査読者に「限界を理解した上でフェアな比較を行っている」という高い信頼性を与えることができる。

---

## 5. 詳細仕様

### 5.1 実験数値のツール直結と完全一致規律
- 本文中に登場するすべての定量的数値（正解率、処理時間、メモリ消費、有意水準 $p$ 値など）は、必ず対応する表識別子（`@tbl:xxx`）または図識別子（`@fig:xxx`）と紐付け、実験DBの実測値と小数点第1位（または指定桁数）まで完全一致させる。
- 査読エージェント（Peer Reviewer）は、本文中の数値を抽出してDB照合を行い、1件でも不一致があれば重大度 `BLOCKER` として差し戻す。

### 5.2 義務的考察4部構成（第5章テンプレート）
第5章（`src/05_evaluation.md`）は、以下の4部構成を必須とする：
1. **(a) 優位性と要因分析 (Superiority & Ablation)**: 提案手法がベースラインを上回った要因を第3章の数理機構と紐付けて説明。
2. **(b) トレードオフ分析 (Trade-offs)**: 精度向上に伴って発生した計算コスト・レイテンシ・メモリオーバーヘッドの定量的開示。
3. **(c) 限界と失敗事例 (Limitations & Failure Cases)**: 提案手法が劣化・失敗するコーナーケースや入力条件の分析。
4. **(d) 妥当性への脅威 (Threats to Validity)**:
   - *内的妥当性 (Internal Validity)*: ハイパーパラメータ依存性、実装上の潜在的バイアス。
   - *外的妥当性 (External Validity)*: 対象データセット以外への一般化可能性の限界。
   - *構成概念・統計的妥当性 (Construct & Statistical Validity)*: 評価指標の妥当性とサンプルサイズ・統計検定の信頼性。

---

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 査読における「数値の信憑性」「過大主張（Overclaiming）」の指摘を根絶できる。
  - 実験の弱点を自ら論理的に防御することで、査読者からの建設的な評価を引き出せる。
- **留意点・トレードオフ (Negative / Neutral)**:
  - 執筆者に「都合の悪い実験データや限界」も開示させる規律が求められる。
  - 実験ログをSQLite形式またはクリーンなCSV形式で事前に整備しておく工数が発生する。
- **次のアクション (Next Actions)**:
  - `src/05_evaluation.md` の見出し構成テンプレートを更新。
  - `infra/mcp-sqlite` による実験DBクエリ環境の整備。

---

## 7. 参考資料 (References)

- [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md): 第4.3節（Section Drafter Mode B指示文）、第5.1節（査読基準マトリクス: 有効性・信頼性）
- ACM/IEEE Transactions on Software Engineering Review Guidelines (Threats to Validity)
