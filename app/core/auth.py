import bcrypt
from datetime import datetime, timedelta, timezone
from pymongo.errors import DuplicateKeyError
from app.db.database import read, write
from app.db.models import User, Role, AuditLog

ADMIN, OFFICER = "Administrator", "Investigating Officer"
_DUMMY = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt())

def audit(db, user_id, action, case_id=None):
    db.insert(AuditLog, user_id=user_id, action=action, case_id=case_id)

def create_user(username: str, password: str, role: str) -> int:
    username = username.strip().lower()
    if not username or len(username) > 60:
        raise ValueError("Username must be 1-60 characters.")
    if len(password) < 10 or len(password.encode()) > 72:
        raise ValueError("Password must be at least 10 characters and at most 72 bytes.")
    try:
        with write() as db:
            r = db.one(Role, {"name": role})
            if r is None:
                raise ValueError("Unknown role.")
            uid = db.insert(User, username=username, role_id=r.id,
                            password_hash=bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode())
            audit(db, uid, "user_created")
            return uid
    except DuplicateKeyError:
        raise ValueError("Username already exists.") from None

def login(username: str, password: str):
    pw = password.encode()
    with write() as db:
        user = db.one(User, {"username": username.strip().lower()})
        if user:
            db.lock(User, user.id)
        if user and _failures(db, user.id) >= 5:
            audit(db, user.id, "login_blocked")
            return None
        stored = user.password_hash.encode() if user else _DUMMY
        ok = len(pw) <= 72 and bcrypt.checkpw(pw, stored) and user is not None
        audit(db, user.id if user else None, "login_ok" if ok else "login_failed")
        return user.id if ok else None

def _failures(db, uid):
    last = db.find(AuditLog, {"user_id": uid, "action": "login_ok"}, [("_id", -1)], 1)
    return db.count(AuditLog, {"user_id": uid, "action": "login_failed",
                              "_id": {"$gt": last[0].id if last else 0},
                              "created_at": {"$gt": datetime.now(timezone.utc) - timedelta(minutes=15)}})

def add_user(actor, username, password, role):
    with read() as db:
        if role_of(db, actor) != ADMIN:
            raise PermissionError("Only an Administrator can add users.")
    uid = create_user(username, password, role)
    record(actor, "user_added")
    return uid

def change_password(uid, old, new):
    if len(new) < 10 or len(new.encode()) > 72:
        raise ValueError("New password must be at least 10 characters and at most 72 bytes.")
    with write() as db:
        user = db.one(User, {"_id": uid})
        if user is None or len(old.encode()) > 72 or not bcrypt.checkpw(old.encode(), user.password_hash.encode()):
            raise ValueError("Current password is wrong.")
        db.update(User, {"_id": uid}, password_hash=bcrypt.hashpw(new.encode(), bcrypt.gensalt()).decode())
        audit(db, uid, "password_changed")

def record(uid, action):
    with write() as db:
        role_of(db, uid)
        audit(db, uid, action)

def role_of(db, user_id: int) -> str:
    user = db.one(User, {"_id": user_id})
    role = db.one(Role, {"_id": user.role_id}) if user else None
    if role is None:
        raise PermissionError("Unknown user.")
    return role.name
