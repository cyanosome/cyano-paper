# 研究コンテキスト・単一真実源 (Research Context: Single Source of Truth)

> [!IMPORTANT]
> 本ドキュメントは、人間および全エージェントが論文執筆・校閲時に参照する「単一真実源 (SSOT)」の人間可読版である。
> **機械可読な正本データは [`context/anchor.sample.json`](anchor.sample.json)（本番時は `anchor.json`）** であり、
> その構造は **[`context/schema/anchor.schema.json`](schema/anchor.schema.json)**（ADR-0007 / ADR-0011 準拠）によって厳格に統制される。
> 研究の前提条件、用語の呼称、主張する貢献が更新された場合は、まずアンカーJSONおよび本書を改訂すること。

---

## 1. 論文メタ情報 (Paper Metadata)

| 項目 | 内容 |
| :--- | :--- |
| **和文タイトル** | コースナビゲーションにおけるマルチエージェント協調探索の提案と実証 |
| **英文タイトル** | Multi-Agent Cooperative Exploration for Academic Course Navigation |
| **著者・所属** | 情報 太郎, 処理 花子（情報学大学大学院 情報学研究科） |
| **ターゲット学会** | 情報処理学会 第184回 DBS / 第165回 IFAT 合同研究会 |
| **原稿締切** | 2026年11月13日(金) 23:59（最大6ページ厳守） |
| **和文キーワード** | マルチエージェントシステム, ナビゲーション, 知識グラフ, 履修支援 |
| **英文キーワード** | Multi-Agent System, Course Navigation, Knowledge Graph, Academic Support |

### 和文アブストラクト（確定版）
```text
近年，高等教育における学術領域の細分化と学際化が進み，学習者が自身の意欲や研究目標に適した履修コースや関連研究を適切に選択する負荷が増大している．従来のシラバス検索システムはキーワード完全一致等に依存し，暗黙的な前提知識の解決や，探索網羅性と厳格な履修制約充足の両立が困難であった．本研究では，広域サーベイ，前提制約検証，パス最適化の役割を分散自律エージェントに担わせるマルチエージェント協調探索アーキテクチャを提案する．大学シラバスの実データを用いた評価実験により，提案手法が従来手法と比較して処理レイテンシを約56%削減しつつ，制約充足率98%以上を達成することを実証した．本成果により，複雑な履修計画立案における柔軟かつ高速なナビゲーションが実現され，学術探索の自律化に貢献する．
```

### 英文アブストラクト (Abstract)
```text
This paper proposes a multi-agent cooperative exploration architecture to support research course navigation. While traditional academic recommendation systems struggle with complex prerequisite dependencies and diverse learner interests, our approach utilizes specialized autonomous agents that cooperatively discover, validate, and optimize feasible navigation paths. Experimental evaluation demonstrates the effectiveness and computational efficiency of the proposed method.
```

---

## 2. 本論文が主張する主な貢献（3点）

全エージェントは、第1章（はじめに）および第6章（おわりに）で以下の3点と完全に一致する主張を行うこと。

1. **貢献1（アーキテクチャ・手法の新規性 / C1）：**
   - 広域探索と制約充足の関心事を分離し，自律エージェント群が協調して動作するスケーラブルな探索パイプラインを設計した点（対応節: 3.1, 3.3 / 評価: 5.2）．
2. **貢献2（アルゴリズム・最適化の有用性 / C2）：**
   - 前提条件の不整合を探索初期段階で排除するプルーニング機構を実現し，無駄なLLM推論を抑制して計算効率を大幅に向上させた点（対応節: 3.4, 3.5 / 評価: 5.3）．
3. **貢献3（実証的知見・評価結果 / C3）：**
   - 大学シラバスデータを用いた実験を通じて，提案手法が従来手法と比較して処理時間を約56%短縮し，制約充足率98%以上を達成することを実証した点（対応節: 3.4 / 評価: 5.2, 5.3）．

---

## 3. 提案システムの設計構想とアーキテクチャ

* **設計思想：** 広域探索と厳格制約充足の関心事の分離（Separation of Concerns）。
* **主要コンポーネント：**
  * **サーベイ・エージェント（Survey Agent）：** ユーザーの入力（学習目標，関心分野，修得単位）に基づき候補コース群を広域探索。
  * **制約検証エージェント（Constraint Validator Agent）：** シラバスの前提科目要件および開講時期を照合し，依存関係の矛盾を検出・枝刈り。
  * **パス統合・最適化エージェント（Path Aggregator Agent）：** 制約を満たす部分パスを有向非巡回グラフ（DAG）として統合し，総合適合度スコア $S(P)$ を最大化する最適コース列を決定。
* **処理パイプライン：**
  1. ユーザー入力解析 $\to$ 2. ナレッジベース広域探索 $\to$ 3. 早期枝刈り制約充足 $\to$ 4. パス最適化 $\to$ 5. ナビゲーション提示

---

## 4. 評価実験のシナリオと想定データ

* **評価対象・環境：** 大学シラバスデータセット、比較対象手法（Exhaustive Search, Greedy, Baseline RAG）。
* **評価指標（メトリクス）：**
  1. 指標1（処理速度/レイテンシ）：処理時間（秒/ms）、APIコール削減率（約56%短縮）
  2. 指標2（精度/制約充足率）：制約充足率（Constraint Satisfaction Rate: 98%以上）
  3. 指標3（最適性スコア）：総合適合度スコア $S(P)$
* **想定される優位性（目標値）：**
  - ベースライン比で処理時間 約56% 短縮
  - 制約充足率 98% 以上維持

---

## 5. 用語集・表記統一ルール (Terminology Dictionary)

エージェント間での表記揺れを防止するため、以下の呼称で完全に統一する。

| 概念 | 正式表記（日本語） | 英語表記 / 略称 | 禁止・非推奨表現 |
| :--- | :--- | :--- | :--- |
| **自己の手法** | **提案手法** | Proposed Method | 本手法、我々の方式、当アプローチ |
| **自己のシステム** | **提案システム** | Proposed System | 本システム、開発ツール、自作アプリ |
| **本稿** | **本稿** / **本論文** | This paper | 本研究（文脈による）、当レポート |
| **エージェント** | **エージェント** | Agent | エージェント群、代理人 |
| **ナビゲーション** | **ナビゲーション** | Navigation | 案内、ナビ |
