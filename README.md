<div align="center">

# 🛡️ RedactFlow v2.0
**The Local-First Document Privacy Suite**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30%2B-FF4B4B.svg)](https://streamlit.io/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-green.svg)](https://opencv.org/)
[![Ollama](https://img.shields.io/badge/AI-Ollama_%7C_Qwen_2.5-orange.svg)](https://ollama.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](http://makeapullrequest.com)

*An enterprise-grade, local-first privacy suite designed to redact sensitive data from documents, images, and AI prompts without ever sending raw data to the cloud.*

[Features](#-key-features) • [Architecture](#-architecture) • [Installation](#-installation--setup) • [Usage](#-usage)

</div>

---

## 📖 Overview

In the era of Generative AI, protecting Personally Identifiable Information (PII) is a critical challenge. **RedactFlow v2.0** solves this by providing a comprehensive suite of privacy tools that run entirely on your local machine. 

Whether you are an HR department dealing with resumes, a legal team handling contracts, or a developer testing AI integrations, RedactFlow ensures that sensitive data (Names, Emails, Credit Cards, IPs, etc.) never leaves your infrastructure.

---

## ✨ Key Features

### 1. 🛡️ Hybrid PII Redaction Engine (Core)
- Combines **Regex** (for structured data like Emails, Credit Cards, IBANs) with **Local AI** (using Ollama & Qwen 2.5) for contextual entities like Names and Addresses.
- Features a fully interactive "Review & Refine" dashboard to approve or reject flagged entities before redaction.

### 2. 👁️ Local Vision OCR & Pixel Burning (New)
- Ingests scanned PDFs or images, applies **OpenCV** (deskewing, denoising) for optimal clarity.
- Extracts text and precise bounding boxes using **Tesseract OCR**.
- **True Pixel Burning:** Unlike standard redactions that only overlay a black box (which can be copied), RedactFlow permanently destroys the underlying pixels.
- Exports secure, searchable PDF and Word (.docx) files.

### 3. 🔒 AI Privacy Gateway (New)
- A smart proxy for cloud LLMs. It intercepts your prompt, masks PII with secure tokens (e.g., `[EMAIL_1]`), and sends the sanitized prompt to the LLM.
- Once the AI responds, the local engine unmaskes the tokens, restoring the original sensitive data for your eyes only.

### 4. 🧹 Metadata Scrubber & Audit Trail (New)
- Strips hidden metadata (Author names, software used, EXIF data) from PDF and DOCX files.
- Generates a cryptographically hashed **Audit Trail** (SHA-256) in JSON format, providing legal proof of which file was processed and when, without storing the actual PII.

### 5. 🔍 Bulk PII Discovery Scanner (New)
- A high-performance, multithreaded directory scanner (`os.walk` + ThreadPool).
- Scans entire folders locally without modifying files, generating a visual dashboard of security risks (e.g., "Found 50 emails and 20 credit cards in HR folder").

### 🎨 Modern UI/UX
- **Glassmorphism Design:** A stunning, modern interface with dynamic Dark/Light modes, featuring neon-orange accents and translucent glass panels.
- **Bilingual Support:** Fully localized in both **English** and **Persian (Farsi)** with instant RTL/LTR switching.
- **Before/After Visualizations:** Side-by-side comparisons for all tools, proving the effectiveness of the redaction.

---

## 🏗️ Architecture

RedactFlow is built with a modular architecture, completely separating the UI layer from the core processing logic:

```text
RedactFlow-v2/
├── app.py                  # Main Streamlit UI & Navigation
├── core/                   # Core text processing engine
│   ├── extractors.py       # PDF, DOCX, TXT text extraction
│   ├── merger.py           # Hybrid detection merger (Regex + AI)
│   ├── redactor.py         # Tokenization and masking logic
│   └── report.py           # Audit report generation
├── ocr/                    # Vision & Image processing pipeline
│   ├── preprocessor.py     # OpenCV deskewing & denoising
│   ├── engine.py           # Tesseract OCR & Bounding Boxes
│   ├── mapper.py           # Mapping text offsets to image coordinates
│   ├── burner.py           # Pixel burning algorithm
│   └── exporter.py         # PDF/DOCX generation
├── gateway/                # AI Privacy Gateway (Mock & Ollama)
├── metadata/               # Metadata scrubber & SHA-256 Audit Logs
├── scanner/                # Multithreaded directory traversal
├── utils/                  # i18n (locales), theme injections, helpers
├── detectors/              # PII detectors (Regex & LLM prompts)
└── sample_docs/            # Test files & ground truth data
🛠️ Tech Stack
Domain	Technologies Used
Frontend	Streamlit, Custom CSS (Glassmorphism), Bilingual i18n
Text Processing	Python, Regex, pdfplumber, python-docx
Vision & OCR	OpenCV, Tesseract OCR (PyTesseract), PyMuPDF
AI / LLM	Ollama (Qwen 2.5-coder), Local Prompt Engineering
Security & Audit	hashlib (SHA-256), Metadata stripping
🚀 Installation & Setup
Prerequisites
Python 3.10 or higher

Tesseract OCR (Ensure you install fas, eng, and osd language packs).

Ollama (For local AI capabilities).

Step-by-Step Guide
Clone the repository:

bash
git clone https://github.com/nimasharifiniko/RedactFlow-v2.git
cd RedactFlow-v2
Create and activate a virtual environment:

bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate
Install dependencies:

bash
pip install -r requirements.txt
Download the Local AI Model (Optional but recommended):

bash
ollama run qwen2.5-coder:7b
Run the application:

bash
streamlit run app.py
📸 Demo & Screenshots
(Add your GIFs or Screenshots here)

Document Redaction: [Insert Screenshot of the Document Tab]

Vision OCR (Before/After): [Insert Screenshot showing the image and the blacked-out pixels]

AI Gateway: [Insert Screenshot of masked prompt and restored response]

Glassmorphism Dark Mode: [Insert Screenshot of the Dark Mode UI]

👨‍💻 Author
Nima Sharifi Niko

🌐 GitHub Profile:https://github.com/nimasharifiniko

💼 LinkedIn :https://www.linkedin.com/in/nima-sharifiniko/

🎯 AI Engineer & Python Developer

"Building real-world AI automation and security tools."

<div align="center"> <i>If you find this project useful, please consider giving it a ⭐!</i> </div> ```