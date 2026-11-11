# Course Navigator システム実装概要 (Single Source of Architecture & Code)

> [!IMPORTANT]
> 本ドキュメントは、実装リポジトリ `C:\dev\course-navigator` の実際の実装コード、
> DBスキーマ、Cypherクエリ、FastAPIエンドポイント、Frontend（React 19）コンポーネント、
> および Ingestion パイプラインを構造化した最新の単一真実源（SSOT）である。
> 論文執筆エージェント（特に第3章・第4章を担当する `section_drafter`）は、推測を排して本仕様に完全に準拠して記述すること。

---

## 1. 全体インフラ・コンテナ構成 (`compose.yaml`)

本システムは Docker Compose によりマイクロサービス化されており、リバースプロキシ `Traefik v3.6` 配下の `gateway` 外部ネットワークで相互接続される。
全サービスはコンテナ間内部通信および Traefik 経由で透過的にルーティングされる。

| サービス名 | コンテナイメージ / ベース | ホスト/内部ポート | 主な役割 | Traefik ルーティング |
| :--- | :--- | :--- | :--- | :--- |
| **`proxy`** | `traefik:v3.6` | `80`, `443`, `8080` | L7リバースプロキシ / 自動TLS / エントリポイント | `Host(${DOMAIN})` |
| **`frontend`** | Node.js (Vite + React 19) | `5173` | 学生用対話UI / 診断UI / 履修台帳・制約チェック / 時間割 | `Host(${DOMAIN})` |
| **`backend`** | Python 3.14 (`uv`) | `8000` | FastAPI / Cypher 3モード検索 / LLM Agent / Dual-prefix | `PathPrefix(/api)` および直下 |
| **`postgres`** | PostgreSQL 18 (`pgvector/pgvector:pg18`) | `5432` | シラバス正本マスター (SSOT) / テキスト埋め込み (HNSW) | 内部接続専用 (`coursenavigator`) |
| **`neo4j`** | `neo4j:5.26-community` + APOC | `7474` (HTTP), `7687` (Bolt) | 履修系統図 (トポロジー) / 前提DAG / SIMILAR_TO | `PathPrefix(/browser)` |
| **`ingestion`** | Python 3.14 (`uv`) | - (CLI / Batch) | 関西大シラバス抽出・Gemini埋め込み・グラフ登録 | 独立パイプライン |

---

## 2. データベース層の設計と多層モデル

### 2.1 PostgreSQL (Truth of Data: SSOT & pgvector)
- **データベースバージョン**: PostgreSQL 18 with `pgvector` extension
- **役割**: シラバス本文、単位数、開講期、担当教員、履修要件区分、および `course_embeddings` (HNSWインデックスによるコサイン類似度探索) を一元管理する単一真実源。
- **主テーブル構造**:
  - `courses`: `id` (SERIAL / UUID), `syllabus_id` (VARCHAR(20), 関西大キー), `course_code`, `title`, `credits`, `term` (開講学期), `year_range` (配当年次), `instructor`, `overview`, `objectives`, `prerequisites_text`
  - `course_requirements`: `syllabus_id` (FK), `requirement_category` (卒業要件区分), `credit_category`
  - `eval_kansai_embeddings`: `syllabus_id` (PRIMARY KEY REFERENCES courses), `embedding` (VECTOR, $d=768$, `gemini-embedding-001`), `text_sha256`, `model`
  - **HNSW インデックス**: `idx_eval_kansai_embeddings_hnsw` on `eval_kansai_embeddings USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)`

### 2.2 Neo4j 知識グラフ (Curriculum Topology & APOC)
- **グラフモデル定義 (関西大学 環境都市工学部 1,029 科目モデル)**:
  - **ノードラベル**:
    - `(:Course)`: 1,029 件（`syllabus_id`, `course_code`, `title`, `credits`, `semester`, `embedding`）
    - `(:CourseGroup)`: 18 件（履修要覧上の公式科目群：応用化学工学系、材料エネルギー系、共通教養等）
    - `(:RequirementCategory)`: 履修要覧に基づく卒業要件区分ノード
  - **エッジ種別**:
    - `(:Course)-[:REQUIRES_PREREQUISITE]->(:Course)`: 直接前提条件エッジ（3種・直接依存）
    - `(:CourseGroup)-[:PREREQUISITE_FOR]->(:CourseGroup)`: 履修系統図に基づく科目群間前提 DAG エッジ（22本）
    - `(:Course)-[:BELONGS_TO_GROUP]->(:CourseGroup)`: 科目と履修系統図科目群との所属エッジ（65本）
    - `(:Course)-[:CLASSIFIED_AS]->(:RequirementCategory)`: 卒業要件区分エッジ（136本）
    - `(:Course)-[:SIMILAR_TO {score}]->(:Course)`: 埋め込みコサイン類似度 $\ge 0.70$ に基づく事前計算類似エッジ（5,145本）
