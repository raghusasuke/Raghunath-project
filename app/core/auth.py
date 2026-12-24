import bcrypt
from sqlalchemy import select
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
        user = db.scalar(select(User).where(User.username == username.strip().lower()))
        stored = user.password_hash.encode() if user else _DUMMY
        ok = len(pw) <= 72 and bcrypt.checkpw(pw, stored) and user is not None
        audit(db, user.id if user else None, "login_ok" if ok else "login_failed")
        return user.id if ok else None

def role_of(db, user_id: int) -> str:
    role = db.scalar(select(Role.name).join(User, User.role_id == Role.id).where(User.id == user_id))
    if role is None:
        raise PermissionError("Unknown user.")
    return role
