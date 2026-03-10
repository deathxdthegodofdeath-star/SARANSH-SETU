import ollama
from typing import List, Optional
from sqlalchemy.orm import Session
from database import SpeechDB
from config import OLLAMA_LLM_MODEL


# ─── Generate Speech ──────────────────────────────────────────
def generate_speech(
    title: str,
    occasion: str,
    context: str,
    tone: str,
    language: str,
    duration_minutes: int,
    key_points: List[str],
    db: Session,
    user_id: int
) -> SpeechDB:
    """
    Generates a full speech using local Ollama LLM.
    tone: formal, motivational, empathetic, informative
    language: english, hindi, tamil, telugu, etc.
    """
    # Estimate word count based on duration
    # Average speaking pace is 130 words per minute
    word_count = duration_minutes * 130

    # Format key points
    if key_points:
        key_points_text = "\n".join([f"- {p}" for p in key_points])
    else:
        key_points_text = "No specific key points provided"

    lang_hint = (
        f"Write the entire speech in {language} language."
        if language != "english" else
        "Write the speech in clear English."
    )

    prompt = f"""You are a professional speechwriter for Saransh Setu,
an AI assistant for senior Indian government officials and public leaders.

Write a complete {tone} speech for the following:

TITLE: {title}
OCCASION: {occasion}
BACKGROUND CONTEXT: {context}
DURATION: approximately {duration_minutes} minutes
TARGET WORD COUNT: approximately {word_count} words
TONE: {tone}

KEY POINTS TO COVER:
{key_points_text}

{lang_hint}

Speech Writing Guidelines:
- Start with a strong respectful greeting to the audience
- Open with an engaging statement or quote relevant to the occasion
- Build the speech around the key points naturally
- Use simple clear language that connects with common people
- Include relevant references to Indian culture or values where appropriate
- For motivational tone use inspiring examples from Indian history
- For formal tone maintain dignity and authority
- End with a powerful memorable closing statement
- Add a formal thank you and closing salutation

Write the complete speech now:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        content = response["message"]["content"].strip()
    except Exception as e:
        content = f"Speech generation failed: {e}"

    # ─── Save to Database ─────────────────────────────────────
    speech = SpeechDB(
        title=title,
        occasion=occasion,
        language=language,
        content=content,
        created_by=user_id
    )
    db.add(speech)
    db.commit()
    db.refresh(speech)

    return speech


# ─── Generate Official Response ───────────────────────────────
def generate_official_response(
    query: str,
    context: str,
    tone: str = "formal",
    language: str = "english"
) -> str:
    """
    Generates an official response letter or statement.
    Useful for responding to public queries or media.
    """
    lang_hint = (
        f"Write the response in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a professional writer for Saransh Setu,
an AI assistant for senior Indian government officials.

Write a formal official response for the following:

QUERY OR MATTER: {query}
BACKGROUND CONTEXT: {context}
TONE: {tone}

{lang_hint}

Guidelines:
- Use formal official language
- Be clear and factual
- Address the query directly
- Maintain dignity and authority
- Keep it concise and professional

OFFICIAL RESPONSE:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Response generation failed: {e}"


# ─── Improve Existing Speech ──────────────────────────────────
def improve_speech(
    original_speech: str,
    improvement_instructions: str,
    language: str = "english"
) -> str:
    """
    Improves an existing speech based on instructions.
    """
    lang_hint = (
        f"Respond in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a professional speechwriter for Saransh Setu.

Improve the following speech based on these instructions:

IMPROVEMENT INSTRUCTIONS:
{improvement_instructions}

{lang_hint}

ORIGINAL SPEECH:
{original_speech}

IMPROVED SPEECH:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Speech improvement failed: {e}"