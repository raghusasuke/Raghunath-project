import tests.mongo_fixture  # isolated MongoDB test backend
import json, os, threading, time, unittest, uuid
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from PySide6.QtWidgets import QApplication
from app.ai import gemini, rag
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.parsers import importer
from app.ui.chat_page import ChatPage

app = QApplication.instance() or QApplication([])
REPLY = {"text": "Two calls are recorded [S1]."}

class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = {"candidates": [{"content": {"parts": [{"text": REPLY["text"]}]}}]}
        data = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)
    def log_message(self, *a): pass

class Stage6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.server = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.old_url, cls.old_key = gemini.URL, os.environ.get("GEMINI_API_KEY")
        gemini.URL = f"http://127.0.0.1:{cls.server.server_port}"
        os.environ["GEMINI_API_KEY"] = "test-key"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); gemini.URL = cls.old_url
        if cls.old_key is None: os.environ.pop("GEMINI_API_KEY", None)
        else: os.environ["GEMINI_API_KEY"] = cls.old_key

    def make(self):
        uid = auth.create_user(uuid.uuid4().hex[:12], "synthetic-pass-1", auth.OFFICER)
        cid = cases.create_case(uid, uuid.uuid4().hex, date(2026, 1, 1), "PS", "D", "",
                                str(Path("sample_data").resolve()))
        return uid, cid

    def test_chat_and_isolation(self):
        uid, cid = self.make()
        evidence.scan(uid, cid)
        rows = evidence.list_evidence(uid, cid)
        evidence.confirm(uid, cid, [r.id for r in rows])
        for r in rows:
            importer.parse(uid, cid, r.id, Path(r.path).stem.split("_")[1].upper())
        sid = rag.ask(uid, cid, None, "Summarize this case")
        self.assertNotIn("WARNING", rag.history(uid, cid, sid)[-1][1])
        REPLY["text"] = "Call 9999999999 [S99]."
        rag.ask(uid, cid, sid, "Who called?")
        self.assertIn("WARNING", rag.history(uid, cid, sid)[-1][1])
        other, other_case = self.make()
        with self.assertRaises(PermissionError):
            rag.history(other, cid, sid)
        with self.assertRaises(PermissionError):
            rag.history(other, other_case, sid)

    def test_page(self):
        REPLY["text"] = "Information is not available [S1]."
        uid, _ = self.make()
        page = ChatPage(uid)
        page.refresh(); page.input.setText("என்ன தகவல் உள்ளது?"); page.send_button.click()
        end = time.time() + 20
        while page.future and time.time() < end:
            app.processEvents(); time.sleep(0.05)
        self.assertIn("Information is not available", page.log.toPlainText())
