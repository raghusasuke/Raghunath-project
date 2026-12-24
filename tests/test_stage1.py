import unittest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from PySide6.QtWidgets import QApplication
from app.db.database import engine, init_db, check_db
from app.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])

class Stage1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db(); init_db()  # must be safe to repeat

    def test_schema(self):
        self.assertEqual(check_db(), (True, "Database ready: 14 tables."))

    def test_audit_append_only(self):
        with engine().connect() as c:
            c.execute(text("INSERT INTO audit_logs(action) VALUES ('test')"))
            with self.assertRaises(DBAPIError):
                c.execute(text("DELETE FROM audit_logs"))
            c.rollback()

    def test_case_isolation(self):
        with engine().connect() as c:
            c.execute(text("INSERT INTO users(id,username,password_hash,role_id) SELECT 900,'t','x',min(id) FROM roles"))
            c.execute(text("INSERT INTO cases(id,crime_number,police_station,district,created_by) VALUES (901,'A','s','d',900),(902,'B','s','d',900)"))
            c.execute(text("INSERT INTO chat_sessions(id,case_id,user_id) VALUES (903,901,900)"))
            with self.assertRaises(DBAPIError):
                c.execute(text("INSERT INTO chat_messages(case_id,session_id,content) VALUES (902,903,'x')"))
            c.rollback()

    def test_window(self):
        w = MainWindow()
        w.status.setText("")
        w.check_button.click()
        self.assertIn("ready", w.status.text())
        self.assertEqual([n for n, b in w.buttons.items() if b.isEnabled()], ["Dashboard"])