- **ベクトルインデックス**: `course_embedding_index` on `Course(embedding)` (768次元, Cosine)
- **全文検索インデックス**: `eval_kansai_fulltext` on `Course(title, overview, objectives)` (analyzer: `cjk`)

---

## 3. バックエンド API & Cypher 3モード検索 (`backend/`)

### 3.1 ルーターおよびエンドポイント構成 (Dual-prefix 登録)
FastAPI アプリケーション（`backend/src/api/main.py`）は、Traefik 環境（`/api` を剥離）および Vite プロキシ環境（`/api` を付与）の双方に対応するため、全ルーターを直接パスおよび `/api` プレフィックスの双方に登録している。

| ルーター | プレフィックス | 主なエンドポイント | 役割 |
| :--- | :--- | :--- | :--- |
| **`navi`** | `/navi` | `POST /navi/search`<br>`GET /navi/department`<br>`GET /navi/courses/{id}` | フロントエンド NaviApp 向け集約 API（科目一覧・詳細・系統図展開） |
| **`search`** | `/search` | `POST /search/hybrid`<br>`POST /search/similarity`<br>`POST /search/graph` | Cypher 3モード検索（Hybrid / Similarity / Pure Graph）の実行口 |
| **`diagnose`** | `/diagnose` | `POST /diagnose/quiz`<br>`POST /diagnose/plan` | 診断アンケート回答に基づく 1年春〜3年秋の推奨履修プラン自動生成 |
| **`assist`** | `/assist` | `POST /assist/ask`<br>`POST /assist/plan_refine` | LLM アシスタント（自然言語対話検索およびプラン微修正、MCPツール連携） |
| **`research`** | `/research` | `POST /research/events`<br>`GET /research/variants` | 被験者実験・ログ収集 API（イベント追跡・A/B 画面変種制御） |
| **`catalog`** | `/catalog` | `GET /catalog/courses`<br>`GET /catalog/groups` | カタログ参照・科目群一覧 API |
| **`agent`** | `/agent` | `POST /agent/query` | LangGraph / MCP 協調探索エージェント |
| **`postgres`** | `/postgres` | `GET /postgres/search` | PostgreSQL 側キーワード・ベクトル検索 |
| **`neo4j`** | `/neo4j` | `GET /neo4j/search` | Neo4j 側トポロジー検索 |
| **`integrated`**| `/integrated` | `GET /integrated/search` | PostgreSQL × Neo4j 統合クロス検索 |

### 3.2 Cypher 3モード検索リポジトリ (`cypher_search_repo.py`)

`backend/src/course_core/repositories/cypher_search_repo.py` は、以下の 3 つの直交探索モードを提供する：

#### [Mode A] Hybrid GraphRAG (`_QUERY_HYBRID_TEMPLATE`)
ベクトル類似度検索で起点ノード（シード）を特定し、1 クエリ内で前提依存関係（1..$h$ ホップ）および卒業要件区分を結合展開する。
```cypher
CALL db.index.vector.queryNodes('course_embedding_index', $candidate_limit, $query_embedding)
YIELD node AS seed, score
WITH coalesce(seed.course_code, seed.code, elementId(seed)) AS course_code, seed, score
ORDER BY score DESC
WITH course_code, head(collect(seed)) AS seed, max(score) AS score
ORDER BY score DESC LIMIT $top_k
OPTIONAL MATCH path = (seed)-[:REQUIRES_PREREQUISITE*1..{max_depth}]->(prereq:Course)
OPTIONAL MATCH (seed)-[:CLASSIFIED_AS]->(req:RequirementCategory)
WITH seed, score,
     collect(DISTINCT req.name) AS req_names,
     collect(DISTINCT {
         code: coalesce(prereq.course_code, prereq.code, ''),
         title: coalesce(prereq.title, prereq.name, ''),
         credits: prereq.credits,
         term: coalesce(prereq.semester, ''),
         depth: length(path)
     }) AS raw_prereqs
RETURN coalesce(seed.course_code, seed.code, '') AS code,
       coalesce(seed.title, seed.name, '') AS title,
       seed.credits AS credits,
       coalesce(seed.semester, '') AS term,
       score, prerequisites
ORDER BY score DESC;
```

#### [Mode B] Similarity / Vector Edge Search (`_QUERY_SIMILARITY_TEMPLATE`)
指定されたシード科目から `SIMILAR_TO` エッジ（コサイン類似度 $\ge 0.70$）をトラバースし、類似科目の前提ツリーおよび要件区分を取得する。

#### [Mode C] Pure Graph Search (`_QUERY_PURE_GRAPH_TEMPLATE`)
ベクトルを用いず、科目名・シラバスコードの完全一致または CJK 全文検索からシードを抽出し、純粋なトポロジー探索（`[:REQUIRES_PREREQUISITE*1..{max_depth}]`）を展開する。

