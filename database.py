from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from config import DB_PATH

# ─── Database Engine ──────────────────────────────────────────
DATABASE_URL = f"sqlite:///{DB_PATH}"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ─── USER TABLE ───────────────────────────────────────────────
class UserDB(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default="staff")
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

# ─── AUDIT LOG TABLE ──────────────────────────────────────────
class AuditLogDB(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    user_id = Column(Integer, nullable=True)
    username = Column(String, nullable=True)
    action = Column(String, nullable=False)
    resource = Column(String, nullable=True)
    ip_address = Column(String, nullable=True)
    success = Column(Boolean, default=True)
    details = Column(Text, nullable=True)
    usb_serial = Column(String, nullable=True)

# ─── DOCUMENT TABLE ───────────────────────────────────────────
class DocumentDB(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    original_name = Column(String, nullable=False)
    file_type = Column(String)
    uploaded_by = Column(Integer)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    summary = Column(Text, nullable=True)
    language = Column(String, default="english")
    tags = Column(String, nullable=True)
    is_deleted = Column(Boolean, default=False)

# ─── MEETING TABLE ────────────────────────────────────────────
class MeetingDB(Base):
    __tablename__ = "meetings"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    date = Column(DateTime)
    transcript = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    action_items = Column(Text, nullable=True)
    participants = Column(String, nullable=True)
    created_by = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

# ─── SCHEDULE TABLE ───────────────────────────────────────────
class ScheduleDB(Base):
    __tablename__ = "schedules"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    location = Column(String, nullable=True)
    priority = Column(String, default="medium")
    created_by = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_cancelled = Column(Boolean, default=False)

# ─── CONSTITUENCY DATA TABLE ──────────────────────────────────
class ConstituencyDB(Base):
    __tablename__ = "constituency_data"
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    status = Column(String, default="open")
    priority = Column(String, default="medium")
    reported_by = Column(String, nullable=True)
    assigned_to = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)

# ─── SPEECH TABLE ─────────────────────────────────────────────
class SpeechDB(Base):
    __tablename__ = "speeches"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    occasion = Column(String, nullable=True)
    language = Column(String, default="english")
    content = Column(Text, nullable=False)
    created_by = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

# ─── SESSION TABLE ────────────────────────────────────────────
class SessionDB(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    token_hash = Column(String, nullable=False)
    usb_serial = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True)
    ip_address = Column(String, nullable=True)

# ─── Create All Tables ────────────────────────────────────────
def create_tables():
    Base.metadata.create_all(bind=engine)

# ─── Dependency for FastAPI ───────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

