import csv
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.auth import ADMIN, audit, role_of
from app.db.database import engine
from app.db.models import AuditLog, User

def entries(uid, limit=1000):
    """Administrators see every entry; officers see their own."""
    with Session(engine()) as db:
        q = (select(AuditLog.created_at, User.username, AuditLog.action, AuditLog.case_id)
             .outerjoin(User, AuditLog.user_id == User.id).order_by(AuditLog.id.desc()))
        if role_of(db, uid) != ADMIN:
            q = q.where(AuditLog.user_id == uid)
        if limit:
            q = q.limit(limit)
        return [(at.astimezone().strftime("%d-%m-%Y %H:%M:%S"), name or "-", action, case or "-")
                for at, name, action, case in db.execute(q)]

def export(uid, path):
    """Writes a new CSV file; refuses to overwrite."""
    safe = lambda v: "'" + v if str(v).startswith(("=", "+", "@", "-", "\t")) else v
    rows = entries(uid, limit=None)
    try:
        with open(path, "x", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["When", "User", "Action", "Case ID"])
            writer.writerows([safe(v) for v in row] for row in rows)
    except OSError:
        raise ValueError("Could not create the file. Choose a new file name.")
    with Session(engine()) as db, db.begin():
        audit(db, uid, "audit_exported")
    return len(rows)
