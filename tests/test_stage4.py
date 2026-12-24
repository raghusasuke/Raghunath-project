import tests.mongo_fixture  # isolated MongoDB test backend
import shutil, tempfile, unittest, uuid
from datetime import date
from pathlib import Path
import pandas as pd
from PySide6.QtWidgets import QApplication
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.parsers import importer
from app.ui.analysis_page import AnalysisPage

app = QApplication.instance() or QApplication([])

class Stage4(unittest.TestCase):
    def setUp(self):
        init_db()
        self.uid = auth.create_user(uuid.uuid4().hex[:12], "synthetic-pass-1", auth.OFFICER)
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        for f in Path("sample_data").glob("*.csv"):
            shutil.copy(f, root)
        (root / "bad.csv").write_text("calling,called,date_time\n0000000001,0000000002,31-02-2026\n"
                                      "0000000001,0000000002,05-01-2026 10:00\n")
        pd.DataFrame([{"Date": "05-01-2026", "Debit": "1,000.50"}]).to_excel(root / "b.xlsx", index=False)
        self.cid = cases.create_case(self.uid, uuid.uuid4().hex, date(2026, 1, 1), "PS", "D", "", str(root))
        evidence.scan(self.uid, self.cid)
        self.ids = {Path(r.path).name: r.id for r in evidence.list_evidence(self.uid, self.cid)}

    def tearDown(self):
        self.tmp.cleanup()

    def run_parse(self, name, kind):
        return importer.parse(self.uid, self.cid, self.ids[name], kind)

    def test_parsers(self):
        with self.assertRaises(ValueError):  # not yet confirmed
            self.run_parse("bad.csv", "CDR")
        evidence.confirm(self.uid, self.cid, self.ids.values())
        for name, kind, count in (("synthetic_cdr.csv", "CDR", 2), ("synthetic_ipdr.csv", "IPDR", 1),
                                  ("synthetic_caf.csv", "CAF", 1), ("synthetic_bank.csv", "BANK", 1),
                                  ("b.xlsx", "BANK", 1)):
            result = self.run_parse(name, kind)
            self.assertEqual((result["imported"], result["rejected"]), (count, []), name)
        result = self.run_parse("bad.csv", "CDR")
        self.assertEqual(result["imported"], 1)
        self.assertTrue(result["rejected"][0].startswith("row 2: started_at"))
        with self.assertRaises(ValueError):  # no double import
            self.run_parse("bad.csv", "CDR")
        ref = importer.records(self.uid, self.cid, self.ids["bad.csv"])[0]
        self.assertEqual((ref[0], ref[2]["calling"]), ("row 3", "0000000001"))

    def test_changed_file_and_button(self):
        evidence.confirm(self.uid, self.cid, self.ids.values())
        with open(Path(self.tmp.name) / "synthetic_cdr.csv", "a") as f:
            f.write("tampered\n")
        with self.assertRaises(ValueError):
            self.run_parse("synthetic_cdr.csv", "CDR")
        page = AnalysisPage(self.uid)
        page.refresh()
        page.file.setCurrentIndex(page.file.findData(self.ids["synthetic_bank.csv"]))
        page.kind.setCurrentText("BANK"); page.parse_button.click()
        self.assertIn("Imported: 1", page.summary.toPlainText())
        self.assertEqual(page.table.rowCount(), 1)
