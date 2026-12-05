# YojanaSahayak AI

A locally running, document-grounded assistant for understanding Indian government welfare scheme documents.

## Important project provenance

This is a separately written starter implementation, not a fork or a repackaged copy of the IndianGovAI repository. The uploaded IndianGovAI archive did not contain a LICENSE file, so its source code has not been copied into this project. Its broad project idea was used only as inspiration. Review the original repository's licence before reusing any of its code.

## Features

- Flask web interface.
- Upload official scheme PDFs and extract page-wise text.
- Chunk and embed text with Sentence Transformers.
- Store vectors locally in ChromaDB.
- Retrieve relevant passages for each question.
- Generate answers with a local Ollama model.
- Return source filenames and page numbers.
- English, Hindi and Hinglish response modes.
- Basic eligibility-screening framework with conservative handling of unknown rules.

## What is included / not included

The project contains a small starter scheme catalogue with official website links. It does **not** include a verified, comprehensive scheme corpus or verified eligibility rules. Upload official PDFs and independently validate each eligibility condition before configuring it in `data/schemes.json`. Do not present the current catalogue as a complete Uttar Pradesh or India-wide database.

Scanned PDFs with no selectable text are not OCR-processed in this version.

## Requirements

- Windows 10/11, macOS or Linux
- Python 3.10+
- Ollama installed and running
- Internet for the first download of the embedding model

## Windows setup

Open this folder in VS Code. In the VS Code terminal:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run this for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

Install and start Ollama, then pull the small model:

```powershell
ollama pull llama3.2:1b
```

Start the Flask application:

```powershell
python app.py
```

Open http://127.0.0.1:5000

## First use

1. Confirm Ollama is running.
2. Upload official scheme PDF guidelines or FAQs.
3. Wait for indexing to finish. The embedding model downloads the first time and may take several minutes.
4. Ask questions about the uploaded documents.
5. Review the cited filename and page number against the original PDF.

## Add verified eligibility rules

Edit `data/schemes.json` only after checking current official guidelines. A rule has this structure:

```json
{
  "field": "state",
  "operator": "eq",
  "value": "Uttar Pradesh",
  "description": "Applicant must reside in Uttar Pradesh (verify from current official guideline)"
}
```

Supported operators: `eq`, `lte`, `gte`, `in`. Use only criteria that are genuinely stated in a current official source. Include a source URL and record the document/version used to verify the rule. The starter entries intentionally have empty `verified_rules` arrays, so the checker reports manual verification rather than guessing.

## Data and privacy

Uploaded PDFs and the ChromaDB index are stored locally in `uploads/` and `chroma_db/`. The question is sent to the local Ollama server configured in `.env`; this starter app does not call a hosted LLM API. Do not upload private identity documents or sensitive personal information.

## Limitations

- This is an educational prototype, not a government service.
- It does not submit applications or determine official eligibility.
- Retrieval can miss relevant passages; always verify citations.
- Scheme rules, income limits, dates and application procedures change.
- No OCR, login system, multi-user isolation or production security hardening is included.
- Add more official documents and verified rule records before making claims about coverage.

## Suggested next development tasks

1. Add OCR for scanned PDFs.
2. Add metadata filters by scheme/state/document type.
3. Add source update dates and stale-document warnings.
4. Create a test set with expected source pages and measure retrieval recall.
5. Add admin-only management for eligibility rules.
6. Add unit tests for eligibility operators and PDF ingestion.
