from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                               QMessageBox, QAbstractItemView)
from app.core import cases, evidence
from app.ui.pages import guard, button, grid, fill

class EvidencePage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid, self.ids = uid, []
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Evidence Manager", objectName="title"))
        self.case = QComboBox(); box.addWidget(self.case)
        self.case.currentIndexChanged.connect(lambda _: self.load())
        row = QHBoxLayout(); box.addLayout(row)
        self.scan_button = button("Scan folder", self.scan, row)
        self.verify_button = button("Verify integrity", self.verify, row)
        self.confirm_button = button("Confirm selected for parsing", self.confirm, row)
        self.message = QLabel(wordWrap=True); box.addWidget(self.message)
        self.table = grid(["File", "Type", "Bytes", "Status", "SHA-256"])
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        box.addWidget(self.table)

    def refresh(self):
        def run():
            current = self.case.currentData()
            self.case.blockSignals(True)
            self.case.clear()
            for c in cases.list_cases(self.uid):
                self.case.addItem(f"{c.crime_number} | {c.police_station}", c.id)
            self.case.setCurrentIndex(max(0, self.case.findData(current)) if self.case.count() else -1)
            self.case.blockSignals(False)
            self.load()
        guard(self, run)

    def case_id(self):
        if self.case.currentData() is None:
            raise ValueError("Create a case first.")
        return self.case.currentData()

    def load(self):
        def run():
            self.message.clear()
            rows = [] if self.case.currentData() is None else evidence.list_evidence(self.uid, self.case_id())
            self.ids = [r.id for r in rows]
            fill(self.table, [(Path(r.path).name, Path(r.path).suffix.lower(), r.size_bytes, r.status, r.sha256)
                              for r in rows])
            for i, r in enumerate(rows):
                self.table.item(i, 0).setToolTip(r.path)
            self.table.clearSelection()
        guard(self, run)

    def work(self, fn):
        def run():
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                text = fn(self.case_id())
            finally:
                QApplication.restoreOverrideCursor()
            self.load()
            self.message.setText(text)
        guard(self, run)

    def scan(self):
        self.work(lambda c: "Scan done: {} new file(s), {} skipped (links or unreadable).".format(
            *evidence.scan(self.uid, c)))

    def verify(self):
        def run(c):
            bad = evidence.verify(self.uid, c)
            return f"WARNING: {bad} file(s) modified, missing or unreadable." if bad else \
                "All recorded files match their SHA-256 hashes."
        self.work(run)

    def ask(self, count):
        return QMessageBox.question(self, "Confirm", f"Approve {count} file(s) for parsing?") == QMessageBox.Yes

    def confirm(self):
        def run():
            ids = [self.ids[i.row()] for i in self.table.selectionModel().selectedRows()]
            if not ids:
                raise ValueError("Select at least one file.")
            if self.ask(len(ids)):
                self.work(lambda c: "{} approved, {} not eligible.".format(*evidence.confirm(self.uid, c, ids)))
        guard(self, run)
