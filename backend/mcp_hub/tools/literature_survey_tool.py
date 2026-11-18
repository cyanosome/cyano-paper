"""backend.mcp_hub.tools.literature_survey_tool - 第1・2章高度化向け学術文献調査・2段階ステージング MCP ツール

既存の NoveltyTool (OpenAlex / Crossref / Semantic Scholar / arXiv + data/literature_cache.db)
および BibTeXTool (bib/references.bib 解析) を資産として継承・発展させ、以下の機能を提供する：

1. 章・論点特化型の横断学術検索 (`literature_search_for_chapters`)
   - 第1章（選択過負荷・損失回避・探索摩擦・専門知識の非対称性・高等教育履修支援）
   - 第2章（コース推薦・ハイブリッドGraphRAG/RRF・説明可能AI）
2. DOI Content Negotiation / Crossref / arXiv / キャッシュ突合による決定論的 BibTeX 解決 (`literature_resolve_bibtex`)
   - LLM の自由生成を排し、外部APIまたは検証済みキャッシュに実在する書誌のみ構造化
3. 2段階ステージング管理（ADR-0006 引用ハルシネーション 0% ＆ Zotero 互換保護）
   - Stage 1 (`literature_stage_candidate`): Survey Specialist が検証済み文献を `bib/candidates.bib` へステージング
   - 一覧確認 (`literature_list_candidates`): `bib/candidates.bib` と `bib/references.bib` の重複・昇格状態を一覧化
   - Stage 2 (`literature_promote_candidates`): Area Chair / 人間承認後に `bib/references.bib` へ重複検査付きで昇格
4. 第1・2章執筆用 Verbatim Evidence Pack 構築 (`literature_build_chapter_evidence_pack`)
"""

from __future__ import annotations

import json
import logging
import math
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mcp.server.mcpserver import MCPServer

from backend.mcp_hub.tools.base import BaseTool
from backend.mcp_hub.tools.bibtex_tool import (
    get_citation_mode,
    parse_bib_entries,
    resolve_active_bib_path,
)
from backend.mcp_hub.tools.novelty_tool import NoveltyTool, normalize_doi, strip_jats_xml
from backend.engine.context.survey_profiles import load_survey_profiles

logger = logging.getLogger("mcp_hub.literature_survey_tool")

# 第1章・第2章の論理構成に対応する検索テーマプロファイル
CHAPTER_THEME_PROFILES: Dict[str, Dict[str, Any]] = {
    "ch1_defensive_choice": {
        "label": "第1章(1.1): 選択過負荷・損失回避・防衛的選択の理論的根拠",
        "expansion_terms": "choice overload loss aversion decision making higher education",
        "usage_guide": "数千科目の選択肢における認知負荷・損失回避（楽単等の満足化行動）を説明する理論的根拠として引用する。",
    },
    "ch1_search_friction_asymmetry": {
        "label": "第1章(1.2): 探索摩擦・情報採餌・専門知識の非対称性",
        "expansion_terms": "information foraging search cost cognitive load curriculum syllabus",
        "usage_guide": "シラバス公開済みでも点情報と系統図PDFの照合コスト（探索摩擦）や知識の非対称性により意思決定が阻害される論拠として引用する。",
    },
    "ch1_higher_ed_advising": {
        "label": "第1章(1.1-1.3): 大学教育における履修選択・アカデミックアドバイジング",
        "expansion_terms": "academic advising course selection university curriculum planning student",
        "usage_guide": "高等教育における履修計画支援・カリキュラム構造把握の重要性と現行RDBシラバス検索の限界を示す根拠として引用する。",
    },
    "ch2_course_recommendation": {
        "label": "第2章(2.1): シラバス検索・視覚的/対話的履修推薦システム",
        "expansion_terms": "course recommendation system university syllabus interactive",
        "usage_guide": "第2章2.1節および4軸比較表において、単一科目推薦と構造的経路探索の差分を論じる先行研究として位置づける。",
    },
    "ch2_hybrid_graphrag_rrf": {
        "label": "第2章(2.2)・第3章: カリキュラム知識グラフ・GraphRAG・RRF順位統合",
        "expansion_terms": "knowledge graph retrieval augmented generation reciprocal rank fusion prerequisite",
        "usage_guide": "第2章2.2節および第3章（2-Phase探索・RRF統合 k=60）のアルゴリズム的正当性と先行手法との構造的差異を示す。",
    },
    "ch2_explainable_ai": {
        "label": "第2章(2.3): 説明可能推薦(XAI)・根拠提示・ハルシネーション抑制",
        "expansion_terms": "explainable recommendation why explanations LLM hallucination education",
        "usage_guide": "第2章2.3節において、LLM自由生成の説明に対する決定論的根拠合成＋事後DB照合の優位性を位置づける。",
    },
    "general": {
        "label": "汎用学術検索（第1・2章共通）",
        "expansion_terms": "",
        "usage_guide": "クエリに直接合致する先行研究・理論文献として書誌と要約を精査して引用する。",
    },
}

STOPWORDS_FOR_KEY = {
    "a", "an", "the", "of", "for", "in", "on", "to", "and", "with", "by", "from",
    "via", "using", "towards", "toward", "based", "study", "analysis", "system",
}


def normalize_title_for_dedup(title: str) -> str:
    """重複判定用にタイトルから記号・空白・大文字小文字揺れを除去する"""
    cleaned = re.sub(r"\{|\}|\\textit|\\textbf", "", title or "")
    cleaned = re.sub(r"[^a-z0-9\u3040-\u30ff\u4e00-\u9fff]+", "", cleaned.lower())
    return cleaned


