"""Optional one-time copy of legacy PostgreSQL rows into a fresh MongoDB database.

Run with a PostgreSQL read-only role, a backup, and a MongoDB setup account.
No records or files are removed from the source.
"""
import os
from app.db.database import database, init_db
from app.db.models import COLLECTIONS, Role, User, encode

def copy_rows(source, db, session):
    # Target is intentionally required to be empty, except for seeded roles.
    kw = {"session": session} if session is not None else {}
    for name in (*COLLECTIONS, "_counters"):
        if name != Role and db[name].count_documents({}, **kw):
            raise ValueError("Target must be empty. Choose a new MONGODB_DATABASE.")
    mappings = {}
    counts = {}
    for name in COLLECTIONS:
        rows = source(name)
        if name == Role:
            for item in rows:
                role = db[Role].find_one({"name": item["name"]}, **kw)
                if role is None:
                    raise ValueError("Unexpected legacy role.")
                mappings[item["id"]] = role["_id"]
            continue
        maximum = count = 0
        for item in rows:
            item = dict(item)
            ident = item.pop("id")
            if name == User:
                item["role_id"] = mappings[item["role_id"]]
            doc = {"_id": ident, **{k: encode(v) for k, v in item.items()}}
            db[name].insert_one(doc, **kw)
            maximum = max(maximum, ident)
            count += 1
        if count:
            db["_counters"].insert_one({"_id": name, "value": maximum}, **kw)
        counts[name] = count
    return counts

def main():
    import psycopg2
    from psycopg2.extras import RealDictCursor
    dsn = os.getenv("LEGACY_POSTGRES_URL")
    if not dsn:
        raise ValueError("Set LEGACY_POSTGRES_URL securely first.")
    dsn = dsn.replace("postgresql+psycopg2://", "postgresql://", 1)
    init_db()
    db = database()
    with psycopg2.connect(dsn, connect_timeout=5) as source:
        source.set_session(readonly=True, isolation_level="REPEATABLE READ")
        def rows(name):
            # Collection/table names are a fixed, trusted constant list.
            with source.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(f'SELECT * FROM "{name}" ORDER BY id')
                yield from cursor
        with db.client.start_session() as session, session.start_transaction():
            counts = copy_rows(rows, db, session)
    for name, count in counts.items():
        print(f"{name}: {count}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Connection strings and evidence content must never appear in logs.
        raise SystemExit(f"Migration failed ({type(exc).__name__}). Verify settings and use a fresh target.") from None
