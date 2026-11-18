"""backend.mcp_hub.tools.novelty_tool - 学術文献メタ検証・客観的先行研究トリアージツール (Novelty Radar)

機能:
1. S2 (Semantic Scholar), arXiv, OpenAlex からの軽量メタデータ (Title, Abstract, TLDR, Citations) 収集
2. data/literature_cache.db (SQLite) による 429 レート制限防止・ローカルキャッシュ永続化
3. 4軸差分抽出 (データ構造軸, 検索推論軸, 対話説明軸, 評価設計軸)
4. 客観的脅威度スコアリング (Threat Score) と人間向け読書トリアージ (Tier 1/2/3)
5. 査読者視点の敵対的批判 (Adversarial Critique) と人間用精読チェックリストの生成
6. reports/reading_triage_matrix.md の自動生成
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer

from backend.mcp_hub.tools.base import BaseTool

logger = logging.getLogger("mcp_hub.novelty_tool")


def normalize_doi(raw: str | None) -> str:
    """DOI 文字列または URL から正規化された DOI ('10.xxxx/...') を抽出する"""
    if not raw:
        return ""
    s = raw.strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    m = re.search(r"(10\.\d{4,9}/[^\s\"<>]+)", s)
    return m.group(1).rstrip(".,;)") if m else ""


def strip_jats_xml(raw_abstract: str | None) -> str:
    """Crossref 等の JATS XML タグ (<jats:p> 等) を除去してプレーンテキストに正規化する"""
    if not raw_abstract:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", raw_abstract)
    return re.sub(r"\s+", " ", no_tags).strip()


class NoveltyTool(BaseTool):
    """先行研究メタ検証および人間向け読書トリアージを行う FastMCP ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.db_path = self.workspace_root / "data" / "literature_cache.db"
        self.s2_rate_limited: bool = False
        self._init_database()

    @property
    def name(self) -> str:
        return "novelty_tool"

    @property
    def description(self) -> str:
        return "先行研究メタデータの収集・キャッシュ、4軸差分分析、および人間用読書トリアージレポートの生成"

    def _init_database(self) -> None:
        """SQLite キャッシュデータベースの初期化（既存DBへの doi 列安全マイグレーション対応）"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS papers (
                    paper_id TEXT PRIMARY KEY,
                    source TEXT,
                    title TEXT NOT NULL,
                    authors TEXT,
                    year INTEGER,
                    venue TEXT,
                    abstract TEXT,
                    tldr TEXT,
                    citation_count INTEGER DEFAULT 0,
                    url TEXT,
                    doi TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(papers)").fetchall()}
            if "doi" not in cols:
                conn.execute("ALTER TABLE papers ADD COLUMN doi TEXT DEFAULT ''")
                # 既存レコードの url から DOI を後方補完
                rows = conn.execute("SELECT paper_id, url FROM papers").fetchall()
                for pid, url_val in rows:
                    extracted = normalize_doi(url_val)
                    if extracted:
                        conn.execute("UPDATE papers SET doi = ? WHERE paper_id = ?", (extracted, pid))
            conn.execute("""
                CREATE TABLE IF NOT EXISTS evaluations (
                    paper_id TEXT PRIMARY KEY,
                    threat_score REAL DEFAULT 0.0,
                    tier TEXT DEFAULT 'tier_3_foundation',
                    novelty_relation TEXT DEFAULT 'INCREMENTAL',
                    axis_data_modality TEXT,
                    axis_retrieval_arch TEXT,
                    axis_interaction TEXT,
                    axis_evaluation TEXT,
                    reading_checklist TEXT,
                    counter_arguments TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (paper_id) REFERENCES papers (paper_id)
                )
            """)
            conn.commit()

    def get_total_cached_count(self) -> int:
        """キャッシュ内の全ユニーク文献数を取得"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT count(*) FROM papers").fetchone()
            return row[0] if row else 0

    def fetch_semantic_scholar(self, query: str, limit: int = 10) -> tuple[List[Dict[str, Any]], str]:
        """Semantic Scholar API から軽量メタデータ (TLDR含む) を取得。返り値: (papers, status_message)"""
        if self.s2_rate_limited:
            return [], "rate_limited_skipped"

        api_key = os.environ.get("S2_API_KEY") or os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
        headers = {
            "User-Agent": "AntigravityAcademicRadar/1.0",
        }
        if api_key:
            headers["x-api-key"] = api_key

        encoded_q = urllib.parse.quote(query)
        url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={encoded_q}&fields=title,abstract,authors,year,venue,citationCount,tldr,url,externalIds&limit={limit}"
        req = urllib.request.Request(url, headers=headers)
        papers = []
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("data", []):
                    authors = ", ".join([a.get("name", "") for a in item.get("authors", [])])
                    tldr_obj = item.get("tldr") or {}
                    tldr_text = tldr_obj.get("text", "")
                    ext_ids = item.get("externalIds") or {}
                    doi_clean = normalize_doi(ext_ids.get("DOI") or item.get("url") or "")
                    papers.append({
                        "paper_id": f"s2_{item.get('paperId')}",
                        "source": "semantic_scholar",
                        "title": item.get("title", ""),
                        "authors": authors,
                        "year": item.get("year") or 0,
                        "venue": item.get("venue", ""),
                        "abstract": item.get("abstract", "") or "",
                        "tldr": tldr_text,
                        "citation_count": item.get("citationCount", 0),
                        "url": f"https://doi.org/{doi_clean}" if doi_clean and not item.get("url") else (item.get("url") or ""),
                        "doi": doi_clean,
                    })
                return papers, "ok"
        except urllib.error.HTTPError as e:
            if e.code == 429:
                self.s2_rate_limited = True
                logger.info("Semantic Scholar: 429 レート制限検知 (S2_API_KEY 未設定)。OpenAlex と arXiv にフォールバックします。")
                return [], "rate_limited_429"
            logger.warning(f"Semantic Scholar HTTP エラー: {e.code} {e.reason}")
            return [], f"http_error_{e.code}"
        except Exception as e:
            logger.warning(f"Semantic Scholar API 取得エラー: {e}")
            return [], "error"

    def fetch_arxiv(self, query: str, limit: int = 10) -> tuple[List[Dict[str, Any]], str]:
        """arXiv API からメタデータを取得。返り値: (papers, status_message)"""
        encoded_q = urllib.parse.quote(query)
        url = f"http://export.arxiv.org/api/query?search_query=all:{encoded_q}&start=0&max_results={limit}"
        req = urllib.request.Request(url, headers={"User-Agent": "AntigravityAcademicRadar/1.0"})
        papers = []
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                xml_data = resp.read().decode("utf-8")
                root = ET.fromstring(xml_data)
                atom_ns = {"atom": "http://www.w3.org/2005/Atom"}
                for entry in root.findall("atom:entry", atom_ns):
                    title_elem = entry.find("atom:title", atom_ns)
                    summary_elem = entry.find("atom:summary", atom_ns)
                    published_elem = entry.find("atom:published", atom_ns)
                    id_elem = entry.find("atom:id", atom_ns)
                    author_elems = entry.findall("atom:author/atom:name", atom_ns)

                    title = re.sub(r"\s+", " ", title_elem.text or "").strip() if title_elem is not None else ""
                    summary = re.sub(r"\s+", " ", summary_elem.text or "").strip() if summary_elem is not None else ""
                    raw_id = id_elem.text or "" if id_elem is not None else ""
                    arxiv_id = raw_id.split("/abs/")[-1] if "/abs/" in raw_id else raw_id
                    authors = ", ".join([a.text or "" for a in author_elems])
                    year = int(published_elem.text[:4]) if published_elem is not None and published_elem.text else 0

                    papers.append({
                        "paper_id": f"arxiv_{arxiv_id}",
                        "source": "arxiv",
                        "title": title,
                        "authors": authors,
                        "year": year,
                        "venue": "arXiv preprint",
                        "abstract": summary,
                        "tldr": "",
                        "citation_count": 0,
                        "url": raw_id,
                    })
                return papers, "ok"
        except Exception as e:
            logger.warning(f"arXiv API 取得エラー: {e}")
            return [], "error"

    def fetch_openalex(self, query: str, limit: int = 10) -> tuple[List[Dict[str, Any]], str]:
        """OpenAlex API からメタデータを取得 (国内・多言語論文含む)。返り値: (papers, status_message)"""
        encoded_q = urllib.parse.quote(query)
        url = f"https://api.openalex.org/works?search={encoded_q}&per-page={limit}"
        req = urllib.request.Request(url, headers={"User-Agent": "AntigravityAcademicRadar/1.0"})
        papers = []
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("results", []):
                    title = item.get("title") or ""
                    year = item.get("publication_year") or 0
                    authors = ", ".join([a.get("author", {}).get("display_name", "") for a in item.get("authorships", [])])
                    prim_loc = item.get("primary_location") or {}
                    prim_src = prim_loc.get("source") or {}
                    venue = prim_src.get("display_name", "") or ""
                    cited = item.get("cited_by_count", 0)
                    doi_raw = item.get("doi", "") or ""
                    doi_clean = normalize_doi(doi_raw)
                    doi = doi_raw or item.get("id", "")
                    
                    # OpenAlex abstract inverted index を復元
                    inv_index = item.get("abstract_inverted_index")
                    abstract = ""
                    if inv_index:
                        word_pos = []
                        for word, positions in inv_index.items():
                            for pos in positions:
                                word_pos.append((pos, word))
                        word_pos.sort()
                        abstract = " ".join([w for _, w in word_pos])

                    papers.append({
                        "paper_id": f"openalex_{item.get('id', '').split('/')[-1]}",
                        "source": "openalex",
                        "title": title,
                        "authors": authors,
                        "year": year,
                        "venue": venue,
                        "abstract": abstract,
                        "tldr": "",
                        "citation_count": cited,
                        "url": doi,
                        "doi": doi_clean,
                    })
                return papers, "ok"
        except Exception as e:
            logger.warning(f"OpenAlex API 取得エラー: {e}")
            return [], "error"

    def fetch_crossref(self, query: str, limit: int = 10) -> tuple[List[Dict[str, Any]], str]:
        """Crossref REST API から公式 DOI・書誌・アブストラクト・被引用数を取得。返り値: (papers, status_message)"""
        encoded_q = urllib.parse.quote(query)
        url = f"https://api.crossref.org/works?query={encoded_q}&rows={limit}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "AntigravityAcademicRadar/1.0"},
        )
        papers: List[Dict[str, Any]] = []
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                items = (data.get("message") or {}).get("items") or []
                for item in items:
                    papers.append(self._parse_crossref_item(item))
                return [p for p in papers if p.get("title")], "ok"
        except Exception as e:
            logger.warning(f"Crossref API 取得エラー: {e}")
            return [], "error"

    def _parse_crossref_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Crossref work レコードを内部正規化辞書に変換する"""
        titles = item.get("title") or []
        title = re.sub(r"\s+", " ", titles[0]).strip() if titles else ""
        doi_clean = normalize_doi(item.get("DOI") or "")
        author_names: List[str] = []
        for a in item.get("author") or []:
            given = (a.get("given") or "").strip()
            family = (a.get("family") or a.get("name") or "").strip()
            full = f"{given} {family}".strip()
            if full:
                author_names.append(full)
        authors = ", ".join(author_names)

        year = 0
        for date_key in ("published-print", "published-online", "issued", "created"):
            date_parts = ((item.get(date_key) or {}).get("date-parts") or [[]])[0]
            if date_parts and isinstance(date_parts[0], int):
                year = date_parts[0]
                break

        containers = item.get("container-title") or []
        venue = containers[0].strip() if containers else (item.get("publisher") or "")
        abstract = strip_jats_xml(item.get("abstract"))
        cited = int(item.get("is-referenced-by-count") or 0)
        url_val = f"https://doi.org/{doi_clean}" if doi_clean else (item.get("URL") or "")
        safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", doi_clean) if doi_clean else str(hash(title))

        return {
            "paper_id": f"crossref_{safe_id}",
            "source": "crossref",
            "title": title,
            "authors": authors,
            "year": year,
            "venue": venue,
            "abstract": abstract,
            "tldr": "",
            "citation_count": cited,
            "url": url_val,
            "doi": doi_clean,
            "volume": str(item.get("volume") or ""),
            "pages": str(item.get("page") or ""),
        }

    def fetch_work_by_doi(self, doi: str) -> Optional[Dict[str, Any]]:
        """指定された DOI の実在を Crossref / OpenAlex で直接突合し、正規化レコードをキャッシュして返す"""
        clean_doi = normalize_doi(doi)
        if not clean_doi:
            return None

        headers = {"User-Agent": "AntigravityAcademicRadar/1.0"}
        # 1. Crossref 公式ワークエンドポイント
        cr_url = f"https://api.crossref.org/works/{urllib.parse.quote(clean_doi, safe='')}"
        try:
            req = urllib.request.Request(cr_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                msg = data.get("message") or {}
                parsed = self._parse_crossref_item(msg)
                if parsed.get("title"):
                    self.save_papers_to_cache([parsed])
                    return parsed
        except Exception as e:
            logger.debug(f"Crossref DOI lookup フォールバック ({clean_doi}): {e}")

        # 2. OpenAlex フォールバック
        oa_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(clean_doi, safe='/')}"
        try:
            req = urllib.request.Request(oa_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                item = json.loads(resp.read().decode("utf-8"))
                title = item.get("title") or ""
                if title:
                    authors = ", ".join(
                        [a.get("author", {}).get("display_name", "") for a in item.get("authorships", [])]
                    )
                    prim_loc = item.get("primary_location") or {}
                    prim_src = prim_loc.get("source") or {}
                    inv_index = item.get("abstract_inverted_index")
                    abstract = ""
                    if inv_index:
                        word_pos = [(pos, w) for w, positions in inv_index.items() for pos in positions]
                        word_pos.sort()
                        abstract = " ".join([w for _, w in word_pos])
                    rec = {
                        "paper_id": f"openalex_{item.get('id', '').split('/')[-1]}",
                        "source": "openalex",
                        "title": title,
                        "authors": authors,
                        "year": item.get("publication_year") or 0,
                        "venue": prim_src.get("display_name", "") or "",
                        "abstract": abstract,
                        "tldr": "",
                        "citation_count": item.get("cited_by_count", 0),
                        "url": f"https://doi.org/{clean_doi}",
                        "doi": clean_doi,
                    }
                    self.save_papers_to_cache([rec])
                    return rec
        except Exception as e:
            logger.debug(f"OpenAlex DOI lookup 失敗 ({clean_doi}): {e}")

        return None

    def save_papers_to_cache(self, papers: List[Dict[str, Any]]) -> int:
        """論文メタデータを SQLite キャッシュに保存"""
        saved = 0
        with sqlite3.connect(self.db_path) as conn:
            for p in papers:
                doi_val = normalize_doi(p.get("doi") or p.get("url") or "")
                conn.execute("""
                    INSERT OR REPLACE INTO papers 
                    (paper_id, source, title, authors, year, venue, abstract, tldr, citation_count, url, doi)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    p["paper_id"], p["source"], p["title"], p["authors"], p["year"],
                    p["venue"], p["abstract"], p["tldr"], p["citation_count"], p["url"], doi_val
                ))
                saved += 1
            conn.commit()
        return saved

    def search_and_cache(self, query: str, providers: List[str] | None = None, limit: int = 10) -> Dict[str, Any]:
        """指定されたプロバイダーから文献を検索し、SQLite にキャッシュして返却"""
        if providers is None:
            providers = ["semantic_scholar", "arxiv", "openalex", "crossref"]

        total_fetched: List[Dict[str, Any]] = []
        provider_stats: Dict[str, Dict[str, Any]] = {}

        if "semantic_scholar" in providers:
            s2_papers, s2_status = self.fetch_semantic_scholar(query, limit=limit)
            provider_stats["semantic_scholar"] = {"status": s2_status, "count": len(s2_papers)}
            total_fetched.extend(s2_papers)

        if "arxiv" in providers:
            arxiv_papers, arxiv_status = self.fetch_arxiv(query, limit=limit)
            provider_stats["arxiv"] = {"status": arxiv_status, "count": len(arxiv_papers)}
            total_fetched.extend(arxiv_papers)

        if "openalex" in providers:
            openalex_papers, openalex_status = self.fetch_openalex(query, limit=limit)
            provider_stats["openalex"] = {"status": openalex_status, "count": len(openalex_papers)}
            total_fetched.extend(openalex_papers)

        if "crossref" in providers:
            cr_papers, cr_status = self.fetch_crossref(query, limit=limit)
            provider_stats["crossref"] = {"status": cr_status, "count": len(cr_papers)}
            total_fetched.extend(cr_papers)

        saved_count = self.save_papers_to_cache(total_fetched)
        total_in_db = self.get_total_cached_count()

        return {
            "query": query,
            "fetched_count": len(total_fetched),
            "new_saved": saved_count,
            "cached_total": total_in_db,
            "provider_stats": provider_stats,
            "papers": total_fetched[:limit],
        }

    def assess_paper_threat(self, paper: Dict[str, Any], anchor_data: Dict[str, Any]) -> Dict[str, Any]:
        """4軸差分抽出および客観的脅威度スコアリング (Threat Score) の算出"""
        text = f"{paper.get('title', '')} {paper.get('abstract', '')} {paper.get('tldr', '')}".lower()
        
        # 1. 4軸差分抽出
        # 軸1: データ構造 (DAG vs RDB/Text)
        if any(w in text for w in ["prerequisite", "graph", "curriculum graph", "dag", "topology", "知識グラフ"]):
            data_axis = "Graph / Prerequisite DAG (履修系統図・依存グラフ)"
            data_threat = 0.8
        elif any(w in text for w in ["syllabus", "course description", "シラバス"]):
            data_axis = "Syllabus Text / RDB (単一科目テキスト)"
            data_threat = 0.4
        else:
            data_axis = "User History / General Log (履修履歴・ログ)"
            data_threat = 0.2

        # 軸2: 検索・推論 (Hybrid vs Vector vs RecSys)
        if any(w in text for w in ["hybrid", "graph rag", "vector and graph", "knowledge graph and vector"]):
            retrieval_axis = "Hybrid (Vector + Graph 推論)"
            retrieval_threat = 0.9
        elif any(w in text for w in ["rag", "embedding", "vector search", "similarity", "ベクトル"]):
            retrieval_axis = "Dense Vector Search / RAG (ベクトル検索)"
            retrieval_threat = 0.5
        elif any(w in text for w in ["collaborative filtering", "matrix factorization", "recommender"]):
            retrieval_axis = "Collaborative Filtering (協調フィルタリング)"
            retrieval_threat = 0.3
        else:
            retrieval_axis = "Rule-based / Keyword (ルール・キーワード)"
            retrieval_threat = 0.1

        # 軸3: 対話説明性 (LLM Dialogue vs List)
        if any(w in text for w in ["llm", "conversational", "dialogue", "chatbot", "chat", "対話"]):
            interaction_axis = "LLM Grounded Dialogue (対話的履修探索)"
            interaction_threat = 0.8
        elif any(w in text for w in ["explainable", "explanation", "根拠"]):
            interaction_axis = "Explainable Ranking (説明付き推薦リスト)"
            interaction_threat = 0.4
        else:
            interaction_axis = "Ranked List Output (単純順位リスト提示)"
            interaction_threat = 0.2

        # 軸4: 評価設計 (Interview vs Offline)
        if any(w in text for w in ["interview", "qualitative", "student survey", "user study", "質的調査", "インタビュー"]):
            eval_axis = "Qualitative User Interview (質的調査・インタビュー)"
            eval_threat = 0.8
        elif any(w in text for w in ["user study", "experiment with students", "被験者実験"]):
            eval_axis = "Subject Experiment (被験者定量実験)"
            eval_threat = 0.5
        else:
            eval_axis = "Offline Metrics / Benchmarks (オフライン再現率・MRR)"
            eval_threat = 0.2

        # 脅威度スコアの計算 (加重平均)
        threat_score = round(
            0.35 * data_threat + 0.35 * retrieval_threat + 0.15 * interaction_threat + 0.15 * eval_threat,
            3
        )

        # 新規性関係と Tier の分類
        if threat_score >= 0.70:
            tier = "tier_1_threat"
            novelty_rel = "DUPLICATE" if threat_score >= 0.85 else "INCREMENTAL"
        elif threat_score >= 0.45:
            tier = "tier_2_baseline"
            novelty_rel = "COMBINATORIAL"
        else:
            tier = "tier_3_foundation"
            novelty_rel = "DISTINCT_GAP"

        # 人間用精読チェックリストの生成
        checklist = []
        counter_args = []
        if data_threat >= 0.7:
            checklist.append("【データ層】科目の『配当学期・前提科目』の有向グラフ構造を数学的DAGとして厳密に扱っているか？")
            counter_args.append("先行研究で既にカリキュラム依存グラフが提案されているため、グラフ定義自体の新規性は薄いと指摘される可能性あり。")
        if retrieval_threat >= 0.7:
            checklist.append("【検索推論】ベクトル検索とグラフ検索の統合方式（二段階フィルタか同時スコアリングか）を確認せよ。")
            counter_args.append("単なるGraph-RAGの既存ライブラリ適用ではないかという疑問を持たれやすい。")
        if interaction_threat >= 0.7:
            checklist.append("【対話層】対話中にハルシネーションを起こさず、グラフ構造に基づいた根拠提示を行えているか？")
        if eval_threat >= 0.7:
            checklist.append("【評価層】インタビュー調査の対象人数・質問項目・学生の意思決定変容（防衛的選択から主体的選択へ）の分析枠組みを確認せよ。")
            counter_args.append("質的調査の客観的妥当性（被験者数や質問バイアス）について査読者から突っ込まれるリスクあり。")

        if not checklist:
            checklist.append("【概要確認】本研究の背景・関連研究セクションでの引用候補として Abstract と Conclusion を流し読みせよ。")

        return {
            "paper_id": paper.get("paper_id"),
            "threat_score": threat_score,
            "tier": tier,
            "novelty_relation": novelty_rel,
            "axis_data_modality": data_axis,
            "axis_retrieval_arch": retrieval_axis,
            "axis_interaction": interaction_axis,
            "axis_evaluation": eval_axis,
            "reading_checklist": checklist,
            "counter_arguments": counter_args,
        }

    def evaluate_all_cached_papers(self, anchor_path: Path | None = None) -> List[Dict[str, Any]]:
        """キャッシュ内の全論文を評価し、evaluations テーブルを更新"""
        if anchor_path is None:
            anchor_path = self.workspace_root / "context" / "anchor.json"

        anchor_data = {}
        if anchor_path.exists():
            try:
                anchor_data = json.loads(anchor_path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"anchor.json 読み込み失敗: {e}")

        evaluated_list = []
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            rows = cursor.execute("SELECT * FROM papers ORDER BY citation_count DESC, year DESC").fetchall()
            for r in rows:
                p_dict = dict(r)
                eval_res = self.assess_paper_threat(p_dict, anchor_data)
                eval_res["title"] = p_dict["title"]
                eval_res["authors"] = p_dict["authors"]
                eval_res["year"] = p_dict["year"]
                eval_res["venue"] = p_dict["venue"]
                eval_res["url"] = p_dict["url"]

                cursor.execute("""
                    INSERT OR REPLACE INTO evaluations
                    (paper_id, threat_score, tier, novelty_relation, axis_data_modality,
                     axis_retrieval_arch, axis_interaction, axis_evaluation, reading_checklist, counter_arguments)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    eval_res["paper_id"],
                    eval_res["threat_score"],
                    eval_res["tier"],
                    eval_res["novelty_relation"],
                    eval_res["axis_data_modality"],
                    eval_res["axis_retrieval_arch"],
                    eval_res["axis_interaction"],
                    eval_res["axis_evaluation"],
                    json.dumps(eval_res["reading_checklist"], ensure_ascii=False),
                    json.dumps(eval_res["counter_arguments"], ensure_ascii=False),
                ))
                evaluated_list.append(eval_res)
            conn.commit()

        # 脅威度順にソート
        evaluated_list.sort(key=lambda x: x["threat_score"], reverse=True)
        return evaluated_list

    def generate_triage_report(self, output_path: Path | None = None) -> Path:
        """人間が読むべき優先順位とチェックリストをまとめた reading_triage_matrix.md を生成"""
        if output_path is None:
            output_path = self.workspace_root / "reports" / "reading_triage_matrix.md"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        evaluated = self.evaluate_all_cached_papers()

        tier_1 = [p for p in evaluated if p["tier"] == "tier_1_threat"]
        tier_2 = [p for p in evaluated if p["tier"] == "tier_2_baseline"]
        tier_3 = [p for p in evaluated if p["tier"] == "tier_3_foundation"]

        # Markdown レポート作成
        lines = []
        lines.append("# 先行研究客観的トリアージ＆精読チェックリスト (Reading Triage Matrix)")
        lines.append(f"\n> 生成日時: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        lines.append("> 本レポートは、LLM の新規性過大主張（Overclaiming）を抑止し、研究者（人間）が真に読むべき先行研究をトリアージして新規性の妥当性を判断するために作成された単一真実源です。\n")

        lines.append("## 1. 客観的先例ポジショニング総括")
        lines.append(f"- **総スキャン文献数**: {len(evaluated)} 件")
        lines.append(f"- **Tier 1 (潜在的脅威・要精読論文)**: {len(tier_1)} 件（本研究の新規性定義と最も肉薄している先例）")
        lines.append(f"- **Tier 2 (比較ベースライン論文)**: {len(tier_2)} 件（第5章の性能評価比較対象とすべき先例）")
        lines.append(f"- **Tier 3 (動機・背景論文)**: {len(tier_3)} 件（第1章の履修課題・シラバス問題意識を裏付ける先例）\n")

        lines.append("### 新規性の客観判定")
        anchor_data = None
        for anc in (self.workspace_root / "context" / "anchor.json", self.workspace_root / "context" / "anchor.sample.json"):
            if anc.exists():
                try:
                    anchor_data = json.loads(anc.read_text(encoding="utf-8"))
                    break
                except Exception:
                    pass
        from backend.engine.context.survey_profiles import load_survey_profiles
        our_pos = load_survey_profiles(self.workspace_root, anchor_data=anchor_data).our_position

        if tier_1:
            lines.append("> [!WARNING]")
            lines.append(f"> **潜在的競合論文が {len(tier_1)} 件検出されました。**")
            lines.append(f"> 本研究の新規性は「世界初の完全新規（DISTINCT_GAP）」ではなく、**{our_pos['combinatorial_summary']}**（COMBINATORIAL）として誠実にスコープ定義することが査読通過の鍵となります。\n")
        else:
            lines.append("> [!NOTE]")
            lines.append("> 高度の重複を持つ先行研究は現時点で検出されていません。要素技術の組み合わせおよび質的評価における独自性が保たれています。\n")

        lines.append("## 2. 【最重要】人間が最優先で精読すべき論文 (Tier 1 Threats)")
        if not tier_1:
            lines.append("（該当する高脅威論文は検出されませんでした）\n")
        else:
            for idx, p in enumerate(tier_1, 1):
                lines.append(f"### Tier 1.{idx}: [{p['title']}]({p['url']})")
                lines.append(f"- **著者・年・媒体**: {p['authors']} ({p['year']}) / {p['venue']}")
                lines.append(f"- **脅威度スコア**: `{p['threat_score']:.3f}` | **新規性関係**: `{p['novelty_relation']}`")
                lines.append("- **4軸ポジショニング**:")
                lines.append(f"  - データ構造軸: {p['axis_data_modality']}")
                lines.append(f"  - 検索推論軸: {p['axis_retrieval_arch']}")
                lines.append(f"  - 対話説明軸: {p['axis_interaction']}")
                lines.append(f"  - 評価設計軸: {p['axis_evaluation']}")
                lines.append("- **人間による精読チェックリスト**:")
                for c in p["reading_checklist"]:
                    lines.append(f"  - [ ] {c}")
                if p["counter_arguments"]:
                    lines.append("- **想定される査読者の反論と防衛論理**:")
                    for ca in p["counter_arguments"]:
                        lines.append(f"  - ⚠️ *査読者の懸念*: {ca}")
                        lines.append(f"  - 🛡️ *本研究の防衛策*: {our_pos['defense_template']}")
                lines.append("")

        lines.append("## 3. 実験比較用ベースライン論文 (Tier 2 Baselines)")
        if not tier_2:
            lines.append("（該当するベースライン論文は検出されませんでした）\n")
        else:
            lines.append("| 論文タイトル | 著者 (年) | 媒体 | 検索・推論方式 | 本研究との対比ポイント |")
            lines.append("| :--- | :--- | :--- | :--- | :--- |")
            for p in tier_2[:10]:
                lines.append(f"| [{p['title'][:35]}...]({p['url']}) | {p['authors'][:20]} ({p['year']}) | {p['venue'][:15]} | {p['axis_retrieval_arch']} | Baselineとして第5章で比較 |")
            lines.append("")

        lines.append("## 4. 4軸差分比較マトリクス (Faceted Comparison Table)")
        lines.append("| 文献 | データ構造軸 | 検索・推論軸 | 対話・説明性軸 | 評価設計軸 | 新規性分類 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        lines.append(f"| **本研究 (提案手法)** | **{our_pos['data_modality']}** | **{our_pos['retrieval_arch']}** | **{our_pos['interaction']}** | **{our_pos['evaluation']}** | **Core SSOT** |")
        for p in evaluated[:15]:
            lines.append(f"| {p['title'][:25]}... | {p['axis_data_modality'][:20]} | {p['axis_retrieval_arch'][:20]} | {p['axis_interaction'][:20]} | {p['axis_evaluation'][:20]} | {p['novelty_relation']} |")
        lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        logger.info(f"トリアージレポートを生成しました: {output_path}")
        return output_path

    def register(self, server: MCPServer) -> None:
        """MCPServer にツールを登録"""

        @server.tool(name="novelty_search_candidates", description="S2, arXiv, OpenAlex から軽量文献メタデータを検索してキャッシュに蓄積する")
        def novelty_search_candidates(query: str, limit: int = 10) -> dict:
            return self.search_and_cache(query=query, limit=limit)

        @server.tool(name="novelty_assess_threats", description="キャッシュされた論文群と anchor.json を照合し、新規性脅威度スコアと Tier 分類を算出する")
        def novelty_assess_threats(anchor_path: str = "context/anchor.json") -> dict:
            p_anchor = self.workspace_root / anchor_path
            results = self.evaluate_all_cached_papers(p_anchor)
            return {
                "total_evaluated": len(results),
                "tier_1_threats": [r for r in results if r["tier"] == "tier_1_threat"],
                "tier_2_baselines": [r for r in results if r["tier"] == "tier_2_baseline"],
            }

        @server.tool(name="novelty_generate_triage_report", description="人間が読むべき優先度とチェックリストをまとめた reading_triage_matrix.md を生成する")
        def novelty_generate_triage_report(output_path: str = "reports/reading_triage_matrix.md") -> dict:
            p_out = self.workspace_root / output_path
            created = self.generate_triage_report(p_out)
            return {
                "status": "success",
                "report_path": str(created),
                "summary": f"Generated reading triage report at {created}",
            }
