from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QLineEdit, QPlainTextEdit
from app.ai import rag
from app.core import cases
from app.ui.pages import guard, button
from app.ui.analysis_page import AnalysisPage

POOL = ThreadPoolExecutor(max_workers=1)  # outlives the page, so auto-lock is safe mid-answer

class ChatPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid, self.future = uid, None
        box = QVBoxLayout(self)
        box.addWidget(QLabel("AI Investigation Chat", objectName="title"))
        box.addWidget(QLabel("Gemini sends your question and case sources to Google. Free-tier content may improve Google products. Verify answers against the evidence.", wordWrap=True))
        self.case, self.session = QComboBox(), QComboBox()
        box.addWidget(self.case)
        row = QHBoxLayout(); box.addLayout(row)
        row.addWidget(self.session, 1)
        self.new_button = button("New chat", lambda: self.session.setCurrentIndex(0), row)
        self.log = QPlainTextEdit(readOnly=True); box.addWidget(self.log)
        row = QHBoxLayout(); box.addLayout(row)
        self.input = QLineEdit(placeholderText="Ask in English or தமிழ்"); row.addWidget(self.input, 1)
        self.send_button = button("Send", self.send, row)
        self.input.returnPressed.connect(self.send)
        self.timer = QTimer(self, interval=200); self.timer.timeout.connect(self.poll)
        self.case.currentIndexChanged.connect(lambda _: self.load_sessions())
        self.session.currentIndexChanged.connect(lambda _: self.load_log())

    def refresh(self):
        if self.future: return
        def run():
            AnalysisPage.reload(self.case, [(f"{c.crime_number} | {c.police_station}", c.id)
                                            for c in cases.list_cases(self.uid)])
            self.load_sessions()
        guard(self, run)

    def load_sessions(self, select=None):
        def run():
            c = self.case.currentData()
            items = [("New conversation", 0)] + [(t, i) for i, t in (rag.sessions(self.uid, c) if c else [])]
            if select:
                self.session.blockSignals(True); self.session.clear()
                for label, data in items: self.session.addItem(label, data)
                self.session.setCurrentIndex(self.session.findData(select)); self.session.blockSignals(False)
            else:
                AnalysisPage.reload(self.session, items)
            self.load_log()
        guard(self, run)

    def load_log(self):
        def run():
            self.log.clear()
            if not self.session.currentData(): return
            for role, content, cites in rag.history(self.uid, self.case.currentData(), self.session.currentData()):
                refs = "".join(f"\n  [{t}] {label}" for t, label in sorted((cites or {}).items()))
                self.log.appendPlainText(f"{'You' if role == 'user' else 'Assistant'}: {content}{refs}\n")
        guard(self, run)

    def busy(self, on):
        for w in (self.case, self.session, self.new_button, self.input, self.send_button):
            w.setEnabled(not on)

    def send(self):
        def run():
            if self.case.currentData() is None:
                raise ValueError("Create a case first.")
            question = self.input.text().strip()
            if not question:
                raise ValueError("Type a question.")
            self.future = POOL.submit(rag.ask, self.uid, self.case.currentData(),
                                      self.session.currentData() or None, question)
            self.busy(True); self.log.appendPlainText("Working on the Gemini API..."); self.timer.start()
        if not self.future: guard(self, run)

    def poll(self):
        if not self.future.done(): return
        self.timer.stop()
        future, self.future = self.future, None
        self.busy(False)
        def run():
            session_id = future.result()
            self.input.clear()
            self.load_sessions(session_id)
        guard(self, run)
        if future.exception(): self.load_log()
