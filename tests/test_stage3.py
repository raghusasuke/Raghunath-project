import tests.mongo_fixture  # isolated MongoDB test backend
import tempfile, unittest, uuid
from datetime import date
from pathlib import Path
from PySide6.QtWidgets import QApplication
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.ui.evidence_page import EvidencePage

app = QApplication.instance() or QApplication([])

class Stage3(unittest.TestCase):
    def setUp(self):
        init_db()
        self.uid, self.other = [auth.create_user(uuid.uuid4().hex[:12], "synthetic-pass-1", auth.OFFICER)
                                for _ in range(2)]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.csv").write_bytes(b"abc")
        (self.root / "fake.pdf").write_bytes(b"not a pdf")
        (self.root / "x.exe").write_bytes(b"x")
        self.cid = cases.create_case(self.uid, uuid.uuid4().hex, date(2026, 1, 1), "PS", "D", "", self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        return {Path(r.path).name: r for r in evidence.list_evidence(self.uid, self.cid)}

    def test_integrity(self):
        self.assertEqual(evidence.scan(self.uid, self.cid), (3, 0))
        self.assertEqual(evidence.scan(self.uid, self.cid), (0, 0))
        r = self.rows()
        self.assertEqual(r["a.csv"].sha256, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertEqual([r[n].status for n in ("a.csv", "fake.pdf", "x.exe")],
                         ["scanned", "format mismatch", "unsupported"])
        self.assertEqual(evidence.confirm(self.uid, self.cid, [x.id for x in r.values()]), (1, 2))
        (self.root / "a.csv").write_bytes(b"tampered")
        self.assertEqual(evidence.verify(self.uid, self.cid), 1)
        self.assertEqual(self.rows()["a.csv"].status, "modified")
        self.assertEqual(self.rows()["a.csv"].sha256, r["a.csv"].sha256)
        (self.root / "a.csv").unlink()
        evidence.verify(self.uid, self.cid)
        self.assertEqual(self.rows()["a.csv"].status, "missing")

    def test_access_denied(self):
        for fn in (evidence.scan, evidence.verify, evidence.list_evidence):
            with self.assertRaises(PermissionError):
                fn(self.other, self.cid)

    def test_buttons(self):
        page = EvidencePage(self.uid)
        page.refresh(); page.scan_button.click()
        self.assertEqual(page.table.rowCount(), 3)
        page.ask = lambda count: True
        page.table.selectRow(0); page.confirm_button.click()
        self.assertIn("1 approved", page.message.text())
        page.verify_button.click()
        self.assertIn("match", page.message.text())
