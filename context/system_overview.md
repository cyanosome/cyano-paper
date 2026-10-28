# Course Navigator システム実装概要 (Single Source of Architecture & Code)

> [!IMPORTANT]
> 本ドキュメントは、隣接リポジトリ `external/course-navigator` に存在する実際の実装コード、
> DBスキーマ、Cypherクエリ、FastAPIエンドポイント、Agentワークフローを自動インデックス化したものである（Milestone 6.2.1 準拠）。
> 論文執筆エージェント（特に第3章・第4章を担当する `section_drafter`）は、推測を排して本仕様に完全に準拠して記述すること。

---

## 1. 全体インフラ・コンテナ構成 (`compose.yaml`)

本システムは Docker Compose によりマイクロサービス化されており、リバースプロキシ `Traefik v3.6` 配下の `gateway` 外部ネットワークで相互接続される。

| サービス名 | コンテナイメージ / ベース | ホスト/内部ポート | 主な役割 | Traefik ルーティング |
| :--- | :--- | :--- | :--- | :--- |
| **`proxy`** | `traefik:v3.6` | `80`, `443`, `8080` | L7リバースプロキシ / 自動TLS / エントリポイント | `Host(${DOMAIN})` |
| **`frontend`** | Node.js (Vite + React 19) | `5173` | 学生用対話UI / 時間割ビュー / 知識グラフ可視化 | `Host(${DOMAIN})` |
| **`backend`** | Python 3.14 (`uv`) | `8000` | FastAPI / Hybrid GraphRAG / Agent 探索 | `PathPrefix(/api)` (StripPrefix) |
| **`postgres`** | PostgreSQL 18 (`pgvector/pgvector:pg18`) | `5432` | シラバス正本マスター (SSOT) / テキスト埋め込み (HNSW) | 内部接続専用 |
| **`neo4j`** | `neo4j:5.x` + APOC | `7474` (HTTP), `7687` (Bolt) | 履修系統図 (トポロジー) / 前提関係・関連グラフ | `PathPrefix(/browser)` |
| **`ingestion`** | Python 3.14 (`uv`) | - (CLI / Batch) | シラバスPDF/Webフェッチ・LLM構造化・グラフ登録 | - |

---

## 2. データベース層の設計と多層モデル

### 2.1 PostgreSQL (Truth of Data: SSOT & pgvector)
- **データベースバージョン**: PostgreSQL 18 with `pgvector` extension (`01_enable_pgvector.sql`)
- **役割**: シラバス本文、単位数、開講期、担当教員、および `course_embeddings` (HNSWインデックスによるコサイン類似度探索) を一元管理。
- **主テーブル構造**:
  - `courses`: `id`, `code`, `title`, `credits`, `term`, `instructor`, `overview`, `objectives`, `prerequisites_text`
  - `course_embeddings`: `course_id` (FK), `embedding` (VECTOR, $d=1536$), `model_name`

### 2.2 Neo4j 知識グラフ (Curriculum Topology & APOC)
- **グラフモデル定義**:
  - **ノードラベル**: `(:Course)`, `(:Topic)`, `(:Field)`
  - **エッジ種別**:
    - `(:Course)-[:REQUIRES]->(:Course)`: 履修系統図に基づく前提・後続履修制約 ($E_{\text{pre}}$)
    - `(:Course)-[:RELATED_TO]->(:Course)`: シラバス概要に基づく概念的関連エッジ ($E_{\text{rel}}$)
    - `(:Course)-[:COVERS]->(:Topic)`: 科目がカバーする知識トピック
- **主要 Cypher クエリ (抜粋)**:
```cypher
// [1] 多段前提科目チェーン探索 (get_prerequisite_chain, max_hops=3)
MATCH (start:Course {code: $code})
MATCH path = (start)-[:REQUIRES_PREREQUISITE*1..3]->(prereq:Course)
WITH prereq, min(length(path)) AS hops, collect(relationships(path))[0] AS rels
RETURN prereq.code AS code, prereq.title AS title, hops ORDER BY hops DESC, code ASC
```

```cypher
// [2] 共通トピックによる関連科目探索 (get_related_by_topic)
MATCH (start:Course {code: $code})-[:COVERS_TOPIC]->(t:Topic)<-[:COVERS_TOPIC]-(other:Course)
WHERE other.code <> $code
WITH other, collect(DISTINCT t.name) AS shared_topics
RETURN other.code AS code, other.title AS title, shared_topics, size(shared_topics) AS shared_count
ORDER BY shared_count DESC, code ASC LIMIT $limit
```

---

## 3. バックエンド API & Agent アーキテクチャ (`backend/`)

### 3.1 ルーターおよびエンドポイント一覧

