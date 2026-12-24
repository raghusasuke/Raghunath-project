from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QLineEdit, QPlainTextEdit
from app.core import cases
from app.reports import service
from app.ui.pages import guard, button, grid, fill
from app.ui.analysis_page import AnalysisPage

class ReportsPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid, self.ids = uid, []
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Reports", objectName="title"))
        self.case, self.kind, self.fmt = QComboBox(), QComboBox(), QComboBox()
        for key, label in service.KINDS.items():
            self.kind.addItem(label, key)
        self.fmt.addItems(list(service.FORMATS))
        self.recipient = QLineEdit(placeholderText="Recipient (letters and emails)")
        self.notes = QPlainTextEdit(placeholderText="Notes, or the text of the letter or email")
        self.notes.setMaximumHeight(100)
        for w in (self.case, self.kind, self.recipient, self.notes):
            box.addWidget(w)
        row = QHBoxLayout(); box.addLayout(row)
        row.addWidget(self.fmt)
        self.generate_button = button("Generate", self.generate, row)
        self.open_button = button("Open selected", self.open, row)
        self.message = QLabel(wordWrap=True); box.addWidget(self.message)
        self.table = grid(["Case", "Type", "Version", "File"]); box.addWidget(self.table)

    def refresh(self):
        def run():
            AnalysisPage.reload(self.case, [(f"{c.crime_number} | {c.police_station}", c.id)
                                            for c in cases.list_cases(self.uid)])
            rows = service.recent(self.uid)
            self.ids = [r[0] for r in rows]
            fill(self.table, [r[1:] for r in rows])
            self.table.clearSelection()
        guard(self, run)

    def generate(self):
        def run():
            if self.case.currentData() is None:
                raise ValueError("Create a case first.")
            path = service.generate(self.uid, self.case.currentData(), self.kind.currentData(),
                                    self.fmt.currentText(), self.recipient.text(), self.notes.toPlainText())
            self.refresh()
            self.message.setText(f"Saved: {path}")
        guard(self, run)

    def launch(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            raise ValueError(f"No program could open {path}")

    def open(self):
        def run():
            rows = self.table.selectionModel().selectedRows()
            if not rows:
                raise ValueError("Select a report first.")
            self.launch(service.report_path(self.uid, self.ids[rows[0].row()]))
        guard(self, run)
