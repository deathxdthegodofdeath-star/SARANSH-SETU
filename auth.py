from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from database import get_db, UserDB
from usb_guard import is_authorized_usb_present, get_current_usb_serial
from audit import log_action, AuditAction
from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, USB_CHECK_ENABLED

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer()


# ─── Password Utilities ───────────────────────────────────────
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ─── JWT Token Utilities ──────────────────────────────────────
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


# ─── Login Function ───────────────────────────────────────────
def authenticate_user(
    username: str,
    password: str,
    db: Session,
    ip: str = None
) -> UserDB:
    """
    Full authentication flow:
    1. Check USB key is present
    2. Verify username exists
    3. Verify password
    4. Log the attempt
    """
    usb_serial = get_current_usb_serial()

    # ─── Step 1: USB Check ────────────────────────────────────
    if USB_CHECK_ENABLED and not is_authorized_usb_present():
        log_action(
            action=AuditAction.USB_MISSING,
            username=username,
            ip_address=ip,
            success=False,
            details="Login attempted without authorized USB key"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorized USB key not detected. Please insert your security key."
        )

    # ─── Step 2: Find User ────────────────────────────────────
    user = db.query(UserDB).filter(UserDB.username == username).first()
    if not user or not user.is_active:
        log_action(
            action=AuditAction.LOGIN_FAILED,
            username=username,
            ip_address=ip,
            success=False,
            details="User not found or inactive",
            usb_serial=usb_serial
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    # ─── Step 3: Verify Password ──────────────────────────────
    if not verify_password(password, user.hashed_password):
        log_action(
            action=AuditAction.LOGIN_FAILED,
            username=username,
            user_id=user.id,
            ip_address=ip,
            success=False,
            details="Wrong password",
            usb_serial=usb_serial
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    # ─── Step 4: Update Last Login ────────────────────────────
    user.last_login = datetime.utcnow()
    db.commit()

    log_action(
        action=AuditAction.LOGIN_SUCCESS,
        username=username,
        user_id=user.id,
        ip_address=ip,
        success=True,
        details="Login successful",
        usb_serial=usb_serial
    )

    return user


# ─── Get Current User from Token ─────────────────────────────
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> UserDB:
    token = credentials.credentials
    payload = decode_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    username = payload.get("sub")
    user = db.query(UserDB).filter(UserDB.username == username).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated"
        )

    # ─── Re-check USB on Every Request ───────────────────────
    if USB_CHECK_ENABLED and not is_authorized_usb_present():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="USB security key removed. Session terminated."
        )

    return user


# ─── Role Check Helpers ───────────────────────────────────────
def require_admin(
    current_user: UserDB = Depends(get_current_user)
) -> UserDB:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


def require_leader_or_admin(
    current_user: UserDB = Depends(get_current_user)
) -> UserDB:
    if current_user.role not in ["admin", "leader"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Leader or Admin access required"
        )
    return current_user


# ─── Create Default Admin on First Run ───────────────────────
def create_default_admin(db: Session):
    """Creates default admin if no users exist."""
    existing = db.query(UserDB).first()
    if not existing:
        admin = UserDB(
            username="admin",
            full_name="System Administrator",
            role="admin",
            hashed_password=hash_password("Admin@SaranshSetu123"),
            is_active=True
        )
        db.add(admin)
        db.commit()
        print("\n========================================")
        print("        DEFAULT ADMIN CREATED           ")
        print("  Username : admin")
        print("  Password : Admin@SaranshSetu123")
        print("  CHANGE THIS PASSWORD IMMEDIATELY!")
        print("========================================\n")
