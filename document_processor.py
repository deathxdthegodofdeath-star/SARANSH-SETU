import os
import uuid
import aiofiles
from pathlib import Path
from typing import Optional
import PyPDF2
import docx
import ollama
from fastapi import UploadFile
from sqlalchemy.orm import Session
from database import DocumentDB
from vector_store import add_document_to_vectordb
from config import UPLOADS_DIR, OLLAMA_LLM_MODEL, MAX_UPLOAD_SIZE_MB


# ─── Extract Text from PDF ────────────────────────────────────
def extract_text_from_pdf(filepath: str) -> str:
    text = ""
    try:
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() or ""
    except Exception as e:
        print(f"[DocProcessor] PDF error: {e}")
    return text.strip()


# ─── Extract Text from DOCX ───────────────────────────────────
def extract_text_from_docx(filepath: str) -> str:
    try:
        doc = docx.Document(filepath)
        return "\n".join([para.text for para in doc.paragraphs]).strip()
    except Exception as e:
        print(f"[DocProcessor] DOCX error: {e}")
        return ""


# ─── Extract Text from TXT ────────────────────────────────────
def extract_text_from_txt(filepath: str) -> str:
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except Exception as e:
        print(f"[DocProcessor] TXT error: {e}")
        return ""


# ─── Route to Correct Extractor ───────────────────────────────
def extract_text(filepath: str, file_type: str) -> str:
    ft = file_type.lower()
    if ft == "pdf":
        return extract_text_from_pdf(filepath)
    elif ft in ["docx", "doc"]:
        return extract_text_from_docx(filepath)
    elif ft == "txt":
        return extract_text_from_txt(filepath)
    else:
        return extract_text_from_txt(filepath)


# ─── Save Uploaded File to Disk ───────────────────────────────
async def save_uploaded_file(file: UploadFile):
    """
    Saves uploaded file to disk.
    Returns: (saved_filename, filepath, file_type)
    """
    ext = Path(file.filename).suffix.lower().strip(".")
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    filepath = UPLOADS_DIR / unique_name

    content = await file.read()

    # Check file size
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_UPLOAD_SIZE_MB:
        raise ValueError(
            f"File too large: {size_mb:.1f}MB. "
            f"Max allowed: {MAX_UPLOAD_SIZE_MB}MB"
        )

    async with aiofiles.open(filepath, "wb") as f:
        await f.write(content)

    return unique_name, str(filepath), ext


# ─── Summarize Text using Ollama ──────────────────────────────
def summarize_text(
    text: str,
    length: str = "medium",
    language: str = "english"
) -> str:
    """
    Summarizes text using local Ollama LLM.
    length: short, medium, detailed
    """
    length_instructions = {
        "short":    "in 3 to 4 bullet points",
        "medium":   "in one clear paragraph",
        "detailed": "in 3 to 4 detailed paragraphs covering all key points"
    }
    length_hint = length_instructions.get(length, "in one clear paragraph")
    lang_hint = (
        f"Respond in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a professional document analyst for Saransh Setu,
an AI assistant for senior Indian government officials.

Summarize the following document {length_hint}.

Focus on:
- Key decisions or findings
- Important dates or deadlines
- Action items or recommendations
- Stakeholders mentioned

{lang_hint}

DOCUMENT:
{text[:6000]}

SUMMARY:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Summarization failed: {e}"


# ─── Full Upload and Process Pipeline ────────────────────────
async def process_document_upload(
    file: UploadFile,
    db: Session,
    user_id: int,
    language: str = "english",
    tags: str = ""
) -> DocumentDB:
    """
    Full pipeline:
    1. Save file to disk
    2. Extract text from file
    3. Summarize using Ollama
    4. Store metadata in database
    5. Add to vector DB for semantic search
    """
    # Step 1: Save file
    saved_name, filepath, file_type = await save_uploaded_file(file)

    # Step 2: Extract text
    raw_text = extract_text(filepath, file_type)

    # Step 3: Summarize
    if raw_text:
        summary = summarize_text(
            raw_text,
            length="medium",
            language=language
        )
    else:
        summary = "Could not extract text from this file."

    # Step 4: Save to database
    doc = DocumentDB(
        filename=saved_name,
        original_name=file.filename,
        file_type=file_type,
        uploaded_by=user_id,
        summary=summary,
        language=language,
        tags=tags
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Step 5: Add to vector DB
    if raw_text:
        add_document_to_vectordb(
            doc_id=doc.id,
            text=raw_text,
            metadata={
                "filename": file.filename,
                "language": language
            }
        )

    return doc

