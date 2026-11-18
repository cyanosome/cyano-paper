# -*- coding: utf-8 -*-
"""
scripts/generate_eval_figures.py
実測データベース (data/experiments.db) から評価実験結果を抽出し、
学術論文用の高品位ワイド棒グラフ (assets/eval_retrieval_comparison.png) を生成するスクリプト。
"""

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
import matplotlib.pyplot as plt

try:
    from backend.engine.context.evaluation_schema import load_evaluation_schema
except ImportError:
    from backend.engine.context.evaluation_schema import load_evaluation_schema

def smart_draw_bar_labels(ax, all_bars_by_cond, n_groups, threshold_func):
    """
    棒グラフ上の数値ラベルを重複なし（Zero-Collision）で描画するスマート配置エンジン。
    同一カテゴリ（X位置グループ）内で、水平距離が近接（delta_x < 0.22）し、
    かつ高さが接近している場合、Yオフセットを交互（Staggered）に配置し、
    微細な接続線（Hairline）でバー頂点と結びつけることで視認性と正確性を両立する。
    """
    labels = []
    for cond_idx, bars in enumerate(all_bars_by_cond):
        for group_idx, bar in enumerate(bars):
            h = bar.get_height()
            if threshold_func(cond_idx, h):
                x_pos = bar.get_x() + bar.get_width() / 2
                labels.append({
                    "group_idx": group_idx,
                    "cond_idx": cond_idx,
                    "x": x_pos,
                    "h": h,
                    "text": f"{h:.3f}"
                })

    # グループID、X座標順にソート
    labels.sort(key=lambda item: (item["group_idx"], item["x"]))

    # グループごとに衝突判定＆描画
    for g_idx in range(n_groups):
        group_items = [item for item in labels if item["group_idx"] == g_idx]
        for idx, item in enumerate(group_items):
            is_staggered = False
            if idx > 0:
                prev_item = group_items[idx - 1]
                dx = item["x"] - prev_item["x"]
                dh = abs(item["h"] - prev_item["h"])
                if dx < 0.22 and dh < 0.15:
                    if not prev_item.get("staggered", False):
                        is_staggered = True

            item["staggered"] = is_staggered

            if is_staggered:
                # 上段配置：微細な接続線（Hairline）を描画してバー頂点との関係を明示
                ax.plot(
                    [item["x"], item["x"]],
                    [item["h"] + 0.005, item["h"] + 0.045],
                    color="#888888", linewidth=0.6, linestyle="-"
                )
                ax.text(
                    item["x"], item["h"] + 0.050,
                    item["text"],
                    ha="center", va="bottom",
                    fontsize=7.5, fontweight="bold", color="#111111"
                )
            else:
                # 下段（標準）配置
                ax.text(
                    item["x"], item["h"] + 0.015,
                    item["text"],
                    ha="center", va="bottom",
                    fontsize=7.5, fontweight="bold", color="#111111"
                )

def render_figure_from_spec(conn: sqlite3.Connection, fig_spec: Dict[str, Any], out_png_path: str) -> None:
    """evaluation_schema.yaml の figures 定義に従って汎用的に棒グラフを生成する。"""
    table = str(fig_spec.get("table") or "results")
    group_col = str(fig_spec.get("group_col") or "category_id")
    cond_col = str(fig_spec.get("condition_col") or "condition_id")
    groups = fig_spec.get("groups") or []
    conditions = fig_spec.get("conditions") or []
    panels = fig_spec.get("panels") or []
    if not groups or not conditions or not panels:
        raise ValueError("figures スキーマには groups, conditions, panels が必須です。")

    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {table};")
    col_names = [d[0] for d in cur.description]
    rows = [dict(zip(col_names, r)) for r in cur.fetchall()]

    data_map: Dict[tuple[str, str], Dict[str, Any]] = {}
    for row in rows:
        data_map[(str(row.get(group_col)), str(row.get(cond_col)))] = row

    palette = ["#4A90E2", "#35B796", "#7CB342", "#9E9E9E", "#D84315", "#8E24AA"]
    hatches = ["//", "\\\\", "xx", "..", "", "++"]

    n_panels = len(panels)
    fig, axes = plt.subplots(1, n_panels, figsize=(5.8 * n_panels, 4.0), dpi=300)
    if n_panels == 1:
        axes = [axes]

    group_ids = [str(g["id"]) for g in groups]
    group_labels = [str(g.get("label") or g["id"]) for g in groups]
    x = np.arange(len(group_ids))
    n_bars = len(conditions)
    bar_width = 0.75 / max(1, n_bars)

    for p_idx, panel in enumerate(panels):
        ax = axes[p_idx]
        metric = str(panel["metric"])
        all_bars = []
        for i, cond in enumerate(conditions):
            cid = str(cond["id"])
            clabel = str(cond.get("label") or cid)
            vals = [float(data_map.get((gid, cid), {}).get(metric) or 0.0) for gid in group_ids]
            offset = (i - (n_bars - 1) / 2) * bar_width
            bars = ax.bar(
                x + offset,
                vals,
                width=bar_width,
                label=clabel,
                color=palette[i % len(palette)],
                hatch=hatches[i % len(hatches)],
                edgecolor="#222222",
                linewidth=0.8,
                alpha=0.9,
            )
            all_bars.append(bars)

        min_lbl = float(panel.get("label_min_value", 0.0))
        smart_draw_bar_labels(ax, all_bars, len(group_ids), threshold_func=lambda _c, h, m=min_lbl: h >= m)
        ax.set_title(str(panel.get("title") or metric), fontsize=10.5, fontweight="bold", pad=10)
        ax.set_ylabel(str(panel.get("ylabel") or metric), fontsize=9.5, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(group_labels, fontsize=8.5)
        ylim = panel.get("ylim")
        if isinstance(ylim, list) and len(ylim) == 2:
            ax.set_ylim(float(ylim[0]), float(ylim[1]))
        ax.grid(axis="y", linestyle="--")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.04), ncol=min(3, len(conditions)), fontsize=8.0, frameon=True)
    plt.tight_layout(rect=[0.02, 0.02, 0.98, 0.92])
    os.makedirs(os.path.dirname(os.path.abspath(out_png_path)), exist_ok=True)
    plt.savefig(out_png_path, dpi=300, bbox_inches="tight")
    plt.close()


