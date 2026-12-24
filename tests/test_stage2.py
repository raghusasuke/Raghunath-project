import tests.mongo_fixture  # isolated MongoDB test backend
import unittest, uuid
from datetime import date
from PySide6.QtWidgets import QApplication
from app.core import auth, cases
from app.db.database import init_db
from app.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
PW = "synthetic-pass-1"

class Stage2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.names = [uuid.uuid4().hex[:12] for _ in range(3)]
        cls.a, cls.b, cls.admin = [auth.create_user(n, PW, r) for n, r in
                                   zip(cls.names, (auth.OFFICER, auth.OFFICER, auth.ADMIN))]

    def make(self, uid):
        return cases.create_case(uid, uuid.uuid4().hex, date(2026, 1, 1), "Test PS", "Test")

    def test_login(self):
        self.assertEqual(auth.login(self.names[0], PW), self.a)
        self.assertIsNone(auth.login(self.names[0], "wrong"))
        self.assertIsNone(auth.login("nobody", PW))
        with self.assertRaises(ValueError):
            auth.create_user("x", "short", auth.OFFICER)

    def test_permissions_and_status(self):
        cid = self.make(self.a)
        for action in (lambda: cases.open_case(self.b, cid), lambda: cases.set_status(self.b, cid, "completed")):
            with self.assertRaises(PermissionError):
                action()
        self.assertEqual(cases.list_cases(self.b), [])
        cases.set_status(self.admin, cid, "completed")
        self.assertEqual(cases.dashboard(self.a)[0]["Completed cases"], 1)
        cases.set_status(self.a, cid, "active")
        self.assertIn("case_marked_active", [h[1] for h in cases.open_case(self.a, cid)[1]])

    def test_validation(self):
        with self.assertRaises(ValueError):
            cases.create_case(self.a, "", date(2026, 1, 1), "PS", "D")
        with self.assertRaises(ValueError):
            cases.create_case(self.a, "1", date(2999, 1, 1), "PS", "D")

    def test_ui_flow(self):
        w = MainWindow()
        w.username.setText(self.names[1]); w.password.setText(PW); w.login_button.click()
        w.buttons["Cases"].click()
        page = w.cases
        page.number.setText(uuid.uuid4().hex); page.station.setText("PS"); page.district.setText("D")
        page.create_button.click()
        self.assertEqual(page.table.rowCount(), 1)
        page.table.selectRow(0); page.open()
        self.assertIn("History", page.detail.toPlainText())
        self.assertTrue(w.idle.isActive())
        w.idle.timeout.emit()
        self.assertFalse(w.idle.isActive())
        self.assertEqual(w.password.text(), "")