def build_deterministic_citation_key(
    authors: str,
    title: str,
    year: int | str,
    existing_keys: Optional[set[str]] = None,
) -> str:
    """Zotero 互換 ('author_firstword_year') の決定論的 citation_key を生成する"""
    existing = existing_keys or set()

    # 筆頭著者の姓を抽出
    author_token = "noauthor"
    if authors and authors.strip():
        raw_auth = authors.strip()
        if re.search(r"\s+and\s+|;", raw_auth, flags=re.IGNORECASE):
            # BibTeX 形式 ("Pan, Liangming and Luo, Yushan" 等)
            first_entry = re.split(r"\s+and\s+|;", raw_auth, flags=re.IGNORECASE)[0].strip()
            if "," in first_entry:
                surname_part = first_entry.split(",", 1)[0].strip()
                parts = [re.sub(r"[^a-zA-Z0-9]", "", p).lower() for p in surname_part.split() if re.sub(r"[^a-zA-Z0-9]", "", p)]
                if parts:
                    author_token = "".join(parts)
            else:
                parts = [re.sub(r"[^a-zA-Z0-9]", "", p).lower() for p in first_entry.split() if re.sub(r"[^a-zA-Z0-9]", "", p)]
                if parts:
                    author_token = parts[-1]
        elif "," in raw_auth:
            comma_parts = [c.strip() for c in raw_auth.split(",") if c.strip()]
            if len(comma_parts) == 2 and len(comma_parts[0].split()) == 1:
                # 単著 "Last, First" 形式 ("Pan, Liangming" / "Iyengar, Sheena S.")
                cand = re.sub(r"[^a-zA-Z0-9]", "", comma_parts[0]).lower()
                if cand:
                    author_token = cand
            else:
                # API カンマ区切りフルネーム形式 ("Sheena S. Iyengar, Mark R. Lepper")
                first_entry = comma_parts[0]
                parts = [re.sub(r"[^a-zA-Z0-9]", "", p).lower() for p in first_entry.split() if re.sub(r"[^a-zA-Z0-9]", "", p)]
                if parts:
                    author_token = parts[-1]
        else:
            parts = [re.sub(r"[^a-zA-Z0-9]", "", p).lower() for p in raw_auth.split() if re.sub(r"[^a-zA-Z0-9]", "", p)]
            if parts:
                author_token = parts[-1]

    # タイトルから最初の有意英単語を抽出
    words = [
        re.sub(r"[^a-z0-9]", "", w.lower())
        for w in re.split(r"[\s\-:/]+", title or "")
    ]
    words = [w for w in words if len(w) >= 3 and w not in STOPWORDS_FOR_KEY]
    title_token = words[0] if words else "paper"

    year_str = str(year).strip() if year and str(year).strip() not in ("0", "") else "nodate"
    base_key = f"{author_token}_{title_token}_{year_str}"
    base_key = re.sub(r"[^a-zA-Z0-9_\-]", "", base_key)

    if base_key not in existing:
        return base_key

    suffix_idx = 1
    while f"{base_key}_{suffix_idx}" in existing:
        suffix_idx += 1
    return f"{base_key}_{suffix_idx}"


def _escape_bibtex_value(val: str) -> str:
    """BibTeX フィールド値の安全な整形"""
    s = re.sub(r"\s+", " ", (val or "").strip())
    # バランスしない波括弧を除去してパーサー破壊を防止
    s = s.replace("{", "").replace("}", "")
    return s


def synthesize_verified_bibtex(record: Dict[str, Any], citation_key: str) -> str:
    """検証済みメタデータ辞書から Pandoc / IPSJ LaTeX 準拠の BibTeX エントリを決定論的に構築する"""
    venue = (record.get("venue") or "").strip()
    source = (record.get("source") or "").lower()
    doi = normalize_doi(record.get("doi") or record.get("url") or "")
    url = (record.get("url") or "").strip()
    if doi and not url:
        url = f"https://doi.org/{doi}"

    venue_lower = venue.lower()
    if source == "arxiv" or "arxiv" in venue_lower or "arxiv.org" in url.lower():
        entry_type = "misc"
    elif any(k in venue_lower for k in ("proceedings", "conference", "symposium", "workshop", "meeting", "acm", "ieee")):
        entry_type = "inproceedings"
    elif venue:
        entry_type = "article"
    else:
        entry_type = "misc"

    # 著者名を BibTeX 標準の ' and ' 区切りへ整形
    raw_authors = (record.get("authors") or "").strip()
    if " and " in raw_authors:
        bib_authors = _escape_bibtex_value(raw_authors)
    elif raw_authors:
        author_list = [a.strip() for a in raw_authors.split(",") if a.strip()]
        bib_authors = " and ".join(_escape_bibtex_value(a) for a in author_list)
    else:
        bib_authors = "Unknown"

    title_val = _escape_bibtex_value(record.get("title") or "Untitled")
    year_val = str(record.get("year") or "").strip()

    lines = [f"@{entry_type}{{{citation_key},"]
    lines.append(f"  title = {{{title_val}}},")
    lines.append(f"  author = {{{bib_authors}}},")
    if year_val and year_val != "0":
        lines.append(f"  year = {{{year_val}}},")
    if entry_type == "inproceedings" and venue:
        lines.append(f"  booktitle = {{{_escape_bibtex_value(venue)}}},")
    elif entry_type == "article" and venue:
        lines.append(f"  journal = {{{_escape_bibtex_value(venue)}}},")
    elif venue:
        lines.append(f"  publisher = {{{_escape_bibtex_value(venue)}}},")

    if record.get("volume"):
        lines.append(f"  volume = {{{_escape_bibtex_value(str(record['volume']))}}},")
    if record.get("pages"):
        lines.append(f"  pages = {{{_escape_bibtex_value(str(record['pages']))}}},")
    if doi:
        lines.append(f"  doi = {{{doi}}},")
    if url:
        lines.append(f"  url = {{{url}}},")
    if record.get("abstract"):
        abs_clean = _escape_bibtex_value(record["abstract"])[:1500]
        lines.append(f"  abstract = {{{abs_clean}}},")
    lines.append("}")
    return "\n".join(lines)


