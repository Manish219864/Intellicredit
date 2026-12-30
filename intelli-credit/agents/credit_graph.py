"""
agents/credit_graph.py
LangGraph multi-step credit appraisal workflow for CredIntel.

Graph topology:
  START
    -> extract_financials
    -> gst_and_cibil_check
    -> retrieve_policy_context   (RAG over RBI Five Cs, GST & circular-trading rules)
    -> web_research
    -> score_and_verdict
    --[conditional edge]-->
        score < 50  -> escalation_review -> generate_cam_doc -> END
        score >= 50 -> generate_cam_doc  -> END
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.cam_agent import build_cam_data, generate_cam
from agents.gst_agent import compare_gst, get_mock_cibil
from agents.scoring_agent import compute_score, compute_verdict
from agents.web_research_agent import _mock_news
from rag.credit_rag import CreditPolicyRAG
from utils.bank_parser import check_circular_trading

logger = logging.getLogger(__name__)


class CreditState(TypedDict, total=False):
    """Typed state passed across every node of the CredIntel LangGraph workflow."""

    # Inputs
    company_name: str
    sector: str
    pan: str
    gstin: str
    loan_amount_requested: float
    loan_purpose: str
    collateral: str
    raw_text: str
    financials: Dict[str, Any]
    gstr3b: Dict[str, Any]
    gstr2a: Dict[str, Any]
    bank_data: Optional[Dict[str, Any]]
    primary_insight_score: float
    promoters: List[Dict[str, Any]]
    generate_docx: bool
    use_live_web: bool

    # Intermediate & output artifacts
    gst_result: Dict[str, Any]
    cibil: Dict[str, Any]
    bank_check: Optional[Dict[str, Any]]
    policy_citations: List[Dict[str, Any]]
    news_articles: List[Dict[str, Any]]
    sentiment_result: Dict[str, Any]
    score_result: Dict[str, Any]
    verdict_data: Dict[str, Any]
    escalated: bool
    escalation_notes: str
    explanation: str
    cam_data: Dict[str, Any]
    cam_docx_bytes: Optional[bytes]
    audit_trail: List[str]


_DEFAULT_RAG: Optional[CreditPolicyRAG] = None


def get_default_rag() -> CreditPolicyRAG:
    """Lazy singleton loader for the default Indian credit policy RAG index."""
    global _DEFAULT_RAG
    if _DEFAULT_RAG is None:
        _DEFAULT_RAG = CreditPolicyRAG()
    return _DEFAULT_RAG


def _append_step(state: CreditState, node_name: str) -> List[str]:
    trail = list(state.get("audit_trail") or [])
    trail.append(node_name)
    return trail


def _heuristic_sentiment(articles: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Deterministic keyword-based sentiment scorer used when LLM calls are skipped."""
    pos_words = ("growth", "positive", "stable", "strong", "secures", "healthy", "profit", "order")
    neg_words = ("pressure", "loss", "litigation", "default", "fraud", "disruption", "decline", "risk")

    pos_hits = 0
    neg_hits = 0
    positives: List[str] = []
    risks: List[str] = []

    for art in articles:
        title = str(art.get("title", ""))
        text = f"{title} {art.get('snippet', '')}".lower()
        p = sum(1 for w in pos_words if w in text)
        n = sum(1 for w in neg_words if w in text)
        pos_hits += p
        neg_hits += n
        if p > n and title:
            positives.append(title)
        elif n > p and title:
            risks.append(title)

    total = pos_hits + neg_hits
    numeric = (pos_hits - neg_hits) / total if total > 0 else 0.0
    if numeric > 0.15:
        label = "positive"
    elif numeric < -0.15:
        label = "negative"
    else:
        label = "neutral"

    return {
        "overall_sentiment": label,
        "sentiment_score": round(numeric, 3),
        "key_positives": positives[:3],
        "key_risks": risks[:3],
        "summary": (
            f"Analyzed {len(articles)} news item(s): {pos_hits} positive vs {neg_hits} negative "
            f"signals ({label})."
        ),
    }


