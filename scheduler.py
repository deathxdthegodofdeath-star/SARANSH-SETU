from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session
from database import ScheduleDB
import ollama
from config import OLLAMA_LLM_MODEL


# ─── Create Schedule Item ─────────────────────────────────────
def create_schedule_item(
    title: str,
    description: str,
    start_time: datetime,
    end_time: Optional[datetime],
    location: str,
    priority: str,
    db: Session,
    user_id: int
) -> ScheduleDB:
    """
    Create a new schedule item.
    priority: low, medium, high, critical
    """
    item = ScheduleDB(
        title=title,
        description=description,
        start_time=start_time,
        end_time=end_time,
        location=location,
        priority=priority,
        created_by=user_id
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# ─── Get Today's Schedule ─────────────────────────────────────
def get_todays_schedule(
    db: Session,
    user_id: int
) -> List[ScheduleDB]:
    """Get all schedule items for today."""
    today = datetime.utcnow().date()
    tomorrow = today + timedelta(days=1)
    return (
        db.query(ScheduleDB)
        .filter(
            ScheduleDB.created_by == user_id,
            ScheduleDB.start_time >= datetime(
                today.year, today.month, today.day, 0, 0, 0
            ),
            ScheduleDB.start_time < datetime(
                tomorrow.year, tomorrow.month, tomorrow.day, 0, 0, 0
            ),
            ScheduleDB.is_cancelled == False
        )
        .order_by(ScheduleDB.start_time.asc())
        .all()
    )


# ─── Get Upcoming Schedule ────────────────────────────────────
def get_upcoming_schedules(
    db: Session,
    user_id: int,
    days: int = 7
) -> List[ScheduleDB]:
    """Get upcoming schedule items for next N days."""
    now = datetime.utcnow()
    future = now + timedelta(days=days)
    return (
        db.query(ScheduleDB)
        .filter(
            ScheduleDB.created_by == user_id,
            ScheduleDB.start_time >= now,
            ScheduleDB.start_time <= future,
            ScheduleDB.is_cancelled == False
        )
        .order_by(ScheduleDB.start_time.asc())
        .all()
    )


# ─── Get Schedule by Priority ─────────────────────────────────
def get_schedule_by_priority(
    db: Session,
    user_id: int,
    priority: str
) -> List[ScheduleDB]:
    """Get schedule items filtered by priority."""
    return (
        db.query(ScheduleDB)
        .filter(
            ScheduleDB.created_by == user_id,
            ScheduleDB.priority == priority,
            ScheduleDB.is_cancelled == False,
            ScheduleDB.start_time >= datetime.utcnow()
        )
        .order_by(ScheduleDB.start_time.asc())
        .all()
    )


# ─── Cancel Schedule Item ─────────────────────────────────────
def cancel_schedule_item(
    item_id: int,
    db: Session
) -> Optional[ScheduleDB]:
    """Cancel a schedule item."""
    item = db.query(ScheduleDB).filter(
        ScheduleDB.id == item_id
    ).first()
    if not item:
        return None
    item.is_cancelled = True
    db.commit()
    db.refresh(item)
    return item


# ─── Generate Daily Briefing ──────────────────────────────────
def generate_daily_briefing(
    db: Session,
    user_id: int,
    language: str = "english"
) -> str:
    """
    Generate an AI powered daily briefing.
    Includes today's schedule and upcoming events.
    """
    today_items = get_todays_schedule(db, user_id)
    upcoming = get_upcoming_schedules(db, user_id, days=3)

    if not today_items and not upcoming:
        return "No scheduled events found for today or the coming days."

    # Format today's schedule
    if today_items:
        today_text = "\n".join([
            f"- {i.start_time.strftime('%H:%M')} | "
            f"[{i.priority.upper()}] | "
            f"{i.title} | "
            f"@ {i.location or 'Location TBD'}"
            for i in today_items
        ])
    else:
        today_text = "No events scheduled for today"

    # Format upcoming schedule
    if upcoming:
        upcoming_text = "\n".join([
            f"- {i.start_time.strftime('%d %b %Y %H:%M')} | "
            f"{i.title} | "
            f"[{i.priority.upper()}]"
            for i in upcoming[:5]
        ])
    else:
        upcoming_text = "No upcoming events in next 3 days"

    lang_hint = (
        f"Write the briefing in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a personal assistant for Saransh Setu,
an AI system for senior Indian government officials.

Generate a professional morning briefing for the official.
Be concise, highlight critical events, and give time management tips.

{lang_hint}

TODAY'S DATE: {datetime.utcnow().strftime('%A, %d %B %Y')}

TODAY'S SCHEDULE:
{today_text}

UPCOMING EVENTS (Next 3 days):
{upcoming_text}

Generate a professional briefing that:
1. Greets the official
2. Highlights the most important events of today
3. Flags any critical priority items
4. Gives a quick preview of upcoming events
5. Ends with a motivational note

MORNING BRIEFING:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Could not generate briefing: {e}"


# ─── Check Schedule Conflicts ─────────────────────────────────
def check_schedule_conflicts(
    db: Session,
    user_id: int,
    start_time: datetime,
    end_time: Optional[datetime]
) -> List[ScheduleDB]:
    """
    Check if a new schedule item conflicts with existing ones.
    Returns list of conflicting items.
    """
    if not end_time:
        end_time = start_time + timedelta(hours=1)

    conflicts = (
        db.query(ScheduleDB)
        .filter(
            ScheduleDB.created_by == user_id,
            ScheduleDB.is_cancelled == False,
            ScheduleDB.start_time < end_time,
            ScheduleDB.end_time > start_time
        )
        .all()
    )
    return conflicts