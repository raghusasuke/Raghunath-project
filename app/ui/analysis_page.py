from pathlib import Path
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPlainTextEdit
from app.core import cases, evidence
from app.parsers import importer
from app.ui.pages import guard, button, grid, fill

class AnalysisPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid = uid
        box = QVBoxLayout(self)
        box.addWidget(QLabel("File Analysis", objectName="title"))
        self.case, self.file, self.kind = QComboBox(), QComboBox(), QComboBox()
        self.kind.addItems(["Choose record type", *importer.MODELS])
        box.addWidget(self.case); box.addWidget(self.file)
        row = QHBoxLayout(); box.addLayout(row)
        row.addWidget(self.kind)
        self.parse_button = button("Parse file", self.parse, row)
        self.summary = QPlainTextEdit(readOnly=True); self.summary.setMaximumHeight(140)
        box.addWidget(self.summary)
        self.table = grid(["Source", "Type", "Original values (first 500)"])
        box.addWidget(self.table)
        self.case.currentIndexChanged.connect(lambda _: self.load_files())
        self.file.currentIndexChanged.connect(lambda _: self.load_records())

    @staticmethod
    def reload(combo, items):
        current = combo.currentData()
        combo.blockSignals(True); combo.clear()
        for label, data in items:
            combo.addItem(label, data)
        combo.setCurrentIndex(max(0, combo.findData(current)) if items else -1)
        combo.blockSignals(False)

    def refresh(self):
        def run():
            self.reload(self.case, [(f"{c.crime_number} | {c.police_station}", c.id)
                                    for c in cases.list_cases(self.uid)])
            self.load_files()
        guard(self, run)

    def load_files(self):
        def run():
            c = self.case.currentData()
            rows = [] if c is None else evidence.list_evidence(self.uid, c)
            self.reload(self.file, [(f"{Path(r.path).name} ({r.status})", r.id) for r in rows])
            self.load_records()
        guard(self, run)

    def load_records(self):
        def run():
            self.summary.clear()
            c, f = self.case.currentData(), self.file.currentData()
            rows = [] if f is None else importer.records(self.uid, c, f)
            fill(self.table, [(ref, kind, ", ".join(f"{k}={v}" for k, v in raw.items())) for ref, kind, raw in rows])
        guard(self, run)

    def parse(self):
        def run():
            if self.file.currentData() is None:
                raise ValueError("Select an evidence file.")
            if self.kind.currentText() not in importer.MODELS:
                raise ValueError("Choose the record type.")
            s = importer.parse(self.uid, self.case.currentData(), self.file.currentData(), self.kind.currentText())
            self.load_records()
            self.summary.setPlainText("\n".join([
                f"Imported: {s['imported']}   Rejected: {len(s['rejected'])}",
                *s["warnings"], *s["rejected"][:200]]))
        guard(self, run)
