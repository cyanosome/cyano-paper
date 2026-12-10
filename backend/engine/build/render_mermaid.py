#!/usr/bin/env python3
"""scripts/render_mermaid.py - Mermaid ブロックの自動画像レンダリング & 非破壊プリプロセッサ

機能:
  1. Markdown 内の ```mermaid {#fig:label caption="..."} ... ``` ブロックを抽出・検証する。
  2. SHA-256 ハッシュをキーとして assets/mermaid_cache/mermaid_<hash>.png にキャッシュする。
  3. キャッシュ未命中時はローカル mmdc、または Docker Compose の mermaid サービス
     (docker/mermaid/Dockerfile: Node.js + @mermaid-js/mermaid-cli + Chromium + 日本語フォント)
     を用いて高解像度 PNG を生成する。
  4. 元原稿 (src/, sample_src/) を一切書き換えず、一時ディレクトリへ変換済み Markdown を展開する。
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

MERMAID_BLOCK_RE = re.compile(
    r"```mermaid(?:\s*\{([^}]*)\})?[ \t]*\r?\n(.*?)\r?\n```",
    re.DOTALL,
)


def parse_mermaid_attributes(attr_str: Optional[str]) -> Tuple[Optional[str], Optional[str], str]:
    """Mermaid ブロックの属性文字列から (#fig:id, caption, classes) を抽出する

    例: '#fig:arch .wide caption="全体構成"' -> ('fig:arch', '全体構成', ' .wide')
    """
    if not attr_str:
        return None, None, ""

    fig_id: Optional[str] = None
    caption: Optional[str] = None

    id_match = re.search(r"#([A-Za-z0-9_:-]+)", attr_str)
    if id_match:
        fig_id = id_match.group(1)

    classes = re.findall(r"(?:^|\s)(\.[A-Za-z0-9_-]+)", attr_str)
    extra_classes = (" " + " ".join(classes)) if classes else ""

    cap_match = re.search(r'caption\s*=\s*"([^"]*)"', attr_str)
    if not cap_match:
        cap_match = re.search(r"caption\s*=\s*'([^']*)'", attr_str)
    if cap_match:
        caption = cap_match.group(1)

    return fig_id, caption, extra_classes


def compute_mermaid_hash(code: str) -> str:
    """Mermaid コードの正規化済み SHA-256 先頭12文字を返す"""
    normalized = code.strip().replace("\r\n", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


def render_mermaid_to_png(
    code: str,
    output_png: Path,
    workspace_root: Path,
    scale: int = 2,
    temp_dir: Optional[Path] = None,
) -> bool:
    """Mermaid コードを PNG 画像としてレンダリングする（ローカル mmdc 優先、次いで Docker mermaid）"""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = temp_dir or (output_png.parent / ".mermaid_tmp")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    code_hash = compute_mermaid_hash(code)
    tmp_mmd = tmp_dir / f"tmp_{code_hash}.mmd"
    tmp_mmd.write_text(code.strip() + "\n", encoding="utf-8")

    try:
        # 1. ホスト環境に mmdc が存在すれば優先利用
        mmdc_exe = shutil.which("mmdc")
        if mmdc_exe:
            cmd = [
                mmdc_exe,
                "-i",
                str(tmp_mmd),
                "-o",
                str(output_png),
                "-b",
                "transparent",
                "-s",
                str(scale),
            ]
            res = subprocess.run(
                cmd,
                cwd=str(workspace_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            if res.returncode == 0 and output_png.exists() and output_png.stat().st_size > 0:
                return True

        # 2. Docker Compose の mermaid サービス（Node.js + Chromium + Noto CJK）を使用
        if shutil.which("docker"):
            try:
                rel_mmd = tmp_mmd.resolve().relative_to(workspace_root.resolve()).as_posix()
                rel_png = output_png.resolve().relative_to(workspace_root.resolve()).as_posix()
            except ValueError:
                print(
                    f"[render_mermaid] [WARN] パスがワークスペース外のため Docker マウント不可: {output_png}",
                    file=sys.stderr,
                )
                return False

            cmd = [
                "docker",
                "compose",
                "-f",
                str(workspace_root / "infra" / "compose.yaml"),
                "--profile",
                "tools",
                "run",
                "--rm",
                "mermaid",
                "-i",
                f"/workspace/{rel_mmd}",
                "-o",
                f"/workspace/{rel_png}",
                "-b",
                "transparent",
                "-s",
                str(scale),
            ]
            res = subprocess.run(
                cmd,
                cwd=str(workspace_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            if res.returncode == 0 and output_png.exists() and output_png.stat().st_size > 0:
                return True
            else:
                print(
                    f"[render_mermaid] [WARN] Docker mermaid レンダリング失敗 (code={res.returncode}): {res.stderr.strip()}",
                    file=sys.stderr,
                )
                return False

        print(
            "[render_mermaid] [WARN] mmdc および docker が見つからないため Mermaid 画像変換をスキップしました。",
            file=sys.stderr,
        )
        return False
    except Exception as e:
        print(f"[render_mermaid] [WARN] Mermaid レンダリング中に例外発生: {e}", file=sys.stderr)
        return False
    finally:
        if tmp_mmd.exists():
            try:
                tmp_mmd.unlink()
            except OSError:
                pass


def transform_markdown_content(
    content: str,
    workspace_root: Path,
    cache_dir: Optional[Path] = None,
    temp_dir: Optional[Path] = None,
) -> Tuple[str, int]:
    """Markdown テキスト内の Mermaid ブロックをキャッシュ済み PNG 参照へ置換する

    Returns:
        (置換後のテキスト, 変換に成功した Mermaid ブロック数)
    """
    if "```mermaid" not in content:
        return content, 0

    resolved_cache_dir = cache_dir or (workspace_root / "assets" / "mermaid_cache")
    converted_count = 0

    def _replace_match(match: re.Match[str]) -> str:
        nonlocal converted_count
        attr_str = match.group(1)
        code = match.group(2)

        fig_id, caption, extra_classes = parse_mermaid_attributes(attr_str)
        code_hash = compute_mermaid_hash(code)
        png_path = resolved_cache_dir / f"mermaid_{code_hash}.png"

        # キャッシュヒット確認
        if png_path.exists() and png_path.stat().st_size > 0:
            ok = True
        else:
            ok = render_mermaid_to_png(code, png_path, workspace_root=workspace_root, temp_dir=temp_dir)

        if not ok:
            # Fail-Safe: レンダリング不可時は元のコードブロックを維持
            return match.group(0)

        converted_count += 1
        try:
            rel_img = png_path.resolve().relative_to(workspace_root.resolve()).as_posix()
        except ValueError:
            rel_img = png_path.as_posix()

        cap_text = caption if caption is not None else ("図" if fig_id else "")
        if fig_id:
            attr_suffix = f"{{#{fig_id}{extra_classes}}}"
        elif extra_classes:
            attr_suffix = f"{{{extra_classes.strip()}}}"
        else:
            attr_suffix = ""
        return f"![{cap_text}]({rel_img}){attr_suffix}"

    new_content = MERMAID_BLOCK_RE.sub(_replace_match, content)
    return new_content, converted_count


def preprocess_markdown_files(
    input_paths: List[Path],
    workspace_root: Path,
    temp_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
) -> List[Path]:
    """入力 Markdown ファイル群を非破壊で一時ディレクトリへコピー・前処理し、パス一覧を返す

    Mermaid ブロックが 1 つも含まれないファイルも一時ディレクトリに配置（またはそのまま返却）し、
    Pandoc に渡す一貫した入力リストを構築する。
    """
    # そもそも全ファイルに ```mermaid が含まれない場合は一時ディレクトリを作らずそのまま返す（ゼロオーバーヘッド）
    contents: List[Tuple[Path, str]] = []
    has_any_mermaid = False
    for p in input_paths:
        text = p.read_text(encoding="utf-8")
        if "```mermaid" in text:
            has_any_mermaid = True
        contents.append((p, text))

    if not has_any_mermaid:
        return input_paths

    resolved_temp = temp_dir or (workspace_root / "dist" / ".preprocessed_md")
    resolved_temp.mkdir(parents=True, exist_ok=True)

    output_paths: List[Path] = []
    for orig_path, text in contents:
        transformed, count = transform_markdown_content(
            text,
            workspace_root=workspace_root,
            cache_dir=cache_dir,
            temp_dir=resolved_temp / ".mermaid_tmp",
        )
        dest_path = resolved_temp / orig_path.name
        dest_path.write_text(transformed, encoding="utf-8")
        if count > 0:
            print(
                f"[render_mermaid] {orig_path.name}: {count} 件の Mermaid 図を PNG 画像参照に変換しました。",
                file=sys.stderr,
            )
        output_paths.append(dest_path)

    return output_paths


def main() -> int:
    """CLI 単体テストおよび手動プリプロセス用エントリポイント"""
    import argparse

    parser = argparse.ArgumentParser(description="Mermaid ブロックの PNG 画像レンダリング確認 CLI")
    parser.add_argument("target", type=str, help="対象 Markdown ファイルまたはディレクトリ")
    parser.add_argument("--dry-run", action="store_true", help="置換結果を標準出力に表示（変換自体はキャッシュへ実行）")
    args = parser.parse_args()

    workspace_root = Path(__file__).resolve().parents[3]
    target_path = Path(args.target)
    if not target_path.is_absolute():
        target_path = (workspace_root / target_path).resolve()

    if target_path.is_file():
        files = [target_path]
    elif target_path.is_dir():
        files = sorted(target_path.glob("*.md"))
    else:
        print(f"エラー: 対象が見つかりません: {target_path}", file=sys.stderr)
        return 1

    processed = preprocess_markdown_files(files, workspace_root=workspace_root)
    if args.dry_run:
        for p in processed:
            print(f"=== {p.name} ===")
            print(p.read_text(encoding="utf-8")[:1000])
    else:
        print(f"処理完了: {len(processed)} ファイル")
    return 0


if __name__ == "__main__":
    sys.exit(main())
