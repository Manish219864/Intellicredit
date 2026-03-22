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

## 🔬 System Workflow

1. Upload financial documents (PDF / CSV)
2. Extract structured financial data using AI agents
3. Perform compliance checks & sentiment analysis
4. Generate credit score & risk insights
5. Export structured Credit Appraisal Memo (CAM)

---

## 🛠 Tech Stack

**Frontend & UI:**
Streamlit

**AI & LLMs:**
LangChain, Groq (Llama 3), OpenAI

**Data Processing & Visualization:**
Pandas, NumPy, Plotly

**Document Processing:**
pdfplumber, pytesseract (OCR), pdf2image, python-docx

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

```
intelli-credit/
├── .streamlit/             
├── agents/                 
│   ├── cam_agent.py        
│   ├── extraction_agent.py 
│   ├── gst_agent.py        
│   ├── scoring_agent.py    
│   └── web_research_agent.py 
├── data/                   
├── templates/              
├── utils/                  
├── app.py                  
├── packages.txt            
├── requirements.txt        
└── README.md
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

