# 実装

## 4.1 全体システム構成とコンテナ基盤
提案手法の検証に向け，対話型履修探索システム（Course Navigator）を実装した．Core i5-1235U，16 GB RAM 上に Docker Compose で基盤を構築した．構成を @fig:arch に，各層仕様を @tbl:tech に示す．

![提案システムの全体アーキテクチャ](assets/system_architecture.png){#fig:arch}

Table: 提案システムの主要技術スタックとコンテナ構成 {#tbl:tech}

| 層 | 採用技術 | 主な役割・仕様 |
| :--- | :--- | :--- |
| `proxy` | Traefik v3.6 | L7リバースプロキシ（`/`, `/api`） |
| `frontend` | React 19, TS | 対話UI，履修経路・出典表示 |
| `backend` | Python 3.14, ADK | 2-Phase探索，MCP，出典照合 |
| `postgres` | PostgreSQL 18 | 正本管理，1536次元HNSW索引 |
| `neo4j` | Neo4j 5.x | 系統図トポロジー，前提木探索 |
| `ingestion` | Python, `pypdf` | 4様式PDF解析，名寄せ，一括投入 |

PostgreSQLに正本・埋め込み表，Neo4jにノードとエッジ $E_{\text{pre}}, E_{\text{rel}}$ を配置した．

## 4.2 シラバス収集・知識グラフ構築パイプライン
`ingestion` 層は，公開シラバス（6,803科目）と系統図（23 PDF）を取得・構造化する．`pypdf` 座標から4様式パーサーで配当学年・区分を抽出する．NFKC正規化とローマ数字統一で6桁コードと名寄せし，PostgreSQL同期および Neo4j への `UNWIND` 一括投入（6,803科目を8.66秒で投入）を実現した．

## 4.3 履修探索エージェントと対話UIの統合実装
バックエンドは Google ADK で実装し，DB層の例外を `Envelope[T]` 型に畳み込み制御層から隔離した．エージェントには読取専用 `neo4j-mcp-server` と，SQL `ANY($1)` による最大20科目の一括詳細取得ツール `get_course_details` を配備した．React UI は回答文，探索経路，検証済み出典（`sources`），未検証警告（`unverified_codes`）を統合表示する[@ma_courseq_2021]．
