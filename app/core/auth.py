import bcrypt
from datetime import timedelta
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.db.database import engine
from app.db.models import User, Role, AuditLog

ADMIN, OFFICER = "Administrator", "Investigating Officer"
_DUMMY = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt())

def audit(db, user_id, action, case_id=None):
    db.add(AuditLog(user_id=user_id, action=action, case_id=case_id))

def create_user(username: str, password: str, role: str) -> int:
    """Used only by the local setup script, not exposed in the UI."""
    username = username.strip().lower()
    if not username or len(username) > 60:
        raise ValueError("Username must be 1-60 characters.")
    if len(password) < 10 or len(password.encode()) > 72:
        raise ValueError("Password must be at least 10 characters and at most 72 bytes.")
    with Session(engine()) as db, db.begin():
        if db.scalar(select(User.id).where(User.username == username)):
            raise ValueError("Username already exists.")
        role_id = db.scalar(select(Role.id).where(Role.name == role))
        if role_id is None:
            raise ValueError("Unknown role.")
        user = User(username=username, role_id=role_id,
                    password_hash=bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode())
        db.add(user); db.flush()
        audit(db, user.id, "user_created")
        return user.id

def login(username: str, password: str):
    """Returns the user id, or None. Both outcomes are audited."""
    pw = password.encode()
    with Session(engine()) as db, db.begin():
        user = db.scalar(select(User).where(User.username == username.strip().lower())
                         .with_for_update())  # no parallel guessing
        if user and _failures(db, user.id) >= 5:
            audit(db, user.id, "login_blocked")
            return None
        stored = user.password_hash.encode() if user else _DUMMY
        ok = len(pw) <= 72 and bcrypt.checkpw(pw, stored) and user is not None
        audit(db, user.id if user else None, "login_ok" if ok else "login_failed")
        return user.id if ok else None

def _failures(db, uid):
    """Failed logins in the last 15 minutes since the last success."""
    last_ok = db.scalar(select(func.max(AuditLog.id)).where(AuditLog.user_id == uid, AuditLog.action == "login_ok"))
    return db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.user_id == uid, AuditLog.action == "login_failed", AuditLog.id > (last_ok or 0),
        AuditLog.created_at > func.now() - timedelta(minutes=15)))

def add_user(actor, username, password, role):
    with Session(engine()) as db:
        if role_of(db, actor) != ADMIN:
            raise PermissionError("Only an Administrator can add users.")
    uid = create_user(username, password, role)
    record(actor, "user_added")
    return uid

def change_password(uid, old, new):
    if len(new) < 10 or len(new.encode()) > 72:
        raise ValueError("New password must be at least 10 characters and at most 72 bytes.")
    with Session(engine()) as db, db.begin():
        user = db.get(User, uid)
        if user is None or len(old.encode()) > 72 or not bcrypt.checkpw(old.encode(), user.password_hash.encode()):
            raise ValueError("Current password is wrong.")
        user.password_hash = bcrypt.hashpw(new.encode(), bcrypt.gensalt()).decode()
        audit(db, uid, "password_changed")

def record(uid, action):
    with Session(engine()) as db, db.begin():
        audit(db, uid, action)

def role_of(db, user_id: int) -> str:
    role = db.scalar(select(Role.name).join(User, User.role_id == Role.id).where(User.id == user_id))
    if role is None:
        raise PermissionError("Unknown user.")
    return role