| カテゴリ | メソッド | パス | 関数名 | 概要 |
| :--- | :--- | :--- | :--- | :--- |
| `agent` | **`POST`** | `/test/agent` | `test_agent_query` | ハイブリッド履修探索エージェントの実行 (`static` / `mcp` ルート切替) |
| `integrated` | **`POST`** | `/test/integrated` | `test_integrated_insert` | PostgreSQL 正本および Neo4j 知識グラフへの同一 UUID 一括登録 |
| `integrated` | **`GET`** | `/test/integrated` | `test_integrated_search` | PostgreSQL と Neo4j を跨ぐ統合検索 |
| `neo4j` | **`POST`** | `/test/neo4j` | `test_neo4j_insert` | Neo4j 科目ノードおよび前提エッジの登録 |
| `neo4j` | **`GET`** | `/test/neo4j` | `test_neo4j_search` | Neo4j トポロジー検索 |
| `postgres` | **`POST`** | `/test/postgres` | `test_postgres_insert` | PostgreSQL シラバスおよび埋め込みベクトルの登録 |
| `postgres` | **`GET`** | `/test/postgres` | `test_postgres_search` | PostgreSQL キーワード・ベクトル検索 |

### 3.2 2-Phase ハイブリッド探索アルゴリズム (`backend/src/agent/`)

学生の自然言語入力 $q$ に対し、以下の 2段階（2-Phase）で履修パスを自律導出する：

```mermaid
flowchart TD
    Input["学生クエリ q<br/>（例: 自然言語処理の基礎を学びたい）"] --> Phase1["Phase 1: 意味的シード科目探索<br/>PostgreSQL + pgvector (ANN コサイン類似度)"]
    Phase1 --> SeedCourses["起点（シード）科目集合 C_seed<br/>（上位 K 件の候補科目）"]
    SeedCourses --> Phase2["Phase 2: トポロジートラバース & 制約充足<br/>Neo4j Cypher (REQUIRES / RELATED_TO)"]
    Phase2 --> Prune["未履修前提科目の充足・履修順序ソート (拓撲的ソート)"]
    Prune --> GroundedResponse["根拠付き履修提案パス P(c_target)<br/>（シラバス直接引用 Evidence 添付）"]
```

1. **Phase 1: 意味的シード科目特定**: 学生の興味・希望分野と各科目の `course_embeddings` をベクトル内積照合し、起点候補 $C_{\text{seed}}$ を取得。
2. **Phase 2: トポロジートラバース**: Neo4j 上で $C_{\text{seed}}$ から `REQUIRES*1..h` を後退探索し、前提履修条件を満たす実行可能パス $P(c_{\text{target}})$ を構築。
3. **エージェント根拠提示 (Evidence Grounding)**: 推薦された各科目について、シラバスの到達目標・履修条件の原文をプロンプトコンテキストへ注入し、ハルシネーションのない回答を生成。

---

## 4. データ取り込みパイプライン (`ingestion/`)

### 4.1 フェッチャー (`ingestion/src/fetchers/komazawa/`)
- **`fetch_data.py` (シラバス正本取得)**:
  - 駒澤大学公開シラバスデータ (`syllabus_information.js`, 約 35.2 MB, 全 6,803 科目) を HTTP ストリーミングで取得し、サイズ・べき等性検証を経て `data/raw/komazawa/` へ保存。
- **`fetch_curriculum.py` (履修系統図・分野コード PDF 取得)**:
  - 全7学部・各学科および全学共通科目の履修系統図・分野表（計 23 PDF ドキュメント）を自動取得し、SHA-256 ハッシュおよび HTTP ヘッダメタデータを `manifest.json` で版管理。

### 4.2 マルチスタイルパーサーと名寄せ (`ingestion/src/parsers/komazawa/`)
- **`parser.py` (シラバス構造化パーサー)**:
  - `syllabus_information.js` 内の非エスケープ制御文字を許容 (`strict=False`) して JSON 配列を抽出し、`subject` トークン列から開講年度トークン (`YYYY年`) および末尾の曜日・時限トークンを境界アンカーとして動的に位置特定し、全 6,803 件を欠損なく構造化 (`0 errors`)。
- **`curriculum_parser.py` (4様式ディスパッチ PDF パーサー)**:
  - `pypdf` の `visitor_text` コールバックでテキスト断片と変換行列座標 `(tm[4], tm[5])` を抽出し、学部別の図面様式に応じて4種の専用パーサーへ振り分け:
    1. **Style 1 (`curriculum_matrix_parser.py`, 11学科)**: 2次元マトリクス表から動的 X 座標境界 (`detect_year_boundaries`) で配当学年（1〜4年）を判定し、記号 (`■` 必修, `◆` 選択必修, `●` 選択) 単位で科目名・単位数・DP（ディプロマポリシー）対象項目・10桁カリキュラムコード・3桁分野コードを抽出。
    2. **Style 2 (`curriculum_block_parser.py`, 10学科)**: Y 座標行クラスタリング（許容誤差 4.0 pt）と X 座標学年判定を組み合わせ、正規化シラバス科目名辞書との最長一致探索で系統図ブロックから科目を抽出。
    3. **Style 3 (`curriculum_booklet_parser.py`)**: 全学共通科目冊子（8ページ）の部門・区分階層と科目一覧を抽出。
    4. **Style 4 (`areacode_parser.py`)**: `areacode.pdf` から 3桁分野コード (`SubjectFieldItem`: 大分類・中分類・小分類) マスタを抽出。
