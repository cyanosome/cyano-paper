# tests/test_metrics_tool.py - MetricsTool (Metrics MCP) 単体テスト
from __future__ import annotations

from pathlib import Path
import pytest
from mcp.server.mcpserver import MCPServer
from services.mcp_hub.tools.metrics_tool import MetricsTool


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def metrics_tool(repo_root: Path) -> MetricsTool:
    return MetricsTool(workspace_root=repo_root)


def test_query_metrics_readonly(metrics_tool: MetricsTool):
    """SELECT クエリが正常実行され、破壊的クエリが遮断されることの検証"""
    server = MCPServer("test-metrics")
    metrics_tool.register(server)

    query_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "metrics_query_readonly")

    # 1. 正常系: SELECT クエリ
    res_ok = query_func(sql="SELECT method_name, avg_latency_sec FROM benchmark_results;")
    assert res_ok["success"] is True
    assert res_ok["row_count"] >= 3
    assert any(row["method_name"] == "提案手法（MAS協調探索）" for row in res_ok["rows"])

    # 2. 異常系: 非 SELECT 構文
    res_non_select = query_func(sql="UPDATE benchmark_results SET avg_latency_sec = 0;")
    assert res_non_select["success"] is False
    assert "SELECT 文のみ実行可能" in res_non_select["error"]

    # 3. 異常系: 破壊的キーワード (DROP TABLE)
    res_drop = query_func(sql="SELECT * FROM benchmark_results; DROP TABLE benchmark_results;")
    assert res_drop["success"] is False
    assert "危険なキーワード" in res_drop["error"]


def test_get_experiment_summary(metrics_tool: MetricsTool):
    """実験サマリの取得機能の検証"""
    server = MCPServer("test-metrics")
    metrics_tool.register(server)

    summary_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "metrics_get_experiment_summary")

    # 正常系 (デフォルト実験)
    res_ok = summary_func(experiment_id="exp_course_navi_01")
    assert res_ok["found"] is True
    assert res_ok["experiment"]["id"] == "exp_course_navi_01"
    assert len(res_ok["benchmark_results"]) == 3

    # 異常系 (未存在実験ID)
    res_ng = summary_func(experiment_id="non_existent_exp")
    assert res_ng["found"] is False


def test_verify_claim_value(metrics_tool: MetricsTool):
    """論文主張数値と実験実測値の客観突合 (ADR-0008) の検証"""
    server = MCPServer("test-metrics")
    metrics_tool.register(server)

    verify_func = next(t.fn for t in server._tool_manager.list_tools() if t.name == "metrics_verify_claim_value")

    # 1. 正常系: 提案手法の処理時間 5.4秒 (許容範囲内)
    res_latency = verify_func(
        method_name="提案手法（MAS協調探索）",
        metric_name="avg_latency_sec",
        claimed_value=5.4,
    )
    assert res_latency["verified"] is True
    assert res_latency["actual_value"] == 5.4

    # 2. 正常系: 提案手法の制約充足率 98.2%
    res_feas = verify_func(
        method_name="提案手法（MAS協調探索）",
        metric_name="feasibility_rate",
        claimed_value=98.2,
    )
    assert res_feas["verified"] is True

    # 3. 異常系: 主張値が実測値から大きく乖離 (例: 5.4秒に対して 1.2秒と過大主張)
    res_inflation = verify_func(
        method_name="提案手法（MAS協調探索）",
        metric_name="avg_latency_sec",
        claimed_value=1.2,
    )
    assert res_inflation["verified"] is False
    assert "数値乖離検知" in res_inflation["message"]
