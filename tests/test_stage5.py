import tests.mongo_fixture  # isolated MongoDB test backend
import unittest, uuid
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from PySide6.QtWidgets import QApplication
from app.analysis.indicators import analyse, spikes, phone
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.parsers import importer
from app.ui.intel_page import IntelPage

app = QApplication.instance() or QApplication([])

class Stage5(unittest.TestCase):
    def setUp(self):
        init_db()
        self.uid, self.other = [auth.create_user(uuid.uuid4().hex[:12], "synthetic-pass-1", auth.OFFICER)
                                for _ in range(2)]
        self.cid = cases.create_case(self.uid, uuid.uuid4().hex, date(2026, 1, 1), "PS", "D", "",
                                     str(Path("sample_data").resolve()))
        evidence.scan(self.uid, self.cid)
        rows = evidence.list_evidence(self.uid, self.cid)
        evidence.confirm(self.uid, self.cid, [r.id for r in rows])
        for r in rows:
            importer.parse(self.uid, self.cid, r.id, Path(r.path).stem.split("_")[1].upper())

    def test_indicators(self):
        out = analyse(self.uid, self.cid)
        self.assertEqual(len(out["Contacts"][1]), 2)
        match = {r[0]: r for r in out["Cross-record matches"][1]}["0000000001"]
        self.assertEqual(match[1], "CAF, CDR")
        self.assertIn("synthetic_caf.csv row 2", match[3])
        self.assertEqual(out["Financial (debits by month)"][1][0][1], 500)
        with self.assertRaises(PermissionError):
            analyse(self.other, self.cid)

    def test_rules(self):
        start = date(2026, 1, 1)
        daily = Counter({start + timedelta(i): 1 for i in range(10)})
        daily[start] = 30
        self.assertEqual(spikes(daily), [start])
        self.assertEqual({phone("+919876543210"), phone("09876543210")}, {"9876543210"})

    def test_page(self):
        page = IntelPage(self.uid)
        page.refresh(); page.run_button.click()
        for i in range(page.view.count()):
            page.view.setCurrentIndex(i)
            self.assertGreater(page.table.rowCount(), 0, page.view.currentText())
