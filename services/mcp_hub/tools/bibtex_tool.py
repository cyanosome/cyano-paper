"""services.mcp_hub.tools.bibtex_tool - Literature MCP 書誌検索・引用突合ツール

仕様準拠:
  - ADR-0006: 客観的学術表現リライト規則 (Rule R1〜R3) の採用と引用キー実在性検査
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.base import BaseTool


def parse_bib_entries(bib_text: str) -> Dict[str, Dict[str, Any]]:
    """BibTeX テキストから各エントリの構造化辞書を抽出するパーサー"""
    entries: Dict[str, Dict[str, Any]] = {}
    pattern = re.compile(
        r"@(?P<type>\w+)\s*\{\s*(?P<key>[a-zA-Z0-9_\-\:\.]+)\s*,\s*(?P<body>.*?)\n\s*\}",
        re.DOTALL,
    )

    for match in pattern.finditer(bib_text):
        entry_type = match.group("type").strip()
        key = match.group("key").strip()
        raw_body = match.group("body")

        # フィールドの簡易抽出 (field = {value} または field = "value" または field = number)
        fields: Dict[str, str] = {}
        field_pattern = re.compile(
            r"(?P<field>[a-zA-Z0-9_\-]+)\s*=\s*(?:\{(?P<val1>.*?)\}|\"(?P<val2>.*?)\"|(?P<val3>[0-9]+))",
            re.DOTALL,
        )
        for fmatch in field_pattern.finditer(raw_body):
            f_name = fmatch.group("field").strip().lower()
            f_val = (
                fmatch.group("val1")
                or fmatch.group("val2")
                or fmatch.group("val3")
                or ""
            )
            # 改行や余分な空白の正規化
            fields[f_name] = re.sub(r"\s+", " ", f_val.strip())

        entries[key] = {
            "key": key,
            "type": entry_type,
            "title": fields.get("title", ""),
            "author": fields.get("author", ""),
            "year": fields.get("year", ""),
            "fields": fields,
            "raw_bibtex": match.group(0).strip(),
        }

    return entries


class BibTeXTool(BaseTool):
    """BibTeX 文献データベースの検索、参照取得、本文引用キー突合ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.bib_path = self.workspace_root / "bib" / "references.bib"

    @property
    def name(self) -> str:
        return "bibtex_tool"

    @property
    def description(self) -> str:
        return (
            "bib/references.bib に対する決定論的文献検索、特定キーの書誌詳細取得、"
            "および論文本文中の引用キー実在性検証 (未解決引用 [?] の検知) を行う。"
        )

    def _load_entries(self) -> Dict[str, Dict[str, Any]]:
        if not self.bib_path.exists():
            return {}
        text = self.bib_path.read_text(encoding="utf-8")
        return parse_bib_entries(text)

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="bibtex_list_citations",
            description="bib/references.bib に登録されている全文献のキー、種別、タイトル、著者、年度一覧を取得する。",
        )
        def list_citations() -> List[Dict[str, str]]:
            entries = self._load_entries()
            return [
                {
                    "key": e["key"],
                    "type": e["type"],
                    "title": e["title"],
                    "author": e["author"],
                    "year": e["year"],
                }
                for e in entries.values()
            ]

        @server.tool(
            name="bibtex_get_citation",
            description="指定された引用キー (citation_key) の完全な書誌情報および BibTeX エントリ文字列を取得する。",
        )
        def get_citation(citation_key: str) -> Dict[str, Any]:
            entries = self._load_entries()
            if citation_key not in entries:
                return {
                    "found": False,
                    "error": f"文献キー '{citation_key}' は bib/references.bib に登録されていません。",
                }
            entry = entries[citation_key]
            return {
                "found": True,
                "key": entry["key"],
                "type": entry["type"],
                "title": entry["title"],
                "author": entry["author"],
                "year": entry["year"],
                "fields": entry["fields"],
                "raw_bibtex": entry["raw_bibtex"],
            }

        @server.tool(
            name="bibtex_validate_citations_in_text",
            description=(
                "論文本文 Markdown テキストを受け取り、本文中の全引用キー ([@key] 等) を抽出して "
                "bib/references.bib と突合する。未解決引用キー ([?]) を検知してレポートする。"
            ),
        )
        def validate_citations_in_text(text: str) -> Dict[str, Any]:
            entries = self._load_entries()
            defined_keys = set(entries.keys())

            # 本文内の [@key] や [@key1; @key2] の走査
            cite_pattern = re.compile(r"\[@([a-zA-Z0-9_\-\:\.]+)(?:\s*;\s*@([a-zA-Z0-9_\-\:\.]+))*\]")
            single_pattern = re.compile(r"@([a-zA-Z0-9_\-\:\.]+)")

            used_keys: set[str] = set()
            for match in cite_pattern.finditer(text):
                block = match.group(0)
                for sm in single_pattern.finditer(block):
                    used_keys.add(sm.group(1))

            missing_keys = sorted(list(used_keys - defined_keys))
            valid_keys = sorted(list(used_keys & defined_keys))
            unused_keys = sorted(list(defined_keys - used_keys))

            is_valid = len(missing_keys) == 0

            return {
                "is_valid": is_valid,
                "total_used": len(used_keys),
                "valid_keys": valid_keys,
                "missing_keys": missing_keys,
                "unused_keys": unused_keys,
                "message": (
                    "すべての引用キーが実在しています。"
                    if is_valid
                    else f"未解決引用 [?] が {len(missing_keys)} 件検出されました: {missing_keys}"
                ),
            }

        @server.tool(
            name="bibtex_search_citations",
            description="キーワード (タイトル・著者・年度等) で references.bib を部分一致検索する。",
        )
        def search_citations(query: str) -> List[Dict[str, Any]]:
            entries = self._load_entries()
            q = query.strip().lower()
            results = []
            for e in entries.values():
                target_str = f"{e['key']} {e['title']} {e['author']} {e['year']}".lower()
                if q in target_str:
                    results.append(
                        {
                            "key": e["key"],
                            "title": e["title"],
                            "author": e["author"],
                            "year": e["year"],
                            "type": e["type"],
                        }
                    )
            return results
