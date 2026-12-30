"""
mcp_server.py
Model Context Protocol (MCP) tool server for CredIntel.

Exposes Indian credit underwriting, GST reconciliation, CIBIL simulation,
RAG policy search, and the full LangGraph credit appraisal pipeline as
standard MCP tools over stdio.

Compatible with mcp 2.x (MCPServer) and mcp 1.x (FastMCP).
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict, List

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:  # pragma: no cover - fallback for mcp<2
    from mcp.server.fastmcp import FastMCP as _MCPServer  # type: ignore[no-redef]

from agents.credit_graph import get_default_rag, run_credit_appraisal as _run_graph
from agents.gst_agent import compare_gst, get_mock_cibil
from agents.scoring_agent import compute_score, compute_verdict

mcp = _MCPServer("CredIntel-Tools")


@mcp.tool()
def check_gst_compliance(gstr3b_turnover: float, gstr2a_turnover: float) -> Dict[str, Any]:
    """Compare GSTR-3B outward turnover against GSTR-2A inward supplies (10% flag threshold)."""
    return compare_gst(
        gstr3b={"taxable_turnover": float(gstr3b_turnover)},
        gstr2a={"inward_supplies_turnover": float(gstr2a_turnover)},
    )


@mcp.tool()
def lookup_cibil_score(pan: str = "") -> Dict[str, Any]:
    """Retrieve a deterministic simulated CIBIL credit score for an Indian borrower PAN."""
    return get_mock_cibil(pan=pan)


@mcp.tool()
def compute_credit_score(
    financials: Dict[str, Any],
    gstr3b_turnover: float,
    gstr2a_turnover: float,
    pan: str = "",
    sentiment_label: str = "neutral",
    sentiment_score: float = 0.0,
    primary_insight_score: float = 70.0,
    loan_amount_requested: float = 0.0,
    collateral: str = "Not specified",
) -> Dict[str, Any]:
    """Compute weighted 0-100 Five Cs credit score and deterministic lending verdict."""
    gst_result = compare_gst(
        {"taxable_turnover": float(gstr3b_turnover)},
        {"inward_supplies_turnover": float(gstr2a_turnover)},
    )
    cibil = get_mock_cibil(pan)
    sentiment = {
        "overall_sentiment": sentiment_label,
        "sentiment_score": float(sentiment_score),
    }
    score_result = compute_score(
        financials=financials,
        gst_result=gst_result,
        cibil=cibil,
        sentiment=sentiment,
        primary_insight_score=float(primary_insight_score),
    )
    verdict = compute_verdict(score_result, float(loan_amount_requested), collateral)
    return {
        "score_result": score_result,
        "verdict": verdict,
        "gst_result": gst_result,
        "cibil": cibil,
    }


@mcp.tool()
def search_credit_policy(query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """Retrieve top-k RBI Five Cs, GST compliance, and circular-trading policy chunks via RAG."""
    hits = get_default_rag().retrieve(query=query, top_k=int(top_k))
    return [h.to_dict() for h in hits]


@mcp.tool()
def run_credit_appraisal(
    company_name: str,
    financials: Dict[str, Any],
    gstr3b_turnover: float,
    gstr2a_turnover: float,
    pan: str = "",
    sector: str = "Manufacturing",
    loan_amount_requested: float = 0.0,
    collateral: str = "Not specified",
    primary_insight_score: float = 70.0,
) -> Dict[str, Any]:
    """Execute the full CredIntel LangGraph appraisal workflow and return score, verdict & citations."""
    final_state = _run_graph(
        {
            "company_name": company_name,
            "sector": sector,
            "pan": pan,
            "financials": dict(financials),
            "gstr3b": {"taxable_turnover": float(gstr3b_turnover)},
            "gstr2a": {"inward_supplies_turnover": float(gstr2a_turnover)},
            "loan_amount_requested": float(loan_amount_requested),
            "collateral": collateral,
            "primary_insight_score": float(primary_insight_score),
            "generate_docx": False,
            "use_live_web": False,
        }
    )
    return {
        "company_name": company_name,
        "total_score": final_state["score_result"]["total_score"],
        "risk_label": final_state["score_result"]["risk_label"],
        "verdict": final_state["verdict_data"],
        "gst_result": final_state["gst_result"],
        "escalated": final_state["escalated"],
        "policy_citations": final_state["policy_citations"],
        "audit_trail": final_state["audit_trail"],
        "explanation": final_state["explanation"],
    }


if __name__ == "__main__":
    mcp.run()