def extract_financials_node(state: CreditState) -> Dict[str, Any]:
    """Node 1: Normalize pre-extracted financials (or run ExtractionAgent if raw_text provided)."""
    fin: Dict[str, Any] = dict(state.get("financials") or {})
    if not fin and state.get("raw_text"):
        try:
            from agents.extraction_agent import ExtractionAgent

            agent = ExtractionAgent()
            extracted = agent.extract_all(state["raw_text"])
            fin = dict(extracted.get("financials") or {})
        except Exception as exc:
            logger.warning("ExtractionAgent fallback triggered: %s", exc)
            fin = {}

    if state.get("company_name"):
        fin.setdefault("company_name", state["company_name"])
    if state.get("gstin"):
        fin.setdefault("gstin", state["gstin"])
    if state.get("pan"):
        fin.setdefault("pan", state["pan"])
    if state.get("loan_amount_requested") is not None:
        fin.setdefault("loan_amount_requested", float(state["loan_amount_requested"]))
    if state.get("loan_purpose"):
        fin.setdefault("loan_purpose", state["loan_purpose"])
    if state.get("promoters"):
        fin.setdefault("promoters", list(state["promoters"]))

    return {
        "financials": fin,
        "audit_trail": _append_step(state, "extract_financials"),
    }


def gst_and_cibil_node(state: CreditState) -> Dict[str, Any]:
    """Node 2: Execute India-specific GST reconciliation, CIBIL lookup, and bank check."""
    gstr3b = state.get("gstr3b") or {}
    gstr2a = state.get("gstr2a") or {}
    pan = state.get("pan") or str((state.get("financials") or {}).get("pan", ""))

    gst_result = compare_gst(gstr3b, gstr2a)
    cibil = get_mock_cibil(pan)

    bank_check: Optional[Dict[str, Any]] = None
    bank_data = state.get("bank_data")
    if bank_data:
        bank_check = check_circular_trading(
            bank_data=bank_data,
            gst_turnover=float(gst_result.get("gstr3b_turnover", 0)),
        )

    return {
        "gst_result": gst_result,
        "cibil": cibil,
        "bank_check": bank_check,
        "audit_trail": _append_step(state, "gst_and_cibil_check"),
    }


def retrieve_policy_node(state: CreditState, rag: Optional[CreditPolicyRAG] = None) -> Dict[str, Any]:
    """Node 3: Retrieve grounded underwriting policy clauses via RAG based on detected risks."""
    retriever = rag or get_default_rag()
    fin = state.get("financials") or {}
    gst_result = state.get("gst_result") or {}
    bank_check = state.get("bank_check") or {}

    query_parts = ["Five Cs credit underwriting guidelines"]
    if gst_result.get("is_mismatch"):
        query_parts.append("GST GSTR-3B GSTR-2A mismatch reconciliation threshold")
    if bank_check.get("is_flagged"):
        query_parts.append("circular trading excess bank credits revenue inflation red flags")
    if float(fin.get("debt_equity_ratio") or 0) > 2.0:
        query_parts.append("debt equity leverage over-leveraged capital")
    if float(fin.get("interest_coverage_ratio") or fin.get("interest_coverage") or 10) < 2.0:
        query_parts.append("interest coverage capacity debt service stress")

    hits = retriever.retrieve(" ".join(query_parts), top_k=3)
    return {
        "policy_citations": [h.to_dict() for h in hits],
        "audit_trail": _append_step(state, "retrieve_policy_context"),
    }


def web_research_node(state: CreditState) -> Dict[str, Any]:
    """Node 4: Gather news articles and compute sentiment (uses offline mock when disabled)."""
    company = state.get("company_name") or str((state.get("financials") or {}).get("company_name", "Borrower"))
    sector = state.get("sector") or "Manufacturing"

    if state.get("sentiment_result"):
        sentiment = state["sentiment_result"]
        articles = list(state.get("news_articles") or [])
    else:
        if state.get("use_live_web"):
            from agents.web_research_agent import search_news

            articles = search_news(company, sector)
        else:
            articles = _mock_news(company, sector)
        sentiment = _heuristic_sentiment(articles)

    return {
        "news_articles": articles,
        "sentiment_result": sentiment,
        "audit_trail": _append_step(state, "web_research"),
    }


def score_and_verdict_node(state: CreditState) -> Dict[str, Any]:
    """Node 5: Compute weighted 0-100 credit score and deterministic rule-based verdict."""
    fin = state.get("financials") or {}
    gst_result = state.get("gst_result") or {}
    cibil = state.get("cibil") or {"score": 700}
    sentiment = state.get("sentiment_result") or {"overall_sentiment": "neutral", "sentiment_score": 0.0}
    primary_score = float(state.get("primary_insight_score", 70.0))
    loan_amount = float(state.get("loan_amount_requested") or fin.get("loan_amount_requested") or 0.0)
    collateral = state.get("collateral") or "Not specified"

    score_result = compute_score(
        financials=fin,
        gst_result=gst_result,
        cibil=cibil,
        sentiment=sentiment,
        primary_insight_score=primary_score,
    )
    verdict_data = compute_verdict(score_result, loan_amount, collateral)

    citations = state.get("policy_citations") or []
    sources_str = ", ".join(dict.fromkeys(str(c.get("source", "")) for c in citations if c.get("source")))
    explanation = (
        f"VERDICT: {verdict_data['verdict']} | Score: {score_result['total_score']:.1f}/100 "
        f"({score_result['risk_label']}). {verdict_data['reason']}"
    )
    if sources_str:
        explanation += f" Policy basis: {sources_str}."

    return {
        "score_result": score_result,
        "verdict_data": verdict_data,
        "explanation": explanation,
        "audit_trail": _append_step(state, "score_and_verdict"),
    }


