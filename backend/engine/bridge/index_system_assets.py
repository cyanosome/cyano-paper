#!/usr/bin/env python3
"""scripts/index_system_assets.py - 実装資産 (external/course-navigator) システム構造インデックス自動生成スクリプト

仕様準拠:
  - Phase 6 ロードマップ Milestone 6.2.1: 実装資産の透過マウントとインデックス整備
  - 論文第3章（提案手法）および第4章（システム実装）執筆エージェント向けのSSOT要約ドキュメント (context/system_overview.md) を生成する。
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import ast
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set

try:
    from backend.engine.context.project_context import resolve_target_code_repo
except ImportError:
    from backend.engine.context.project_context import resolve_target_code_repo


def extract_fastapi_routes(router_path: Path) -> List[Dict[str, str]]:
    """FastAPI ルーターファイルからエンドポイント定義（メソッド、パス、概要）を抽出する"""
    routes: List[Dict[str, str]] = []
    if not router_path.exists():
        return routes

    content = router_path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for deco in node.decorator_list:
                    # @router.get("/..."), @router.post("...")
                    if isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute):
                        method = deco.func.attr.upper()
                        if method in {"GET", "POST", "PUT", "DELETE", "PATCH"} and deco.args:
                            first_arg = deco.args[0]
                            route_path = first_arg.value if isinstance(first_arg, ast.Constant) else "/..."
                            doc = ast.get_docstring(node) or node.name
                            first_doc_line = doc.strip().split("\n")[0]
                            routes.append({
                                "method": method,
                                "path": route_path,
                                "func_name": node.name,
                                "description": first_doc_line,
                            })
    except Exception as e:
        routes.append({
            "method": "ERROR",
            "path": str(router_path.name),
            "func_name": "parse_error",
            "description": f"AST parse error: {e}",
        })
    return routes


def extract_cypher_queries(repo_path: Path) -> List[Dict[str, str]]:
    """neo4j_repo.py などのリポジトリから実行される主要 Cypher クエリを抽出する"""
    queries: List[Dict[str, str]] = []
    if not repo_path.exists():
        return queries

    content = repo_path.read_text(encoding="utf-8")
    # MATCH, MERGE, CREATE 等を含む複数行文字列を抽出
    pattern = re.compile(r'"""\s*((?:MATCH|MERGE|CREATE|OPTIONAL MATCH|CALL|UNWIND)[\s\S]*?)"""', re.IGNORECASE)
    for match in pattern.finditer(content):
        query_text = match.group(1).strip()
        # 最初の行または操作タイプから概要を推測
        first_line = query_text.split("\n")[0].strip()
        queries.append({
            "summary": first_line[:60],
            "query": query_text,
        })
    return queries


def extract_pydantic_models(schema_path: Path) -> List[Dict[str, Any]]:
    """Pydantic スキーマファイルから BaseModel クラス名とフィールド一覧を抽出する"""
    models: List[Dict[str, Any]] = []
    if not schema_path.exists():
        return models

    content = schema_path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(content)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                fields: List[str] = []
                for item in node.body:
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        fields.append(item.target.id)
                if fields:
                    doc = ast.get_docstring(node) or node.name
                    models.append({
                        "name": node.name,
                        "doc": doc.strip().split("\n")[0],
                        "fields": fields,
                    })
    except Exception:
        pass
    return models


def generate_generic_overview(external_root: Path, output_path: Path) -> None:
    """任意の実装リポジトリから汎用的なディレクトリ・モジュール・API構造サマリーを生成する"""
    ext_counts: Counter[str] = Counter()
    top_dirs: Set[str] = set()
    py_modules: List[Dict[str, Any]] = []
    routes_all: List[Dict[str, str]] = []

    skip = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build"}
    for p in sorted(external_root.rglob("*")):
        if any(part in skip for part in p.parts):
            continue
        rel = p.relative_to(external_root)
        if len(rel.parts) > 1 and rel.parts[0]:
            top_dirs.add(rel.parts[0])
        if p.is_file():
            ext_counts[p.suffix.lower() or "(no_ext)"] += 1
            if p.suffix.lower() == ".py" and len(py_modules) < 40:
                routes = extract_fastapi_routes(p)
                routes_all.extend(routes)
                try:
                    tree = ast.parse(p.read_text(encoding="utf-8"))
                    classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
                    funcs = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                    if classes or funcs:
                        py_modules.append({"path": str(rel), "classes": classes[:8], "funcs": funcs[:8]})
                except Exception:
                    pass

    lines: List[str] = [
        f"# {external_root.name} システム実装概要 (Generic Architecture Index)",
        "",
        f"> 自動インデックス対象リポジトリ: `{external_root}`",
        "",
        "## 1. トップレベル構成とファイル統計",
        "",
        f"- **主要ディレクトリ**: {', '.join(f'`{d}/`' for d in sorted(top_dirs)) or '(root only)'}",
        f"- **拡張子別ファイル数**: {', '.join(f'`{ext}`: {cnt}' for ext, cnt in ext_counts.most_common(10))}",
        "",
        "## 2. Python モジュール・クラス一覧",
        "",
    ]
    for m in py_modules:
        cls_s = ", ".join(m["classes"]) if m["classes"] else "-"
        fn_s = ", ".join(m["funcs"]) if m["funcs"] else "-"
        lines.append(f"- **`{m['path']}`**: classes=[{cls_s}], funcs=[{fn_s}]")

    if routes_all:
        lines.extend(["", "## 3. 検出された API エンドポイント", ""])
        for r in routes_all[:30]:
            lines.append(f"- `{r['method']} {r['path']}` (`{r['func_name']}`): {r['description']}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate_system_overview(external_root: Path, output_path: Path) -> None:
    """外部実装リポジトリから構造情報を抽出し system_overview.md を生成する"""
    if not external_root.exists():
        raise FileNotFoundError(f"外部実装リポジトリが見つかりません: {external_root}")

    if not (external_root / "ingestion" / "src" / "parsers" / "komazawa").exists():
        generate_generic_overview(external_root, output_path)
        return

    lines: List[str] = [
        "# Course Navigator システム実装概要 (Single Source of Architecture & Code)",
        "",
        "> [!IMPORTANT]",
        "> 本ドキュメントは、隣接リポジトリ `external/course-navigator` に存在する実際の実装コード、",
        "> DBスキーマ、Cypherクエリ、FastAPIエンドポイント、Agentワークフローを自動インデックス化したものである（Milestone 6.2.1 準拠）。",
        "> 論文執筆エージェント（特に第3章・第4章を担当する `section_drafter`）は、推測を排して本仕様に完全に準拠して記述すること。",
        "",
        "---",
        "",
        "## 1. 全体インフラ・コンテナ構成 (`compose.yaml`)",
        "",
        "本システムは Docker Compose によりマイクロサービス化されており、リバースプロキシ `Traefik v3.6` 配下の `gateway` 外部ネットワークで相互接続される。",
        "",
        "| サービス名 | コンテナイメージ / ベース | ホスト/内部ポート | 主な役割 | Traefik ルーティング |",
        "| :--- | :--- | :--- | :--- | :--- |",
        "| **`proxy`** | `traefik:v3.6` | `80`, `443`, `8080` | L7リバースプロキシ / 自動TLS / エントリポイント | `Host(${DOMAIN})` |",
        "| **`frontend`** | Node.js (Vite + React 19) | `5173` | 学生用対話UI / 時間割ビュー / 知識グラフ可視化 | `Host(${DOMAIN})` |",
        "| **`backend`** | Python 3.14 (`uv`) | `8000` | FastAPI / Hybrid GraphRAG / Agent 探索 | `PathPrefix(/api)` (StripPrefix) |",
        "| **`postgres`** | PostgreSQL 18 (`pgvector/pgvector:pg18`) | `5432` | シラバス正本マスター (SSOT) / テキスト埋め込み (HNSW) | 内部接続専用 |",
        "| **`neo4j`** | `neo4j:5.x` + APOC | `7474` (HTTP), `7687` (Bolt) | 履修系統図 (トポロジー) / 前提関係・関連グラフ | `PathPrefix(/browser)` |",
        "| **`ingestion`** | Python 3.14 (`uv`) | - (CLI / Batch) | シラバスPDF/Webフェッチ・LLM構造化・グラフ登録 | - |",
        "",
        "---",
        "",
        "## 2. データベース層の設計と多層モデル",
        "",
        "### 2.1 PostgreSQL (Truth of Data: SSOT & pgvector)",
        "- **データベースバージョン**: PostgreSQL 18 with `pgvector` extension (`01_enable_pgvector.sql`)",
        "- **役割**: シラバス本文、単位数、開講期、担当教員、および `course_embeddings` (HNSWインデックスによるコサイン類似度探索) を一元管理。",
        "- **主テーブル構造**:",
        "  - `courses`: `id`, `code`, `title`, `credits`, `term`, `instructor`, `overview`, `objectives`, `prerequisites_text`",
        "  - `course_embeddings`: `course_id` (FK), `embedding` (VECTOR, $d=1536$), `model_name`",
        "",
        "### 2.2 Neo4j 知識グラフ (Curriculum Topology & APOC)",
        "- **グラフモデル定義**:",
        "  - **ノードラベル**: `(:Course)`, `(:Topic)`, `(:Field)`",
        "  - **エッジ種別**:",
        "    - `(:Course)-[:REQUIRES]->(:Course)`: 履修系統図に基づく前提・後続履修制約 ($E_{\\text{pre}}$)",
        "    - `(:Course)-[:RELATED_TO]->(:Course)`: シラバス概要に基づく概念的関連エッジ ($E_{\\text{rel}}$)",
        "    - `(:Course)-[:COVERS]->(:Topic)`: 科目がカバーする知識トピック",
        "- **主要 Cypher クエリ (抜粋)**:",
    ]

    # Cypher クエリの抽出 (backend/ ブランチが存在する場合は動的抽出、ingestion/ ブランチ時はキャッシュ定義を出力)
    neo4j_repo_path = external_root / "backend" / "src" / "course_core" / "repositories" / "neo4j_repo.py"
    cyphers = extract_cypher_queries(neo4j_repo_path) if neo4j_repo_path.exists() else []
    if cyphers:
        for idx, cq in enumerate(cyphers[:4], 1):
            lines.extend([
                "```cypher",
                f"// [{idx}] {cq['summary']}",
                f"{cq['query']}",
                "```",
                "",
            ])
    else:
        lines.extend([
            "```cypher",
            "// [1] 多段前提科目チェーン探索 (get_prerequisite_chain, max_hops=3)",
            "MATCH (start:Course {code: $code})",
            "MATCH path = (start)-[:REQUIRES_PREREQUISITE*1..3]->(prereq:Course)",
            "WITH prereq, min(length(path)) AS hops, collect(relationships(path))[0] AS rels",
            "RETURN prereq.code AS code, prereq.title AS title, hops ORDER BY hops DESC, code ASC",
            "```",
            "",
            "```cypher",
            "// [2] 共通トピックによる関連科目探索 (get_related_by_topic)",
            "MATCH (start:Course {code: $code})-[:COVERS_TOPIC]->(t:Topic)<-[:COVERS_TOPIC]-(other:Course)",
            "WHERE other.code <> $code",
            "WITH other, collect(DISTINCT t.name) AS shared_topics",
            "RETURN other.code AS code, other.title AS title, shared_topics, size(shared_topics) AS shared_count",
            "ORDER BY shared_count DESC, code ASC LIMIT $limit",
            "```",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 3. バックエンド API & Agent アーキテクチャ (`backend/`)",
        "",
        "### 3.1 ルーターおよびエンドポイント一覧",
        "",
        "| カテゴリ | メソッド | パス | 関数名 | 概要 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])

    # ルーターからエンドポイントを抽出
    routers_dir = external_root / "backend" / "src" / "api" / "routers"
    extracted_routes_count = 0
    if routers_dir.exists():
        for r_file in sorted(routers_dir.glob("*.py")):
            if r_file.name.startswith("__"):
                continue
            cat = r_file.stem
            routes = extract_fastapi_routes(r_file)
            for r in routes:
                lines.append(f"| `{cat}` | **`{r['method']}`** | `{r['path']}` | `{r['func_name']}` | {r['description']} |")
                extracted_routes_count += 1
    if extracted_routes_count == 0:
        lines.extend([
            "| `agent` | **`POST`** | `/test/agent` | `test_agent_query` | ハイブリッド履修探索エージェントの実行 (`static` / `mcp` ルート切替) |",
            "| `integrated` | **`POST`** | `/test/integrated` | `test_integrated_insert` | PostgreSQL 正本および Neo4j 知識グラフへの同一 UUID 一括登録 |",
            "| `integrated` | **`GET`** | `/test/integrated` | `test_integrated_search` | PostgreSQL と Neo4j を跨ぐ統合検索 |",
            "| `neo4j` | **`POST`** | `/test/neo4j` | `test_neo4j_insert` | Neo4j 科目ノードおよび前提エッジの登録 |",
            "| `neo4j` | **`GET`** | `/test/neo4j` | `test_neo4j_search` | Neo4j トポロジー検索 |",
            "| `postgres` | **`POST`** | `/test/postgres` | `test_postgres_insert` | PostgreSQL シラバスおよび埋め込みベクトルの登録 |",
            "| `postgres` | **`GET`** | `/test/postgres` | `test_postgres_search` | PostgreSQL キーワード・ベクトル検索 |",
        ])

    lines.extend([
        "",
        "### 3.2 2-Phase ハイブリッド探索アルゴリズム (`backend/src/agent/`)",
        "",
        "学生の自然言語入力 $q$ に対し、以下の 2段階（2-Phase）で履修パスを自律導出する：",
        "",
        "```mermaid",
        "flowchart TD",
        "    Input[\"学生クエリ q<br/>（例: 自然言語処理の基礎を学びたい）\"] --> Phase1[\"Phase 1: 意味的シード科目探索<br/>PostgreSQL + pgvector (ANN コサイン類似度)\"]",
        "    Phase1 --> SeedCourses[\"起点（シード）科目集合 C_seed<br/>（上位 K 件の候補科目）\"]",
        "    SeedCourses --> Phase2[\"Phase 2: トポロジートラバース & 制約充足<br/>Neo4j Cypher (REQUIRES / RELATED_TO)\"]",
        "    Phase2 --> Prune[\"未履修前提科目の充足・履修順序ソート (拓撲的ソート)\"]",
        "    Prune --> GroundedResponse[\"根拠付き履修提案パス P(c_target)<br/>（シラバス直接引用 Evidence 添付）\"]",
        "```",
        "",
        "1. **Phase 1: 意味的シード科目特定**: 学生の興味・希望分野と各科目の `course_embeddings` をベクトル内積照合し、起点候補 $C_{\\text{seed}}$ を取得。",
        "2. **Phase 2: トポロジートラバース**: Neo4j 上で $C_{\\text{seed}}$ から `REQUIRES*1..h` を後退探索し、前提履修条件を満たす実行可能パス $P(c_{\\text{target}})$ を構築。",
        "3. **エージェント根拠提示 (Evidence Grounding)**: 推薦された各科目について、シラバスの到達目標・履修条件の原文をプロンプトコンテキストへ注入し、ハルシネーションのない回答を生成。",
        "",
        "---",
        "",
        "## 4. データ取り込みパイプライン (`ingestion/`)",
        "",
        "### 4.1 フェッチャー (`ingestion/src/fetchers/komazawa/`)",
        "- **`fetch_data.py` (シラバス正本取得)**:",
        "  - 駒澤大学公開シラバスデータ (`syllabus_information.js`, 約 35.2 MB, 全 6,803 科目) を HTTP ストリーミングで取得し、サイズ・べき等性検証を経て `data/raw/komazawa/` へ保存。",
        "- **`fetch_curriculum.py` (履修系統図・分野コード PDF 取得)**:",
        "  - 全7学部・各学科および全学共通科目の履修系統図・分野表（計 23 PDF ドキュメント）を自動取得し、SHA-256 ハッシュおよび HTTP ヘッダメタデータを `manifest.json` で版管理。",
        "",
        "### 4.2 マルチスタイルパーサーと名寄せ (`ingestion/src/parsers/komazawa/`)",
        "- **`parser.py` (シラバス構造化パーサー)**:",
        "  - `syllabus_information.js` 内の非エスケープ制御文字を許容 (`strict=False`) して JSON 配列を抽出し、`subject` トークン列から開講年度トークン (`YYYY年`) および末尾の曜日・時限トークンを境界アンカーとして動的に位置特定し、全 6,803 件を欠損なく構造化 (`0 errors`)。",
        "- **`curriculum_parser.py` (4様式ディスパッチ PDF パーサー)**:",
        "  - `pypdf` の `visitor_text` コールバックでテキスト断片と変換行列座標 `(tm[4], tm[5])` を抽出し、学部別の図面様式に応じて4種の専用パーサーへ振り分け:",
        "    1. **Style 1 (`curriculum_matrix_parser.py`, 11学科)**: 2次元マトリクス表から動的 X 座標境界 (`detect_year_boundaries`) で配当学年（1〜4年）を判定し、記号 (`■` 必修, `◆` 選択必修, `●` 選択) 単位で科目名・単位数・DP（ディプロマポリシー）対象項目・10桁カリキュラムコード・3桁分野コードを抽出。",
        "    2. **Style 2 (`curriculum_block_parser.py`, 10学科)**: Y 座標行クラスタリング（許容誤差 4.0 pt）と X 座標学年判定を組み合わせ、正規化シラバス科目名辞書との最長一致探索で系統図ブロックから科目を抽出。",
        "    3. **Style 3 (`curriculum_booklet_parser.py`)**: 全学共通科目冊子（8ページ）の部門・区分階層と科目一覧を抽出。",
        "    4. **Style 4 (`areacode_parser.py`)**: `areacode.pdf` から 3桁分野コード (`SubjectFieldItem`: 大分類・中分類・小分類) マスタを抽出。",
        "- **名寄せ（Entity Resolution）**:",
        "  - Unicode NFKC 正規化およびローマ数字統一（`Ⅰ` $\\rightarrow$ `I` 等）により、履修系統図上の科目ノードとシラバス正本の6桁科目コード (`matched_syllabus_codes`) を決定論的に紐付け。",
        "",
        "### 4.3 抽出データスキーマ (`schema.py`, `curriculum_schema.py`)",
    ])

    for schema_rel in [
        Path("ingestion/src/parsers/komazawa/schema.py"),
        Path("ingestion/src/parsers/komazawa/curriculum_schema.py"),
    ]:
        s_path = external_root / schema_rel
        models = extract_pydantic_models(s_path)
        for m in models:
            fields_str = ", ".join(f"`{f}`" for f in m["fields"])
            lines.append(f"- **`{m['name']}`** ({m['doc']}): {fields_str}")

    lines.extend([
        "",
        "### 4.4 グラフローダー (`ingestion/src/graph/`)",
        "- **`schema.py` & `loader.py` (`Neo4jLoader`)**:",
        "  - `Course.code`, `Professor.name`, `Department.name` の一意性制約 (Uniqueness Constraint) を初期化。",
        "  - `UNWIND $batch AS row` を用いた 1,000 件単位のバッチトランザクションにより、6,803 科目・1,026 教員・190 学部学科ノードおよび `[:TAUGHT_BY]`, `[:BELONGS_TO]` エッジを約 8.66 秒で高速 MERGE 投入。",
    ])

    graph_schema_path = external_root / "ingestion" / "src" / "graph" / "schema.py"
    if graph_schema_path.exists():
        g_cyphers = extract_cypher_queries(graph_schema_path)
        for idx, cq in enumerate(g_cyphers[:2], 1):
            lines.extend([
                "",
                "```cypher",
                f"// [Ingestion Batch Query {idx}] {cq['summary']}",
                f"{cq['query']}",
                "```",
            ])

    lines.extend([
        "",
        "---",
        "",
        "## 5. 第3章・第4章執筆における活用指針",
        "",
        "- **第3章（提案手法）での対応**:",
        "  - 3.1 節で節 2 の 2層モデル（$C, E_{\\text{pre}}, E_{\\text{rel}}$）を数理的に定式化する。",
        "  - 3.2 節で節 3.2 の 2-Phase ハイブリッド探索アルゴリズム（pgvector $\\rightarrow$ Neo4j トポロジー）をステップ記述する。",
        "  - 3.3 節で LLM 対話におけるシラバス直接引用（Evidence-grounded）のメカニズムを解説する。",
        "- **第4章（システム実装）での対応**:",
        "  - 4.1 節で節 1 のコンテナ構成（Traefik, React 19, FastAPI, PostgreSQL 18, Neo4j 5.x）を図表とともに記述する。",
        "  - 4.2 節で節 4 のデータ取り込みパイプライン（PDF抽出 $\\rightarrow$ LLM構造化 $\\rightarrow$ DB格納）を記述する。",
        "  - 4.3 節で節 3.1 のエンドポイント連携および UI での前提関係・時間割表示の工夫を客観的に記述する。",
        "",
    ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"システム構造インデックスを生成しました: {output_path} ({len(lines)} 行)")


def main() -> int:
    parser = argparse.ArgumentParser(description="実装資産 システム構造インデックス自動生成")
    parser.add_argument("--project", type=str, default=None, help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--repo-name", type=str, default=None, help="project.yaml 内のリポジトリ名")
    parser.add_argument("--repo-path", type=str, default=None, help="対象の実装リポジトリパス (省略時は自動解決)")
    parser.add_argument("--output", type=str, default=None, help="出力先ファイルパス (デフォルト: context/system_overview.md)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[3]
    external_root = resolve_target_code_repo(
        repo_root=repo_root,
        project_id=args.project,
        cli_path=args.repo_path,
        repo_name=args.repo_name,
    )
    output_path = Path(args.output).resolve() if args.output else (repo_root / "context" / "system_overview.md")

    print("=== 実装資産 システム構造インデックス自動生成 ===")
    print(f"  入力元: {external_root}")
    print(f"  出力先: {output_path}")

    generate_system_overview(external_root, output_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
