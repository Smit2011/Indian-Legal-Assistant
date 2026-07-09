# 🏛️ Indian Legal Assistant

> **LLM-based Intelligent Legal Assistance System for Indian Laws**

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com)
[![Ollama](https://img.shields.io/badge/Ollama-Llama3-orange.svg)](https://ollama.ai)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An AI-powered legal assistance system that helps citizens, students, and non-legal professionals access and understand Indian legal information in a simplified, understandable format.

![Indian Legal Assistant](static/hero_banner.png)

---

## 🎯 Problem Statement

Access to legal information in India is often:
- **Complex** - Legal jargon makes laws difficult to understand
- **Expensive** - Consulting lawyers for basic information is costly
- **Inaccessible** - Many citizens don't know where to find legal information
- **Language Barrier** - Most legal documents are in English only

## 💡 Our Solution

A **voice-enabled, multilingual AI legal assistant** that:
- ✅ Answers legal questions in **English, Hindi, and Gujarati**
- ✅ Supports **voice input and output** for accessibility
- ✅ Provides **simplified explanations** with proper citations
- ✅ **Auto-detects input language** and responds in the same language
- ✅ Generates **professional PDF documents** in legal format
- ✅ Runs **completely locally** - no data leaves your system

---

## ✨ Key Features

### 🎤 Voice-Enabled Interface
- **Speech-to-Text**: Speak your question in English, Hindi, or Gujarati
- **Text-to-Speech**: Listen to answers read aloud
- **Auto Language Detection**: Automatically detects and responds in the same language

### 🌐 Multilingual Support
| Language | Voice Input | Voice Output | Text Response |
|----------|-------------|--------------|---------------|
| English | ✅ | ✅ | ✅ |
| Hindi (हिंदी) | ✅ | ✅ | ✅ |
| Gujarati (ગુજરાતી) | ✅ | ✅ | ✅ |

### 📚 Comprehensive Legal Coverage
- **IPC** - Indian Penal Code, 1860
- **CrPC** - Code of Criminal Procedure, 1973
- **CPC** - Code of Civil Procedure, 1908
- **IEA** - Indian Evidence Act, 1872
- **HMA** - Hindu Marriage Act, 1955
- **IDA** - Indian Divorce Act, 1869
- **NIA** - Negotiable Instruments Act, 1881
- **MVA** - Motor Vehicles Act, 1988

### 🤖 AI-Powered RAG System
- Uses **Retrieval-Augmented Generation** for accurate responses
- **ChromaDB** vector database for efficient semantic search
- Powered by **Ollama/Llama3** for intelligent response generation
- Provides **source citations** with relevance scores

### 📄 PDF Generation
- Professional legal document format
- Includes all citations and sources
- Multilingual support
- Ready for printing and official use

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+**
- **Ollama** installed ([Download here](https://ollama.ai/))
- **Llama3** model pulled (`ollama pull llama3`)

### Installation

```bash
# 1. Clone the repository
cd ipc-llama-rag

# 2. Run setup script (Windows)
setup.bat

# OR manually set up:
python -m venv venv
venv\Scripts\activate  # On Windows
pip install -r requirements.txt

# 3. Start Ollama (in another terminal)
ollama serve

# 4. Pull the model (first time only)
ollama pull llama3

# 5. Run the application
python main.py
```

### Access the Application
- **Web Interface**: http://localhost:8000
- **API Documentation**: http://localhost:8000/api/docs

---

## 🎮 Usage Guide

### Text Input
1. Type your question in the search box
2. Select specific act or leave as "All Acts"
3. Choose output language or use "Auto-detect"
4. Click "Ask" or press Enter

### Voice Input
1. Click the 🎤 microphone button
2. Speak your question in any supported language
3. The system auto-detects the language
4. Answer is generated and can be read aloud

### Example Queries

| English | Hindi | Gujarati |
|---------|-------|----------|
| What is the punishment for murder? | हत्या की सजा क्या है? | હત્યાની સજા શું છે? |
| Grounds for divorce | तलाक के आधार | છૂટાછેડાના કારણો |
| What is anticipatory bail? | अग्रिम जमानत क्या है? | અગ્રિમ જામીન શું છે? |

---

## 💻 API Reference

### Query Endpoint
```http
POST /api/query
Content-Type: application/json

{
    "question": "What is the punishment for theft?",
    "act_filter": "ipc",
    "language": "english",
    "summarize": false,
    "n_results": 5
}
```

### Generate PDF
```http
POST /api/generate-pdf
Content-Type: application/json

{
    "question": "...",
    "answer": "...",
    "sources": [...],
    "language": "english"
}
```

### Other Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/stats` | GET | System statistics |
| `/api/acts` | GET | Available law acts |
| `/api/search` | GET | Search documents |
| `/api/build-index` | POST | Build/rebuild index |

---

## 📁 Project Structure

```
ipc-llama-rag/
├── main.py              # Application entry point
├── api.py               # FastAPI REST API server
├── rag_engine.py        # RAG pipeline with Ollama LLM
├── vector_store.py      # ChromaDB vector database
├── data_loader.py       # Law data loading & processing
├── pdf_generator.py     # Professional PDF generation
├── config.py            # Configuration settings
├── requirements.txt     # Python dependencies
├── setup.bat            # Windows setup script
├── run.bat              # Windows run script
├── README.md            # Documentation
├── .gitignore           # Git ignore rules
├── static/
│   ├── index.html       # Web interface with voice support
│   └── hero_banner.png  # Hero image
├── data/
│   └── ipc.json         # Indian Penal Code data
└── vector_db/           # ChromaDB persistent storage
```

---

## 🛠️ Technology Stack

| Component | Technology |
|-----------|------------|
| **Backend** | FastAPI, Python 3.9+ |
| **LLM** | Ollama, Llama3 |
| **Vector DB** | ChromaDB |
| **Embeddings** | Sentence Transformers (all-MiniLM-L6-v2) |
| **PDF** | ReportLab |
| **Frontend** | HTML5, CSS3, JavaScript |
| **Speech** | Web Speech API |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │ Voice Input │  │ Text Input  │  │ PDF/Audio Output    │  │
│  └──────┬──────┘  └──────┬──────┘  └─────────┬───────────┘  │
└─────────┼────────────────┼───────────────────┼──────────────┘
          │                │                   │
          ▼                ▼                   ▲
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                           │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              RAG Engine                              │    │
│  │  ┌───────────────┐    ┌──────────────────────────┐  │    │
│  │  │ Vector Search │ -> │ LLM Response Generation  │  │    │
│  │  │  (ChromaDB)   │    │      (Ollama/Llama3)     │  │    │
│  │  └───────────────┘    └──────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
          │                                    │
          ▼                                    ▼
┌─────────────────────┐              ┌─────────────────────┐
│   Vector Database   │              │   Ollama Server     │
│     (ChromaDB)      │              │     (Llama3)        │
│   2,214+ Documents  │              │  Local LLM Model    │
└─────────────────────┘              └─────────────────────┘
```

---

## 🎯 Hackathon Highlights

### Innovation Points
1. **Voice-First Accessibility** - Makes legal info accessible to all
2. **Multilingual Support** - Breaks language barriers
3. **Auto Language Detection** - Seamless user experience
4. **Offline Capable** - Runs completely locally
5. **Privacy Focused** - No data leaves user's system

### Technical Excellence
1. **RAG Architecture** - Accurate, cited responses
2. **Efficient Embeddings** - Fast semantic search
3. **Professional Output** - Legal-format PDF generation
4. **Modern UI** - Glassmorphism design with animations

---

## 📊 Performance

| Metric | Value |
|--------|-------|
| Documents Indexed | 2,214+ |
| Query Response Time | ~3-5 seconds |
| Embedding Model Size | 80 MB |
| LLM Model Size | 4.7 GB (Llama3) |
| Supported Languages | 3 |

---

## 🤝 Contribution

Contributions are welcome! Please feel free to submit a Pull Request.

---

## 📄 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgments

- [Ollama](https://ollama.ai/) for local LLM hosting
- [ChromaDB](https://www.trychroma.com/) for vector storage
- [CivicTech India](https://github.com/civictech-India/Indian-Law-Penal-Code-Json) for legal datasets
- [FastAPI](https://fastapi.tiangolo.com/) for the amazing framework

---

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

<p align="center">
  <strong>Built with ❤️ for the Hackathon</strong>
  <br>
  <em>Making legal information accessible to everyone</em>
</p>
