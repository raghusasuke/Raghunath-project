from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QLineEdit, QComboBox, QFileDialog)
from app.ai import ollama
from app.core import auth, auditlog
from app.ui.pages import guard, button, grid, fill

class AuditPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid = uid
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Audit Logs", objectName="title"))
        self.table = grid(["When", "User", "Action", "Case ID"]); box.addWidget(self.table)
        button("Refresh", self.refresh, box)
        button("Export CSV", self.export, box)

    def refresh(self):
        def run():
            fill(self.table, auditlog.entries(self.uid))
            self.table.resizeColumnsToContents()
        guard(self, run)

    def export(self):
        def run():
            path, _ = QFileDialog.getSaveFileName(self, "New file", "audit_log.csv", "CSV (*.csv)",
                                                  options=QFileDialog.DontConfirmOverwrite)
            if path:
                auditlog.export(self.uid, path)
                self.refresh()
        guard(self, run)

class SettingsPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid = uid
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Settings", objectName="title"))
        def field(hint, secret=False):
            w = QLineEdit(placeholderText=hint)
            if secret: w.setEchoMode(QLineEdit.Password)
            box.addWidget(w)
            return w
        self.old, self.new = field("Current password", True), field("New password", True)
        button("Change password", self.change, box)
        self.name, self.password = field("New user name"), field("New user password", True)
        self.role = QComboBox(); self.role.addItems([auth.OFFICER, auth.ADMIN]); box.addWidget(self.role)
        self.add_button = button("Add user (Administrator only)", self.add, box)
        button("Check local AI", lambda: guard(self, lambda: self.message.setText(ollama.status())), box)
        self.message = QLabel(wordWrap=True); box.addWidget(self.message)
        box.addStretch()

    def refresh(self):
        self.message.clear()
        for w in (self.old, self.new, self.name, self.password):
            w.clear()

    def change(self):
        def run():
            auth.change_password(self.uid, self.old.text(), self.new.text())
            self.refresh(); self.message.setText("Password changed.")
        guard(self, run)

    def add(self):
        def run():
            auth.add_user(self.uid, self.name.text(), self.password.text(), self.role.currentText())
            self.refresh(); self.message.setText("User added.")
        guard(self, run)
