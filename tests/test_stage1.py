import tests.mongo_fixture
import unittest, uuid
from datetime import date
from app.db.database import read, write, init_db, check_db
from app.db.models import AuditLog, Message
from app.core import auth, cases
from app.ai import rag

class Stage1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db(); init_db()

    def test_schema(self):
        self.assertEqual(check_db(), (True, "Database ready: 14 collections."))

    def test_audit_append_only(self):
        with write() as db:
            ident = db.insert(AuditLog, action="test", user_id=None, case_id=None)
            with self.assertRaises(PermissionError):
                db.update(AuditLog, {"_id": ident}, action="altered")
            self.assertEqual(db.one(AuditLog, {"_id": ident}).action, "test")

    def test_case_isolation(self):
        uid = auth.create_user(uuid.uuid4().hex, "synthetic-pass-1", auth.OFFICER)
        a, b = [cases.create_case(uid, uuid.uuid4().hex, date(2026, 1, 1), "s", "d")
                for _ in range(2)]
        from app.db.models import Session_
        with write() as db:
            sid = db.insert(Session_, case_id=a, user_id=uid, title="test")
            with self.assertRaises(ValueError):
                db.insert(Message, case_id=b, session_id=sid, content="test")
        with self.assertRaises(PermissionError):
            rag.history(uid, b, sid)

    def test_unique_case(self):
        uid = auth.create_user(uuid.uuid4().hex, "synthetic-pass-1", auth.OFFICER)
        number = uuid.uuid4().hex
        cases.create_case(uid, number, date(2026, 1, 1), "s", "d")
        with self.assertRaises(ValueError):
            cases.create_case(uid, number, date(2026, 1, 1), "s", "d")
