import tests.mongo_fixture  # isolated MongoDB test backend
import io, os, tempfile, unittest, uuid
from datetime import date
from pathlib import Path
from docx import Document
from PySide6.QtWidgets import QApplication
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.reports import service
from app.ui.reports_page import ReportsPage

app = QApplication.instance() or QApplication([])

class Stage7(unittest.TestCase):
    def setUp(self):
        init_db()
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["AICW_REPORT_DIR"] = self.tmp.name
        self.uid, self.other = [auth.create_user(uuid.uuid4().hex[:12], "synthetic-pass-1", auth.OFFICER)
                                for _ in range(2)]
        self.cid = cases.create_case(self.uid, uuid.uuid4().hex, date(2026, 1, 1), "PS", "D", "விசாரணை",
                                     str(Path("sample_data").resolve()))
        evidence.scan(self.uid, self.cid)

    def tearDown(self):
        os.environ.pop("AICW_REPORT_DIR"); self.tmp.cleanup()

    def test_formats_versions_access(self):
        first = service.generate(self.uid, self.cid, "investigation", "DOCX")
        original = first.read_bytes()
        second = service.generate(self.uid, self.cid, "investigation", "PDF")
        self.assertEqual((first.name, second.name), ("investigation_v1.docx", "investigation_v2.pdf"))
        self.assertEqual(first.read_bytes(), original)
        self.assertTrue(second.read_bytes().startswith(b"%PDF"))
        doc = Document(io.BytesIO(original))
        cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
        self.assertIn(evidence.list_evidence(self.uid, self.cid)[0].sha256, cells)
        self.assertIn("விசாரணை", [p.text for p in doc.paragraphs])
        for kind in ("summary", "letter", "email"):
            self.assertIn("DRAFT", service.generate(self.uid, self.cid, kind, "TXT").read_text("utf-8-sig"))
        report_id = service.recent(self.uid)[0][0]
        for fn in (lambda: service.generate(self.other, self.cid, "summary", "TXT"),
                   lambda: service.report_path(self.other, report_id)):
            with self.assertRaises(PermissionError):
                fn()
        self.assertEqual(service.recent(self.other), [])

    def test_page(self):
        page = ReportsPage(self.uid)
        opened = []
        page.launch = opened.append
        page.refresh(); page.generate_button.click()
        self.assertIn("Saved", page.message.text())
        page.table.selectRow(0); page.open_button.click()
        self.assertEqual(len(opened), 1)
