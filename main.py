from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Request, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List

# ─── Internal Imports ─────────────────────────────────────────
from database import (
    get_db, create_tables, UserDB, ConstituencyDB,
    ScheduleDB, SpeechDB, DocumentDB, MeetingDB
)
from auth import (
    authenticate_user, create_access_token, get_current_user,
    require_admin, require_leader_or_admin,
    hash_password, create_default_admin
)
from audit import log_action, AuditAction, get_audit_logs
from kill_switch import (
    activate_kill_switch, deactivate_kill_switch,
    is_kill_switch_active, get_kill_switch_info
)
from usb_guard import (
    is_authorized_usb_present,
    get_connected_usb_serials
)
from document_processor import process_document_upload, summarize_text
from meeting_processor import create_meeting, get_meeting_insights
from speech_generator import generate_speech, generate_official_response, improve_speech
from translation_service import translate_text, detect_language, get_supported_languages
from constituency_tracker import (
    add_constituency_issue, update_constituency_issue,
    get_constituency_insights, get_critical_issues,
    generate_status_report
)
from scheduler import (
    create_schedule_item, get_upcoming_schedules,
    get_todays_schedule, generate_daily_briefing,
    check_schedule_conflicts
)
from vector_store import search_vectordb
from models import (
    LoginRequest, TokenResponse, CreateUserRequest, UserResponse,
    MeetingCreateRequest, SpeechRequest, ScheduleCreateRequest,
    ConstituencyCreateRequest, ConstituencyUpdateRequest,
    QueryRequest, QueryResponse, TranslationRequest, KillSwitchRequest
)
from config import ACCESS_TOKEN_EXPIRE_MINUTES, OLLAMA_LLM_MODEL
import ollama