class LiteratureSurveyTool(BaseTool):
    """第1・2章の理論武装・先行研究調査および2段階検証済みBibTeXステージングツール"""

    def __init__(
        self,
        workspace_root: Path | None = None,
        novelty_tool: NoveltyTool | None = None,
    ) -> None:
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.bib_dir = self.workspace_root / "bib"
        self.references_bib_path = self.bib_dir / "references.bib"
        self.candidates_bib_path = self.bib_dir / "candidates.bib"
        self.novelty_tool = novelty_tool or NoveltyTool(workspace_root=self.workspace_root)

    @property
    def name(self) -> str:
        return "literature_survey_tool"

    @property
    def description(self) -> str:
        return (
            "第1章（背景・目的の理論的根拠）および第2章（関連研究4軸比較）の高度化に向け、"
            "OpenAlex / Crossref / Semantic Scholar / arXiv を横断検索し、"
            "実在検証済み文献の2段階ステージング (bib/candidates.bib -> bib/references.bib) を行う。"
        )

    # ------------------------------------------------------------------
    # 内部ヘルパー: 既存 BibTeX インデックスおよびキャッシュ検索
    # ------------------------------------------------------------------
    def _load_bib_file(self, path: Path) -> Dict[str, Dict[str, Any]]:
        if not path.exists():
            return {}
        return parse_bib_entries(path.read_text(encoding="utf-8"))

    def _build_bib_lookup_sets(
        self, entries: Dict[str, Dict[str, Any]]
    ) -> Tuple[set[str], Dict[str, str], Dict[str, str]]:
        """(keys, doi_to_key, norm_title_to_key) を構築する"""
        keys = set(entries.keys())
        doi_map: Dict[str, str] = {}
        title_map: Dict[str, str] = {}
        for k, item in entries.items():
            fields = item.get("fields", {})
            d = normalize_doi(fields.get("doi") or fields.get("url") or "")
            if d:
                doi_map[d.lower()] = k
            nt = normalize_title_for_dedup(item.get("title", ""))
            if nt:
                title_map[nt] = k
        return keys, doi_map, title_map

    def _find_cached_paper(self, identifier: str) -> Optional[Dict[str, Any]]:
        """paper_id, DOI, または arXiv ID で data/literature_cache.db を検索する"""
        ident = identifier.strip()
        norm_d = normalize_doi(ident)
        arxiv_clean = re.sub(r"^arxiv[:_]", "", ident, flags=re.IGNORECASE)

        with sqlite3.connect(self.novelty_tool.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM papers WHERE paper_id = ?", (ident,)).fetchone()
            if row:
                return dict(row)

            if norm_d:
                row = conn.execute(
                    "SELECT * FROM papers WHERE lower(doi) = ? OR lower(url) LIKE ?",
                    (norm_d.lower(), f"%{norm_d.lower()}%"),
                ).fetchone()
                if row:
                    return dict(row)

            row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ? OR url LIKE ?",
                (f"arxiv_{arxiv_clean}", f"%/abs/{arxiv_clean}%"),
            ).fetchone()
            if row:
                return dict(row)

        return None

    def fetch_official_doi_bibtex(self, doi: str) -> Optional[str]:
        """DOI Content Negotiation (https://doi.org/{doi}) から出版社公式 BibTeX を取得する"""
        clean_doi = normalize_doi(doi)
        if not clean_doi:
            return None

        url = f"https://doi.org/{urllib.parse.quote(clean_doi, safe='/')}"
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/x-bibtex; charset=utf-8",
                "User-Agent": "AntigravityAcademicRadar/1.0 (mailto:dev@reserch_course_navi.local)",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                if raw.startswith("@") and "{" in raw:
                    return raw
        except Exception as e:
            logger.debug(f"DOI BibTeX content negotiation フォールバック ({clean_doi}): {e}")
        return None

    def _rekey_and_normalize_bibtex(
        self,
        raw_bibtex: str,
        target_key: str,
        fallback_record: Dict[str, Any],
    ) -> str:
        """取得した公式 BibTeX のキーを指定キーへ統一し、parse_bib_entries 互換フォーマットへ整形する"""
        # 1行コンパクトBibTeXの場合でも確実に複数行化して parse_bib_entries で読めるようにする
        m_head = re.match(r"^\s*@(\w+)\s*\{\s*([^,]+)\s*,(.*)\}\s*$", raw_bibtex, flags=re.DOTALL)
        if not m_head:
            return synthesize_verified_bibtex(fallback_record, target_key)

        rekeyed = re.sub(
            r"^\s*@(\w+)\s*\{\s*[^,]+\s*,",
            rf"@\1{{{target_key},",
            raw_bibtex.strip(),
            count=1,
        )
        # 閉じ括弧の前に改行が無い場合（DOI negotiationの1行出力対策）は改行を挿入
        if not re.search(r"\n\s*\}\s*$", rekeyed):
            rekeyed = re.sub(r"\}\s*$", "\n}", rekeyed)

        parsed = parse_bib_entries(rekeyed)
        if target_key not in parsed or not parsed[target_key].get("title"):
            return synthesize_verified_bibtex(fallback_record, target_key)

        # abstract が公式 BibTeX に無くキャッシュにある場合は補完
        if "abstract" not in parsed[target_key]["fields"] and fallback_record.get("abstract"):
            abs_clean = _escape_bibtex_value(fallback_record["abstract"])[:1500]
            rekeyed = re.sub(
                r"\n\s*\}\s*$",
                f",\n  abstract = {{{abs_clean}}}\n}}",
                rekeyed,
            )
        return rekeyed

    # ------------------------------------------------------------------
    # コア機能メソッド (テストおよび MCP ツールから直接呼び出し可能)
    # ------------------------------------------------------------------
    def search_for_chapters(
        self,
        query: str,
        chapter_theme: str = "general",
        providers: Optional[List[str]] = None,
        min_citations: int = 0,
        year_from: Optional[int] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """第1・2章のテーマに沿って外部学術APIとローカルキャッシュを横断検索する"""
        anchor_data = None
        for anc in (self.workspace_root / "context" / "anchor.json", self.workspace_root / "context" / "anchor.sample.json"):
            if anc.exists():
                try:
                    anchor_data = json.loads(anc.read_text(encoding="utf-8"))
                    break
                except Exception:
                    pass
        profiles = load_survey_profiles(self.workspace_root, anchor_data=anchor_data).theme_profiles
        profile = profiles.get(chapter_theme, profiles.get("general", CHAPTER_THEME_PROFILES["general"]))
        effective_providers = providers or ["openalex", "crossref", "semantic_scholar", "arxiv"]

        # ユーザークエリを主軸としつつ、キャッシュおよび外部APIを検索
        search_res = self.novelty_tool.search_and_cache(
            query=query,
            providers=effective_providers,
            limit=max(limit, 8),
        )

        # ローカルキャッシュからもクエリ語に合致する過去の有望文献を統合抽出
        tokens = [t.lower() for t in re.split(r"\s+", query.strip()) if len(t) >= 2]
        combined_by_dedup: Dict[str, Dict[str, Any]] = {}

        def _ingest(p: Dict[str, Any]) -> None:
            doi = normalize_doi(p.get("doi") or p.get("url") or "")
            nt = normalize_title_for_dedup(p.get("title", ""))
            dedup_key = f"doi:{doi.lower()}" if doi else f"title:{nt or p.get('paper_id')}"
            existing = combined_by_dedup.get(dedup_key)
            if existing is None:
                rec = dict(p)
                rec["doi"] = doi
                combined_by_dedup[dedup_key] = rec
            else:
                # 複数ソースでヒットした場合、被引用数の最大値とより長いAbstractを採用
                existing["citation_count"] = max(
                    int(existing.get("citation_count") or 0),
                    int(p.get("citation_count") or 0),
                )
                if len(p.get("abstract") or "") > len(existing.get("abstract") or ""):
                    existing["abstract"] = p.get("abstract") or ""
                if not existing.get("tldr") and p.get("tldr"):
                    existing["tldr"] = p.get("tldr")
                if not existing.get("venue") and p.get("venue"):
                    existing["venue"] = p.get("venue")
                if not existing.get("doi") and doi:
                    existing["doi"] = doi

        for p in search_res.get("papers", []):
            _ingest(p)

        # SQLite キャッシュ内の既存合致文献もフォールバック統合（オフライン/429耐性）
        with sqlite3.connect(self.novelty_tool.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM papers").fetchall()
            for r in rows:
                d_row = dict(r)
                haystack = f"{d_row.get('title', '')} {d_row.get('abstract', '')} {d_row.get('tldr', '')}".lower()
                if tokens and all(tok in haystack for tok in tokens[:3]):
                    _ingest(d_row)

        ref_entries = self._load_bib_file(self.references_bib_path)
        cand_entries = self._load_bib_file(self.candidates_bib_path)
        ref_keys, ref_dois, ref_titles = self._build_bib_lookup_sets(ref_entries)
        cand_keys, cand_dois, cand_titles = self._build_bib_lookup_sets(cand_entries)
        all_known_keys = ref_keys | cand_keys

        filtered: List[Dict[str, Any]] = []
        for rec in combined_by_dedup.values():
            cites = int(rec.get("citation_count") or 0)
            yr = int(rec.get("year") or 0)
            if cites < min_citations:
                continue
            if year_from is not None and yr > 0 and yr < year_from:
                continue

            doi_low = (rec.get("doi") or "").lower()
            nt = normalize_title_for_dedup(rec.get("title", ""))

            existing_ref_key = ref_dois.get(doi_low) or ref_titles.get(nt)
            existing_cand_key = cand_dois.get(doi_low) or cand_titles.get(nt)

            if existing_ref_key:
                bib_status = "in_references_bib"
                suggested_key = existing_ref_key
            elif existing_cand_key:
                bib_status = "staged_in_candidates_bib"
                suggested_key = existing_cand_key
            else:
                bib_status = "not_staged"
                suggested_key = build_deterministic_citation_key(
                    rec.get("authors", ""),
                    rec.get("title", ""),
                    yr,
                    all_known_keys,
                )

            # クエリ語一致率 + 被引用数対数スコアでランキング
            hay = f"{rec.get('title', '')} {rec.get('abstract', '')}".lower()
            kw_hits = sum(1 for t in tokens if t in hay) if tokens else 1
            rank_score = round(kw_hits * 2.0 + math.log10(cites + 1), 3)

            filtered.append({
                "paper_id": rec.get("paper_id"),
                "source": rec.get("source"),
                "title": rec.get("title"),
                "authors": rec.get("authors"),
                "year": yr,
                "venue": rec.get("venue"),
                "doi": rec.get("doi") or "",
                "url": rec.get("url") or "",
                "citation_count": cites,
                "tldr": rec.get("tldr") or "",
                "verbatim_abstract": rec.get("abstract") or "",
                "bib_status": bib_status,
                "suggested_citation_key": suggested_key,
                "rank_score": rank_score,
            })

        filtered.sort(key=lambda x: (x["rank_score"], x["citation_count"], x["year"]), reverse=True)

        return {
            "query": query,
            "chapter_theme": chapter_theme,
            "theme_label": profile["label"],
            "usage_guide": profile["usage_guide"],
            "provider_stats": search_res.get("provider_stats", {}),
            "total_matched": len(filtered),
            "results": filtered[:limit],
        }

    def resolve_bibtex(
        self,
        identifier: str,
        custom_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """paper_id / DOI / arXiv ID から実在検証済みの BibTeX エントリを解決する（未検証文字列は拒絶）"""
        ident = (identifier or "").strip()
        if not ident:
            return {"verified": False, "error": "identifier が空です。paper_id, DOI, または arXiv ID を指定してください。"}

        # 1. ローカルキャッシュの照会
        record = self._find_cached_paper(ident)

        # 2. キャッシュ未命中かつ DOI の場合は Crossref / OpenAlex から直接検証取得
        norm_d = normalize_doi(ident)
        if record is None and norm_d:
            record = self.novelty_tool.fetch_work_by_doi(norm_d)

        # 3. キャッシュ未命中かつ arXiv ID 形式の場合は arXiv API で検証
        arxiv_match = re.match(r"^(?:arxiv[:_])?(\d{4}\.\d{4,5}(?:v\d+)?)$", ident, flags=re.IGNORECASE)
        if record is None and arxiv_match:
            aid = arxiv_match.group(1)
            papers, st = self.novelty_tool.fetch_arxiv(aid, limit=3)
            if st == "ok" and papers:
                exact = next((p for p in papers if aid.split("v")[0] in p.get("paper_id", "")), papers[0])
                self.novelty_tool.save_papers_to_cache([exact])
                record = exact

        if record is None or not (record.get("title") or "").strip():
            return {
                "verified": False,
                "identifier": ident,
                "error": (
                    f"識別子 '{ident}' に対応する実在文献を外部学術APIまたは検証キャッシュで確認できませんでした。"
                    "ハルシネーション防止（ADR-0006）のため BibTeX 生成を拒絶しました。"
                ),
            }

        ref_entries = self._load_bib_file(self.references_bib_path)
        cand_entries = self._load_bib_file(self.candidates_bib_path)
        existing_keys = set(ref_entries.keys()) | set(cand_entries.keys())

        if custom_key and custom_key.strip():
            sanitized_custom = re.sub(r"[^a-zA-Z0-9_\-\:\.]", "", custom_key.strip())
            citation_key = sanitized_custom or build_deterministic_citation_key(
                record.get("authors", ""), record.get("title", ""), record.get("year", 0), existing_keys
            )
        else:
            citation_key = build_deterministic_citation_key(
                record.get("authors", ""), record.get("title", ""), record.get("year", 0), existing_keys
            )

        doi_val = normalize_doi(record.get("doi") or record.get("url") or norm_d)
        official_bib = self.fetch_official_doi_bibtex(doi_val) if doi_val else None

        if official_bib:
            bibtex_str = self._rekey_and_normalize_bibtex(official_bib, citation_key, record)
            resolution_method = "doi_content_negotiation"
        else:
            bibtex_str = synthesize_verified_bibtex(record, citation_key)
            resolution_method = f"verified_metadata_{record.get('source', 'cache')}"

        return {
            "verified": True,
            "identifier": ident,
            "paper_id": record.get("paper_id", ""),
            "citation_key": citation_key,
            "resolution_method": resolution_method,
            "title": record.get("title", ""),
            "authors": record.get("authors", ""),
            "year": record.get("year", 0),
            "venue": record.get("venue", ""),
            "doi": doi_val,
            "url": record.get("url", ""),
            "bibtex": bibtex_str,
        }

    def stage_candidate(
        self,
        identifier: str,
        target_chapter: str = "ch1",
        rationale: str = "",
        custom_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """[Stage 1] 検証済み文献を bib/candidates.bib にステージング保存する（references.bib は不変）"""
        resolved = self.resolve_bibtex(identifier=identifier, custom_key=custom_key)
        if not resolved.get("verified"):
            return {
                "staged": False,
                "status": "rejected_unverified",
                "error": resolved.get("error", "未検証文献のためステージングを拒絶しました。"),
            }

        ref_entries = self._load_bib_file(self.references_bib_path)
        cand_entries = self._load_bib_file(self.candidates_bib_path)
        _, ref_dois, ref_titles = self._build_bib_lookup_sets(ref_entries)
        _, cand_dois, cand_titles = self._build_bib_lookup_sets(cand_entries)

        doi_low = (resolved.get("doi") or "").lower()
        nt = normalize_title_for_dedup(resolved.get("title", ""))

        # 既に references.bib に登録済みの場合は既存キーを案内して重複防止
        if (doi_low and doi_low in ref_dois) or (nt and nt in ref_titles) or (resolved["citation_key"] in ref_entries):
            existing_key = (
                ref_dois.get(doi_low)
                or ref_titles.get(nt)
                or resolved["citation_key"]
            )
            return {
                "staged": False,
                "status": "already_in_references",
                "citation_key": existing_key,
                "message": f"同一文献が既に bib/references.bib にキー '{existing_key}' として登録されています。そのまま [@{existing_key}] として引用可能です。",
            }

        # 既に candidates.bib にステージング済みの場合
        if (doi_low and doi_low in cand_dois) or (nt and nt in cand_titles) or (resolved["citation_key"] in cand_entries):
            existing_cand = (
                cand_dois.get(doi_low)
                or cand_titles.get(nt)
                or resolved["citation_key"]
            )
            return {
                "staged": False,
                "status": "already_staged",
                "citation_key": existing_cand,
                "message": f"同一文献は既に bib/candidates.bib にキー '{existing_cand}' としてステージング済みです。",
            }

        self.bib_dir.mkdir(parents=True, exist_ok=True)
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        clean_chapter = re.sub(r"[^a-zA-Z0-9_\-]", "", target_chapter or "ch1")
        clean_rationale = re.sub(r"[\r\n|]+", " ", rationale or "第1・2章の論拠補強").strip()

        meta_comment = (
            f"% [CANDIDATE] key={resolved['citation_key']} | chapter={clean_chapter} "
            f"| source={resolved['resolution_method']} | doi={resolved.get('doi') or 'N/A'} "
            f"| staged_at={now_iso} | rationale={clean_rationale}"
        )
        block = f"\n{meta_comment}\n{resolved['bibtex']}\n"

        existing_text = (
            self.candidates_bib_path.read_text(encoding="utf-8")
            if self.candidates_bib_path.exists()
            else "% bib/candidates.bib - Verified Staged Literature Candidates (Stage 1)\n"
        )
        self.candidates_bib_path.write_text(existing_text.rstrip() + "\n" + block, encoding="utf-8")

        return {
            "staged": True,
            "status": "staged_to_candidates",
            "citation_key": resolved["citation_key"],
            "target_chapter": clean_chapter,
            "candidates_file": str(self.candidates_bib_path.relative_to(self.workspace_root).as_posix()),
            "title": resolved["title"],
            "doi": resolved.get("doi", ""),
            "bibtex": resolved["bibtex"],
            "message": (
                f"検証済み文献 '{resolved['citation_key']}' を bib/candidates.bib にステージングしました。"
                "本文で正式引用する前に Area Chair または人間承認のもと `literature_promote_candidates` を実行してください。"
            ),
        }

    def list_candidates(self, target_chapter: Optional[str] = None) -> Dict[str, Any]:
        """bib/candidates.bib にステージングされている候補文献一覧と昇格状態を返す"""
        if not self.candidates_bib_path.exists():
            return {"count": 0, "candidates": [], "candidates_file": "bib/candidates.bib"}

        raw_text = self.candidates_bib_path.read_text(encoding="utf-8")
        cand_entries = parse_bib_entries(raw_text)
        ref_entries = self._load_bib_file(self.references_bib_path)
        _, ref_dois, ref_titles = self._build_bib_lookup_sets(ref_entries)

        # メタデータコメント行の抽出
        meta_by_key: Dict[str, Dict[str, str]] = {}
        for line in raw_text.splitlines():
            if line.startswith("% [CANDIDATE]"):
                payload = line[len("% [CANDIDATE]"):].strip()
                kv: Dict[str, str] = {}
                for part in payload.split("|"):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        kv[k.strip()] = v.strip()
                if "key" in kv:
                    meta_by_key[kv["key"]] = kv

        items: List[Dict[str, Any]] = []
        for key, entry in cand_entries.items():
            meta = meta_by_key.get(key, {})
            chap = meta.get("chapter", "unspecified")
            if target_chapter and chap != target_chapter:
                continue

            fields = entry.get("fields", {})
            doi_val = normalize_doi(fields.get("doi") or fields.get("url") or "")
            nt = normalize_title_for_dedup(entry.get("title", ""))
            promoted_key = (
                key if key in ref_entries else (ref_dois.get(doi_val.lower()) or ref_titles.get(nt))
            )

            items.append({
                "citation_key": key,
                "title": entry.get("title", ""),
                "author": entry.get("author", ""),
                "year": entry.get("year", ""),
                "type": entry.get("type", ""),
                "doi": doi_val,
                "target_chapter": chap,
                "source": meta.get("source", ""),
                "rationale": meta.get("rationale", ""),
                "staged_at": meta.get("staged_at", ""),
                "already_in_references": bool(promoted_key),
                "references_key": promoted_key or "",
            })

        return {
            "count": len(items),
            "candidates_file": "bib/candidates.bib",
            "candidates": items,
        }

    def promote_candidates(
        self,
        citation_keys: List[str],
        remove_from_candidates: bool = True,
    ) -> Dict[str, Any]:
        """[Stage 2: Area Chair / 承認後専用] bib/candidates.bib の指定キーを bib/references.bib へ昇格追記する"""
        if get_citation_mode(self.workspace_root) == "verified_only":
            return {
                "promoted": [],
                "skipped": [],
                "missing": list(citation_keys or []),
                "error": (
                    "現在 Verified-Only Agent Mode (citation_mode='verified_only') が有効なため、"
                    "AI による新規文献昇格は禁止されています。人間が確認の上 verify_citations.py で承認してください。"
                ),
            }

        if not citation_keys:
            return {"promoted": [], "skipped": [], "missing": [], "error": "citation_keys が指定されていません。"}

        if not self.candidates_bib_path.exists():
            return {
                "promoted": [],
                "skipped": [],
                "missing": list(citation_keys),
                "error": "bib/candidates.bib が存在しません。",
            }

        cand_text = self.candidates_bib_path.read_text(encoding="utf-8")
        cand_entries = parse_bib_entries(cand_text)

        self.bib_dir.mkdir(parents=True, exist_ok=True)
        ref_text = (
            self.references_bib_path.read_text(encoding="utf-8")
            if self.references_bib_path.exists()
            else ""
        )
        ref_entries = parse_bib_entries(ref_text)
        _, ref_dois, ref_titles = self._build_bib_lookup_sets(ref_entries)

        promoted: List[str] = []
        skipped: List[Dict[str, str]] = []
        missing: List[str] = []
        blocks_to_append: List[str] = []

        for req_key in citation_keys:
            if req_key not in cand_entries:
                missing.append(req_key)
                continue

            entry = cand_entries[req_key]
            fields = entry.get("fields", {})
            doi_low = normalize_doi(fields.get("doi") or fields.get("url") or "").lower()
            nt = normalize_title_for_dedup(entry.get("title", ""))

            dup_key = (
                req_key
                if req_key in ref_entries
                else (ref_dois.get(doi_low) if doi_low else None) or (ref_titles.get(nt) if nt else None)
            )
            if dup_key:
                skipped.append({"requested_key": req_key, "existing_references_key": dup_key})
                continue

            blocks_to_append.append(entry["raw_bibtex"])
            promoted.append(req_key)
            ref_entries[req_key] = entry
            if doi_low:
                ref_dois[doi_low] = req_key
            if nt:
                ref_titles[nt] = req_key

        if blocks_to_append:
            new_ref_text = ref_text.rstrip() + "\n\n" + "\n\n".join(blocks_to_append) + "\n"
            # 書き込み前にパース整合性を検証
            verified_after = parse_bib_entries(new_ref_text)
            for pk in promoted:
                if pk not in verified_after:
                    return {
                        "promoted": [],
                        "skipped": skipped,
                        "missing": missing,
                        "error": f"昇格後の BibTeX 構文検証に失敗したためロールバックしました: {pk}",
                    }
            self.references_bib_path.write_text(new_ref_text, encoding="utf-8")

        if remove_from_candidates and promoted:
            remaining_lines: List[str] = []
            # 昇格済みエントリ以外の候補を再構成
            remaining_blocks: List[str] = [
                "% bib/candidates.bib - Verified Staged Literature Candidates (Stage 1)"
            ]
            meta_map: Dict[str, str] = {}
            for line in cand_text.splitlines():
                if line.startswith("% [CANDIDATE]") and f"key=" in line:
                    m_k = re.search(r"key=([^\s|]+)", line)
                    if m_k:
                        meta_map[m_k.group(1)] = line

            for k, entry in cand_entries.items():
                if k in promoted:
                    continue
                if k in meta_map:
                    remaining_blocks.append(meta_map[k])
                remaining_blocks.append(entry["raw_bibtex"])
            self.candidates_bib_path.write_text("\n\n".join(remaining_blocks) + "\n", encoding="utf-8")

        return {
            "promoted": promoted,
            "skipped": skipped,
            "missing": missing,
            "references_total": len(ref_entries),
            "message": f"{len(promoted)} 件の検証済み文献を bib/references.bib へ昇格しました。",
        }

    def build_chapter_evidence_pack(
        self,
        chapter: str = "all",
        include_staged: bool = True,
    ) -> Dict[str, Any]:
        """bib/references.bib (verified_only 時は bib/verified_references.bib のみ) とキャッシュを突合し、1・2章執筆用 Verbatim Evidence Pack を生成する"""
        mode = get_citation_mode(self.workspace_root)
        active_bib = resolve_active_bib_path(self.workspace_root)
        effective_include_staged = include_staged and (mode != "verified_only")

        ref_entries = self._load_bib_file(active_bib)
        cand_info = self.list_candidates() if effective_include_staged else {"candidates": []}
        cand_entries = self._load_bib_file(self.candidates_bib_path) if effective_include_staged else {}
        cand_meta_by_key = {c["citation_key"]: c for c in cand_info.get("candidates", [])}

        # キャッシュ内の論文情報を DOI / 正規化タイトルで引ける辞書化
        cache_by_doi: Dict[str, Dict[str, Any]] = {}
        cache_by_title: Dict[str, Dict[str, Any]] = {}
        with sqlite3.connect(self.novelty_tool.db_path) as conn:
            conn.row_factory = sqlite3.Row
            for r in conn.execute("SELECT * FROM papers").fetchall():
                d = dict(r)
                doi_low = normalize_doi(d.get("doi") or d.get("url") or "").lower()
                if doi_low:
                    cache_by_doi[doi_low] = d
                nt = normalize_title_for_dedup(d.get("title", ""))
                if nt:
                    cache_by_title[nt] = d

        evidence_pool: List[Dict[str, Any]] = []
        ev_counter = 1

        def _classify_section(title_text: str, abs_text: str, staged_chap: str = "") -> str:
            if staged_chap in ("ch1", "ch2"):
                return staged_chap
            combined = f"{title_text} {abs_text}".lower()
            if any(w in combined for w in ("overload", "loss aversion", "foraging", "bounded rationality", "anxiety", "decision-making", "履修選択", "意思決定")):
                return "ch1"
            return "ch2"

        for source_status, entries_dict in [
            ("in_references_bib", ref_entries),
            ("staged_in_candidates_bib", cand_entries),
        ]:
            for key, entry in entries_dict.items():
                if source_status == "staged_in_candidates_bib" and key in ref_entries:
                    continue
                fields = entry.get("fields", {})
                doi_val = normalize_doi(fields.get("doi") or fields.get("url") or "")
                nt = normalize_title_for_dedup(entry.get("title", ""))
                cached = cache_by_doi.get(doi_val.lower()) or cache_by_title.get(nt) or {}

                verbatim_abs = fields.get("abstract") or cached.get("abstract") or ""
                tldr = cached.get("tldr") or ""
                staged_meta = cand_meta_by_key.get(key, {})
                sec_tag = _classify_section(
                    entry.get("title", ""),
                    verbatim_abs,
                    staged_meta.get("target_chapter", "")[:3],
                )
                if chapter in ("ch1", "ch2") and sec_tag != chapter:
                    continue

                evidence_pool.append({
                    "evidence_id": f"EV-{ev_counter:03d}",
                    "citation_key": key,
                    "bib_status": source_status,
                    "recommended_chapter": sec_tag,
                    "title": entry.get("title", ""),
                    "author": entry.get("author", ""),
                    "year": entry.get("year", ""),
                    "venue": fields.get("journal") or fields.get("booktitle") or cached.get("venue") or "",
                    "doi": doi_val,
                    "citation_count": int(cached.get("citation_count") or 0),
                    "tldr": tldr,
                    "verbatim_abstract": verbatim_abs,
                    "rationale": staged_meta.get("rationale", ""),
                    "citable_now": source_status == "in_references_bib",
                })
                ev_counter += 1

        return {
            "chapter_filter": chapter,
            "total_evidence_items": len(evidence_pool),
            "citable_immediately_count": sum(1 for e in evidence_pool if e["citable_now"]),
            "staged_pending_promotion_count": sum(1 for e in evidence_pool if not e["citable_now"]),
            "evidence_pool": evidence_pool,
        }

    # ------------------------------------------------------------------
    # FastMCP サーバーへのツール登録
    # ------------------------------------------------------------------
    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="literature_search_for_chapters",
            description=(
                "第1章（背景・選択過負荷・損失回避・探索摩擦・履修支援）および第2章（関連研究4軸比較）向けに、"
                "OpenAlex / Crossref / Semantic Scholar / arXiv を横断検索し、引用候補と要約エビデンスを返す。"
            ),
        )
        def literature_search_for_chapters(
            query: str,
            chapter_theme: str = "general",
            providers: Optional[List[str]] = None,
            min_citations: int = 0,
            year_from: Optional[int] = None,
            limit: int = 10,
        ) -> Dict[str, Any]:
            return self.search_for_chapters(
                query=query,
                chapter_theme=chapter_theme,
                providers=providers,
                min_citations=min_citations,
                year_from=year_from,
                limit=limit,
            )

        @server.tool(
            name="literature_resolve_bibtex",
            description=(
                "paper_id, DOI ('10.xxxx/...'), または arXiv ID から実在性を検証した上で、"
                "DOI Content Negotiation または検証済みメタデータから決定論的 BibTeX を生成する。"
            ),
        )
        def literature_resolve_bibtex(
            identifier: str,
            custom_key: Optional[str] = None,
        ) -> Dict[str, Any]:
            return self.resolve_bibtex(identifier=identifier, custom_key=custom_key)

        @server.tool(
            name="literature_stage_candidate",
            description=(
                "[Stage 1: 候補ステージング] 実在検証済みの文献 (paper_id / DOI / arXiv ID) を "
                "bib/candidates.bib にステージング保存する（references.bib は直接変更しない）。"
            ),
        )
        def literature_stage_candidate(
            identifier: str,
            target_chapter: str = "ch1",
            rationale: str = "",
            custom_key: Optional[str] = None,
        ) -> Dict[str, Any]:
            return self.stage_candidate(
                identifier=identifier,
                target_chapter=target_chapter,
                rationale=rationale,
                custom_key=custom_key,
            )

        @server.tool(
            name="literature_list_candidates",
            description="bib/candidates.bib にステージングされている検証済み候補文献と references.bib への昇格状況を一覧取得する。",
        )
        def literature_list_candidates(target_chapter: Optional[str] = None) -> Dict[str, Any]:
            return self.list_candidates(target_chapter=target_chapter)

        @server.tool(
            name="literature_promote_candidates",
            description=(
                "[Stage 2: 承認後昇格 (Area Chair 専用)] bib/candidates.bib の指定キーを重複・構文検査の上で "
                "bib/references.bib へ正式追記し、Pandoc [@key] 引用を有効化する。"
            ),
        )
        def literature_promote_candidates(
            citation_keys: List[str],
            remove_from_candidates: bool = True,
        ) -> Dict[str, Any]:
            return self.promote_candidates(
                citation_keys=citation_keys,
                remove_from_candidates=remove_from_candidates,
            )

        @server.tool(
            name="literature_build_chapter_evidence_pack",
            description=(
                "bib/references.bib および bib/candidates.bib とローカル文献キャッシュを突合し、"
                "第1章・第2章執筆用の原文アブストラクト付き Verbatim Evidence Pack (EV-001...) を出力する。"
            ),
        )
        def literature_build_chapter_evidence_pack(
            chapter: str = "all",
            include_staged: bool = True,
        ) -> Dict[str, Any]:
            return self.build_chapter_evidence_pack(chapter=chapter, include_staged=include_staged)
