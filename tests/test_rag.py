import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "intelli-credit"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag.credit_rag import CreditPolicyRAG, chunk_text


def test_chunk_text_overlap_and_empty():
    assert chunk_text("   ", source="empty.md") == []
    sample = ("Paragraph one with credit policy details. " * 20).strip()
    chunks = chunk_text(sample, source="policy.md", chunk_size=200, chunk_overlap=40)
    assert len(chunks) >= 3
    assert all(c.source == "policy.md" for c in chunks)
    assert chunks[0].chunk_id == "policy.md::chunk_0"


def test_rag_loads_knowledge_base():
    rag = CreditPolicyRAG()
    assert rag.num_chunks >= 3


def test_rag_retrieves_gst_policy_first():
    rag = CreditPolicyRAG()
    hits = rag.retrieve("GSTR-3B vs GSTR-2A turnover mismatch threshold", top_k=3)
    assert len(hits) >= 1
    assert hits[0].source == "gst_compliance_rules.md"
    assert hits[0].score > 0


def test_rag_retrieves_circular_trading_first():
    rag = CreditPolicyRAG()
    hits = rag.retrieve("circular trading excess bank credits revenue inflation", top_k=3)
    assert len(hits) >= 1
    assert hits[0].source == "circular_trading_red_flags.md"
    assert hits[0].score > 0


def test_rag_retrieves_five_cs_escalation():
    rag = CreditPolicyRAG()
    hits = rag.retrieve("credit committee escalation policy score 30 to 49", top_k=3)
    assert len(hits) >= 1
    assert hits[0].source == "rbi_five_cs_guidelines.md"


def test_rag_dynamic_document_ingestion():
    rag = CreditPolicyRAG(auto_load=False)
    assert rag.num_chunks == 0
    added = rag.add_text(
        "Borrower Alpha exports precision turbine valves to Germany with zero overdue loans.",
        source="alpha_filing.txt",
    )
    assert added >= 1
    hits = rag.retrieve("precision turbine valves Germany", top_k=2)
    assert len(hits) == 1
    assert hits[0].source == "alpha_filing.txt"


def test_rag_handles_empty_query():
    rag = CreditPolicyRAG()
    assert rag.retrieve("") == []
    assert rag.retrieve("   ", top_k=3) == []
