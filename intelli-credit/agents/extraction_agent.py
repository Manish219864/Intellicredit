"""
agents/extraction_agent.py
Phase 1, Day 3 – Structured Data Extraction via LLM

Uses LangChain PromptTemplate + ChatOpenAI to extract key financial fields
from raw text and returns them as a structured Python dictionary.
"""

import logging
from typing import Optional

from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from utils.helpers import get_env, safe_json_parse

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Prompt Templates
# ──────────────────────────────────────────────

FINANCIAL_EXTRACTION_TEMPLATE = """
You are a financial analyst assistant specializing in Indian credit appraisal.
Extract the following fields from the provided text and return ONLY valid JSON.

Fields to extract:
- company_name (string)
- financial_year (string, e.g. "2023-24")
- total_revenue (number, in INR)
- net_profit (number, in INR)
- ebitda (number, in INR, if available)
- total_loans (number, in INR)
- current_ratio (number)
- debt_equity_ratio (number)
- interest_coverage_ratio (number)
- total_assets (number, in INR)
- net_worth (number, in INR)
- loan_amount_requested (number, in INR, if mentioned)
- loan_purpose (string, if mentioned)

If a field is not found, use null.

Text:
{text}

Return ONLY a JSON object with these fields. No explanation, no markdown.
"""

PROMOTER_EXTRACTION_TEMPLATE = """
You are a financial analyst assistant.
Extract information about the promoters / directors from the text below.
Return ONLY valid JSON as a list of objects with fields:
  - name (string)
  - designation (string)
  - din (string, if available)
  - shareholding_percent (number, if available)

Text:
{text}

Return ONLY a JSON array. No explanation, no markdown.
"""

RISK_EXTRACTION_TEMPLATE = """
You are a senior credit analyst. Based on the following text from a company's financial document,
identify the top 5 key risk factors. Return ONLY a JSON array of strings, each string being a concise risk factor.

Text:
{text}

Return ONLY a JSON array of strings. No explanation, no markdown.
"""

# ──────────────────────────────────────────────
# Agent Class
# ──────────────────────────────────────────────

DEFAULT_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.6-27b",
    "openai/gpt-oss-20b",
]

class ExtractionAgent:
    """
    Task 1 & 2 (Day 3): LLM-powered structured data extraction.
    Use extract_all() for a complete extraction run.
    """

    def __init__(self, model: Optional[str] = None, temperature: float = 0):
        self.temperature = temperature
        self.groq_api_key = get_env("GROQ_API_KEY")
        self.openai_api_key = get_env("OPENAI_API_KEY")

        # Determine candidate models to try
        self.models_to_try = []
        if model:
            self.models_to_try.append(model)
        env_model = get_env("GROQ_MODEL")
        if env_model and env_model not in self.models_to_try:
            self.models_to_try.append(env_model)
        for m in DEFAULT_GROQ_MODELS:
            if m not in self.models_to_try:
                self.models_to_try.append(m)

        self.current_model = self.models_to_try[0]
        self.has_groq = bool(self.groq_api_key and self.groq_api_key != "your_groq_api_key_here")
        self.has_openai = bool(self.openai_api_key and self.openai_api_key != "your_openai_api_key_here")

    def _run_chain(self, template: str, text: str) -> str:
        """Run a prompt | llm | parser chain with resilient Groq model fallback and OpenAI fallback."""
        prompt = PromptTemplate(input_variables=["text"], template=template)
        input_text = text[:25000]  # Stay within reasonable token limits
        errors = []

        # Try Groq models if Groq key is configured
        if self.has_groq:
            for m in list(self.models_to_try):
                try:
                    llm = ChatGroq(
                        model=m,
                        temperature=self.temperature,
                        api_key=self.groq_api_key,
                    )
                    chain = prompt | llm | StrOutputParser()
                    result = chain.invoke({"text": input_text})
                    # On success, prioritize this working model
                    self.current_model = m
                    if m in self.models_to_try:
                        self.models_to_try.remove(m)
                        self.models_to_try.insert(0, m)
                    return result
                except Exception as e:
                    logger.warning("Groq model '%s' failed: %s", m, e)
                    errors.append(f"Groq ({m}): {str(e)}")

        # If Groq models failed or Groq key missing, fallback to OpenAI
        if self.has_openai:
            try:
                from langchain_openai import ChatOpenAI
                logger.info("Using OpenAI gpt-4o-mini fallback...")
                openai_llm = ChatOpenAI(
                    model="gpt-4o-mini",
                    temperature=self.temperature,
                    api_key=self.openai_api_key,
                )
                chain = prompt | openai_llm | StrOutputParser()
                return chain.invoke({"text": input_text})
            except Exception as e_openai:
                logger.error("OpenAI fallback failed: %s", e_openai)
                errors.append(f"OpenAI: {str(e_openai)}")

        if errors:
            raise RuntimeError(f"Extraction failed across models: {'; '.join(errors)}")
        else:
            raise RuntimeError("No valid GROQ_API_KEY or OPENAI_API_KEY found. Please add API keys to your environment / secrets.")

    def extract_financials(self, text: str) -> dict:
        """
        Task 1 (Day 3): Extract financial KPIs from raw PDF text.
        Returns a dictionary of financial fields.
        """
        raw = self._run_chain(FINANCIAL_EXTRACTION_TEMPLATE, text)
        data = safe_json_parse(raw)
        logger.info("Extracted %d financial fields", len(data))
        return data

    def extract_promoters(self, text: str) -> list:
        """Extract promoter / director information."""
        raw = self._run_chain(PROMOTER_EXTRACTION_TEMPLATE, text)
        result = safe_json_parse(raw)
        # The LLM might return a list wrapped in a dict key
        if isinstance(result, list):
            return result
        return result.get("promoters", result.get("directors", []))

    def extract_risks(self, text: str) -> list[str]:
        """Extract textual risk factors from financial documents."""
        raw = self._run_chain(RISK_EXTRACTION_TEMPLATE, text)
        result = safe_json_parse(raw)
        if isinstance(result, list):
            return [str(r) for r in result]
        return []

    def extract_all(self, text: str) -> dict:
        """
        Task 2 (Day 3): Single-call full extraction.
        Returns a merged dict with all extracted data.
        """
        financials = self.extract_financials(text)
        promoters = self.extract_promoters(text)
        risks = self.extract_risks(text)
        return {
            **financials,
            "promoters": promoters,
            "risk_factors": risks,
        }


# ──────────────────────────────────────────────
# Demo fallback: load from JSON if no PDF given
# ──────────────────────────────────────────────

def load_sample_data(json_path: str = "data/annual_reports/sample_borrower.json") -> dict:
    """Load pre-structured borrower data for demo/testing purposes."""
    import json, os
    if os.path.exists(json_path):
        with open(json_path) as f:
            raw = json.load(f)
        # Flatten for compatibility
        flat = {"company_name": raw.get("company"), **raw.get("financials", {})}
        flat["loan_amount_requested"] = raw.get("loan_request", {}).get("amount")
        flat["loan_purpose"] = raw.get("loan_request", {}).get("purpose")
        flat["promoters"] = raw.get("promoters", [])
        return flat
    return {}
