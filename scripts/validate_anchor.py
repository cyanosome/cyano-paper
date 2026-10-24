#!/usr/bin/env python3
"""scripts/validate_anchor.py - 不変コアアンカー (anchor.json) スキーマ・セマンティックバリデータ

仕様準拠:
  - ADR-0007: 不変コアアンカー (anchor.json) スキーマの定義と三角論理突合プロトコルの採用
  - ADR-0011: 企画書・初期ドラフトからの対話的アンカー自律生成プロトコルとAgentツール化の採用方針

使い方:
  uv run python scripts/validate_anchor.py
  uv run python scripts/validate_anchor.py context/anchor.sample.json
  uv run python scripts/validate_anchor.py --schema context/schema/anchor.schema.json context/anchor.sample.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import jsonschema


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"
    GRAY = "\033[90m"


def colorize(text: str, color: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"{color}{text}{Color.RESET}"


def validate_anchor_data(
    data: Dict[str, Any],
    schema: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """アンカーの辞書データとスキーマを受け取り、検証結果とエラーメッセージリストを返す。"""
    errors: List[str] = []

    # 1. JSON Schema Draft-07 による構造検証
    validator = jsonschema.Draft7Validator(schema)
    schema_errors = sorted(validator.iter_errors(data), key=lambda e: e.path)
    for err in schema_errors:
        path = " -> ".join([str(p) for p in err.absolute_path]) if err.absolute_path else "root"
        errors.append(f"[SCHEMA_ERROR] {path}: {err.message}")

    # スキーマ構造自体に致命的な破綻がある場合はセマンティック検証をスキップ
    if errors:
        return False, errors

    # 2. セマンティック検証: 貢献ID (C1〜C4) の一意性と連番チェック
    contributions = data.get("contributions", [])
    seen_ids: Set[str] = set()
    for idx, c in enumerate(contributions):
        cid = c.get("id", "")
        expected_id = f"C{idx + 1}"
        if cid in seen_ids:
            errors.append(f"[SEMANTIC_ERROR] contributions[{idx}]: 貢献ID '{cid}' が重複しています。")
        seen_ids.add(cid)
        if cid != expected_id:
            errors.append(
                f"[SEMANTIC_ERROR] contributions[{idx}]: 貢献ID '{cid}' は昇順連番 '{expected_id}' である必要があります。"
            )

    # 3. セマンティック検証: グローバル数式記号表の記号重複チェック
    notations = data.get("global_notation_table", [])
    seen_symbols: Dict[str, int] = {}
    seen_latex_cmds: Dict[str, int] = {}

    for idx, n in enumerate(notations):
        sym = n.get("symbol", "").strip()
        cmd = n.get("latex_cmd", "").strip()

        if sym in seen_symbols:
            prev_idx = seen_symbols[sym]
            errors.append(
                f"[SEMANTIC_ERROR] global_notation_table[{idx}]: シンボル '{sym}' はインデックス {prev_idx} で既に定義されています。"
            )
        else:
            seen_symbols[sym] = idx

        if cmd in seen_latex_cmds:
            prev_idx = seen_latex_cmds[cmd]
            errors.append(
                f"[SEMANTIC_ERROR] global_notation_table[{idx}]: LaTeXコマンド '{cmd}' はインデックス {prev_idx} で既に定義されています。"
            )
        else:
            seen_latex_cmds[cmd] = idx

    return len(errors) == 0, errors


def validate_anchor_file(
    anchor_path: Path,
    schema_path: Path | None = None,
) -> Tuple[bool, List[str]]:
    """ファイルパスを指定してアンカーを検証する。"""
    repo_root = Path(__file__).resolve().parent.parent

    if schema_path is None:
        schema_path = repo_root / "context" / "schema" / "anchor.schema.json"

    if not schema_path.exists():
        return False, [f"[FILE_NOT_FOUND] スキーマファイルが見つかりません: {schema_path}"]

    if not anchor_path.exists():
        return False, [f"[FILE_NOT_FOUND] アンカーファイルが見つかりません: {anchor_path}"]

    try:
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
    except Exception as e:
        return False, [f"[JSON_PARSE_ERROR] スキーマファイルの読み込みに失敗しました: {e}"]

    try:
        with open(anchor_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return False, [f"[JSON_PARSE_ERROR] アンカーファイルの読み込みに失敗しました: {e}"]

    return validate_anchor_data(data, schema)


def main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="不変コアアンカー (anchor.json) スキーマ・セマンティックバリデータ")
    parser.add_argument(
        "anchor_file",
        nargs="?",
        default="context/anchor.sample.json",
        help="検証対象のアンカーJSONファイルパス (デフォルト: context/anchor.sample.json)",
    )
    parser.add_argument(
        "--schema",
        default="context/schema/anchor.schema.json",
        help="JSON Schemaファイルパス (デフォルト: context/schema/anchor.schema.json)",
    )

    args = parser.parse_args()

    anchor_path = Path(args.anchor_file).resolve()
    schema_path = Path(args.schema).resolve()

    print(colorize("=== 不変コアアンカー (SSOT) 形式検証 ===", Color.CYAN + Color.BOLD))
    print(f"  検証対象アンカー: {anchor_path}")
    print(f"  適用スキーマ:     {schema_path}")

    is_valid, errors = validate_anchor_file(anchor_path, schema_path)

    if is_valid:
        print(colorize(f"\n[SUCCESS] アンカーファイルはスキーマおよび整合性規則に完全に適合しています。", Color.GREEN + Color.BOLD))
        return 0
    else:
        print(colorize(f"\n[ERROR] 検証エラーが {len(errors)} 件検出されました:", Color.RED + Color.BOLD))
        for err in errors:
            print(f"  - {err}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
