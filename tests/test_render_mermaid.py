# tests/test_render_mermaid.py - Mermaid 非破壊画像変換プリプロセッサ 単体・Docker統合テスト
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.engine.build.render_mermaid import (
    compute_mermaid_hash,
    parse_mermaid_attributes,
    preprocess_markdown_files,
    render_mermaid_to_png,
    transform_markdown_content,
)


def test_parse_mermaid_attributes():
    """Mermaid ブロックの {#fig:id .wide caption="..."} 属性パース検証"""
    fig_id, cap, cls = parse_mermaid_attributes('#fig:arch caption="提案システムの全体構成"')
    assert fig_id == "fig:arch"
    assert cap == "提案システムの全体構成"
    assert cls == ""

    fig_id2, cap2, cls2 = parse_mermaid_attributes("#fig:flow .wide caption='探索フロー'")
    assert fig_id2 == "fig:flow"
    assert cap2 == "探索フロー"
    assert cls2 == " .wide"

    fig_id3, cap3, cls3 = parse_mermaid_attributes(None)
    assert fig_id3 is None
    assert cap3 is None
    assert cls3 == ""


def test_compute_mermaid_hash_deterministic():
    """CRLF/LF および前後空白を吸収する決定論的ハッシュ計算"""
    code_lf = "flowchart LR\n    A --> B\n"
    code_crlf = "  flowchart LR\r\n    A --> B  \r\n"
    assert compute_mermaid_hash(code_lf) == compute_mermaid_hash(code_crlf)
    assert len(compute_mermaid_hash(code_lf)) == 12


def test_cache_hit_skips_rendering(tmp_path: Path):
    """キャッシュヒット時はレンダリング処理を実行せずに置換されること"""
    workspace = tmp_path
    cache_dir = workspace / "assets" / "mermaid_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    mermaid_code = "flowchart LR\n    Query --> GraphDB"
    code_hash = compute_mermaid_hash(mermaid_code)
    cached_png = cache_dir / f"mermaid_{code_hash}.png"
    cached_png.write_bytes(b"\x89PNG\r\n\x1a\ndummy_png_content")

    md_text = (
        "# 第3章\n\n"
        '```mermaid {#fig:arch caption="検索フロー"}\n'
        f"{mermaid_code}\n"
        "```\n\n"
        "詳細は @fig:arch を参照。\n"
    )

    with patch("backend.engine.build.render_mermaid.render_mermaid_to_png") as mock_render:
        transformed, count = transform_markdown_content(
            md_text, workspace_root=workspace, cache_dir=cache_dir
        )
        mock_render.assert_not_called()

    assert count == 1
    assert f"![検索フロー](assets/mermaid_cache/mermaid_{code_hash}.png){{#fig:arch}}" in transformed
    assert "```mermaid" not in transformed


def test_preprocess_markdown_non_destructive(tmp_path: Path):
    """元ファイルは1バイトも改変せず、一時ディレクトリ内のみ置換されること"""
    workspace = tmp_path
    src_dir = workspace / "sample_src"
    src_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = workspace / "dist" / ".preprocessed"
    cache_dir = workspace / "assets" / "mermaid_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    code = "flowchart TD\n    User --> Agent"
    code_hash = compute_mermaid_hash(code)
    (cache_dir / f"mermaid_{code_hash}.png").write_bytes(b"\x89PNG\r\n\x1a\ndata")

    orig_md = src_dir / "03_proposed_method.md"
    orig_content = (
        "# 提案手法\n\n"
        '```mermaid {#fig:sys caption="全体図"}\n'
        f"{code}\n"
        "```\n"
    )
    orig_md.write_text(orig_content, encoding="utf-8")

    plain_md = src_dir / "01_introduction.md"
    plain_md.write_text("# はじめに\n\n図なし。\n", encoding="utf-8")

    out_paths = preprocess_markdown_files(
        [plain_md, orig_md],
        workspace_root=workspace,
        temp_dir=temp_dir,
        cache_dir=cache_dir,
    )

    assert len(out_paths) == 2
    assert out_paths[1].parent == temp_dir
    # 元ファイルは不変
    assert orig_md.read_text(encoding="utf-8") == orig_content
    # 一時ファイルは PNG 参照に置換済み
    processed_text = out_paths[1].read_text(encoding="utf-8")
    assert f"![全体図](assets/mermaid_cache/mermaid_{code_hash}.png){{#fig:sys}}" in processed_text


def test_preprocess_zero_overhead_when_no_mermaid(tmp_path: Path):
    """Mermaid ブロックが存在しない場合は一時ディレクトリを作らず元パスリストを返すこと"""
    src_dir = tmp_path / "sample_src"
    src_dir.mkdir(parents=True, exist_ok=True)
    md = src_dir / "01_introduction.md"
    md.write_text("# はじめに\n\n通常テキストのみ。\n", encoding="utf-8")

    temp_dir = tmp_path / "dist" / ".preprocessed"
    res = preprocess_markdown_files([md], workspace_root=tmp_path, temp_dir=temp_dir)
    assert res == [md]
    assert not temp_dir.exists()


def test_fallback_on_render_failure(tmp_path: Path):
    """レンダリング失敗時はクラッシュせず元の Mermaid ブロックを維持すること"""
    md_text = '```mermaid {#fig:fail caption="失敗テスト"}\nflowchart LR\n    A --> B\n```'
    with patch("backend.engine.build.render_mermaid.render_mermaid_to_png", return_value=False):
        transformed, count = transform_markdown_content(md_text, workspace_root=tmp_path)
    assert count == 0
    assert transformed == md_text


@pytest.mark.skipif(not shutil.which("docker"), reason="Docker CLI not available")
def test_docker_mermaid_japanese_rendering():
    """実際の Docker mermaid コンテナを用いて日本語ラベル入り Mermaid 図が PNG 生成されることを検証"""
    ping = subprocess.run(["docker", "info"], capture_output=True, timeout=10)
    if ping.returncode != 0:
        pytest.skip("Docker daemon is not running")

    repo_root = Path(__file__).resolve().parent.parent
    test_png = repo_root / "dist" / ".mermaid_tmp" / "test_japanese_render.png"
    if test_png.exists():
        test_png.unlink()

    sample_code = (
        "flowchart LR\n"
        '    Q["学生の自然言語クエリ"] --> Agent["Agentic GraphRAG"]\n'
        '    Agent --> Neo4j[("知識グラフ (履修系統図)")]\n'
    )

    ok = render_mermaid_to_png(sample_code, output_png=test_png, workspace_root=repo_root)
    try:
        assert ok is True, "Docker mermaid コンテナでの PNG 生成に失敗しました"
        assert test_png.exists()
        raw = test_png.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", "生成されたファイルが有効な PNG ではありません"
        assert len(raw) > 5000, "生成された PNG サイズが極端に小さく描画不良の可能性があります"
    finally:
        if test_png.exists():
            test_png.unlink()
