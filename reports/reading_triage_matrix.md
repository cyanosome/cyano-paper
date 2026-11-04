# 先行研究客観的トリアージ＆精読チェックリスト (Reading Triage Matrix)

> 生成日時: 2026-11-04 14:37:11 UTC
> 本レポートは、LLM の新規性過大主張（Overclaiming）を抑止し、研究者（人間）が真に読むべき先行研究をトリアージして新規性の妥当性を判断するために作成された単一真実源です。

## 1. 客観的先例ポジショニング総括
- **総スキャン文献数**: 178 件
- **Tier 1 (潜在的脅威・要精読論文)**: 5 件（本研究の新規性定義と最も肉薄している先例）
- **Tier 2 (比較ベースライン論文)**: 43 件（第5章の性能評価比較対象とすべき先例）
- **Tier 3 (動機・背景論文)**: 130 件（第1章の履修課題・シラバス問題意識を裏付ける先例）

### 新規性の客観判定
> [!WARNING]
> **潜在的競合論文が 5 件検出されました。**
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

### Tier 1.2: [The Benefits of Asynchronous Discussion in a Hybrid Economics Course: Evidence from a Large Enrollment Economics Course](https://doi.org/10.2139/ssrn.2118745)
- **著者・年・媒体**: Travis Roach (2012) / Elsevier BV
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

### Tier 1.3: [Campus Knowledge Engine - Instruction Fine-Tuning Dataset for Graph RAG on Academic Curricula](https://doi.org/10.5281/zenodo.23619338)
- **著者・年・媒体**: Prabhas (2026) / Zenodo (CERN European Organization for Nuclear Research)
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

### Tier 1.4: [MED-COPILOT: A Medical Assistant Powered by GraphRAG and Similar Patient Case Retrieval](https://doi.org/10.48550/arxiv.2603.00460)
- **著者・年・媒体**: Shuheng Chen, Namratha Patil, Haonan Pan, Angel Hsing‐Chi Hwang, Yao Du, Ruishan Liu, Jieyu Zhao (2026) / arXiv (Cornell University)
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

### Tier 1.5: [From Slides to Chatbots: Ontology-Driven Pedagogical Knowledge Graphs](https://openalex.org/W7224150065)
- **著者・年・媒体**: Zhenghao Xu, Boyang Wu, Aishani Sakalabhaktula, Anya Chauhan (2026) / Purdue e-Pubs (Purdue University System)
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
| [A Hybrid Transformer–Graph Framewor...](https://doi.org/10.3390/a19040308) | Ritika Awasthi, Abhi (2026) | Algorithms | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [Leveraging deep learning and graph ...](https://doi.org/10.1038/s41598-025-02156-y) | Xinxin Chen, Xiaojin (2025) | Scientific Repo | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [A Semantic Enhanced Course Recommen...](https://doi.org/10.1007/s42979-023-02399-4) | Juan Sanguino, Rubén (2023) | SN Computer Sci | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [Construction of a Vocational Colleg...](https://doi.org/10.7716/aem.v15i3.3625) | W. Liu (2026) | Advanced Electr | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [Intelligent Researcher Recommendati...](https://doi.org/10.1109/ecnct70535.2026.11661455) | Xiangmao Kong, Yuxi  (2026) | 2026 8th Intern | Hybrid (Vector + Graph 推論) | Baselineとして第5章で比較 |
| [Conversational Education at Scale: ...](https://doi.org/10.18653/v1/2025.findings-emnlp.161) | Jiahuan Pei, Fanghua (2025) | Findings of the | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [Claim Knowledge Graph Construction ...](https://doi.org/10.3390/buildings16040845) | Xinxue Wang, Jun Fan (2026) | Buildings | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [GRAPHxx: DSML engineering for knowl...](https://doi.org/10.1007/s10270-025-01297-y) | Andrei Chiș, Ana-Mar (2025) | Software & Syst | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [Comparing RAG and GraphRAG for Page...](https://doi.org/10.48550/arxiv.2509.16780) | Eason Chen, Chengfei (2025) | arXiv (Cornell  | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |
| [FAIR GraphRAG: A Retrieval-Augmente...](http://arxiv.org/abs/2607.11464v1) | Marlena Flüh, Soo-Yo (2026) | arXiv preprint | Dense Vector Search / RAG (ベクトル検索) | Baselineとして第5章で比較 |

## 4. 4軸差分比較マトリクス (Faceted Comparison Table)
| 文献 | データ構造軸 | 検索・推論軸 | 対話・説明性軸 | 評価設計軸 | 新規性分類 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **本研究 (提案手法)** | **履修系統図DAG + シラバス知識グラフ** | **ベクトル×グラフトラバース (二段階ハイブリッド)** | **LLM対話探索 (根拠パス付き提示)** | **制約充足率実測 + 学生質的インタビュー** | **Core SSOT** |
| A hybrid approach for cou... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| The Benefits of Asynchron... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| Campus Knowledge Engine -... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| MED-COPILOT: A Medical As... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| From Slides to Chatbots: ... | Graph / Prerequisite | Hybrid (Vector + Gra | LLM Grounded Dialogu | Offline Metrics / Be | INCREMENTAL |
| A Hybrid Transformer–Grap... | Graph / Prerequisite | Hybrid (Vector + Gra | Explainable Ranking  | Offline Metrics / Be | COMBINATORIAL |
| Leveraging deep learning ... | Graph / Prerequisite | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| A Semantic Enhanced Cours... | Graph / Prerequisite | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| Construction of a Vocatio... | Graph / Prerequisite | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| Intelligent Researcher Re... | Graph / Prerequisite | Hybrid (Vector + Gra | Ranked List Output ( | Offline Metrics / Be | COMBINATORIAL |
| Conversational Education ... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| Claim Knowledge Graph Con... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| GRAPHxx: DSML engineering... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| Comparing RAG and GraphRA... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
| FAIR GraphRAG: A Retrieva... | Graph / Prerequisite | Dense Vector Search  | LLM Grounded Dialogu | Offline Metrics / Be | COMBINATORIAL |
