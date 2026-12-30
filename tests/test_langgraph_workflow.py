import json
import sys
from pathlib import Path

INTELLI_DIR = Path(__file__).resolve().parent.parent / "intelli-credit"
if str(INTELLI_DIR) not in sys.path:
    sys.path.insert(0, str(INTELLI_DIR))

from agents.credit_graph import run_credit_appraisal


def test_sample_borrower_end_to_end_generates_docx():
    borrower = json.loads((INTELLI_DIR / "data" / "sample_borrower.json").read_text(encoding="utf-8"))
    gst = json.loads((INTELLI_DIR / "data" / "sample_gst.json").read_text(encoding="utf-8"))

    fin = dict(borrower["financials"])
    fin["company_name"] = borrower["company"]
    fin["gstin"] = borrower["gstin"]
    fin["pan"] = borrower["pan"]
    fin["loan_amount_requested"] = borrower["loan_request"]["amount"]
    fin["loan_purpose"] = borrower["loan_request"]["purpose"]

    result = run_credit_appraisal(
        {
            "company_name": borrower["company"],
            "pan": borrower["pan"],
            "gstin": borrower["gstin"],
            "financials": fin,
            "gstr3b": gst["gstr3b"],
            "gstr2a": gst["gstr2a"],
            "loan_amount_requested": borrower["loan_request"]["amount"],
            "loan_purpose": borrower["loan_request"]["purpose"],
            "collateral": borrower["loan_request"]["collateral"],
            "promoters": borrower["promoters"],
            "generate_docx": True,
            "use_live_web": False,
        }
    )

    assert result["gst_result"]["is_mismatch"] is True
    assert result["gst_result"]["mismatch_pct"] == round(abs(4850000 - 4200000) / 4850000, 4)
    assert 0 <= result["score_result"]["total_score"] <= 100
    assert result["verdict_data"]["verdict"] in {
        "APPROVE",
        "CONDITIONAL APPROVE",
        "REFER TO CREDIT COMMITTEE",
        "REJECT",
    }
    assert len(result["policy_citations"]) >= 1
    assert any(c["source"] == "gst_compliance_rules.md" for c in result["policy_citations"])
    assert result["cam_docx_bytes"] is not None
    assert len(result["cam_docx_bytes"]) > 1000
    # Valid DOCX files are ZIP archives starting with PK\x03\x04
    assert result["cam_docx_bytes"][:4] == b"PK\x03\x04"
    assert "extract_financials" in result["audit_trail"]
    assert "retrieve_policy_context" in result["audit_trail"]
    assert "generate_cam_doc" in result["audit_trail"]


def test_healthy_borrower_skips_escalation_node():
    result = run_credit_appraisal(
        {
            "company_name": "Apex Precision Pvt Ltd",
            "pan": "AABCA1234D",
            "financials": {
                "total_revenue": 100_000_000,
                "net_profit": 18_000_000,
                "ebitda": 25_000_000,
                "total_loans": 10_000_000,
                "current_ratio": 2.4,
                "debt_equity_ratio": 0.4,
                "interest_coverage": 8.0,
            },
            "gstr3b": {"taxable_turnover": 10_000_000},
            "gstr2a": {"inward_supplies_turnover": 9_800_000},
            "loan_amount_requested": 15_000_000,
            "primary_insight_score": 90.0,
            "generate_docx": False,
            "use_live_web": False,
        }
    )

    assert result["score_result"]["total_score"] >= 75.0
    assert result["verdict_data"]["verdict"] == "APPROVE"
    assert result["escalated"] is False
    assert "escalation_review" not in result["audit_trail"]
    assert result["audit_trail"][-1] == "generate_cam_doc"


def test_high_risk_borrower_triggers_conditional_escalation():
    result = run_credit_appraisal(
        {
            "company_name": "Distressed Traders Ltd",
            "pan": "ZZZZZ0000Z",
            "financials": {
                "total_revenue": 20_000_000,
                "net_profit": -5_000_000,
                "ebitda": -2_000_000,
                "total_loans": 40_000_000,
                "current_ratio": 0.6,
                "debt_equity_ratio": 5.5,
                "interest_coverage": 0.5,
            },
            "gstr3b": {"taxable_turnover": 20_000_000},
            "gstr2a": {"inward_supplies_turnover": 10_000_000},
            "bank_data": {"total_credits": 30_000_000, "total_debits": 29_500_000, "num_transactions": 120},
            "loan_amount_requested": 10_000_000,
            "primary_insight_score": 20.0,
            "sentiment_result": {
                "overall_sentiment": "negative",
                "sentiment_score": -0.8,
                "key_risks": ["Active litigation and default notice"],
                "key_positives": [],
                "summary": "Severe negative media signals.",
            },
            "generate_docx": False,
            "use_live_web": False,
        }
    )

    assert result["score_result"]["total_score"] < 50.0
    assert result["escalated"] is True
    assert "escalation_review" in result["audit_trail"]
    assert "MANDATORY CREDIT COMMITTEE ESCALATION" in result["escalation_notes"]
    assert result["verdict_data"]["approved_limit"] == 0
    assert result["bank_check"]["is_flagged"] is True
