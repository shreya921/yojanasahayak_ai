

from pathlib import Path
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

from pdf_processor import extract_pdf_pages
from rag import (
    add_document_pages,
    answer_question,
    get_indexed_documents
)
from eligibility import check_eligibility, load_schemes


# =================================================
# 1. CONFIGURATION
# =================================================

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# =================================================
# 2. HOME PAGE
# =================================================

@app.get("/")
def home():
    return render_template("index.html")


# =================================================
# 3. HEALTH CHECK
# =================================================

@app.get("/api/health")
def health():

    return jsonify({
        "status": "ok",
        "llm_provider": "Ollama"
    })


# =================================================
# 4. PDF UPLOAD AND INDEXING
# =================================================

@app.post("/api/upload")
def upload_pdf():

    if "file" not in request.files:

        return jsonify({
            "error": "Choose a PDF file first."
        }), 400

    uploaded = request.files["file"]

    if not uploaded.filename or not allowed_file(uploaded.filename):

        return jsonify({
            "error": "Only PDF files are supported."
        }), 400

    filename = secure_filename(uploaded.filename)

    if not filename:

        return jsonify({
            "error": "Invalid filename."
        }), 400

    destination = UPLOAD_DIR / filename

    try:

        # Save uploaded PDF
        uploaded.save(destination)

        # Extract text page by page
        pages = extract_pdf_pages(destination)

        if not pages:

            return jsonify({
                "error": (
                    "No selectable text found. "
                    "This PDF may be scanned."
                )
            }), 400

        # IMPORTANT: Correct argument order
        indexing_result = add_document_pages(
            pages,
            filename
        )

        return jsonify({

            "message": (
                f"Successfully indexed {filename}."
            ),

            "filename": filename,

            "pages_with_text": len(pages),

            "chunks_created": indexing_result.get(
                "chunks_created", 0
            )

        })

    except Exception as exc:

        app.logger.exception("PDF processing failed")

        return jsonify({
            "error": str(exc)
        }), 500


# =================================================
# 5. CHAT API
# =================================================

@app.post("/api/chat")
def chat():

    data = request.get_json(silent=True) or {}

    question = (
        data.get("question") or ""
    ).strip()

    language = (
        data.get("language") or "same"
    ).strip().lower()

    if not question:

        return jsonify({
            "error": "Please enter a question."
        }), 400

    try:

        result = answer_question(
            question,
            language
        )

        return jsonify(result)

    except Exception as exc:

        app.logger.exception("Chat request failed")

        return jsonify({
            "error": str(exc)
        }), 500


# =================================================
# 6. ELIGIBILITY CHECKER
# =================================================

@app.post("/api/eligibility")
def eligibility():

    profile = request.get_json(silent=True) or {}

    try:

        results = check_eligibility(profile)

        return jsonify({
            "results": results
        })

    except Exception as exc:

        app.logger.exception("Eligibility check failed")

        return jsonify({
            "error": str(exc)
        }), 500


# =================================================
# 7. INDEXED DOCUMENTS API
# =================================================

@app.get("/api/schemes")
def schemes():

    try:

        indexed_documents = get_indexed_documents()

    except Exception as exc:

        app.logger.exception(
            "Could not retrieve indexed documents"
        )

        return jsonify({
            "error": "Could not load indexed documents.",
            "details": str(exc),
            "schemes": [],
            "indexed_documents": []
        }), 500

    try:

        scheme_list = load_schemes()

    except Exception as exc:

        app.logger.exception("Could not load schemes")

        scheme_list = []

    return jsonify({

        "schemes": scheme_list,

        "indexed_documents": indexed_documents

    })


# =================================================
# 8. APPLICATION START
# =================================================

if __name__ == "__main__":

    app.run(

        host="127.0.0.1",

        port=int(os.getenv("PORT", "5000")),

        debug=False

    )