# ─── App Initialization ───────────────────────────────────────
app = FastAPI(
    title="Saransh Setu",
    description="AI Co-Pilot for Public Leaders and Administrators",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


# ─── CORS Middleware ──────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
  


# ─── Kill Switch Middleware ────────────────────────────────────
@app.middleware("http")
async def kill_switch_middleware(request: Request, call_next):
    """Block ALL requests if kill switch is active."""
    safe_paths = [
        "/health",
        "/kill-switch/status",
        "/kill-switch/deactivate"
    ]
    if is_kill_switch_active() and request.url.path not in safe_paths:
        return JSONResponse(
            status_code=503,
            content={
                "error": "SYSTEM LOCKED",
                "message": "Kill switch is active. System is locked.",
                "info": get_kill_switch_info()
            }
        )
    return await call_next(request)


# ─── Startup Event ────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    print("\n========================================")
    print("       SARANSH SETU - Starting Up       ")
    print("   AI Co-Pilot for Public Leaders       ")
    print("========================================")
    create_tables()
    from database import SessionLocal
    db = SessionLocal()
    create_default_admin(db)
    db.close()
    if is_kill_switch_active():
        print("[WARNING] Kill switch is ACTIVE. System is locked.")
    else:
        print("[OK] System is operational.")
    print("========================================\n")


# ══════════════════════════════════════════════════════════════
# HEALTH AND STATUS
# ══════════════════════════════════════════════════════════════

@app.get("/health")
def health_check():
    return {
        "status": "running",
        "app": "Saransh Setu",
        "version": "1.0.0",
        "kill_switch_active": is_kill_switch_active(),
        "usb_present": is_authorized_usb_present(),
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/system/status")
def system_status(
    current_user: UserDB = Depends(require_admin)
):
    return {
        "kill_switch": get_kill_switch_info(),
        "usb_status": {
            "authorized_usb_present": is_authorized_usb_present(),
            "connected_drives": get_connected_usb_serials()
        },
        "ollama_model": OLLAMA_LLM_MODEL
    }


# ══════════════════════════════════════════════════════════════
# AUTH ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/auth/login", response_model=TokenResponse)
def login(
    request: Request,
    body: LoginRequest,
    db: Session = Depends(get_db)
):
    ip = request.client.host if request.client else "unknown"
    user = authenticate_user(body.username, body.password, db, ip)
    token = create_access_token({
        "sub": user.username,
        "role": user.role
    })
    return TokenResponse(
        access_token=token,
        user_role=user.role,
        full_name=user.full_name,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@app.post("/auth/logout")
def logout(
    request: Request,
    current_user: UserDB = Depends(get_current_user)
):
    log_action(
        action=AuditAction.LOGOUT,
        username=current_user.username,
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None
    )
    return {"message": "Logged out successfully"}


@app.get("/auth/me", response_model=UserResponse)
def get_me(current_user: UserDB = Depends(get_current_user)):
    return current_user


# ══════════════════════════════════════════════════════════════
# USER MANAGEMENT (Admin only)
# ══════════════════════════════════════════════════════════════

@app.post("/users/create", response_model=UserResponse)
def create_user(
    body: CreateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin)
):
    existing = db.query(UserDB).filter(
        UserDB.username == body.username
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )
    new_user = UserDB(
        username=body.username,
        full_name=body.full_name,
        role=body.role,
        hashed_password=hash_password(body.password),
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    log_action(
        action=AuditAction.USER_CREATE,
        username=current_user.username,
        user_id=current_user.id,
        resource=body.username,
        ip_address=request.client.host if request.client else None,
        details=f"Created user: {body.username} role: {body.role}"
    )
    return new_user


@app.get("/users", response_model=List[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin)
):
    return db.query(UserDB).all()


@app.put("/users/{user_id}/deactivate")
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin)
):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    db.commit()
    log_action(
        action=AuditAction.USER_DEACTIVATE,
        username=current_user.username,
        resource=user.username
    )
    return {"message": f"User {user.username} deactivated"}


# ══════════════════════════════════════════════════════════════
# DOCUMENT ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/documents/upload")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    language: str = Form("english"),
    tags: str = Form(""),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    doc = await process_document_upload(
        file, db, current_user.id, language, tags
    )
    log_action(
        action=AuditAction.DOCUMENT_UPLOAD,
        username=current_user.username,
        user_id=current_user.id,
        resource=file.filename,
        ip_address=request.client.host if request.client else None
    )
    return {
        "message": "Document uploaded and summarized",
        "document_id": doc.id,
        "summary": doc.summary
    }


@app.get("/documents")
def list_documents(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return db.query(DocumentDB).filter(
        DocumentDB.is_deleted == False
    ).all()


@app.get("/documents/{doc_id}/summary")
def get_document_summary(
    doc_id: int,
    language: str = Query("english"),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    doc = db.query(DocumentDB).filter(
        DocumentDB.id == doc_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    log_action(
        action=AuditAction.DOCUMENT_SUMMARY,
        username=current_user.username,
        resource=str(doc_id)
    )
    return {
        "document_id": doc_id,
        "filename": doc.original_name,
        "summary": doc.summary
    }


@app.delete("/documents/{doc_id}")
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_leader_or_admin)
):
    doc = db.query(DocumentDB).filter(
        DocumentDB.id == doc_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.is_deleted = True
    db.commit()
    log_action(
        action=AuditAction.DOCUMENT_DELETE,
        username=current_user.username,
        resource=str(doc_id)
    )
    return {"message": "Document deleted"}


# ══════════════════════════════════════════════════════════════
# MEETING ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/meetings/create")
def create_meeting_route(
    body: MeetingCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    meeting = create_meeting(
        title=body.title,
        date=body.date,
        transcript=body.transcript,
        participants=body.participants,
        language=body.language,
        db=db,
        user_id=current_user.id
    )
    log_action(
        action=AuditAction.MEETING_CREATE,
        username=current_user.username,
        resource=body.title,
        ip_address=request.client.host if request.client else None
    )
    return {
        "message": "Meeting created and summarized",
        "meeting_id": meeting.id,
        "summary": meeting.summary,
        "action_items": meeting.action_items
    }


@app.get("/meetings")
def list_meetings(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return db.query(MeetingDB).order_by(
        MeetingDB.date.desc()
    ).all()


@app.get("/meetings/{meeting_id}")
def get_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    meeting = db.query(MeetingDB).filter(
        MeetingDB.id == meeting_id
    ).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@app.get("/meetings/insights/all")
def meeting_insights(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    meetings = db.query(MeetingDB).order_by(
        MeetingDB.date.desc()
    ).limit(10).all()
    insights = get_meeting_insights(meetings)
    return {"insights": insights}


# ══════════════════════════════════════════════════════════════
# SPEECH ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/speeches/generate")
def generate_speech_route(
    body: SpeechRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    speech = generate_speech(
        title=body.title,
        occasion=body.occasion,
        context=body.context,
        tone=body.tone,
        language=body.language,
        duration_minutes=body.duration_minutes,
        key_points=body.key_points or [],
        db=db,
        user_id=current_user.id
    )
    log_action(
        action=AuditAction.SPEECH_GENERATE,
        username=current_user.username,
        resource=body.title
    )
    return {
        "message": "Speech generated successfully",
        "speech_id": speech.id,
        "content": speech.content
    }


@app.get("/speeches")
def list_speeches(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return db.query(SpeechDB).filter(
        SpeechDB.created_by == current_user.id
    ).all()


@app.get("/speeches/{speech_id}")
def get_speech(
    speech_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    speech = db.query(SpeechDB).filter(
        SpeechDB.id == speech_id
    ).first()
    if not speech:
        raise HTTPException(status_code=404, detail="Speech not found")
    return speech


# ══════════════════════════════════════════════════════════════
# SCHEDULE ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/schedule/create")
def create_schedule(
    body: ScheduleCreateRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    item = create_schedule_item(
        title=body.title,
        description=body.description,
        start_time=body.start_time,
        end_time=body.end_time,
        location=body.location,
        priority=body.priority,
        db=db,
        user_id=current_user.id
    )
    log_action(
        action=AuditAction.SCHEDULE_CREATE,
        username=current_user.username,
        resource=body.title
    )
    return {
        "message": "Schedule created successfully",
        "schedule_id": item.id
    }


@app.get("/schedule/today")
def today_schedule(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return get_todays_schedule(db, current_user.id)


@app.get("/schedule/upcoming")
def upcoming_schedule(
    days: int = Query(7),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return get_upcoming_schedules(db, current_user.id, days)


@app.get("/schedule/briefing")
def daily_briefing(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    briefing = generate_daily_briefing(db, current_user.id)
    return {"briefing": briefing}


@app.delete("/schedule/{item_id}")
def cancel_schedule(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    item = db.query(ScheduleDB).filter(
        ScheduleDB.id == item_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Schedule not found")
    item.is_cancelled = True
    db.commit()
    log_action(
        action=AuditAction.SCHEDULE_DELETE,
        username=current_user.username,
        resource=str(item_id)
    )
    return {"message": "Schedule cancelled"}


# ══════════════════════════════════════════════════════════════
# CONSTITUENCY ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/constituency/add")
def add_issue(
    body: ConstituencyCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    item = add_constituency_issue(
        category=body.category,
        title=body.title,
        description=body.description,
        location=body.location,
        priority=body.priority,
        reported_by=body.reported_by,
        db=db,
        user_id=current_user.id
    )
    log_action(
        action=AuditAction.CONSTITUENCY_ADD,
        username=current_user.username,
        resource=body.title
    )
    return {
        "message": "Issue added successfully",
        "issue_id": item.id
    }


@app.put("/constituency/{item_id}/update")
def update_issue(
    item_id: int,
    body: ConstituencyUpdateRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    item = update_constituency_issue(
        item_id=item_id,
        db=db,
        status=body.status,
        assigned_to=body.assigned_to,
        priority=body.priority,
        description=body.description
    )
    if not item:
        raise HTTPException(status_code=404, detail="Issue not found")
    log_action(
        action=AuditAction.CONSTITUENCY_UPDATE,
        username=current_user.username,
        resource=str(item_id)
    )
    return {"message": "Issue updated", "item_id": item_id}


@app.get("/constituency/list")
def list_issues(
    status: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    query = db.query(ConstituencyDB)
    if status:
        query = query.filter(ConstituencyDB.status == status)
    if category:
        query = query.filter(ConstituencyDB.category == category)
    return query.order_by(ConstituencyDB.created_at.desc()).all()


@app.get("/constituency/insights")
def constituency_insights(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    insights = get_constituency_insights(db)
    return {"insights": insights}


@app.get("/constituency/critical")
def critical_issues(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    return get_critical_issues(db)


@app.get("/constituency/report")
def status_report(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    report = generate_status_report(db)
    return {"report": report}


# ══════════════════════════════════════════════════════════════
# AI QUERY ROUTE
# ══════════════════════════════════════════════════════════════

@app.post("/query", response_model=QueryResponse)
def ask_question(
    body: QueryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    # Search vector DB for relevant context
    results = search_vectordb(
        body.question,
        context_type=body.context_type,
        n_results=5
    )
    context_text = "\n\n".join([
        f"[{r['source'].upper()}]: {r['content']}"
        for r in results
    ])
    sources = list(set([r["source"] for r in results]))

    lang_hint = (
        f"Respond in {body.language} language."
        if body.language != "english" else ""
    )

    prompt = f"""You are a highly intelligent AI assistant for Saransh Setu,
an AI system for senior Indian government officials.

Answer the following question based on the provided context.
If context does not have enough information say so clearly.

{lang_hint}

CONTEXT FROM KNOWLEDGE BASE:
{context_text or "No relevant context found in knowledge base."}

QUESTION: {body.question}

ANSWER:"""

    try:
        response = ollama.chat(
            model=OLLAMA_LLM_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        answer = response["message"]["content"].strip()
    except Exception as e:
        answer = f"Query failed: {e}"

    log_action(
        action=AuditAction.QUERY_ASKED,
        username=current_user.username,
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        details=f"Query: {body.question[:100]}"
    )

    return QueryResponse(
        answer=answer,
        sources=sources,
        language=body.language
    )


# ══════════════════════════════════════════════════════════════
# TRANSLATION ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/translate")
def translate(
    body: TranslationRequest,
    current_user: UserDB = Depends(get_current_user)
):
    result = translate_text(
        body.text,
        body.source_language,
        body.target_language
    )
    log_action(
        action=AuditAction.TRANSLATE,
        username=current_user.username,
        details=f"{body.source_language} to {body.target_language}"
    )
    return {
        "original_text": body.text,
        "translated_text": result,
        "source_language": body.source_language,
        "target_language": body.target_language
    }


@app.get("/translate/languages")
def supported_languages(
    current_user: UserDB = Depends(get_current_user)
):
    return get_supported_languages()


@app.post("/translate/detect")
def detect_lang(
    body: dict,
    current_user: UserDB = Depends(get_current_user)
):
    text = body.get("text", "")
    detected = detect_language(text)
    return {"detected_language": detected}


# ══════════════════════════════════════════════════════════════
# AUDIT LOG ROUTES (Admin only)
# ══════════════════════════════════════════════════════════════

@app.get("/audit/logs")
def fetch_audit_logs(
    skip: int = 0,
    limit: int = 100,
    username: Optional[str] = None,
    action: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin)
):
    logs = get_audit_logs(
        db,
        skip=skip,
        limit=limit,
        username=username,
        action=action
    )
    return logs


# ══════════════════════════════════════════════════════════════
# KILL SWITCH ROUTES
# ══════════════════════════════════════════════════════════════

@app.post("/kill-switch/activate")
def activate_ks(
    body: KillSwitchRequest,
    request: Request,
    current_user: UserDB = Depends(require_admin)
):
    if not body.confirm:
        raise HTTPException(
            status_code=400,
            detail="Must set confirm=true to activate kill switch"
        )
    log_action(
        action=AuditAction.KILL_SWITCH,
        username=current_user.username,
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        details=f"Reason: {body.reason}"
    )
    activate_kill_switch(
        reason=body.reason,
        triggered_by=current_user.username
    )
    return {"message": "Kill switch activated. System shutting down."}


@app.post("/kill-switch/deactivate")
def deactivate_ks(
    current_user: UserDB = Depends(require_admin)
):
    result = deactivate_kill_switch(
        deactivated_by=current_user.username
    )
    return {
        "message": "Kill switch deactivated. Restart the server.",
        "success": result
    }


@app.get("/kill-switch/status")
def ks_status():
    return get_kill_switch_info()