def route_after_scoring(state: CreditState) -> Literal["escalation_review", "generate_cam_doc"]:
    """Conditional edge: escalate high-risk borrowers (< 50) to Credit Committee review."""
    total = float((state.get("score_result") or {}).get("total_score", 0.0))
    return "escalation_review" if total < 50.0 else "generate_cam_doc"


def escalation_review_node(state: CreditState) -> Dict[str, Any]:
    """Node 6a (high-risk branch): Attach mandatory Credit Committee escalation guidance."""
    score_result = state.get("score_result") or {}
    gst_result = state.get("gst_result") or {}
    bank_check = state.get("bank_check") or {}

    reasons: List[str] = [
        f"Overall score {score_result.get('total_score', 0):.1f}/100 is below the 50-point approval threshold."
    ]
    if gst_result.get("is_mismatch"):
        reasons.append(f"GST deviation {gst_result.get('mismatch_pct', 0):.1%} exceeds 10% limit.")
    if bank_check.get("is_flagged"):
        reasons.append("Bank credits indicate potential revenue inflation / circular trading.")

    notes = "MANDATORY CREDIT COMMITTEE ESCALATION: " + " ".join(reasons)
    return {
        "escalated": True,
        "escalation_notes": notes,
        "audit_trail": _append_step(state, "escalation_review"),
    }


def generate_cam_node(state: CreditState) -> Dict[str, Any]:
    """Node 6b/7: Assemble Five Cs CAM payload and optionally render .docx bytes."""
    fin = dict(state.get("financials") or {})
    if state.get("escalation_notes"):
        existing_risks = list(fin.get("risk_factors") or [])
        existing_risks.append(state["escalation_notes"])
        fin["risk_factors"] = existing_risks

    cam_data = build_cam_data(
        financials=fin,
        score_result=state.get("score_result") or {},
        gst_result=state.get("gst_result") or {},
        sentiment_result=state.get("sentiment_result") or {},
        score_explanation=state.get("explanation") or "",
        collateral=state.get("collateral") or "Not specified",
        bank_check=state.get("bank_check"),
        verdict_data=state.get("verdict_data"),
    )

    docx_bytes: Optional[bytes] = None
    if state.get("generate_docx", True):
        docx_bytes = generate_cam(cam_data)

    return {
        "cam_data": cam_data,
        "cam_docx_bytes": docx_bytes,
        "escalated": bool(state.get("escalated", False)),
        "audit_trail": _append_step(state, "generate_cam_doc"),
    }


def build_credit_graph(rag: Optional[CreditPolicyRAG] = None) -> Any:
    """Compile and return the CredIntel LangGraph StateGraph application."""
    graph: StateGraph = StateGraph(CreditState)

    graph.add_node("extract_financials", extract_financials_node)
    graph.add_node("gst_and_cibil_check", gst_and_cibil_node)
    graph.add_node(
        "retrieve_policy_context",
        lambda state: retrieve_policy_node(state, rag=rag),
    )
    graph.add_node("web_research", web_research_node)
    graph.add_node("score_and_verdict", score_and_verdict_node)
    graph.add_node("escalation_review", escalation_review_node)
    graph.add_node("generate_cam_doc", generate_cam_node)

    graph.add_edge(START, "extract_financials")
    graph.add_edge("extract_financials", "gst_and_cibil_check")
    graph.add_edge("gst_and_cibil_check", "retrieve_policy_context")
    graph.add_edge("retrieve_policy_context", "web_research")
    graph.add_edge("web_research", "score_and_verdict")
    graph.add_conditional_edges(
        "score_and_verdict",
        route_after_scoring,
        {
            "escalation_review": "escalation_review",
            "generate_cam_doc": "generate_cam_doc",
        },
    )
    graph.add_edge("escalation_review", "generate_cam_doc")
    graph.add_edge("generate_cam_doc", END)

    return graph.compile()


def run_credit_appraisal(
    initial_state: CreditState,
    rag: Optional[CreditPolicyRAG] = None,
) -> CreditState:
    """Convenience runner executing the compiled LangGraph workflow end-to-end."""
    compiled = build_credit_graph(rag=rag)
    return compiled.invoke(initial_state)
