# [ADR-0009] 重大度欠陥スコア U(t) と最大反復回数（T_max=3）によるArea Chair強制裁定プロトコル

- **ステータス**: 提案中 (Proposed)
- **起票日**: 2026-10-24
- **決定者 / 起票者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [調査レポート](../reports/autonomous_writing_architecture_report.md), [task_board.md](../../context/task_board.md), [adr/0005-4-agent-architecture-and-mcp-infrastructure.md](0005-4-agent-architecture-and-mcp-infrastructure.md)

---

## 1. 背景と課題 (Context & Problem Statement)

執筆エージェント（Section Drafter）と査読エージェント（Peer Reviewer）の間でフィードバックループを自律実行させる際、以下の2つの深刻な制御破綻（Failure Modes）が発生しやすい：

1. **修正無限ループ（Oscillation / 振動現象）**:
   - イテレーション $t$ で査読者の指摘に従って表現AをBに書き換えたところ、イテレーション $t+1$ で査読者がBを批判して再びAに近い表現へ戻させる「ピンポン現象」が発生し、APIクォータを浪費しながら収束しなくなる。
2. **手詰まり状態での数値・主張の捏造（Forced Hallucination）**:
   - 査読者から「第1章の貢献に対して第5章の実験結果の数値が不十分である」と指摘された際、執筆エージェントが指摘を解消しようと焦るあまり、実験データを無理に改変・捏造して論文全体を破綻させる危険がある。

## 2. 決定の判断基準 (Decision Drivers)

- **有限ステップでの確実な収束性 (Guaranteed Convergence)**: 無限ループに陥ることなく、高々3ステップ以内で確実に採択または裁定へ着地させること。
- **品質基準の定量的評価**: 「どの程度重大な欠陥が残っているか」を客観的スコアとして計測し、単調減少制約を課すこと。
- **論理的調停の安全性 (Scope Calibration)**: 実験データと貢献の不一致が発生した際、データを捏造させるのではなく、上位の主張トーンを控えめに引き下げる安全な調停手順を確立すること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: 単純な最大ターン数（3〜5回）での機械的打ち切り（現状維持）**
   - ターン数上限に達したら、その時点のドラフトをそのまま採択する。
2. **選択肢 B: 重大度欠陥スコア $U(t)$ ＋ 振動検知 ＋ Area Chair（AC）強制裁定 (提案案)**
   - 重大度重み付き欠陥スコア $U(t)$ の単調減少を要求し、$T_{\max}=3$ または振動検知時に上位ACが介入して最良候補を選び、必要に応じて第1章貢献をダウングレード（Scope Calibration）する。
3. **選択肢 C: 査読エージェントによる本文の直接書き換え**
   - 指摘を出すのではなく、査読者自身が正しいと思う表現に直接書き直す。

## 4. 決定事項と選定理由 (Decision & Rationale)

**提案**: **選択肢 B (重大度欠陥スコア $U(t)$ ＋ 振動検知 ＋ Area Chair 強制裁定)**

### 選定理由

- 調査レポート [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md)（第6.3節）の知見（The AI Scientist, AgentReview, DIAGPaper）に基づき、欠陥スコア $U(t)$ と編集距離による先祖返り検知を組み合わせることで、修正ループの停滞・振動を数学的に検知できる。
- 選択肢Aのように単純打ち切りを行うと、致命的な欠陥（BLOCKER）が残ったまま採択されてしまうリスクがある。
- 選択肢Cは査読者の役割逸脱を招き、執筆者との同時編集競合を引き起こすため不可。
- **Scope Calibration**（実験事実に合わせて第1章・第6章の表現をダウングレードする）こそが、学術的に最も誠実であり、ハルシネーションを防ぐ決定論的な収束解である。

---

## 5. 詳細仕様

### 5.1 重大度重み付き残存欠陥スコア $U(t)$
イテレーション $t$ における査読出力の指摘事項集合 $\mathcal{W}^{(t)}$ に対し、残存欠陥スコア $U(t)$ を以下のように算出する：

$$U(t) = 10.0 \times N_{\text{BLOCKER}}(t) + 3.0 \times N_{\text{MAJOR}}(t) + 0.5 \times N_{\text{MINOR}}(t)$$

* **重大度定義**:
  - `BLOCKER` (重み 10.0): 架空引用、未解決参照 `[?]`、第1章と第5章の論理矛盾、実験数値不一致。
  - `MAJOR` (重み 3.0): 4大査読基準における説明不足、トレードオフやThreats to Validityの欠落、textlintエラー。
  - `MINOR` (重み 0.5): 表現の微細な改善提案、語彙の調整。
* **正常収束条件**:
  $$N_{\text{BLOCKER}}(t) = 0 \land N_{\text{MAJOR}}(t) = 0 \land U(t) \le 1.5$$
  （重大な欠陥がゼロになり、MINOR指摘が3件以下となった時点で即時採択）。

### 5.2 停滞および振動（先祖返り）の検知
1. **停滞 (Stagnation)**:
   - 前イテレーションとの編集距離 $\Delta_{\text{edit}}(t, t-1) < 1.5\%$ なのにスコアが改善しない場合。
2. **振動 (Revert Oscillation)**:
   - 2世代前のテキストとの距離が $\Delta_{\text{edit}}(t, t-2) < \Delta_{\text{edit}}(t, t-1) \times 0.3$ となり、以前の表現に戻っている場合。

### 5.3 Area Chair（AC）強制裁定と Scope Calibration
反復回数が $t = T_{\max} = 3$ に到達した時点、または停滞・振動が検知された場合、Orchestrator（AC兼任）が以下の裁定を実行する：
1. **最良候補の選択**: 過去の全候補から最も欠陥スコアの低いドラフトを選択する（$F_{\text{best}} = \arg\min_{j} U(j)$）。
2. **Scope Calibration（主張の引き下げ）**:
   - 残存問題が「第1章の貢献（$C_i$）に対して第5章の実験結果の裏付けがわずかに不足している」場合、第5章を捏造・改変させるのではなく、**不変コアアンカー（`anchor.json`）側の第1章貢献および第6章結論の表現トーンを控えめにダウングレードするパッチを発行**し、単一パスで全体を整合・収束させる。

---

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 査読ループが確実に最大3回で停止し、APIコストの暴走や作業の膠着がゼロになる。
  - 実験結果の不足に対して「嘘をつく（捏造する）」のではなく「主張を正直に下げる」という健全な学術倫理がシステムレベルで強制される。
- **留意点・トレードオフ (Negative / Neutral)**:
  - Scope Calibration が発動した場合、論文が主張する貢献の範囲が当初の目標より狭まる可能性がある（ただし査読での即リジェクトを回避できる）。
- **次のアクション (Next Actions)**:
  - 査読出力JSONスキーマ（`PeerReviewAuditOutputSchema`）への重大度スコア算出ロジックの実装。
  - AC裁定プロトコルのオーケストレータへの組み込み。

---

## 7. 参考資料 (References)

- [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md): 第6.3節（修正無限ループ防止と合議制収束アルゴリズム）
- AgentReview: Multi-Agent Consensus Simulation (EMNLP 2024)
- Sakana AI: The AI Scientist-v2 Writeup Reflection Loop (ICLR 2025 WS)
