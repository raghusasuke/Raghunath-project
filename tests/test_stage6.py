import tests.mongo_fixture  # isolated MongoDB test backend
import json, os, threading, time, unittest, uuid
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from PySide6.QtWidgets import QApplication
from app.ai import ollama, rag
from app.core import auth, cases, evidence
from app.db.database import init_db
from app.parsers import importer
from app.ui.chat_page import ChatPage

app = QApplication.instance() or QApplication([])
REPLY = {"text": "Two calls are recorded [S1]."}

class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = {"embeddings": [[1.0, 0.0]] * len(body["input"])} if "input" in body \
            else {"message": {"content": REPLY["text"]}}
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
        os.environ["AICW_OLLAMA_URL"] = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); os.environ.pop("AICW_OLLAMA_URL")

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

    def test_local_only(self):
        for key, value in (("AICW_OLLAMA_URL", "http://example.com"), ("AICW_CHAT_MODEL", "x:120b-cloud")):
            old = os.environ.get(key); os.environ[key] = value
            try:
                with self.assertRaises(ValueError):
                    ollama.settings()
            finally:
                os.environ.pop(key) if old is None else os.environ.update({key: old})

    def test_page(self):
        REPLY["text"] = "Information is not available [S1]."
        uid, _ = self.make()
        page = ChatPage(uid)
        page.refresh(); page.input.setText("என்ன தகவல் உள்ளது?"); page.send_button.click()
        end = time.time() + 20
        while page.future and time.time() < end:
            app.processEvents(); time.sleep(0.05)
        self.assertIn("Information is not available", page.log.toPlainText())
