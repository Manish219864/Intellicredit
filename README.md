# 🏦 CredIntel – AI Credit Risk Decision Engine

🚀 End-to-end AI system combining **Machine Learning + NLP + LLMs** for real-world credit evaluation
🔗 **Live Demo:** https://intellicredit-gmcbtyhacq6ozughqosgyo.streamlit.app/

---

## 🧠 Overview

CredIntel is an AI-powered credit appraisal assistant designed to automate and enhance the traditional loan evaluation process.

It integrates **LLMs (Llama 3 via Groq), LangChain agents, and financial analytics** to extract insights from documents, perform compliance checks, analyze market sentiment, and generate structured credit decisions.

👉 Built to simulate real-world banking workflows using the **Five Cs of Credit**

---

## ⚡ Key Features

* 📄 **Automated Financial Data Extraction** from PDFs using OCR + AI
* 🇮🇳 **India-Specific Compliance Checks** (GST mismatch, CIBIL, bank statements)
* 🌐 **Web Research & Sentiment Analysis** using SerpAPI
* 📊 **AI-based Credit Scoring Engine** with explainable insights
* 🧾 **Automated CAM (Credit Appraisal Memo)** generation in `.docx` format
* 📈 Interactive dashboards & financial insights using Streamlit + Plotly

---

## 🚀 Why This Project Stands Out
- Combines **ML + NLP + LLMs (RAG)** into a single pipeline
- Automates **CAM (Credit Appraisal Memo)** generation — a real banking workflow
- Uses **real-time web sentiment analysis** for decision support
- Designed as a **production-style AI system**, not just a model

---

## 🔬 LangGraph Agentic Workflow

CredIntel orchestrates its credit appraisal pipeline using a typed **LangGraph `StateGraph`** ([`intelli-credit/agents/credit_graph.py`](intelli-credit/agents/credit_graph.py)) with conditional routing and an auditable node execution trail:

```mermaid
flowchart TD
    START([Start]) --> E[extract_financials]
    E --> G[gst_and_cibil_check]
    G --> R["retrieve_policy_context (RAG)"]
    R --> W[web_research]
    W --> S[score_and_verdict]
    S -->|score < 50| ESC[escalation_review]
    S -->|score >= 50| CAM[generate_cam_doc]
    ESC --> CAM
    CAM --> END([End: .docx CAM + Audit Trail])
```

- **Conditional Routing:** Borrowers scoring below `50/100` automatically route through `escalation_review` to append mandatory Credit Committee escalation notes and fraud/GST flags before generating the `.docx` Credit Appraisal Memo.
- **Offline-Safe Execution:** Deterministic scoring, rule-based verdicts, mock CIBIL, and keyword sentiment fallback allow full end-to-end testing without external API keys.

---

## 🔌 MCP Tool Server

CredIntel exposes its core underwriting capabilities as a standard **Model Context Protocol (MCP)** server ([`intelli-credit/mcp_server.py`](intelli-credit/mcp_server.py)) compatible with `mcp 2.x` (`MCPServer`) and `mcp 1.x` (`FastMCP`):

| Tool | Purpose |
| :--- | :--- |
| `check_gst_compliance` | Compares GSTR-3B vs GSTR-2A turnover (10% mismatch flag threshold) |
| `lookup_cibil_score` | Returns deterministic simulated CIBIL score for a borrower PAN |
| `compute_credit_score` | Computes weighted 0–100 Five Cs score and lending verdict |
| `search_credit_policy` | Retrieves top-*k* policy chunks from the RAG knowledge base |
| `run_credit_appraisal` | Executes the full LangGraph workflow and returns score, verdict, citations & audit trail |

```bash
# Run the MCP server over stdio
python intelli-credit/mcp_server.py
```

---

## 📚 RAG Policy Retrieval

[`intelli-credit/rag/credit_rag.py`](intelli-credit/rag/credit_rag.py) indexes Indian credit underwriting policies ([`intelli-credit/data/knowledge_base/`](intelli-credit/data/knowledge_base/)) into overlapping chunks using TF-IDF cosine similarity (`scikit-learn`), grounding risk decisions in:
- `rbi_five_cs_guidelines.md` — Five Cs underwriting criteria & escalation bands
- `gst_compliance_rules.md` — GSTR-3B vs GSTR-2A reconciliation thresholds
- `circular_trading_red_flags.md` — Bank credit inflation & circular-trading checks

Supports dynamic ingestion of uploaded borrower text via `CreditPolicyRAG.add_text()`.

