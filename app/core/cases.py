"""Case services. Permissions are checked here, not in the UI.
Officers see their own cases; Administrators see all."""
import os
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.auth import ADMIN, audit, role_of
from app.db.database import engine
from app.db.models import Case, Evidence, Report, AuditLog

def _visible(db, uid, model=Case):
    q = select(model)
    if role_of(db, uid) != ADMIN:
        q = q.where(Case.created_by == uid)
    return q

def _owned(db, uid, case_id):
    case = db.scalar(_visible(db, uid).where(Case.id == case_id))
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
        with Session(engine()) as db, db.begin():
            role_of(db, uid)
            case = Case(**fields, incident_date=incident_date, description=description.strip(),
                        evidence_folder=folder or None, created_by=uid)
            db.add(case); db.flush()
            audit(db, uid, "case_created", case.id)
            return case.id
    except IntegrityError:
        raise ValueError("This crime number already exists for that police station.")

def list_cases(uid):
    with Session(engine(), expire_on_commit=False) as db:
        return db.scalars(_visible(db, uid).order_by(Case.id.desc())).all()

def open_case(uid, case_id):
    with Session(engine(), expire_on_commit=False) as db, db.begin():
        case = _owned(db, uid, case_id)
        audit(db, uid, "case_opened", case.id)
        history = db.execute(select(AuditLog.created_at, AuditLog.action)
                             .where(AuditLog.case_id == case.id).order_by(AuditLog.id.desc()).limit(50)).all()
        return case, history

def set_status(uid, case_id, status):
    if status not in ("active", "completed"):
        raise ValueError("Invalid status.")
    with Session(engine()) as db, db.begin():
        _owned(db, uid, case_id).status = status
        audit(db, uid, f"case_marked_{status}", case_id)

def link_folder(uid, case_id, folder):
    if not os.path.isdir(folder):
        raise ValueError("Evidence folder does not exist.")
    with Session(engine()) as db, db.begin():
        _owned(db, uid, case_id).evidence_folder = folder
        audit(db, uid, "evidence_folder_linked", case_id)

def dashboard(uid):
    with Session(engine()) as db:
        ids = _visible(db, uid).with_only_columns(Case.id)
        def count(model, *where):
            return db.scalar(select(func.count()).select_from(model).where(*where))
        activity = select(AuditLog.created_at, AuditLog.action)
        if role_of(db, uid) != ADMIN:
            activity = activity.where(AuditLog.user_id == uid)
        return {
            "Total cases": count(Case, Case.id.in_(ids)),
            "Active cases": count(Case, Case.id.in_(ids), Case.status == "active"),
            "Completed cases": count(Case, Case.id.in_(ids), Case.status == "completed"),
            "Evidence files processed": count(Evidence, Evidence.case_id.in_(ids)),
            "Reports": count(Report, Report.case_id.in_(ids)),
        }, db.execute(activity.order_by(AuditLog.id.desc()).limit(10)).all()
