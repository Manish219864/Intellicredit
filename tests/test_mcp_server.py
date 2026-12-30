import asyncio
import json
import sys
from pathlib import Path

INTELLI_DIR = Path(__file__).resolve().parent.parent / "intelli-credit"
if str(INTELLI_DIR) not in sys.path:
    sys.path.insert(0, str(INTELLI_DIR))

import mcp_server


def test_mcp_server_registers_all_credit_tools():
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = {t.name for t in tools}
    assert {
        "check_gst_compliance",
        "lookup_cibil_score",
        "compute_credit_score",
        "search_credit_policy",
        "run_credit_appraisal",
    }.issubset(names)


def test_mcp_check_gst_compliance_flags_mismatch():
    res = mcp_server.check_gst_compliance(gstr3b_turnover=4_850_000, gstr2a_turnover=4_200_000)
    assert res["is_mismatch"] is True
    assert res["mismatch_pct"] == round(abs(4_850_000 - 4_200_000) / 4_850_000, 4)


def test_mcp_search_credit_policy_returns_ranked_chunks():
    hits = mcp_server.search_credit_policy("GSTR-3B GSTR-2A mismatch threshold", top_k=2)
    assert len(hits) == 2
    assert hits[0]["source"] == "gst_compliance_rules.md"


def test_mcp_compute_credit_score_and_verdict():
    res = mcp_server.compute_credit_score(
        financials={
            "total_revenue": 50_000_000,
            "net_profit": 6_000_000,
            "current_ratio": 2.1,
            "debt_equity_ratio": 0.9,
            "interest_coverage": 5.0,
        },
        gstr3b_turnover=10_000_000,
        gstr2a_turnover=9_700_000,
        pan="AABCU9603R",
        sentiment_label="positive",
        sentiment_score=0.5,
        primary_insight_score=80.0,
        loan_amount_requested=10_000_000,
    )
    assert res["score_result"]["total_score"] >= 75.0
    assert res["verdict"]["verdict"] == "APPROVE"
    assert res["gst_result"]["is_mismatch"] is False


def test_mcp_run_credit_appraisal_executes_langgraph():
    res = mcp_server.run_credit_appraisal(
        company_name="Sunrise Manufacturing Pvt Ltd",
        financials={
            "total_revenue": 52_000_000,
            "net_profit": 4_100_000,
            "ebitda": 6_500_000,
            "current_ratio": 1.45,
            "debt_equity_ratio": 2.1,
            "interest_coverage": 3.2,
        },
        gstr3b_turnover=4_850_000,
        gstr2a_turnover=4_200_000,
        pan="AABCU9603R",
        loan_amount_requested=10_000_000,
        collateral="Factory Land & Building",
    )
    assert res["gst_result"]["is_mismatch"] is True
    assert "retrieve_policy_context" in res["audit_trail"]
    assert len(res["policy_citations"]) >= 1
    assert json.dumps(res)  # JSON-serializable for MCP transport
