"""Case services. Officers see their own cases; Administrators see all."""
import os
from datetime import date
from pymongo.errors import DuplicateKeyError
from app.core.auth import ADMIN, audit, role_of
from app.db.database import read, write
from app.db.models import Case, Evidence, Report, AuditLog

def _visible(db, uid):
    return {} if role_of(db, uid) == ADMIN else {"created_by": uid}

def _owned(db, uid, case_id):
    case = db.one(Case, {"_id": case_id, **_visible(db, uid)})
    if case is None:
        raise PermissionError("Case not found or access denied.")
    return case

def create_case(uid, crime_number, incident_date: date, police_station, district, description="", folder=""):
    fields = {"crime_number": crime_number.strip(), "police_station": police_station.strip(),
              "district": district.strip()}
    for name, limit in (("crime_number", 60), ("police_station", 120), ("district", 80)):
        if not 0 < len(fields[name]) <= limit:
            raise ValueError(f"{name.replace('_', ' ').title()} is required (max {limit} characters).")
    if incident_date > date.today():
        raise ValueError("Incident date cannot be in the future.")
    if folder and not os.path.isdir(folder):
        raise ValueError("Evidence folder does not exist.")
    try:
        with write() as db:
            role_of(db, uid)
            cid = db.insert(Case, **fields, incident_date=incident_date, description=description.strip(),
                            evidence_folder=folder or None, created_by=uid, status="active")
            audit(db, uid, "case_created", cid)
            return cid
    except DuplicateKeyError:
        raise ValueError("This crime number already exists for that police station.") from None

def list_cases(uid):
    with read() as db:
        return db.find(Case, _visible(db, uid), [("_id", -1)])

def open_case(uid, case_id):
    with write() as db:
        case = _owned(db, uid, case_id)
        audit(db, uid, "case_opened", case.id)
        history = db.find(AuditLog, {"case_id": case.id}, [("_id", -1)], 50)
        return case, [(r.created_at, r.action) for r in history]

def set_status(uid, case_id, status):
    if status not in ("active", "completed"):
        raise ValueError("Invalid status.")
    with write() as db:
        _owned(db, uid, case_id)
        db.update(Case, {"_id": case_id}, status=status)
        audit(db, uid, f"case_marked_{status}", case_id)

def link_folder(uid, case_id, folder):
    if not os.path.isdir(folder):
        raise ValueError("Evidence folder does not exist.")
    with write() as db:
        _owned(db, uid, case_id)
        db.update(Case, {"_id": case_id}, evidence_folder=folder)
        audit(db, uid, "evidence_folder_linked", case_id)

def dashboard(uid):
    with read() as db:
        visible = _visible(db, uid)
        ids = [c.id for c in db.find(Case, visible)]
        linked = {"case_id": {"$in": ids}}
        activity = db.find(AuditLog, {} if role_of(db, uid) == ADMIN else {"user_id": uid},
                           [("_id", -1)], 10)
        return {
            "Total cases": len(ids),
            "Active cases": db.count(Case, {**visible, "status": "active"}),
            "Completed cases": db.count(Case, {**visible, "status": "completed"}),
            "Evidence files processed": db.count(Evidence, linked),
            "Reports": db.count(Report, linked),
        }, [(r.created_at, r.action) for r in activity]
