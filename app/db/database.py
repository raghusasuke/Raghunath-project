"""Native PyMongo access; transactions protect related document writes."""
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pymongo import MongoClient, ReturnDocument
from app.core.config import mongo_settings
from app.db.models import *

@lru_cache(maxsize=1)
def _client(uri):
    return MongoClient(uri, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000,
                       tz_aware=True, appname="AICW")

def database():
    uri, name = mongo_settings()
    return _client(uri)[name]

class Store:
    def __init__(self, db, session=None):
        self.db = db
        self.session = session
        self.kw = {"session": session} if session is not None else {}

    def find(self, collection, query=None, sort=None, limit=0):
        cur = self.db[collection].find(query or {}, **self.kw)
        if sort:
            cur = cur.sort(sort)
        if limit:
            cur = cur.limit(limit)
        return [row(doc) for doc in cur]

    def one(self, collection, query):
        return row(self.db[collection].find_one(query, **self.kw))

    def count(self, collection, query=None):
        return self.db[collection].count_documents(query or {}, **self.kw)

    def insert(self, collection, **fields):
        # MongoDB does not provide SQL foreign keys: enforce the links in the
        # same transaction as the insert. There are no application deletes.
        if collection in (Evidence, Parsed, CDR, IPDR, CAF, Bank, Session_, Message, Report):
            if not self.one(Case, {"_id": fields["case_id"]}):
                raise ValueError("Case not found.")
        parent_links = {Parsed: (Evidence, "evidence_id"),
                        CDR: (Parsed, "record_id"), IPDR: (Parsed, "record_id"),
                        CAF: (Parsed, "record_id"), Bank: (Parsed, "record_id"),
                        Message: (Session_, "session_id")}
        if collection in parent_links:
            parent, field = parent_links[collection]
            if not self.one(parent, {"_id": fields[field], "case_id": fields["case_id"]}):
                raise ValueError("Parent record is not in this case.")
        # Integer IDs preserve existing UI behavior and monotonically ordered history.
        n = self.db["_counters"].find_one_and_update(
            {"_id": collection}, {"$inc": {"value": 1}}, upsert=True,
            return_document=ReturnDocument.AFTER, **self.kw)["value"]
        doc = {"_id": n, "created_at": datetime.now(timezone.utc),
               **{k: encode(v) for k, v in fields.items()}}
        self.db[collection].insert_one(doc, **self.kw)
        return n

    def update(self, collection, query, **fields):
        if collection == AuditLog:
            raise PermissionError("Audit records are append-only.")
        return self.db[collection].update_one(query, {"$set": {k: encode(v) for k, v in fields.items()}},
                                               **self.kw).matched_count

    def lock(self, collection, ident):
        # Force a write conflict instead of allowing concurrent check-then-write operations.
        self.db[collection].update_one({"_id": ident}, {"$inc": {"_revision": 1}}, **self.kw)

@contextmanager
def read():
    yield Store(database())

@contextmanager
def write():
    db = database()
    with db.client.start_session() as session, session.start_transaction():
        yield Store(db, session)

def init_db():
    db = database()
    existing = set(db.list_collection_names())
    for name in (*COLLECTIONS, "_counters"):
        if name not in existing:
            db.create_collection(name)
    for name, keys in (
        (Role, [("name", 1)]), (User, [("username", 1)]),
        (Case, [("crime_number", 1), ("police_station", 1)]),
        (Evidence, [("case_id", 1), ("path", 1)]),
        (Parsed, [("evidence_id", 1), ("source_ref", 1)]),
        *((m, [("record_id", 1)]) for m in (CDR, IPDR, CAF, Bank)),
        (Report, [("case_id", 1), ("kind", 1), ("version", 1)]),
        (Templates, [("name", 1)]),
    ):
        db[name].create_index(keys, unique=True)
    for name in (Evidence, Parsed, CDR, IPDR, CAF, Bank, Session_, Message, Report, AuditLog):
        db[name].create_index([("case_id", 1), ("_id", -1)])
    db[Case].create_index([("created_by", 1), ("_id", -1)])
    db[AuditLog].create_index([("user_id", 1), ("_id", -1)])
    db[Message].create_index([("session_id", 1), ("case_id", 1), ("_id", 1)])
    # Roles are fixed; avoid allocating a new ID on every initialization.
    for ident, name in enumerate(("Administrator", "Investigating Officer"), 1):
        db[Role].update_one({"name": name}, {"$setOnInsert": {"_id": ident}}, upsert=True)

def check_db():
    try:
        db = database()
        db.client.admin.command("ping")
        missing = set((*COLLECTIONS, "_counters")) - set(db.list_collection_names())
    except Exception as exc:
        return False, f"Database unavailable ({type(exc).__name__}). See README.md."
    if missing:
        return False, f"{len(missing)} collections missing. Run: python -m scripts.init_db"
    return True, f"Database ready: {len(COLLECTIONS)} collections."