---

## ✅ Automated Testing & CI

Automated `pytest` suites run on every push and PR to `main` via [GitHub Actions](.github/workflows/ci.yml):
- [`tests/test_langgraph_workflow.py`](tests/test_langgraph_workflow.py) — End-to-end sample borrower `.docx` generation, healthy `APPROVE` path, and high-risk conditional `escalation_review` branch
- [`tests/test_mcp_server.py`](tests/test_mcp_server.py) — Verifies all 5 registered MCP tools and end-to-end JSON-serializable execution
- [`tests/test_rag.py`](tests/test_rag.py) — Chunking, policy ranking accuracy, dynamic ingestion, and edge cases

**Latest run:** **15 passed, 0 failed** (`python -m pytest tests -v`)

---

## 🛠 Tech Stack

**Agent Orchestration & Tooling:**
LangGraph (`StateGraph`), Model Context Protocol (`mcp`), LangChain

**RAG & NLP:**
scikit-learn TF-IDF cosine retriever, Groq (Llama 3 / GPT-OSS), OpenAI

**Frontend & UI:**
Streamlit, Plotly

**Document Processing:**
pdfplumber, pytesseract (OCR), pdf2image, python-docx

**Testing & CI:**
pytest, GitHub Actions

**Integrations:**
SerpAPI (Google News Search)

---

## 📸 Screenshots

*Add screenshots of:*

* Upload & Extract page
* Sentiment Analysis dashboard
* Credit Score & Insights
* CAM Output

---

## ⚙️ Installation & Setup

### Prerequisites

* Python 3.9+
* Tesseract OCR
* Poppler

### Install Dependencies

#### Ubuntu / Debian / WSL

```
sudo apt-get update
sudo apt-get install tesseract-ocr poppler-utils
```

#### macOS (Homebrew)

```
brew install tesseract poppler
```

#### Windows

Download Tesseract OCR and Poppler installers and add them to PATH

---

### Project Setup

```
git clone https://github.com/your-username/intelli-credit.git
cd intelli-credit

python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

---

### Environment Variables

Create a `.env` file and add:

```
GROQ_API_KEY=your_groq_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
SERPAPI_KEY=your_serpapi_key_here
```

---

### Run the Application

```
streamlit run app.py
```

---

## ☁️ Deployment (Streamlit Cloud)

1. Push code to GitHub
2. Add `packages.txt` with:

```
tesseract-ocr
poppler-utils
```

3. Deploy on Streamlit Cloud
4. Add API keys in Secrets

---

## 📁 Project Structure

```text
intelli-credit/
├── .streamlit/
├── agents/
│   ├── cam_agent.py          # Five Cs .docx CAM generator
│   ├── credit_graph.py       # LangGraph StateGraph workflow + conditional routing
│   ├── extraction_agent.py   # LLM structured KPI extraction
│   ├── gst_agent.py          # GSTR-3B vs GSTR-2A reconciliation + CIBIL mock
│   ├── scoring_agent.py      # Weighted 0-100 scoring & verdict engine
│   └── web_research_agent.py # SerpAPI news & sentiment analysis
├── data/
│   └── knowledge_base/       # Policy corpus for RAG (Five Cs, GST, circular trading)
├── rag/
│   └── credit_rag.py         # Chunking & TF-IDF cosine-similarity retriever
├── templates/
├── utils/
├── app.py                    # Streamlit dashboard
├── mcp_server.py             # MCP tool server exposing 5 credit tools
├── packages.txt
└── requirements.txt
tests/
├── test_langgraph_workflow.py
├── test_mcp_server.py
└── test_rag.py
.github/workflows/ci.yml      # GitHub Actions pytest CI
```

---

## 🎯 Key Highlights

* Built a **production-style AI system** simulating real credit workflows
* Integrated **multi-agent architecture using LangChain**
* Combined **financial analytics + NLP + LLM reasoning**
* Designed for **real-world scalability & decision support systems**

---

## 🤝 Contributing

Contributions, issues, and feature requests are welcome!
Feel free to fork the repo and improve the system 🚀

---

## 📬 Connect

* 🔗 LinkedIn: https://www.linkedin.com/in/manish-jha-91664027b/
* 💻 GitHub: https://github.com/Manish219864/

---

💡 *This project reflects my focus on building production-ready AI systems using LLMs, RAG, and real-world data pipelines.*

Let me know if you would like me to adjust any of the sections, such as adding a specific license or your name/project URL to it!

