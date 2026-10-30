# 先行研究客観的トリアージ＆精読チェックリスト (Reading Triage Matrix)

> 生成日時: 2026-10-30 18:05:31 UTC
> 本レポートは、LLM の新規性過大主張（Overclaiming）を抑止し、研究者（人間）が真に読むべき先行研究をトリアージして新規性の妥当性を判断するために作成された単一真実源です。

## 1. 客観的先例ポジショニング総括
- **総スキャン文献数**: 21 件
- **Tier 1 (潜在的脅威・要精読論文)**: 1 件（本研究の新規性定義と最も肉薄している先例）
- **Tier 2 (比較ベースライン論文)**: 6 件（第5章の性能評価比較対象とすべき先例）
- **Tier 3 (動機・背景論文)**: 14 件（第1章の履修課題・シラバス問題意識を裏付ける先例）

### 新規性の客観判定
> [!WARNING]
> **潜在的競合論文が 1 件検出されました。**
> 本研究の新規性は「世界初の完全新規（DISTINCT_GAP）」ではなく、**『履修系統図DAGとベクトル検索の二段階統合ハイブリッド方式』および『学生の科目選択意思決定変容に関する質的インタビュー調査』の新結合（COMBINATORIAL）** として誠実にスコープ定義することが査読通過の鍵となります。

## 2. 【最重要】人間が最優先で精読すべき論文 (Tier 1 Threats)
### Tier 1.1: [A hybrid approach for course recommendation: leveraging collaborative filtering and knowledge graphs](https://doi.org/10.1080/09540091.2026.2635259)
- **著者・年・媒体**: Priscila Valdiviezo-Díaz, Janneth Alexandra Chicaiza, Fernando Ortega, Daniel Guamán (2026) / Connection Science
- **脅威度スコア**: `0.745` | **新規性関係**: `INCREMENTAL`
- **4軸ポジショニング**:
  - データ構造軸: Graph / Prerequisite DAG (履修系統図・依存グラフ)
  - 検索推論軸: Hybrid (Vector + Graph 推論)
  - 対話説明軸: LLM Grounded Dialogue (対話的履修探索)
  - 評価設計軸: Offline Metrics / Benchmarks (オフライン再現率・MRR)
- **人間による精読チェックリスト**:
  - [ ] 【データ層】科目の『配当学期・前提科目』の有向グラフ構造を数学的DAGとして厳密に扱っているか？
  - [ ] 【検索推論】ベクトル検索とグラフ検索の統合方式（二段階フィルタか同時スコアリングか）を確認せよ。
  - [ ] 【対話層】対話中にハルシネーションを起こさず、グラフ構造に基づいた根拠提示を行えているか？
- **想定される査読者の反論と防衛論理**:
  - ⚠️ *査読者の懸念*: 先行研究で既にカリキュラム依存グラフが提案されているため、グラフ定義自体の新規性は薄いと指摘される可能性あり。
  - 🛡️ *本研究の防衛策*: 単なる類似度ではなく、履修系統図のトポロジカルソートと配当学期制約を厳密に解いた二段階ハイブリッドアーキテクチャの優位性（C1）および、インタビューによる選択心理変容の解明（C2）を対比して記述する。
  - ⚠️ *査読者の懸念*: 単なるGraph-RAGの既存ライブラリ適用ではないかという疑問を持たれやすい。
  - 🛡️ *本研究の防衛策*: 単なる類似度ではなく、履修系統図のトポロジカルソートと配当学期制約を厳密に解いた二段階ハイブリッドアーキテクチャの優位性（C1）および、インタビューによる選択心理変容の解明（C2）を対比して記述する。

## 3. 実験比較用ベースライン論文 (Tier 2 Baselines)
| 論文タイトル | 著者 (年) | 媒体 | 検索・推論方式 | 本研究との対比ポイント |
| :--- | :--- | :--- | :--- | :--- |
| [Construction of a Vocational Colleg...](https://doi.org/10.7716/aem.v15i3.3625) | W. Liu (2026) | Advanced Electr | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [AI Agent-Driven Framework for Autom...](http://arxiv.org/abs/2511.11017v1) | Dimitar Peshevski, R (2025) | arXiv preprint | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [A Multi-Agent System for Semantic M...](http://arxiv.org/abs/2511.06455v1) | Milena Trajanoska, R (2025) | arXiv preprint | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [Teaching Knowledge Graph for Knowle...](https://openalex.org/W7223425962) | E. Ilkou, H. Abu-Ras (2026) | City Research O | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [Micro Concept Mapping AI for Automa...](https://doi.org/10.70729/se26523114026) | Pratiksha Ramprasad  (2026) | International J | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [XSimGCL: Towards Extremely Simple G...](http://arxiv.org/abs/2209.02544v4) | Junliang Yu, Xin Xia (2022) | arXiv preprint | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |

## 4. 4軸差分比較マトリクス (Faceted Comparison Table)
| 文献 | データ構造軸 | 検索・推論軸 | 対話・説明性軸 | 評価設計軸 | 新規性分類 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **本研究 (提案手法)** | **履修系統図DAG + シラバス知識グラフ** | **ベクトル×グラフトラバース (二段階ハイブリッド)** | **LLM対話探索 (根拠パス付き提示)** | **制約充足率実測 + 学生質的インタビュー** | **Core SSOT** |
| A hybrid approach for cou... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| Construction of a Vocatio... | Graph / Prerequisite | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| AI Agent-Driven Framework... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| A Multi-Agent System for ... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| Teaching Knowledge Graph ... | Graph / Prerequisite | Dense Vector Search  | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| Micro Concept Mapping AI ... | Graph / Prerequisite | Dense Vector Search  | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| XSimGCL: Towards Extremel... | Graph / Prerequisite | Dense Vector Search  | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| Symmetries and periodic o... | User History / Gener | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | DISTINCT_GAP |
| Performing Hybrid Recomme... | User History / Gener | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | DISTINCT_GAP |
| A Survey of Conversationa... | User History / Gener | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | DISTINCT_GAP |
| Promoting Online Safety b... | User History / Gener | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | DISTINCT_GAP |
| A systematic literature r... | Graph / Prerequisite | Rule-based / Keyword | Ranked List Output ( | Offline Metrics / Be | DISTINCT_GAP |
| Heterogeneous teaching ev... | Graph / Prerequisite | Rule-based / Keyword | Ranked List Output ( | Offline Metrics / Be | DISTINCT_GAP |
| Tax Knowledge Graph for a... | Graph / Prerequisite | Rule-based / Keyword | Ranked List Output ( | Offline Metrics / Be | DISTINCT_GAP |
| OpineBot: Class Feedback ... | User History / Gener | Rule-based / Keyword | LLM Grounded Dialogu | Qualitative User Int | DISTINCT_GAP |
