"""backend.mcp_hub.tools.bibtex_tool - Literature MCP 書誌検索・引用突合・Citation Mode 制御ツール

仕様準拠:
  - ADR-0006: 客観的学術表現リライト規則 (Rule R1〜R3) の採用と引用キー実在性検査
  - 2層 BibTeX ガバナンス:
    - llm_assisted (デフォルト): bib/references.bib (LLM 作業プール) を使用
    - verified_only (Verified-Only Agent Mode): bib/verified_references.bib (人間検証済み SSOT) のみ許可
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml
from mcp.server.mcpserver import MCPServer
from backend.mcp_hub.tools.base import BaseTool


VALID_CITATION_MODES = ("llm_assisted", "verified_only")


def get_citation_mode(workspace_root: Path) -> str:
    """config/target_conf.yaml から現在の引用検証モードを取得する (デフォルト: llm_assisted)"""
    config_path = workspace_root / "config" / "target_conf.yaml"
    if not config_path.exists():
        return "llm_assisted"
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        mode = str(data.get("format_constraints", {}).get("citation_mode", "llm_assisted")).strip().lower()
        return mode if mode in VALID_CITATION_MODES else "llm_assisted"
    except Exception:
        return "llm_assisted"


def set_citation_mode(workspace_root: Path, mode: str) -> bool:
    """config/target_conf.yaml の citation_mode を切り替える"""
    norm_mode = mode.strip().lower()
    if norm_mode not in VALID_CITATION_MODES:
        raise ValueError(f"無効な citation_mode です: {mode} ('llm_assisted' または 'verified_only' を指定してください)")

    config_path = workspace_root / "config" / "target_conf.yaml"
    if not config_path.exists():
        return False

    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if "format_constraints" not in data or not isinstance(data["format_constraints"], dict):
        data["format_constraints"] = {}
    data["format_constraints"]["citation_mode"] = norm_mode
    config_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return True


def resolve_active_bib_path(workspace_root: Path) -> Path:
    """現在の citation_mode に応じた有効な BibTeX ファイルパスを解決する"""
    mode = get_citation_mode(workspace_root)
    if mode == "verified_only":
        return workspace_root / "bib" / "verified_references.bib"
    return workspace_root / "bib" / "references.bib"


def _extract_balanced_braces(text: str, open_idx: int) -> tuple[str, int]:
    """open_idx の '{' から対応する閉じ '}' までをブレースバランスで抽出する"""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
        i += 1
    return text[open_idx + 1 :], n - 1


def _parse_bib_fields(raw_body: str) -> Dict[str, str]:
    """BibTeX エントリ本体からネスト中括弧に対応してフィールド辞書を抽出する"""
    fields: Dict[str, str] = {}
    i = 0
    n = len(raw_body)
    key_re = re.compile(r"([a-zA-Z0-9_\-]+)\s*=\s*")

    while i < n:
        m = key_re.search(raw_body, i)
        if not m:
            break
        f_name = m.group(1).strip().lower()
        val_start = m.end()
        while val_start < n and raw_body[val_start].isspace():
            val_start += 1
        if val_start >= n:
            break

        ch = raw_body[val_start]
        if ch == "{":
            raw_val, close_idx = _extract_balanced_braces(raw_body, val_start)
            i = close_idx + 1
        elif ch == '"':
            j = val_start + 1
            while j < n:
                if raw_body[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if raw_body[j] == '"':
                    break
                j += 1
            raw_val = raw_body[val_start + 1 : j]
            i = j + 1
        else:
            j = val_start
            while j < n and raw_body[j] not in ",}\r\n":
                j += 1
            raw_val = raw_body[val_start:j]
            i = j

        fields[f_name] = re.sub(r"\s+", " ", raw_val.strip())

    return fields


def parse_bib_entries(bib_text: str) -> Dict[str, Dict[str, Any]]:
    """BibTeX テキストから各エントリの構造化辞書を抽出するパーサー（ネスト中括弧・単一行完全対応）"""
    entries: Dict[str, Dict[str, Any]] = {}
    header_re = re.compile(r"@(?P<type>\w+)\s*\{\s*(?P<key>[a-zA-Z0-9_\-\:\.]+)\s*,", re.DOTALL)

    pos = 0
    n = len(bib_text)
    while pos < n:
        match = header_re.search(bib_text, pos)
        if not match:
            break

        entry_type = match.group("type").strip()
        key = match.group("key").strip()
        open_brace_idx = bib_text.find("{", match.start())
        full_inner, close_brace_idx = _extract_balanced_braces(bib_text, open_brace_idx)

        # key の後ろの最初の ',' 以降がフィールド本体
        comma_idx = full_inner.find(",")
        raw_body = full_inner[comma_idx + 1 :] if comma_idx != -1 else ""
        fields = _parse_bib_fields(raw_body)

        raw_bibtex = bib_text[match.start() : close_brace_idx + 1].strip()
        entries[key] = {
            "key": key,
            "type": entry_type,
            "title": fields.get("title", ""),
            "author": fields.get("author", ""),
            "year": fields.get("year", ""),
            "fields": fields,
            "raw_bibtex": raw_bibtex,
        }
        pos = close_brace_idx + 1

    return entries


class BibTeXTool(BaseTool):
    """BibTeX 文献データベースの検索、参照取得、本文引用キー突合、Citation Mode 制御ツール"""

    def __init__(self, workspace_root: Path | None = None) -> None:
        self.workspace_root = workspace_root or Path.cwd()
        self.bib_path = self.workspace_root / "bib" / "references.bib"
        self.verified_bib_path = self.workspace_root / "bib" / "verified_references.bib"

    @property
    def name(self) -> str:
        return "bibtex_tool"

    @property
    def description(self) -> str:
        return (
            "現在の Citation Mode (llm_assisted / verified_only) に応じて bib/references.bib または "
            "bib/verified_references.bib を対象に文献検索、詳細取得、未解決引用キー ([?]) 検証、"
            "および引用文脈監査レポート生成を行う。"
        )

    def _get_active_bib_path(self) -> Path:
        return resolve_active_bib_path(self.workspace_root)

    def _load_entries(self, bib_path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
        target_path = bib_path or self._get_active_bib_path()
        if not target_path.exists():
            return {}
        text = target_path.read_text(encoding="utf-8")
        return parse_bib_entries(text)

    def register(self, server: MCPServer) -> None:
        @server.tool(
            name="bibtex_get_citation_mode",
            description="現在の引用検証モード ('llm_assisted' または 'verified_only') と有効な BibTeX ファイル情報を取得する。",
        )
        def get_mode() -> Dict[str, Any]:
            mode = get_citation_mode(self.workspace_root)
            active_path = self._get_active_bib_path()
            active_rel = active_path.relative_to(self.workspace_root).as_posix()
            llm_count = len(self._load_entries(self.bib_path))
            ver_count = len(self._load_entries(self.verified_bib_path))
            return {
                "success": True,
                "citation_mode": mode,
                "is_verified_only": mode == "verified_only",
                "active_bib_file": active_rel,
                "counts": {
                    "references_bib": llm_count,
                    "verified_references_bib": ver_count,
                },
                "message": (
                    "Verified-Only Agent Mode が有効です。bib/verified_references.bib に存在する文献のみ引用可能です。"
                    if mode == "verified_only"
                    else "LLM-Assisted Mode が有効です。日常執筆用に bib/references.bib を参照できます。"
                ),
            }

        @server.tool(
            name="bibtex_set_citation_mode",
            description=(
                "引用検証モードを切り替える (mode: 'llm_assisted' または 'verified_only')。"
                "'verified_only' では人間検証済みの bib/verified_references.bib のみ引用可能となる。"
            ),
        )
        def set_mode(mode: str) -> Dict[str, Any]:
            try:
                ok = set_citation_mode(self.workspace_root, mode)
                current = get_citation_mode(self.workspace_root)
                active_rel = self._get_active_bib_path().relative_to(self.workspace_root).as_posix()
                return {
                    "success": ok,
                    "citation_mode": current,
                    "active_bib_file": active_rel,
                    "message": f"引用検証モードを '{current}' (対象: {active_rel}) に切り替えました。",
                }
            except Exception as e:
                return {"success": False, "error": str(e)}

        @server.tool(
            name="bibtex_generate_citation_report",
            description=(
                "原稿内で引用されている全文献について、検証ステータス (VERIFIED / UNVERIFIED_LLM / MISSING) と "
                "引用箇所・前後文脈スニペットをまとめた監査レポート (reports/citation_audit_report.md) を生成する。"
            ),
        )
        def generate_citation_report(
            target_dir: str = "sample_src",
            output_path: str = "reports/citation_audit_report.md",
        ) -> Dict[str, Any]:
            try:
                from backend.engine.audit.audit_citations_report import write_citation_audit_report

                out_file, audit_data = write_citation_audit_report(
                    workspace_root=self.workspace_root,
                    target_dir=target_dir,
                    output_path=output_path,
                )
                return {
                    "success": True,
                    "report_path": out_file.relative_to(self.workspace_root).as_posix(),
                    "summary": audit_data["summary"],
                    "used_entries": audit_data["used_entries"],
                }
            except Exception as e:
                return {"success": False, "error": str(e)}

        @server.tool(
            name="bibtex_list_citations",
            description="現在の Citation Mode で有効な BibTeX ファイルに登録されている全文献一覧を取得する。",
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
            description="指定された引用キー (citation_key) の書誌情報および BibTeX エントリ文字列を取得する。",
        )
        def get_citation(citation_key: str) -> Dict[str, Any]:
            mode = get_citation_mode(self.workspace_root)
            active_rel = self._get_active_bib_path().relative_to(self.workspace_root).as_posix()
            entries = self._load_entries()
            if citation_key not in entries:
                return {
                    "found": False,
                    "citation_mode": mode,
                    "active_bib_file": active_rel,
                    "error": f"文献キー '{citation_key}' は {active_rel} (mode={mode}) に登録されていません。",
                }
            entry = entries[citation_key]
            return {
                "found": True,
                "citation_mode": mode,
                "active_bib_file": active_rel,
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
                "論文本文 Markdown テキスト内の全引用キー ([@key] 等) を抽出し、"
                "現在の Citation Mode で有効な BibTeX (verified_only 時は bib/verified_references.bib) と突合する。"
            ),
        )
        def validate_citations_in_text(text: str) -> Dict[str, Any]:
            mode = get_citation_mode(self.workspace_root)
            active_rel = self._get_active_bib_path().relative_to(self.workspace_root).as_posix()
            entries = self._load_entries()
            defined_keys = set(entries.keys())

            cite_pattern = re.compile(r"\[@([a-zA-Z0-9_\-\:\.]+)(?:\s*;\s*@([a-zA-Z0-9_\-\:\.]+))*\]")
            single_pattern = re.compile(r"@([a-zA-Z0-9_\-\:\.]+)")

            used_keys: set[str] = set()
            for match in cite_pattern.finditer(text):
                block = match.group(0)
                for sm in single_pattern.finditer(block):
                    key = sm.group(1)
                    if not key.lower().startswith(("fig:", "tbl:", "eq:", "lst:", "sec:")):
                        used_keys.add(key)

            missing_keys = sorted(list(used_keys - defined_keys))
            valid_keys = sorted(list(used_keys & defined_keys))
            unused_keys = sorted(list(defined_keys - used_keys))
            is_valid = len(missing_keys) == 0

            return {
                "is_valid": is_valid,
                "citation_mode": mode,
                "active_bib_file": active_rel,
                "total_used": len(used_keys),
                "valid_keys": valid_keys,
                "missing_keys": missing_keys,
                "unused_keys": unused_keys,
                "message": (
                    f"すべての引用キーが {active_rel} (mode={mode}) に実在しています。"
                    if is_valid
                    else f"未解決/未検証引用が {len(missing_keys)} 件検出されました ({active_rel}, mode={mode}): {missing_keys}"
                ),
            }

        @server.tool(
            name="bibtex_search_citations",
            description="キーワード (タイトル・著者・年度等) で現在のモードで有効な BibTeX ファイルを検索する。",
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
