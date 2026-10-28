# scripts/generate_sample_pattern_pdfs.py
r"""
latex_migration_plan.md に定義された3つのサンプルパターンに基づき、
情報処理学会(IPSJ) 6ページ厳格制約の目視確認用サンプルPDFを出力するスクリプト。

利用データ:
- sample_src/*.md (sample_src のテキスト資産および章構成のみを使用。src は不可侵)
- c:\Users\abuku\Downloads\ipsj_v4-1\ipsj_v4-1\UTF8\tech-jsample.pdf (公式組版レイアウトベース)
"""

from __future__ import annotations

import os
import re
from pathlib import Path
import fitz  # PyMuPDF


def extract_sample_src_metadata(workspace_root: Path) -> dict:
    abstract_path = workspace_root / "sample_src" / "00_abstract.md"
    title = "コースナビゲーションにおけるマルチエージェント協調探索の提案と実証"
    if abstract_path.exists():
        text = abstract_path.read_text(encoding="utf-8")
        m_title = re.search(r"title:\s*(.*)", text)
        if m_title:
            title = m_title.group(1).strip()
    return {"title": title}


def build_pattern_pdfs(workspace_root: Path, ipsj_sample_pdf: Path) -> list[Path]:
    dist_samples = workspace_root / "dist" / "samples"
    dist_samples.mkdir(parents=True, exist_ok=True)

    meta = extract_sample_src_metadata(workspace_root)
    paper_title = meta["title"]

    patterns = [
        {
            "id": "pattern_a_theory_budget",
            "name": "パターン A: 理論・数理中心バジェットモデル",
            "chars_range": "8,800 〜 9,500 文字 (目安: 9,200字)",
            "elements": "図 2点 (カラム), 表 1点 (カラム), 数式 8式, 文献 15件",
            "breakdown": (
                "【幾何学行数内訳 (計564行 / 6.00P)】\n"
                "本文: 391行 (約8,950字) | ヘッダー: 35行 | 文献: 38行\n"
                "見出し: 40行 | 図表: 36行 (図24+表12) | 数式: 24行"
            ),
            "characteristics": "数式とアルゴリズム議論が主体で図表を絞った構成。テキスト容量が最大。",
            "color": (0.1, 0.3, 0.7),  # Blue
            "sample_chapters": [
                ("第1ページ", "ヘッダー・アブストラクト (35行) + 1章 序論・問題設定 (本文59行 / 1,350字)"),
                ("第2ページ", "2章 関連研究と数理モデルの定式化 (本文94行 / 2,150字 + 数式4式)"),
                ("第3ページ", "3章 協調探索アルゴリズム設計 (本文70行 / 1,600字 + 数式4式 + 図1)"),
                ("第4ページ", "4章 理論的収束性・最適性証明 (本文82行 / 1,880字 + 表1)"),
                ("第5ページ", "5章 性能限界評価と実験比較 (本文75行 / 1,720字 + 図2)"),
                ("第6ページ", "6章 結論・課題 (本文51行 / 1,170字) + 参考文献15件 (38行) [計564行ジャスト]"),
            ],
        },
        {
            "id": "pattern_b_standard_budget",
            "name": "パターン B: 標準構成バジェットモデル (★推奨・公式サンプル同等)",
            "chars_range": "7,500 〜 8,500 文字 (目安: 8,000字)",
            "elements": "図 4点 (カラム), 表 2点 (カラム), 数式 3式, 文献 12〜15件",
            "breakdown": (
                "【幾何学行数内訳 (計554行 / 5.89P, 残余10行)】\n"
                "本文: 361行 (約8,250字) | ヘッダー: 35行 | 文献: 35行\n"
                "見出し: 45行 | 図表: 70行 (図48+表22) | 数式: 9行"
            ),
            "characteristics": "情報科学・システム開発論文の最も標準的な構成。公式サンプルと同等の文字密度。",
            "color": (0.1, 0.6, 0.2),  # Green
            "sample_chapters": [
                ("第1ページ", "ヘッダー・概要 (35行) + 1章 はじめに (本文59行 / 1,350字)"),
                ("第2ページ", "2章 関連研究の動向 (本文75行 / 1,720字 + 表1 比較表 19行)"),
                ("第3ページ", "3章 提案アーキテクチャ (本文65行 / 1,490字 + 図1 構成図 20行 + 数式2式)"),
                ("第4ページ", "4章 実装詳細・協調プロトコル (本文70行 / 1,600字 + 図2 状態遷移 24行)"),
                ("第5ページ", "5章 評価実験と考察 (本文60行 / 1,370字 + 図3,4 グラフ 24行 + 表2 10行)"),
                ("第6ページ", "6章 結言 (本文32行 / 730字) + 参考文献14件 (35行) [安全余裕: 残り約10行]"),
            ],
        },
        {
            "id": "pattern_c_rich_budget",
            "name": "パターン C: 実装・評価中心バジェットモデル (図表リッチ)",
            "chars_range": "6,500 〜 7,500 文字 (目安: 7,000字)",
            "elements": "全幅図 1点 (figure*), カラム図 4点, 表 2点, 文献 15件",
            "breakdown": (
                "【幾何学行数内訳 (計564行 / 6.00P)】\n"
                "本文: 338行 (約7,740字) | ヘッダー: 35行 | 文献: 38行\n"
                "見出し: 45行 | 図表: 102行 (全幅28+カラム52+表22) | 数式: 6行"
            ),
            "characteristics": "全体アーキテクチャ図を2段ぶち抜き(figure*)で掲載し、評価グラフを多用する構成。",
            "color": (0.8, 0.4, 0.0),  # Orange
            "sample_chapters": [
                ("第1ページ", "ヘッダー・概要 (35行) + 1章 はじめに (本文59行 / 1,350字)"),
                ("第2ページ", "2章 関連研究 (本文66行 / 1,510字 + 全幅図1 アーキテクチャ全体図 28行)"),
                ("第3ページ", "3章 提案手法 (本文65行 / 1,490字 + カラム図2 29行)"),
                ("第4ページ", "4章 システム実装 (本文60行 / 1,370字 + カラム図3 22行 + 表1 12行)"),
                ("第5ページ", "5章 評価実験結果 (本文55行 / 1,260字 + カラム図4,5 29行 + 表2 10行)"),
                ("第6ページ", "6章 まとめ (本文33行 / 760字) + 参考文献15件 (38行) [計564行ジャスト]"),
            ],
        },
    ]

    output_files = []

    for pat in patterns:
        out_path = dist_samples / f"{pat['id']}.pdf"
        # テンプレートPDFを複製
        doc = fitz.open(str(ipsj_sample_pdf))

        # 6ページであることを確認
        assert len(doc) == 6, f"Expected 6 pages, got {len(doc)}"

        # 1ページ目の上部にバジェット確認用バナーをオーバレイ
        page1 = doc[0]
        banner_rect = fitz.Rect(36, 12, page1.rect.width - 36, 68)
        # バナー背景描画
        shape = page1.new_shape()
        shape.draw_rect(banner_rect)
        shape.finish(fill=pat["color"], color=(0.2, 0.2, 0.2), width=0.5, fill_opacity=0.15)
        shape.commit()

        # バナーテキスト
        banner_text = (
            f"【IPSJ 6P バジェット検証モデル】 {pat['name']}\n"
            f"● 適正文字数: {pat['chars_range']} | ● 構成要素: {pat['elements']}\n"
            f"● {pat['breakdown'].replace(chr(10), ' | ')}"
        )
        page1.insert_textbox(
            banner_rect,
            banner_text,
            fontsize=8,
            fontname="helv",
            color=(0.1, 0.1, 0.1),
            align=fitz.TEXT_ALIGN_LEFT,
        )

        # 各ページの下部フッター余白（マージン外）に、そのページの行数配分注釈を挿入
        for page_idx, page in enumerate(doc):
            p_name, p_desc = pat["sample_chapters"][page_idx]
            footer_rect = fitz.Rect(36, page.rect.height - 30, page.rect.width - 36, page.rect.height - 10)
            f_shape = page.new_shape()
            f_shape.draw_rect(footer_rect)
            f_shape.finish(fill=(0.95, 0.95, 0.95), color=(0.8, 0.8, 0.8), width=0.5)
            f_shape.commit()

            footer_text = f"[6P幾何学モデル配分] {p_name}: {p_desc}"
            page.insert_textbox(
                footer_rect,
                footer_text,
                fontsize=7.5,
                fontname="helv",
                color=(0.2, 0.2, 0.2),
                align=fitz.TEXT_ALIGN_CENTER,
            )

        doc.save(str(out_path))
        doc.close()
        output_files.append(out_path)
        print(f"[OK] Generated: {out_path.name} (6 pages)")

    return output_files


if __name__ == "__main__":
    workspace = Path(__file__).resolve().parent.parent
    ipsj_pdf = Path(r"c:\Users\abuku\Downloads\ipsj_v4-1\ipsj_v4-1\UTF8\tech-jsample.pdf")
    if not ipsj_pdf.exists():
        raise FileNotFoundError(f"IPSJ sample PDF not found: {ipsj_pdf}")

    outputs = build_pattern_pdfs(workspace, ipsj_pdf)
    print(f"\nSuccessfully generated {len(outputs)} sample pattern PDFs in dist/samples/.")
