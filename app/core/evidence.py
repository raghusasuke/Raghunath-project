"""Evidence inventory. Original files are only ever opened for reading."""
import hashlib
from pathlib import Path
from app.core.auth import audit
from app.core.cases import _owned
from app.db.database import read, write
from app.db.models import Evidence

SUPPORTED = {".csv": None, ".txt": None, ".pdf": b"%PDF", ".xlsx": b"PK", ".xls": b"\xd0\xcf\x11\xe0"}

def inspect_file(path: Path):
    """Returns (sha256, size, status) from a single read."""
    digest, size, head = hashlib.sha256(), 0, b""
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            head = head or chunk[:4096]
            digest.update(chunk); size += len(chunk)
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        status = "unsupported"
    elif SUPPORTED[ext]:
        status = "scanned" if head.startswith(SUPPORTED[ext]) else "format mismatch"
    else:
        utf16 = head.startswith((b"\xff\xfe", b"\xfe\xff"))
        status = "format mismatch" if b"\0" in head and not utf16 else "scanned"
    return digest.hexdigest(), size, status

def _rows(db, case_id):
    return db.find(Evidence, {"case_id": case_id}, [("path", 1)])

def list_evidence(uid, case_id):
    with read() as db:
        _owned(db, uid, case_id)
        return _rows(db, case_id)

def _check(row):
    """Compare with the recorded hash. The recorded hash is never replaced."""
    path = Path(row.path)
    try:
        if path.is_symlink() or not path.is_file():
            row.status = "missing"
            return
        sha, _, status = inspect_file(path)
    except OSError:
        row.status = "unreadable"
        return
    if sha != row.sha256:
        row.status = "modified"
    elif row.status in ("missing", "modified", "unreadable"):
        row.status = status  # restored; needs confirmation again

def scan(uid, case_id):
    """Adds new files and re-checks known ones. Returns (added, skipped)."""
    with write() as db:
        case = _owned(db, uid, case_id)
        db.lock("cases", case_id)  # one scan per case at a time
        if not case.evidence_folder or not Path(case.evidence_folder).is_dir():
            raise ValueError("Link an existing evidence folder to this case first.")
        root = Path(case.evidence_folder).resolve()
        known = {r.path: r for r in _rows(db, case_id)}
        added, skipped, seen = 0, 0, set()
        for path in sorted(root.rglob("*")):
            try:
                if path.is_dir():
                    continue
                if path.is_symlink() or not path.resolve().is_relative_to(root):
                    skipped += 1
                elif str(path) not in known:
                    sha, size, status = inspect_file(path)
                    db.insert(Evidence, case_id=case_id, path=str(path), sha256=sha, size_bytes=size, status=status)
                    added += 1
                seen.add(str(path))
            except OSError:
                skipped += 1
        for row in known.values():
            _check(row)
            db.update(Evidence, {"_id": row.id, "case_id": case_id}, status=row.status)
        audit(db, uid, "evidence_scanned", case_id)
        return added, skipped

def verify(uid, case_id):
    """Re-hashes every recorded file. Returns the number with integrity problems."""
    with write() as db:
        _owned(db, uid, case_id)
        rows = _rows(db, case_id)
        for row in rows:
            _check(row)
            db.update(Evidence, {"_id": row.id, "case_id": case_id}, status=row.status)
        bad = sum(r.status in ("missing", "modified", "unreadable") for r in rows)
        audit(db, uid, "evidence_verify_failed" if bad else "evidence_verified", case_id)
        return bad

def confirm(uid, case_id, ids):
    """Investigator approval for parsing; each file is re-hashed first."""
    with write() as db:
        _owned(db, uid, case_id)
        rows = [r for r in _rows(db, case_id) if r.id in set(ids)]
        for row in rows:
            _check(row)
            if row.status == "scanned":
                row.status = "confirmed"
            db.update(Evidence, {"_id": row.id, "case_id": case_id}, status=row.status)
        approved = sum(r.status == "confirmed" for r in rows)
        if approved:
            audit(db, uid, "evidence_confirmed", case_id)
        return approved, len(rows) - approved
