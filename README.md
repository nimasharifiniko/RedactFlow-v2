<div align="center">

# 🛡️ RedactFlow v2.0

**A local-first document privacy toolkit**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30%2B-FF4B4B.svg)](https://streamlit.io/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-green.svg)](https://opencv.org/)
[![Ollama](https://img.shields.io/badge/AI-Ollama_%7C_Qwen_2.5-orange.svg)](https://ollama.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](http://makeapullrequest.com)

*Redact sensitive data from documents, scanned images and AI prompts, with processing done on your own machine.*

[Features](#features) • [Architecture](#architecture) • [Installation](#installation) • [Usage](#usage) • [Limitations](#limitations)

</div>

---

## 📖 Overview

In the era of generative AI, protecting Personally Identifiable Information (PII) is a real challenge. **RedactFlow v2.0** is a suite of privacy tools that run on your local machine. Documents are processed locally; the only tool that can forward text anywhere is the AI Privacy Gateway, and it forwards the text **only after masking it**.

Typical users: an HR team handling resumes, a legal team handling contracts, or a developer testing LLM integrations with realistic text. Detected data includes names, emails, phone numbers, IBANs, credit cards, IP addresses and addresses.

---

<a id="features"></a>

## ✨ Key Features

### 1. 🛡️ Hybrid PII Redaction Engine (core)

- Combines **Regex** (for structured data such as emails, credit cards and IBANs) with a **local AI model** (Ollama and Qwen 2.5) for contextual entities such as names and addresses.
- An interactive **Review & Refine** dashboard lets a human approve or reject every flagged entity before redaction.

### 2. 👁️ Local Vision OCR and Pixel Burning (new in v2)

- Takes scanned PDFs or photos and cleans them up with **OpenCV** (deskewing, denoising).
- Extracts text and word bounding boxes with **Tesseract OCR**.
- **Pixel burning:** a black box drawn over text can often be removed or copied around. RedactFlow burns the redaction into the image pixels, so the exported file does not contain the original pixels.
- Exports a searchable PDF and a Word (`.docx`) file.

### 3. 🔒 AI Privacy Gateway (new in v2)

- Sits between you and an LLM. It masks PII in your prompt with tokens (for example `[EMAIL_1]`) and forwards only the masked prompt.
- When the answer comes back, the local engine replaces the tokens with the original values, so only you see the real data.
- The included demo runs against a mock upstream and a local Ollama model.

### 4. 🧹 Metadata Scrubber and Audit Trail (new in v2)

- Removes hidden metadata (author names, software used, EXIF data) from PDF and DOCX files.
- Writes a JSON **audit trail** with SHA-256 hashes of the processed files and timestamps, without storing the actual PII values.

### 5. 🔍 Bulk PII Discovery Scanner (new in v2)

- A multithreaded directory scanner (`os.walk` plus a thread pool).
- **Read-only:** it scans folders locally without modifying any file, then shows a dashboard of where sensitive data was found (for example: "50 emails and 20 credit cards in the HR folder").

### 🎨 UI and UX

- **Glassmorphism design** with Dark and Light modes and translucent glass panels.
- **Bilingual:** English and Persian (Farsi), with instant RTL/LTR switching.
- **Before/After views** for the tools, so you can check every result.

---

<a id="architecture"></a>

## 🧱 Architecture

The UI layer is kept separate from the processing logic:

```text
RedactFlow-v2/
├── app.py                  # Main Streamlit UI and navigation
├── core/                   # Core text processing engine
│   ├── extractors.py       # PDF, DOCX, TXT text extraction
│   ├── merger.py           # Hybrid detection merger (Regex + AI)
│   ├── redactor.py         # Tokenization and masking logic
│   └── report.py           # Audit report generation
├── ocr/                    # Vision and image processing pipeline
│   ├── preprocessor.py     # OpenCV deskewing and denoising
│   ├── engine.py           # Tesseract OCR and bounding boxes
│   ├── mapper.py           # Maps text offsets to image coordinates
│   ├── burner.py           # Pixel burning
│   └── exporter.py         # PDF and DOCX generation
├── gateway/                # AI Privacy Gateway (mock and Ollama)
├── metadata/               # Metadata scrubber and SHA-256 audit logs
├── scanner/                # Multithreaded directory traversal
├── utils/                  # i18n (locales), theme injection, helpers
├── detectors/              # PII detectors (Regex and LLM prompts)
└── sample_docs/            # Test files and ground-truth data
```

### 🧰 Tech Stack

| Domain | Technologies |
| --- | --- |
| Frontend | Streamlit, custom CSS (glassmorphism), bilingual i18n |
| Text processing | Python, Regex, pdfplumber, python-docx |
| Vision and OCR | OpenCV, Tesseract OCR (pytesseract), PyMuPDF |
| AI / LLM | Ollama (Qwen 2.5), local prompt engineering |
| Security and audit | hashlib (SHA-256), metadata stripping |

---

<a id="installation"></a>

## 🚀 Installation

### Prerequisites

- **Python 3.12 or higher**
- **Tesseract OCR** with the `fas`, `eng` and `osd` language data installed. On Windows, add the install folder (for example `C:\Program Files\Tesseract-OCR`) to your `PATH`.
- **Ollama**, for the local AI features.

### Step by step

**1. Clone the repository**

```bash
git clone https://github.com/nimasharifiniko/RedactFlow-v2.git
cd RedactFlow-v2
```

**2. Create and activate a virtual environment**

```bash
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate
```

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

**4. Download the local AI model** (optional, but needed for names and addresses)

```bash
ollama pull qwen2.5-coder:7b
```

**5. Run the app**

```bash
streamlit run app.py
```

Streamlit prints a local address, usually `http://localhost:8501`. Open it in your browser.

---

<a id="usage"></a>

## 🧭 Usage

Choose a tool in the app, then:

- **Document redaction:** upload a PDF, DOCX or TXT file → run detection → review the flagged items (approve or reject) → download the redacted file.
- **Vision OCR:** upload a photo or scanned PDF → run OCR → review the findings → export the searchable PDF or Word file.
- **AI Privacy Gateway:** type a prompt → check the masked version that would be sent → read the answer with the original values restored.
- **Metadata scrubber:** upload a PDF or DOCX → clean it → download the file and the JSON audit trail.
- **Discovery scanner:** enter a folder path → start the scan → read the dashboard and report.

---

## 📸 Demo and Screenshots

**Document redaction**

![Document redaction](docs/img/document-redaction.png)

**Vision OCR (before and after)**

![Vision OCR before and after](docs/img/ocr-before-after.png)

**AI Privacy Gateway (masked prompt and restored answer)**

![AI Privacy Gateway](docs/img/gateway.png)

**Glassmorphism dark mode**

![Dark mode UI](docs/img/dark-mode.png)

---

<a id="limitations"></a>

## ⚠️ Limitations

- **Detection is not perfect.** Regex and checksums are reliable for structured data, but names and addresses depend on a small local model and can be missed. Always review the result before sharing a document.
- **OCR is built for printed text.** Handwriting is not supported, and complex tables and layouts are only partly preserved in the Word export. Photo quality affects accuracy.
- **The audit trail is a record, not legal proof.** It does not identify who performed the action.
- **Not a compliance certification.** RedactFlow helps with privacy work; it does not make a process GDPR compliant by itself.
- **Use sample data for testing.** Do not test with real personal documents.

---

## 📄 License

Released under the MIT License. See the `LICENSE` file for details.

---

## 👨‍💻 Author

**Nima Sharifi Niko**, Python Developer · AI Automation & AI Agents

- 🌐 [GitHub profile](https://github.com/nimasharifiniko)
- 💼 [LinkedIn](https://www.linkedin.com/in/YOUR-LINKEDIN-ID)

*"Building real-world AI automation and security tools."*

<div align="center">

<i>If you find this project useful, please consider giving it a ⭐!</i>

</div>