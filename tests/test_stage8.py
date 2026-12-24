import tests.mongo_fixture  # isolated MongoDB test backend
import tempfile, unittest, uuid
from pathlib import Path
from PySide6.QtWidgets import QApplication
from app.core import auth, auditlog
from app.db.database import init_db
from app.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
PW = "synthetic-pass-1"

class Stage8(unittest.TestCase):
    def setUp(self):
        init_db()
        self.name = uuid.uuid4().hex[:12]
        self.uid = auth.create_user(self.name, PW, auth.OFFICER)

    def test_lockout(self):
        for _ in range(5):
            self.assertIsNone(auth.login(self.name, "wrong"))
        self.assertIsNone(auth.login(self.name, PW))

    def test_permissions_password_export(self):
        with self.assertRaises(PermissionError):
            auth.add_user(self.uid, "z" + self.name[:8], PW, auth.ADMIN)
        with self.assertRaises(ValueError):
            auth.change_password(self.uid, "wrong", PW + "x")
        auth.change_password(self.uid, PW, PW + "x")
        self.assertEqual(auth.login(self.name, PW + "x"), self.uid)
        self.assertEqual({r[1] for r in auditlog.entries(self.uid)}, {self.name})
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.csv"
            auditlog.export(self.uid, path)
            with self.assertRaises(ValueError):
                auditlog.export(self.uid, path)

    def test_every_screen_and_logout(self):
        w = MainWindow()
        w.username.setText(self.name); w.password.setText(PW); w.login_button.click()
        for title, b in list(w.buttons.items()):
            self.assertTrue(b.isEnabled(), title)
            if title != "Logout":
                b.click()
        w.buttons["Logout"].click()
        self.assertEqual(auditlog.entries(self.uid)[0][2], "logout")
