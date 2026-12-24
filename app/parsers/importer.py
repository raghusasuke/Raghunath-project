import hashlib, io, re
from pathlib import Path
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.auth import audit
from app.core.cases import _owned
from app.db.database import engine
from app.db.models import Evidence, Parsed, CDR, IPDR, CAF, Bank
from app.parsers.fields import SPECS

MODELS = {"CDR": CDR, "IPDR": IPDR, "CAF": CAF, "BANK": Bank}
MAX_BYTES = 50 * 1024 * 1024

def _norm(name): return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")

def _tables(data, ext):
    """Yields (label, DataFrame of strings)."""
    opts = {"dtype": str, "keep_default_na": False}
    if ext == ".csv":
        yield "", pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", skip_blank_lines=False,
                              index_col=False, **opts)
    elif ext in (".xlsx", ".xls"):
        for sheet, frame in pd.read_excel(io.BytesIO(data), sheet_name=None, **opts).items():
            yield f"{sheet} ", frame
    else:
        raise ValueError("Only CSV, XLSX and XLS can be parsed at present.")

def _convert(row, columns, spec):
    out = {}
    for field, (conv, _, required) in spec.items():
        value = str(row.get(columns.get(field), "")).strip()
        if not value:
            if required: raise ValueError(f"{field} is empty")
            continue
        try:
            out[field] = conv(value)
        except ValueError as exc:
            raise ValueError(f"{field}: {exc}")
    if spec is SPECS["BANK"] and "debit" not in out and "credit" not in out:
        raise ValueError("no debit or credit amount")
    return out

def parse(uid, case_id, evidence_id, kind):
    """Imports one confirmed file. Returns {imported, rejected, warnings}."""
    spec, summary = SPECS[kind], {"imported": 0, "rejected": [], "warnings": []}
    with Session(engine()) as db, db.begin():
        _owned(db, uid, case_id)
        ev = db.scalar(select(Evidence).where(Evidence.id == evidence_id, Evidence.case_id == case_id)
                       .with_for_update())
        if ev is None or ev.status != "confirmed":
            raise ValueError("Confirm this file in Evidence Manager first.")
        if db.scalar(select(Parsed.id).where(Parsed.evidence_id == ev.id).limit(1)):
            raise ValueError("This file has already been imported.")
        path = Path(ev.path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise ValueError("File is missing or larger than 50 MB.")
        data = path.read_bytes()  # parse exactly the bytes that are hashed
        if hashlib.sha256(data).hexdigest() != ev.sha256:
            raise ValueError("Hash mismatch: the file changed since it was recorded. Run Verify.")
        try:
            tables = list(_tables(data, path.suffix.lower()))
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Could not read the file ({type(exc).__name__}).")
        for label, frame in tables:
            headers = {_norm(c): c for c in frame.columns}
            columns = {f: headers[a] for f, (_, names, _r) in spec.items() for a in (f, *names) if a in headers}
            missing = [f for f, (_, _n, req) in spec.items() if req and f not in columns]
            if missing:
                summary["warnings"].append(f"{label or 'File'}: skipped, missing columns: {', '.join(missing)}")
                continue
            unused = [str(c) for c in frame.columns if c not in columns.values()]
            if unused:
                summary["warnings"].append(f"{label}Columns not mapped (kept in raw data): {', '.join(unused)}")
            duplicates = int(frame.duplicated().sum())
            if duplicates:
                summary["warnings"].append(f"{label}{duplicates} duplicate row(s) imported; please verify.")
            for index, row in enumerate(frame.to_dict("records")):
                if not any(str(v).strip() for v in row.values()):
                    continue
                ref = f"{label}row {index + 2}"  # row 1 is the header
                try:
                    values = _convert(row, columns, spec)
                except ValueError as exc:
                    summary["rejected"].append(f"{ref}: {exc}")
                    continue
                parent = Parsed(case_id=case_id, evidence_id=ev.id, source_ref=ref, record_type=kind,
                                raw={str(k): str(v) for k, v in row.items()})
                db.add(parent); db.flush()
                db.add(MODELS[kind](case_id=case_id, record_id=parent.id, **values))
                summary["imported"] += 1
        audit(db, uid, "file_parsed", case_id)
    return summary

def records(uid, case_id, evidence_id, limit=500):
    with Session(engine()) as db:
        _owned(db, uid, case_id)
        return db.execute(select(Parsed.source_ref, Parsed.record_type, Parsed.raw)
                          .where(Parsed.case_id == case_id, Parsed.evidence_id == evidence_id)
                          .order_by(Parsed.id).limit(limit)).all()
