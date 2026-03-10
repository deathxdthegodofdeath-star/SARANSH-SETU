import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from database import AuditLogDB, SessionLocal
from config import LOGS_DIR

# ─── File Logger for Audit ────────────────────────────────────
audit_file_logger = logging.getLogger("audit")
audit_file_logger.setLevel(logging.INFO)
fh = logging.FileHandler(LOGS_DIR / "audit.log")
fh.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
audit_file_logger.addHandler(fh)


# ─── Action Constants ─────────────────────────────────────────
class AuditAction:
    LOGIN_SUCCESS       = "LOGIN_SUCCESS"
    LOGIN_FAILED        = "LOGIN_FAILED"
    LOGOUT              = "LOGOUT"
    USB_MISSING         = "USB_KEY_MISSING"
    USB_DETECTED        = "USB_KEY_DETECTED"
    KILL_SWITCH         = "KILL_SWITCH_ACTIVATED"
    DOCUMENT_UPLOAD     = "DOCUMENT_UPLOAD"
    DOCUMENT_SUMMARY    = "DOCUMENT_SUMMARY"
    DOCUMENT_DELETE     = "DOCUMENT_DELETE"
    MEETING_CREATE      = "MEETING_CREATE"
    MEETING_SUMMARY     = "MEETING_SUMMARY"
    SPEECH_GENERATE     = "SPEECH_GENERATE"
    QUERY_ASKED         = "QUERY_ASKED"
    TRANSLATE           = "TRANSLATE"
    SCHEDULE_CREATE     = "SCHEDULE_CREATE"
    SCHEDULE_DELETE     = "SCHEDULE_DELETE"
    CONSTITUENCY_ADD    = "CONSTITUENCY_ADD"
    CONSTITUENCY_UPDATE = "CONSTITUENCY_UPDATE"
    USER_CREATE         = "USER_CREATE"
    USER_DEACTIVATE     = "USER_DEACTIVATE"
    UNAUTHORIZED_ACCESS = "UNAUTHORIZED_ACCESS"


def log_action(
    action: str,
    username: Optional[str] = None,
    user_id: Optional[int] = None,
    resource: Optional[str] = None,
    ip_address: Optional[str] = None,
    success: bool = True,
    details: Optional[str] = None,
    usb_serial: Optional[str] = None,
    db: Optional[Session] = None
):
    # ─── Log to File ──────────────────────────────────────────
    log_line = (
        f"ACTION={action} | "
        f"USER={username or 'anonymous'} | "
        f"RESOURCE={resource or '-'} | "
        f"IP={ip_address or '-'} | "
        f"SUCCESS={success} | "
        f"USB={usb_serial or '-'} | "
        f"DETAILS={details or '-'}"
    )
    if success:
        audit_file_logger.info(log_line)
    else:
        audit_file_logger.warning(log_line)

    # ─── Log to Database ──────────────────────────────────────
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    try:
        entry = AuditLogDB(
            timestamp=datetime.utcnow(),
            user_id=user_id,
            username=username,
            action=action,
            resource=resource,
            ip_address=ip_address,
            success=success,
            details=details,
            usb_serial=usb_serial
        )
        db.add(entry)
        db.commit()
    except Exception as e:
        audit_file_logger.error(f"Failed to write audit to DB: {e}")
    finally:
        if close_db:
            db.close()


def get_audit_logs(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    username: Optional[str] = None,
    action: Optional[str] = None
):
    query = db.query(AuditLogDB)
    if username:
        query = query.filter(AuditLogDB.username == username)
    if action:
        query = query.filter(AuditLogDB.action == action)
    return (
        query
        .order_by(AuditLogDB.timestamp.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