def generate_evaluation_figures(
    db_path: str,
    out_png_path: str,
    schema_path: Optional[str] = None,
    project_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    figure_id: Optional[str] = None,
):
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database not found: {db_path}")

    root_dir = Path(__file__).resolve().parents[3]
    schema = load_evaluation_schema(
        root_dir,
        project_id=project_id,
        paper_id=paper_id,
        explicit_path=Path(schema_path) if schema_path else None,
    )

    conn = sqlite3.connect(db_path)
    if schema.figures:
        target_fig = None
        if figure_id:
            target_fig = next((f for f in schema.figures if f.get("id") == figure_id), None)
        elif schema_path or (project_id and paper_id):
            target_fig = schema.figures[0]
        if target_fig is not None and target_fig.get("id") != "eval_retrieval_comparison":
            try:
                render_figure_from_spec(conn, target_fig, out_png_path)
            finally:
                conn.close()
            print(f"[generate_eval_figures] [OK] Generated schema-driven figure: {out_png_path}")
            return

    cursor = conn.cursor()

    query = """
    SELECT category_id, condition_id, method_name, recall_at_10, ndcg_at_10, pvr_at_10, ppc_at_10, csr_at_10, latency_med_ms
    FROM phase2_category_results
    ORDER BY category_id, condition_id;
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()

    # データ構造化
    # categories: Cat1, Cat2, Cat3, Cat4
    # conditions: C1, C2, C3, C4, C5
    cats = ["Cat1", "Cat2", "Cat3", "Cat4"]
    cat_labels = [
        "Cat 1\n(Abstract Theme)",
        "Cat 2\n(Attribute Filter)",
        "Cat 3\n(Prereq Order)",
        "Cat 4\n(Alternative Search)"
    ]
    conds = [
        "C1_pg_pure_vector",
        "C2_pg_vector_metadata",
        "C3_neo4j_pure_graph",
        "C4_neo4j_vector_only",
        "C5_neo4j_hybrid_graphrag"
    ]
    cond_labels = [
        "C1: Vector Baseline (pgvector)",
        "C2: Metadata Baseline (pgvector+SQL)",
        "C3: Pure Graph (Neo4j Cypher)",
        "C4: Vector Control (Neo4j Vector)",
        "C5: Proposed Hybrid GraphRAG"
    ]

    # 配色とハッチング（モノクロ耐性・高コントラスト）
    colors = ["#4A90E2", "#35B796", "#7CB342", "#9E9E9E", "#D84315"]
    hatches = ["//", "\\\\", "xx", "..", ""]

    # データをマッピング
    data_map = {}
    for r in rows:
        c_id = r[0]
        m_id = r[1]
        data_map[(c_id, m_id)] = {
            "ndcg_at_10": r[4],
            "pvr_at_10": r[5],
            "ppc_at_10": r[6] if r[6] is not None else 0.0,
            "csr_at_10": r[7] if r[7] is not None else 0.0,
            "latency": r[8]
        }

    # 図の設定: 横長 2 パネル (12 x 4.2 インチ)
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.size"] = 9
    plt.rcParams["axes.linewidth"] = 0.8
    plt.rcParams["grid.linewidth"] = 0.5
    plt.rcParams["grid.alpha"] = 0.5

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.0), dpi=300)

    x = np.arange(len(cats))
    total_width = 0.75
    n_bars = len(conds)
    bar_width = total_width / n_bars

    # -------------------------------------------------------------
    # パネル (a): カテゴリ別 検索適合度 (nDCG@10)
    # -------------------------------------------------------------
    all_bars_a = []
    for i, c_key in enumerate(conds):
        vals = [data_map.get((cat, c_key), {}).get("ndcg_at_10", 0.0) for cat in cats]
        offset = (i - (n_bars - 1) / 2) * bar_width
        bars = ax1.bar(
            x + offset, vals,
            width=bar_width,
            label=cond_labels[i],
            color=colors[i],
            hatch=hatches[i],
            edgecolor="#222222",
            linewidth=0.8,
            alpha=0.9
        )
        all_bars_a.append(bars)

    smart_draw_bar_labels(
        ax1, all_bars_a, len(cats),
        threshold_func=lambda cond_idx, h: (h >= 0.70 or (cond_idx == 4 and h > 0.60))
    )

    ax1.set_title("(a) Retrieval Relevance by Category (nDCG@10)", fontsize=10.5, fontweight="bold", pad=10)
    ax1.set_ylabel("Relevance Score (nDCG@10)", fontsize=9.5, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cat_labels, fontsize=8.5)
    ax1.set_ylim(0.0, 1.08)
    ax1.grid(axis="y", linestyle="--")

    # -------------------------------------------------------------
    # パネル (b): 制約充足率および前提順序充足度 (Constraint & Prerequisite Satisfaction)
    # -------------------------------------------------------------
    # 比較軸:
    # 1. Cat 2: 属性制約適合率 (CSR@10)
    # 2. Cat 3: 前提パス網羅率 (PPC@10)
    # 3. Cat 4: 前提順序充足度 (1 - PVR@10)
    eval_axes = [
        ("Cat 2: Constraint\n(CSR@10)", "Cat2", "csr_at_10"),
        ("Cat 3: Path Coverage\n(PPC@10)", "Cat3", "ppc_at_10"),
        ("Cat 4: Prereq Valid\n(1 - PVR@10)", "Cat4", "pvr_inv")
    ]
    x2 = np.arange(len(eval_axes))

    all_bars_b = []
    for i, c_key in enumerate(conds):
        vals2 = []
        for _, cat, metric in eval_axes:
            d = data_map.get((cat, c_key), {})
            if metric == "csr_at_10":
                val = d.get("csr_at_10", 0.0)
            elif metric == "ppc_at_10":
                val = d.get("ppc_at_10", 0.0)
            elif metric == "pvr_inv":
                val = 1.0 - d.get("pvr_at_10", 0.0)
            vals2.append(val)

        offset = (i - (n_bars - 1) / 2) * bar_width
        bars2 = ax2.bar(
            x2 + offset, vals2,
            width=bar_width,
            label=cond_labels[i],
            color=colors[i],
            hatch=hatches[i],
            edgecolor="#222222",
            linewidth=0.8,
            alpha=0.9
        )
        all_bars_b.append(bars2)

    smart_draw_bar_labels(
        ax2, all_bars_b, len(eval_axes),
        threshold_func=lambda cond_idx, h: (h >= 0.85)
    )

    ax2.set_title("(b) Logical Constraint & Prerequisite Satisfaction", fontsize=10.5, fontweight="bold", pad=10)
    ax2.set_ylabel("Satisfaction Rate (0.0 - 1.0)", fontsize=9.5, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels([e[0] for e in eval_axes], fontsize=8.5)
    ax2.set_ylim(0.0, 1.08)
    ax2.grid(axis="y", linestyle="--")

    # 共通凡例（上部に横並び配置）
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(
        handles, labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.04),
        ncol=3,
        fontsize=8.0,
        frameon=True,
        edgecolor="#cccccc"
    )

    plt.tight_layout(rect=[0.02, 0.02, 0.98, 0.92])

    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    plt.savefig(out_png_path, dpi=300, bbox_inches="tight")
    plt.close()

    print(f"[generate_eval_figures] [OK] Successfully generated: {out_png_path}")

if __name__ == "__main__":
    import sys
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db = os.path.join(root_dir, "data", "experiments.db")
    out = os.path.join(root_dir, "assets", "eval_retrieval_comparison.png")
    generate_evaluation_figures(db, out)
