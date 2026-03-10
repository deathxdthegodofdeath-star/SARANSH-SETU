from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# ─── AUTH MODELS ──────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str
    usb_serial: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_role: str
    full_name: str
    expires_in: int

class CreateUserRequest(BaseModel):
    username: str
    full_name: str
    password: str
    role: str = "staff"

class UserResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True

# ─── DOCUMENT MODELS ──────────────────────────────────────────
class DocumentSummaryRequest(BaseModel):
    document_id: int
    language: str = "english"
    summary_length: str = "medium"

class DocumentResponse(BaseModel):
    id: int
    filename: str
    original_name: str
    file_type: str
    uploaded_at: datetime
    summary: Optional[str] = None
    language: str
    tags: Optional[str] = None

    class Config:
        from_attributes = True

# ─── MEETING MODELS ───────────────────────────────────────────
class MeetingCreateRequest(BaseModel):
    title: str
    date: datetime
    transcript: str
    participants: Optional[str] = None
    language: str = "english"

class MeetingResponse(BaseModel):
    id: int
    title: str
    date: datetime
    summary: Optional[str] = None
    action_items: Optional[str] = None
    participants: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# ─── SPEECH MODELS ────────────────────────────────────────────
class SpeechRequest(BaseModel):
    title: str
    occasion: str
    context: str
    tone: str = "formal"
    language: str = "english"
    duration_minutes: int = 5
    key_points: Optional[List[str]] = []

class SpeechResponse(BaseModel):
    id: int
    title: str
    occasion: str
    language: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

# ─── SCHEDULE MODELS ──────────────────────────────────────────
class ScheduleCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: Optional[datetime] = None
    location: Optional[str] = None
    priority: str = "medium"

class ScheduleResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: Optional[datetime] = None
    location: Optional[str] = None
    priority: str
    is_cancelled: bool

    class Config:
        from_attributes = True

# ─── CONSTITUENCY MODELS ──────────────────────────────────────
class ConstituencyCreateRequest(BaseModel):
    category: str
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    priority: str = "medium"
    reported_by: Optional[str] = None

class ConstituencyUpdateRequest(BaseModel):
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = None
    description: Optional[str] = None

class ConstituencyResponse(BaseModel):
    id: int
    category: str
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    status: str
    priority: str
    reported_by: Optional[str] = None
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# ─── QUERY MODELS ─────────────────────────────────────────────
class QueryRequest(BaseModel):
    question: str
    language: str = "english"
    context_type: str = "all"

class QueryResponse(BaseModel):
    answer: str
    sources: List[str]
    language: str

# ─── TRANSLATION MODELS ───────────────────────────────────────
class TranslationRequest(BaseModel):
    text: str
    source_language: str = "english"
    target_language: str = "hindi"

class TranslationResponse(BaseModel):
    original_text: str
    translated_text: str
    source_language: str
    target_language: str

# ─── AUDIT LOG MODELS ─────────────────────────────────────────
class AuditLogResponse(BaseModel):
    id: int
    timestamp: datetime
    username: Optional[str] = None
    action: str
    resource: Optional[str] = None
    ip_address: Optional[str] = None
    success: bool
    details: Optional[str] = None

    class Config:
        from_attributes = True

# ─── KILL SWITCH MODELS ───────────────────────────────────────
class KillSwitchRequest(BaseModel):
    confirm: bool
    reason: str


