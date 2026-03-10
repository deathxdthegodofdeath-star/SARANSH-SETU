import ollama
from sqlalchemy.orm import Session
from database import MeetingDB
from vector_store import add_meeting_to_vectordb
from config import OLLAMA_LLM_MODEL


# ─── Summarize Meeting Transcript ────────────────────────────
def summarize_meeting(
    transcript: str,
    language: str = "english"
):
    """
    Analyzes meeting transcript and returns:
    - summary
    - action items
    """
    lang_hint = (
        f"Respond in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are an expert meeting analyst for Saransh Setu,
an AI assistant for senior Indian government officials.

Analyze this meeting transcript and provide:
1. A concise SUMMARY of what was discussed
2. Clear ACTION ITEMS with who is responsible

{lang_hint}

TRANSCRIPT:
{transcript[:7000]}

Respond in exactly this format:

SUMMARY:
[Write 2 to 3 paragraphs summarizing the meeting]

ACTION ITEMS:
[Write bullet points like: - Person/Department: Task to be done by Date]"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        content = response["message"]["content"].strip()

        # ─── Parse Summary and Action Items ───────────────────
        if "ACTION ITEMS:" in content:
            parts = content.split("ACTION ITEMS:")
            summary = parts[0].replace("SUMMARY:", "").strip()
            action_items = parts[1].strip()
        else:
            summary = content
            action_items = "No specific action items identified."

        return summary, action_items

    except Exception as e:
        error_msg = f"Meeting summarization failed: {e}"
        return error_msg, "Could not extract action items."


# ─── Create Meeting Full Pipeline ────────────────────────────
def create_meeting(
    title: str,
    date,
    transcript: str,
    participants: str,
    language: str,
    db: Session,
    user_id: int
) -> MeetingDB:
    """
    Full pipeline:
    1. Summarize transcript using Ollama
    2. Extract action items
    3. Save to database
    4. Add to vector DB for semantic search
    """
    # Step 1 and 2: Summarize and extract action items
    summary, action_items = summarize_meeting(transcript, language)

    # Step 3: Save to database
    meeting = MeetingDB(
        title=title,
        date=date,
        transcript=transcript,
        summary=summary,
        action_items=action_items,
        participants=participants,
        created_by=user_id
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    # Step 4: Add to vector DB
    searchable_text = f"{title}\n{transcript}"
    add_meeting_to_vectordb(
        meeting_id=meeting.id,
        text=searchable_text,
        metadata={
            "title": title,
            "language": language
        }
    )

    return meeting


# ─── Get Meeting Insights ─────────────────────────────────────
def get_meeting_insights(
    meetings: list,
    language: str = "english"
) -> str:
    """
    Generate insights from multiple meetings.
    Useful for finding patterns and recurring issues.
    """
    if not meetings:
        return "No meetings found to analyze."

    lang_hint = (
        f"Respond in {language} language."
        if language != "english" else ""
    )

    # Build summary of all meetings
    meetings_text = ""
    for m in meetings[:10]:  # Limit to last 10 meetings
        meetings_text += f"\nMeeting: {m.title}\n"
        meetings_text += f"Date: {m.date}\n"
        meetings_text += f"Summary: {m.summary or 'No summary'}\n"
        meetings_text += f"Action Items: {m.action_items or 'None'}\n"
        meetings_text += "---\n"

    prompt = f"""You are an analyst for Saransh Setu,
an AI assistant for senior Indian government officials.

Based on these recent meetings, provide:
1. Recurring themes or issues
2. Pending action items that need attention
3. Overall progress assessment
4. Recommendations for the leader

{lang_hint}

MEETINGS DATA:
{meetings_text}

INSIGHTS:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Could not generate insights: {e}"