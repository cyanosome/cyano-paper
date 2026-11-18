#!/usr/bin/env python3
# scripts/validate_mermaid.py - Mermaid構文静的リンタースクリプト
# 
# 使い方:
#   uv run python scripts/validate_mermaid.py docs/architecture.md
#   uv run python scripts/validate_mermaid.py --all

import re
import sys
from pathlib import Path

def validate_mermaid_code(code: str, block_name: str = "Block"):
    errors = []
    warnings = []
    lines = code.splitlines()

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("%%"):
            continue

        # 1. Check for unquoted parenthesis / brackets / slashes in edge labels: |label|
        edge_label_matches = re.findall(r"(\-\->|\-\.\->|==>|<--|<-->|<-\.->|<==>)\|([^\|]+)\|", stripped)
        for arrow, label in edge_label_matches:
            label_trimmed = label.strip()
            # If not properly enclosed in double quotes: "..."
            if not (label_trimmed.startswith('"') and label_trimmed.endswith('"')):
                if any(char in label_trimmed for char in ["(", ")", "{", "}", "[", "]", "/", "=", "<", ">", ";", " "]):
                    errors.append(
                        f"Line {idx}: Unquoted special characters or spaces in edge label |{label_trimmed}|. "
                        f"Fix: |\"{label_trimmed}\"|"
                    )

        # 2. Check for unquoted brackets inside node labels
        node_matches = re.findall(r'(\b\w+)\s*(\[|\(|\{\{|\(\()([^"\'\]\)\}]*)(\]|\)|\}\}|\)\))', stripped)
        for node_id, open_b, inner, close_b in node_matches:
            inner_trimmed = inner.strip()
            if any(char in inner_trimmed for char in ["(", ")", "{", "}", "[", "]"]):
                warnings.append(
                    f"Line {idx}: Unquoted parenthesis/brackets inside node {node_id}{open_b}{inner_trimmed}{close_b}. "
                    f"Recommended: {node_id}{open_b}\"{inner_trimmed}\"{close_b}"
                )

    return errors, warnings

def validate_markdown_file(file_path: Path):
    if not file_path.exists():
        print(f"File not found: {file_path}")
        return False

    content = file_path.read_text(encoding="utf-8")
    blocks = re.findall(r"```mermaid\s+(.*?)\s+```", content, re.DOTALL)

    if not blocks:
        return True

    print(f"=== Validating {len(blocks)} Mermaid block(s) in {file_path} ===")
    has_error = False

    for i, block in enumerate(blocks, 1):
        errors, warnings = validate_mermaid_code(block, f"Block #{i}")
        if not errors and not warnings:
            print(f"  [Mermaid Block #{i}]: PASS")
        else:
            print(f"  [Mermaid Block #{i}]: FAIL")
            if errors:
                has_error = True
                for err in errors:
                    print(f"    x {err}")
            if warnings:
                for w in warnings:
                    print(f"    ! {w}")

    return not has_error

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        md_files = list(Path(".").glob("**/*.md"))
        all_passed = True
        for md in md_files:
            if any(p in md.parts for p in [".git", ".gemini", "external", ".venv", "dist"]):
                continue
            if not validate_markdown_file(md):
                all_passed = False
        sys.exit(0 if all_passed else 1)
    else:
        target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/architecture.md")
        ok = validate_markdown_file(target)
        sys.exit(0 if ok else 1)
