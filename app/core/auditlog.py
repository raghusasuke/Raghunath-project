import csv
from app.core.auth import ADMIN, audit, role_of
from app.db.database import read, write
from app.db.models import AuditLog, User

def entries(uid, limit=1000):
    """Administrators see every entry; officers see their own."""
    with read() as db:
        query = {} if role_of(db, uid) == ADMIN else {"user_id": uid}
        users = {u.id: u.username for u in db.find(User)}
        return [(r.created_at.astimezone().strftime("%d-%m-%Y %H:%M:%S"),
                 users.get(r.user_id, "-"), r.action, r.case_id or "-")
                for r in db.find(AuditLog, query, [("_id", -1)], limit or 0)]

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
    with write() as db:
        audit(db, uid, "audit_exported")
    return len(rows)
