import os
import signal
import logging
from datetime import datetime
from config import KILL_SWITCH_FILE, KILL_SWITCH_ENABLED, LOGS_DIR

# ─── Kill Switch Logger ───────────────────────────────────────
ks_logger = logging.getLogger("kill_switch")
ks_logger.setLevel(logging.WARNING)
fh = logging.FileHandler(LOGS_DIR / "kill_switch.log")
fh.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
ks_logger.addHandler(fh)


def activate_kill_switch(reason: str = "Manual activation", triggered_by: str = "system"):
    """
    ACTIVATES kill switch:
    1. Creates KILL_SWITCH_ACTIVE file
    2. Logs the event
    3. Terminates the server process
    """
    print(f"\n[KILL SWITCH] ACTIVATED by {triggered_by}")
    print(f"[KILL SWITCH] Reason: {reason}")
    ks_logger.critical(f"KILL SWITCH ACTIVATED | By: {triggered_by} | Reason: {reason}")

    # Write kill switch file with metadata
    try:
        with open(KILL_SWITCH_FILE, "w") as f:
            f.write(f"KILL SWITCH ACTIVATED\n")
            f.write(f"Time: {datetime.utcnow().isoformat()}\n")
            f.write(f"Triggered By: {triggered_by}\n")
            f.write(f"Reason: {reason}\n")
    except Exception as e:
        ks_logger.error(f"Could not write kill switch file: {e}")

    # Terminate the server process
    print("[KILL SWITCH] Shutting down Saransh Setu server NOW...")
    os.kill(os.getpid(), signal.SIGTERM)


def deactivate_kill_switch(deactivated_by: str = "admin"):
    """
    Removes the kill switch file so server can restart.
    Only an admin physically present can do this.
    """
    if KILL_SWITCH_FILE.exists():
        KILL_SWITCH_FILE.unlink()
        ks_logger.info(f"Kill switch DEACTIVATED by: {deactivated_by}")
        print(f"[KILL SWITCH] Deactivated by {deactivated_by}")
        print("[KILL SWITCH] You can now restart the server.")
        return True
    else:
        print("[KILL SWITCH] No active kill switch found.")
        return False


def is_kill_switch_active() -> bool:
    """Check if kill switch file exists."""
    if not KILL_SWITCH_ENABLED:
        return False
    return KILL_SWITCH_FILE.exists()


def get_kill_switch_info() -> dict:
    """Read kill switch file metadata."""
    if not KILL_SWITCH_FILE.exists():
        return {"active": False}
    try:
        content = KILL_SWITCH_FILE.read_text()
        return {"active": True, "details": content}
    except:
        return {"active": True, "details": "Unknown"}


if __name__ == "__main__":
    print("Kill Switch Status:", is_kill_switch_active())