- **名寄せ（Entity Resolution）**:
  - Unicode NFKC 正規化およびローマ数字統一（`Ⅰ` $\rightarrow$ `I` 等）により、履修系統図上の科目ノードとシラバス正本の6桁科目コード (`matched_syllabus_codes`) を決定論的に紐付け。

### 4.3 抽出データスキーマ (`schema.py`, `curriculum_schema.py`)
- **`CourseSummary`** (Normalized syllabus summary record for a course.): `course_code`, `course_name`, `course_name_kana`, `instructor`, `instructor_kana`, `department`, `year`, `term`, `credits`, `day_of_week`, `period`, `text`, `raw_subject`
- **`SubjectFieldItem`** (Academic subject field code master record from areacode.pdf.): `code`, `category`, `field`, `subfield`
- **`CurriculumSubjectItem`** (Canonical curriculum subject extracted from curriculum tree PDF.): `id`, `name`, `raw_name`, `faculty`, `department`, `year`, `requirement_type`, `credits`, `dp_targets`, `curriculum_code`, `field_code`, `field_name`, `source_file`, `style`, `matched_syllabus_codes`, `match_status`
- **`DepartmentParseReport`** (Parsing summary for a single department PDF.): `id`, `faculty`, `department`, `filename`, `style`, `extracted_count`, `matched_count`, `unmatched_count`, `year_distribution`, `requirement_distribution`
- **`ParseReport`** (Overall curriculum parsing audit report.): `total_files_processed`, `total_subjects_extracted`, `total_syllabus_matches`, `overall_match_rate_pct`, `departments`

### 4.4 グラフローダー (`ingestion/src/graph/`)
- **`schema.py` & `loader.py` (`Neo4jLoader`)**:
  - `Course.code`, `Professor.name`, `Department.name` の一意性制約 (Uniqueness Constraint) を初期化。
  - `UNWIND $batch AS row` を用いた 1,000 件単位のバッチトランザクションにより、6,803 科目・1,026 教員・190 学部学科ノードおよび `[:TAUGHT_BY]`, `[:BELONGS_TO]` エッジを約 8.66 秒で高速 MERGE 投入。

```cypher
// [Ingestion Batch Query 1] UNWIND $batch AS row
UNWIND $batch AS row
MERGE (c:Course {code: row.course_code})
SET c.name = row.course_name,
    c.title = row.course_name,
    c.name_kana = row.course_name_kana,
    c.year = row.year,
    c.term = row.term,
    c.credits = row.credits,
    c.day_of_week = row.day_of_week,
    c.period = row.period,
    c.text = row.text

WITH c, row
WHERE row.instructor IS NOT NULL AND row.instructor <> ''
MERGE (p:Professor {name: row.instructor})
ON CREATE SET p.name_kana = row.instructor_kana
ON MATCH SET p.name_kana = coalesce(p.name_kana, row.instructor_kana)
MERGE (c)-[:TAUGHT_BY]->(p)

WITH c, row
WHERE row.department IS NOT NULL AND row.department <> ''
MERGE (d:Department {name: row.department})
MERGE (c)-[:BELONGS_TO]->(d)
```

---

## 5. 第3章・第4章執筆における活用指針

- **第3章（提案手法）での対応**:
  - 3.1 節で節 2 の 2層モデル（$C, E_{\text{pre}}, E_{\text{rel}}$）を数理的に定式化する。
  - 3.2 節で節 3.2 の 2-Phase ハイブリッド探索アルゴリズム（pgvector $\rightarrow$ Neo4j トポロジー）をステップ記述する。
  - 3.3 節で LLM 対話におけるシラバス直接引用（Evidence-grounded）のメカニズムを解説する。
- **第4章（システム実装）での対応**:
  - 4.1 節で節 1 のコンテナ構成（Traefik, React 19, FastAPI, PostgreSQL 18, Neo4j 5.x）を図表とともに記述する。
  - 4.2 節で節 4 のデータ取り込みパイプライン（PDF抽出 $\rightarrow$ LLM構造化 $\rightarrow$ DB格納）を記述する。
  - 4.3 節で節 3.1 のエンドポイント連携および UI での前提関係・時間割表示の工夫を客観的に記述する。

