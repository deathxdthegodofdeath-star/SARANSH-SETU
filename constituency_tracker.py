from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from database import ConstituencyDB
from vector_store import add_constituency_to_vectordb
import ollama
from config import OLLAMA_LLM_MODEL


# ─── Add New Issue ────────────────────────────────────────────
def add_constituency_issue(
    category: str,
    title: str,
    description: str,
    location: str,
    priority: str,
    reported_by: str,
    db: Session,
    user_id: int
) -> ConstituencyDB:
    """
    Add a new constituency issue to database.
    category: water, roads, health, education, electricity, etc.
    priority: low, medium, high, critical
    """
    item = ConstituencyDB(
        category=category,
        title=title,
        description=description,
        location=location,
        priority=priority,
        reported_by=reported_by
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    # Add to vector DB for AI search
    searchable = f"{category} {title} {description} {location}"
    add_constituency_to_vectordb(
        item_id=item.id,
        text=searchable,
        metadata={
            "category": category,
            "status": "open",
            "location": location or "",
            "priority": priority
        }
    )

    return item


# ─── Update Issue ─────────────────────────────────────────────
def update_constituency_issue(
    item_id: int,
    db: Session,
    status: Optional[str] = None,
    assigned_to: Optional[str] = None,
    priority: Optional[str] = None,
    description: Optional[str] = None
) -> Optional[ConstituencyDB]:
    """
    Update an existing constituency issue.
    status: open, in_progress, resolved
    """
    item = db.query(ConstituencyDB).filter(
        ConstituencyDB.id == item_id
    ).first()

    if not item:
        return None

    if status:
        item.status = status
        if status == "resolved":
            item.resolved_at = datetime.utcnow()

    if assigned_to:
        item.assigned_to = assigned_to

    if priority:
        item.priority = priority

    if description:
        item.description = description

    item.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(item)

    return item


# ─── Get Issues by Category ───────────────────────────────────
def get_issues_by_category(
    db: Session,
    category: str
) -> List[ConstituencyDB]:
    return (
        db.query(ConstituencyDB)
        .filter(ConstituencyDB.category == category)
        .order_by(ConstituencyDB.created_at.desc())
        .all()
    )


# ─── Get Issues by Status ─────────────────────────────────────
def get_issues_by_status(
    db: Session,
    status: str
) -> List[ConstituencyDB]:
    return (
        db.query(ConstituencyDB)
        .filter(ConstituencyDB.status == status)
        .order_by(ConstituencyDB.created_at.desc())
        .all()
    )


# ─── Get Critical Issues ──────────────────────────────────────
def get_critical_issues(db: Session) -> List[ConstituencyDB]:
    return (
        db.query(ConstituencyDB)
        .filter(
            ConstituencyDB.priority == "critical",
            ConstituencyDB.status != "resolved"
        )
        .order_by(ConstituencyDB.created_at.desc())
        .all()
    )


# ─── Generate AI Insights ─────────────────────────────────────
def get_constituency_insights(
    db: Session,
    language: str = "english"
) -> str:
    """
    Use Ollama LLM to generate insights from constituency data.
    Helps leader understand what needs urgent attention.
    """
    items = db.query(ConstituencyDB).all()

    if not items:
        return "No constituency data available yet."

    # Build statistics
    categories = {}
    statuses = {"open": 0, "in_progress": 0, "resolved": 0}
    priorities = {"low": 0, "medium": 0, "high": 0, "critical": 0}

    summary_lines = []
    for item in items:
        categories[item.category] = categories.get(item.category, 0) + 1
        statuses[item.status] = statuses.get(item.status, 0) + 1
        priorities[item.priority] = priorities.get(item.priority, 0) + 1
        summary_lines.append(
            f"- [{item.priority.upper()}] "
            f"{item.category}: {item.title} "
            f"({item.status}) "
            f"@ {item.location or 'Unknown location'}"
        )

    data_text = "\n".join(summary_lines[:50])

    lang_hint = (
        f"Respond in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a constituency analytics expert for Saransh Setu,
an AI assistant for senior Indian government officials.

Based on the following constituency data provide:
1. Top 3 most critical problem areas needing immediate attention
2. Overall health status of the constituency
3. Specific recommended actions for the leader
4. Any patterns or trends you notice
5. Estimated resolution priorities

{lang_hint}

CONSTITUENCY STATISTICS:
Total Issues: {len(items)}
By Status: Open={statuses['open']}, In Progress={statuses['in_progress']}, Resolved={statuses['resolved']}
By Priority: Critical={priorities['critical']}, High={priorities['high']}, Medium={priorities['medium']}, Low={priorities['low']}
By Category: {categories}

DETAILED ISSUES:
{data_text}

INSIGHTS AND RECOMMENDATIONS:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Could not generate insights: {e}"


# ─── Generate Status Report ───────────────────────────────────
def generate_status_report(
    db: Session,
    language: str = "english"
) -> str:
    """
    Generate a formal status report of constituency issues.
    """
    items = db.query(ConstituencyDB).all()

    if not items:
        return "No data available for report."

    total = len(items)
    resolved = len([i for i in items if i.status == "resolved"])
    in_progress = len([i for i in items if i.status == "in_progress"])
    open_issues = len([i for i in items if i.status == "open"])
    critical = len([i for i in items if i.priority == "critical"])

    lang_hint = (
        f"Write the report in {language} language."
        if language != "english" else ""
    )

    prompt = f"""You are a report writer for Saransh Setu,
an AI assistant for senior Indian government officials.

Write a formal constituency status report based on this data:

Total Issues Tracked: {total}
Resolved: {resolved}
In Progress: {in_progress}
Open: {open_issues}
Critical Issues: {critical}
Resolution Rate: {round((resolved/total)*100, 1)}%

{lang_hint}

Write a professional formal report suitable for official records:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Could not generate report: {e}"