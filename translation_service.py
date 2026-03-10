import ollama
from typing import Optional
from config import OLLAMA_LLM_MODEL, SUPPORTED_LANGUAGES


def translate_text(
    text: str,
    source_language: str,
    target_language: str
) -> str:
    """
    Translates text using local Ollama LLM.
    Works completely offline after model is downloaded.
    """
    # No translation needed if same language
    if source_language.lower() == target_language.lower():
        return text

    src = source_language.lower()
    tgt = target_language.lower()

    prompt = f"""You are a professional translator specializing in Indian languages.
You work for Saransh Setu, an AI assistant for Indian government officials.

Translate the following text from {src} to {tgt}.

Rules:
- Maintain formal and official tone
- Keep proper nouns, names, and places as they are
- Keep numbers as they are
- Only return the translated text, nothing else
- Do not add any explanation or notes

TEXT TO TRANSLATE:
{text}

TRANSLATION:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Translation failed: {e}"


def detect_language(text: str) -> str:
    """
    Detects language of given text using Ollama.
    Returns language name in lowercase like: english, hindi, tamil
    """
    prompt = f"""Detect the language of the following text.
Respond with ONLY the language name in lowercase.
Examples of valid responses: english, hindi, tamil, telugu, bengali, marathi, gujarati, kannada, malayalam, punjabi, odia

TEXT: {text[:300]}

LANGUAGE:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        detected = response["message"]["content"].strip().lower()
        if detected in SUPPORTED_LANGUAGES:
            return detected
        return "english"
    except:
        return "english"


def translate_to_english(text: str, source_language: str) -> str:
    """Helper to translate any language to English."""
    if source_language.lower() == "english":
        return text
    return translate_text(text, source_language, "english")


def translate_from_english(text: str, target_language: str) -> str:
    """Helper to translate English to any language."""
    if target_language.lower() == "english":
        return text
    return translate_text(text, "english", target_language)


def get_supported_languages() -> dict:
    """Returns all supported languages."""
    return SUPPORTED_LANGUAGES


if __name__ == "__main__":
    # Quick test
    print("Testing translation service...")
    result = translate_text(
        text="Hello, how are you?",
        source_language="english",
        target_language="hindi"
    )
    print(f"Translation result: {result}")
