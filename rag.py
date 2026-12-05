
import os
import re
import hashlib
import requests
import chromadb

from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

# ---------------- CONFIGURATION ----------------

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL", "http://localhost:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

CHROMA_PATH = "chroma_db"
COLLECTION_NAME = "yojana_documents"

CHUNK_SIZE = 950
CHUNK_OVERLAP = 140
RETRIEVAL_LIMIT = 6
FINAL_CONTEXT_LIMIT = 3

embedding_model = SentenceTransformer(EMBEDDING_MODEL)

chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)

collection = chroma_client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"}
)


# ---------------- TEXT PROCESSING ----------------

def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):

    text = re.sub(r"\s+", " ", str(text)).strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


def get_page_values(page_data, fallback_page):

    if isinstance(page_data, dict):

        page_text = (
            page_data.get("text")
            or page_data.get("content")
            or page_data.get("page_text")
            or ""
        )

        page_number = (
            page_data.get("page")
            or page_data.get("page_number")
            or fallback_page
        )

    else:
        page_text = str(page_data)
        page_number = fallback_page

    return str(page_text), str(page_number)


# ---------------- PDF INDEXING ----------------

def add_document_pages(pages, filename):

    documents = []
    metadatas = []
    ids = []

    for page_index, page_data in enumerate(pages, start=1):

        page_text, page_number = get_page_values(
            page_data, page_index
        )

        for chunk_index, chunk in enumerate(split_text(page_text)):

            unique_text = (
                f"{filename}|{page_number}|{chunk_index}|{chunk}"
            )

            chunk_id = hashlib.sha256(
                unique_text.encode("utf-8")
            ).hexdigest()

            documents.append(chunk)

            metadatas.append({
                "source": filename,
                "page": page_number,
                "chunk": chunk_index
            })

            ids.append(chunk_id)

    if not documents:
        raise ValueError("No readable text found in the PDF.")

    # Replace previous index for this same file.
    collection.delete(where={"source": filename})

    embeddings = embedding_model.encode(
        documents,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32
    ).tolist()

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )

    return {
        "filename": filename,
        "pages_processed": len(pages),
        "chunks_created": len(documents)
    }


# ---------------- QUESTION UNDERSTANDING ----------------

INTENTS = {
    "beneficiary": {
        "patterns": [
            "kiske liye", "kis ke liye", "kisko",
            "kise milega", "kaun benefit", "who benefits",
            "who will benefit", "beneficiary"
        ],
        "search": "target beneficiaries who will benefit"
    },

    "eligibility": {
        "patterns": [
            "eligible", "eligibility", "patra",
            "patrata", "kaun eligible", "who can apply"
        ],
        "search": "eligibility criteria eligible beneficiaries"
    },

    "benefits": {
        "patterns": [
            "benefit", "benefits", "amount",
            "kitna paisa", "kitni rashi", "financial assistance"
        ],
        "search": "scheme benefits financial assistance payment amount"
    },

    "exclusion": {
        "patterns": [
            "not eligible", "excluded", "apaatra",
            "kisko nahi milega", "who cannot"
        ],
        "search": "exclusion criteria excluded beneficiaries"
    },

    "documents": {
        "patterns": [
            "document", "documents", "dastavez", "paper"
        ],
        "search": "required documents identity proof"
    },

    "application": {
        "patterns": [
            "apply", "application", "registration",
            "aavedan", "how to apply"
        ],
        "search": "application registration procedure"
    },

    "objective": {
        "patterns": [
            "objective", "purpose", "what is it about",
            "kis bare mein", "yojana kya hai"
        ],
        "search": "scheme objective purpose overview"
    }
}


def detect_intent(question):

    q = question.lower().strip()

    for intent, details in INTENTS.items():

        if any(pattern in q for pattern in details["patterns"]):
            return intent

    return None


def build_search_queries(question):

    intent = detect_intent(question)

    queries = [question.strip()]

    if intent:
        queries.append(INTENTS[intent]["search"])

    return queries, intent


# ---------------- RETRIEVAL ----------------

def retrieve(question, top_k=RETRIEVAL_LIMIT):

    total = collection.count()

    if total == 0:
        return []

    queries, intent = build_search_queries(question)

    query_embeddings = embedding_model.encode(
        queries,
        normalize_embeddings=True,
        show_progress_bar=False
    ).tolist()

    results = collection.query(
        query_embeddings=query_embeddings,
        n_results=min(top_k, total),
        include=["documents", "metadatas", "distances"]
    )

    ranked = {}

    for query_index in range(len(queries)):

        docs = results["documents"][query_index]
        metas = results["metadatas"][query_index]
        distances = results["distances"][query_index]

        for rank, (doc, metadata, distance) in enumerate(
            zip(docs, metas, distances), start=1
        ):

            key = (
                metadata.get("source", "Unknown"),
                str(metadata.get("page", "Unknown")),
                metadata.get("chunk", rank)
            )

            if key not in ranked:

                ranked[key] = {
                    "text": doc,
                    "source": key[0],
                    "page": key[1],
                    "distance": float(distance),
                    "score": 0
                }

            ranked[key]["score"] += 1 / (60 + rank)

    ordered = sorted(
        ranked.values(),
        key=lambda item: item["score"],
        reverse=True
    )

    return ordered[:FINAL_CONTEXT_LIMIT]