---

## 4. フロントエンド UI アーキテクチャ (`frontend/`)

React 19 + TypeScript + Vite で構築され、コンペティション（U-a: 「左で作り、右で確かめる」）を経て採用された UX 設計に基づく。

```mermaid
flowchart LR
    subgraph LeftPane["左ペイン: プラン構築・対話 (Creator)"]
        Diagnose["診断画面 (DiagnoseScreen)<br/>興味・学習スタイル・不安分野"]
        Plan["学期別プランエディタ (PlanScreen)<br/>1年春〜3年秋の履修枠"]
        Timetable["時間割グリッド (TimetableGrid)<br/>曜日・時限の配当・空き時間"]
        AiRefine["AI 微修正対話 (PlanAi)<br/>自然言語での制約修正依頼"]
    end

    subgraph RightPane["右ペイン: リアルタイム検証 (Validator)"]
        Ledger["履修台帳 (Ledger)<br/>卒業要件・区分別単位集計"]
        Status["制約チェックパネル (StatusPanel)<br/>・単位数上限 (credits)<br/>・時間割重複 (no_overlap)<br/>・空き時間制約 (free_slot)<br/>・系統図基幹保持 (group_count)"]
    end

    Diagnose --> Plan
    Plan <--> Ledger & Status
    AiRefine --> Plan
```

### 4.1 主要コンポーネント構成
1. **`NaviApp` (`NaviApp.tsx`)**:
   アプリケーション全体のルートコンポーネント。画面スタック遷移、研究ログイベント発行、被験者実験バリアント制御（`variant.ts`）を統括。
2. **`DiagnoseScreen` (`DiagnoseScreen.tsx` / `diagnose-ui`)**:
   学生の関心分野（材料、有機、プラント等）、学習スタイル（実験、講義、演習）、苦手分野（数学、化学）、希望空き曜日を入力する診断アンケート。回答から LLM を介さずルールベースで 1年春〜3年秋の推奨初期プランを一括生成する。
3. **`PlanScreen` & `PlanLayout` (`PlanScreen.tsx`, `PlanLayout.tsx`)**:
   「左で作り、右で確かめる」2 ペイン UI。
   - **左ペイン**: 学期別の科目リスト（`PlanCourseBody`）、時間割配置（`TimetableGrid`）、手動追加・削除（`AddOthers`）、および別クラス振替ツール（`useClassMoves`）。
   - **右ペイン**: 履修台帳（`Ledger`）と制約チェック一覧（`StatusPanel`）。
4. **`PlanAi` (`PlanAi.tsx`)**:
   自然言語によるプラン微修正欄（V31 変種で提供）。「月曜のバイトを空けたい」「電磁気学１を追加したい」といったプロンプトを受け取り、バックエンドの診断候補から実在科目を照合・選定して修正案（追加/削除）を提示する。
5. **`HistoryScreen` & `PastTermScreen` (`HistoryScreen.tsx` / `term-history-ui`)**:
   既修得科目を学期別に登録・表示し、前提条件充足判定（`S_taken`）の入力基盤を提供する。
6. **デザインシステム & アクセシビリティ検証**:
   関西大学向けフォント（`mplus1p`）の最適化、専用デザインチェックツール（`check_contrast.py`, `check_font.py`, `check_banlist.py`）により、厳格なコントラスト比および UI 規約を維持。

---

## 5. データ取り込みパイプライン (`ingestion/`)

関西大学 環境都市工学部（2026年度開講 1,029 科目）を対象としたデータ抽出・埋め込み生成・DB 登録パイプライン。

1. **シラバス抽出 (`courses_detail.json`)**:
   関西大学公開シラバスから 1,029 科目の科目名、配当年次、開講期、単位数、講義概要、到達目標、授業計画を正規化抽出。
2. **履修系統図・卒業要件解析 (`bulletin_cee_requirements.json`, `curriculum_group_graph.json`)**:
   履修要覧から卒業要件 136 件、履修系統図から科目群 18 ノードおよび科目群間前提 DAG エッジ 22 本を構造化。
3. **埋め込みベクトル生成 (`embedding_generator.py`)**:
   `gemini-embedding-001`（768 次元、L2 正規化）を使用し、全 1,029 科目のテキスト埋め込みを一括生成。SHA-256 ハッシュを固定したスナップショット（`course_embeddings.json`）を作成し、PostgreSQL と Neo4j の双方にビット単位で同一のベクトルを同期投入。
4. **トポロジー・類似エッジ構築 (`verify/similarity.py`)**:
   埋め込みコサイン類似度 $\ge 0.70$ の上位 5 科目を抽出し、5,145 本の `SIMILAR_TO` エッジを Neo4j 上にバッチ投入。
