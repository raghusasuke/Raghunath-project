from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QDateEdit,
    QPlainTextEdit, QFormLayout, QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, QAbstractItemView)
from app.core import cases
from app.reports import service as report_service

def guard(widget, fn):
    """Run an action and show a safe message instead of crashing."""
    try:
        return fn()
    except (ValueError, PermissionError) as exc:
        QMessageBox.warning(widget, "Not done", str(exc))
    except Exception as exc:
        QMessageBox.critical(widget, "Error", f"Operation failed ({type(exc).__name__}).")

def button(text, slot, layout):
    b = QPushButton(text, objectName="action")
    b.clicked.connect(lambda: slot())
    layout.addWidget(b)
    return b

def grid(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.horizontalHeader().setStretchLastSection(True)
    return t

def fill(t, rows):
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            t.setItem(r, c, QTableWidgetItem(str(value)))

def stamp(rows):
    return [(at.astimezone().strftime("%d-%m-%Y %H:%M"), action.replace("_", " ")) for at, action in rows]

class Dashboard(QWidget):
    def __init__(self, uid, go_cases):
        super().__init__()
        self.uid = uid
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Dashboard", objectName="title"))
        self.stats = QLabel(wordWrap=True)
        box.addWidget(self.stats)
        box.addWidget(QLabel("Recent activity"))
        self.activity = grid(["When", "Action"])
        box.addWidget(self.activity)
        box.addWidget(QLabel("Recent reports"))
        self.recent = grid(["Case", "Type", "Version"])
        box.addWidget(self.recent)
        row = QHBoxLayout(); box.addLayout(row)
        button("New / open case", go_cases, row)
        button("Refresh", self.refresh, row)

    def refresh(self):
        def run():
            stats, activity = cases.dashboard(self.uid)
            self.stats.setText("     ".join(f"{k}: {v}" for k, v in stats.items()))
            fill(self.activity, stamp(activity))
            fill(self.recent, [r[1:4] for r in report_service.recent(self.uid, 5)])
        guard(self, run)

class Cases(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid, self.folder, self.ids = uid, "", []
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Cases", objectName="title"))
        form = QFormLayout(); box.addLayout(form)
        self.number, self.station, self.district = QLineEdit(), QLineEdit(), QLineEdit()
        self.date = QDateEdit(QDate.currentDate(), calendarPopup=True)
        self.date.setMaximumDate(QDate.currentDate())
        self.description = QPlainTextEdit(); self.description.setMaximumHeight(60)
        for label, w in (("Crime number", self.number), ("Incident date", self.date),
                         ("Police station", self.station), ("District", self.district),
                         ("Description", self.description)):
            form.addRow(label, w)
        row = QHBoxLayout(); box.addLayout(row)
        self.folder_button = button("Choose evidence folder", self.choose, row)
        self.create_button = button("Create case", self.create, row)
        self.table = grid(["Crime number", "Station", "District", "Status"])
        box.addWidget(self.table)
        row = QHBoxLayout(); box.addLayout(row)
        button("Open", self.open, row)
        button("Mark completed", lambda: self.mark("completed"), row)
        button("Reopen", lambda: self.mark("active"), row)
        button("Link folder to selected", self.link, row)
        self.detail = QPlainTextEdit(readOnly=True)
        box.addWidget(self.detail)

    def refresh(self):
        def run():
            found = cases.list_cases(self.uid)
            self.ids = [c.id for c in found]
            fill(self.table, [(c.crime_number, c.police_station, c.district, c.status) for c in found])
            self.table.clearSelection()
        guard(self, run)

    def selected(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            raise ValueError("Select a case first.")
        return self.ids[rows[0].row()]

    def choose(self):
        self.folder = QFileDialog.getExistingDirectory(self, "Evidence folder")
        self.folder_button.setText(f"Folder: {self.folder}" if self.folder else "Choose evidence folder")

    def create(self):
        def run():
            cases.create_case(self.uid, self.number.text(), self.date.date().toPython(), self.station.text(),
                              self.district.text(), self.description.toPlainText(), self.folder)
            for w in (self.number, self.station, self.district, self.description):
                w.clear()
            self.folder = ""; self.folder_button.setText("Choose evidence folder")
            self.refresh()
        guard(self, run)

    def show_case(self, case_id):
        c, history = cases.open_case(self.uid, case_id)
        self.detail.setPlainText("\n".join([
            f"{c.crime_number} | {c.police_station}, {c.district} | {c.status}",
            f"Incident date: {c.incident_date:%d-%m-%Y}", f"Folder: {c.evidence_folder or 'not linked'}",
            c.description or "", "", "History:", *[f"{a}  {b}" for a, b in stamp(history)]]))

    def open(self):
        guard(self, lambda: self.show_case(self.selected()))

    def mark(self, status):
        def run():
            case_id = self.selected()
            cases.set_status(self.uid, case_id, status)
            self.refresh(); self.show_case(case_id)
        guard(self, run)

    def link(self):
        def run():
            case_id = self.selected()
            folder = QFileDialog.getExistingDirectory(self, "Evidence folder")
            if folder:
                cases.link_folder(self.uid, case_id, folder)
                self.show_case(case_id)
        guard(self, run)