# ---------------- EXTRACTIVE FALLBACK ----------------

def extractive_answer(chunks, intent):

    if not chunks:
        return (
            "The uploaded document does not contain enough "
            "retrieved information to answer this question."
        )

    sentences = []

    for chunk in chunks:

        parts = re.split(
            r"(?<=[.!?])\s+",
            chunk["text"]
        )

        for sentence in parts:

            sentence = sentence.strip()

            if len(sentence) < 35:
                continue

            sentences.append({
                "text": sentence,
                "page": chunk["page"]
            })

    if not sentences:
        return "I could not find a clear answer in the retrieved passages."

    keywords = {
        "beneficiary": [
            "beneficiar", "farmer", "landholding",
            "cultivable", "family", "income support"
        ],
        "eligibility": [
            "eligible", "eligibility", "landholding",
            "cultivable", "exclusion", "farmer"
        ],
        "benefits": [
            "financial", "assistance", "payment",
            "amount", "benefit", "transfer"
        ],
        "exclusion": [
            "exclusion", "excluded", "ineligible",
            "income tax", "not eligible"
        ],
        "documents": [
            "document", "aadhaar", "identity",
            "land record", "bank account"
        ],
        "application": [
            "application", "registration",
            "enrolment", "portal"
        ],
        "objective": [
            "objective", "purpose", "income support",
            "scheme"
        ]
    }

    terms = keywords.get(intent, [])

    scored = []

    for item in sentences:

        sentence_lower = item["text"].lower()

        score = sum(
            1 for word in terms
            if word in sentence_lower
        )

        if score:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)

    if not scored:
        return (
            "I found related passages, but they do not clearly "
            "answer the question. Please try a more specific question."
        )

    selected = []

    for score, item in scored[:2]:

        selected.append(
            f"{item['text']} (Page {item['page']})"
        )

    return "The document states:\n" + "\n".join(selected)


# ---------------- LANGUAGE ----------------

def get_language_instruction(language):

    language = str(language).lower().strip()

    if language in ["english", "en"]:
        return "Answer only in English."

    if language in ["hindi", "hi"]:
        return "Answer in simple Hindi."

    return """
Answer in the same language as the question.
For Roman Hindi questions, use simple Hinglish.
For English questions, use English.
"""


# ---------------- OLLAMA GENERATION ----------------

def generate_answer(
    question,
    retrieved_chunks,
    intent=None,
    response_language="same"
):

    if not retrieved_chunks:
        return extractive_answer([], intent)

    context = "\n\n".join(
        f"Source page {chunk['page']}:\n{chunk['text']}"
        for chunk in retrieved_chunks
    )

    prompt = f"""
You are YojanaSahayak AI.

Answer the user's question using ONLY the document text.

Rules:
- Give a direct answer in 2 to 4 short sentences.
- Do not copy the entire document passage.
- Do not repeat the question.
- Do not display raw retrieved text.
- Do not invent facts.
- Do not confuse administrative procedures with eligibility.
- Never change yearly payments into monthly payments.
- Mention page numbers for factual claims.
- If the document does not answer the question, say so.

Language:
{get_language_instruction(response_language)}

Question category: {intent or "general"}

Document:
{context}

User question:
{question}

Write only the final answer.
"""

    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "10m",
            "options": {
                "temperature": 0,
                "num_ctx": 3072,
                "num_predict": 160
            }
        },
        timeout=150
    )

    response.raise_for_status()

    answer = response.json().get("response", "").strip()

    # Reject empty or raw-passage-like model output.
    looks_like_raw_text = (
        not answer
        or len(answer) > 1800
        or "[Source page" in answer
        or answer.count("\\n") > 12
    )

    if looks_like_raw_text:
        return extractive_answer(retrieved_chunks, intent)

    return answer


# ---------------- MAIN CHAT FUNCTION ----------------

def answer_question(question, response_language="same"):

    if not question or not question.strip():

        return {
            "answer": "Please enter a question.",
            "citations": [],
            "retrieved_chunks": []
        }

    retrieved_chunks = retrieve(question)

    intent = detect_intent(question)

    try:

        answer = generate_answer(
            question,
            retrieved_chunks,
            intent,
            response_language
        )

    except requests.exceptions.ConnectionError:

        answer = (
            "Ollama is not running. Please start Ollama "
            "and try again."
        )

    except requests.exceptions.Timeout:

        answer = (
            "The model took too long to respond. "
            "Please try again."
        )

    except Exception as error:

        answer = f"Answer generation failed: {error}"

    citations = []
    seen = set()

    for chunk in retrieved_chunks:

        key = (chunk["source"], chunk["page"])

        if key not in seen:

            seen.add(key)

            citations.append({
                "source": chunk["source"],
                "page": chunk["page"]
            })

    return {
        "answer": answer,
        "citations": citations,
        "retrieved_chunks": retrieved_chunks
    }


# ---------------- INDEXED DOCUMENTS ----------------

def get_indexed_documents():

    if collection.count() == 0:
        return []

    result = collection.get(include=["metadatas"])

    filenames = set()

    for metadata in result.get("metadatas", []):

        if metadata and metadata.get("source"):
            filenames.add(metadata["source"])

    return sorted(filenames)

