import os
from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QLineEdit, QPushButton, QStackedWidget)
from app.core.auth import login, record
from app.db.database import check_db
from app.ui.pages import Dashboard, Cases, button, guard
from app.ui.evidence_page import EvidencePage
from app.ui.analysis_page import AnalysisPage
from app.ui.intel_page import IntelPage
from app.ui.chat_page import ChatPage
from app.ui.reports_page import ReportsPage
from app.ui.admin_pages import AuditPage, SettingsPage

STYLE = """
QWidget { background:#0a1628; color:#dce8f5; font-family:'Segoe UI'; font-size:14px; }
#side, #side QWidget { background:#0f2038; }
QLineEdit, QPlainTextEdit, QDateEdit, QTableWidget, QHeaderView::section { background:#10243f; border:1px solid #1d3b63; padding:4px; }
QPushButton { padding:9px 14px; border:0; border-radius:6px; }
QPushButton:hover:enabled { background:#1b5799; }
QPushButton:checked, #action { background:#14457a; color:#5ee7ff; }
QPushButton:disabled { color:#60758f; }
#title { font-size:24px; font-weight:600; color:#5ee7ff; }
"""

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Investigation Chat & CoWork System")
        self.resize(1100, 760)
        self.setStyleSheet(STYLE)
        minutes = max(1, int(os.getenv("AICW_LOCK_MINUTES", "5")))
        self.idle = QTimer(self, singleShot=True, interval=minutes * 60_000)
        self.idle.timeout.connect(lambda: self.lock("Locked after inactivity."))
        QApplication.instance().installEventFilter(self)
        self.uid = None
        self.lock()

    def eventFilter(self, obj, event):
        if self.idle.isActive() and event.type() in (QEvent.KeyPress, QEvent.MouseButtonPress,
                                                     QEvent.MouseMove, QEvent.Wheel):
            self.idle.start()
        return False

    def lock(self, message=""):
        """Also used for logout: discards the workspace and all case data on screen."""
        self.idle.stop()
        if self.uid:
            uid, self.uid = self.uid, None
            guard(self, lambda: record(uid, "session_locked" if "inactivity" in message else "logout"))
        for w in QApplication.topLevelWidgets():  # close open dialogs that may show case data
            if w is not self and w.isVisible() and w.inherits("QDialog"):
                w.close()
        page = QWidget()
        box = QVBoxLayout(page)
        box.setAlignment(Qt.AlignCenter)
        box.addWidget(QLabel("Sign in", objectName="title"))
        self.username = QLineEdit(placeholderText="Username")
        self.password = QLineEdit(placeholderText="Password", echoMode=QLineEdit.Password)
        self.message = QLabel(message or ("" if check_db()[0] else check_db()[1]))
        for w in (self.username, self.password, self.message):
            w.setMinimumWidth(320); box.addWidget(w)
        self.login_button = button("Log in", self.sign_in, box)
        self.password.returnPressed.connect(self.sign_in)
        self.setCentralWidget(page)

    def sign_in(self):
        uid = guard(self, lambda: login(self.username.text(), self.password.text()) or 0)
        if uid:
            self.workspace(uid)
        elif uid == 0:
            self.password.clear()
            self.message.setText("Invalid username or password.")

    def workspace(self, uid):
        root, side, self.stack = QWidget(), QWidget(objectName="side"), QStackedWidget()
        layout, nav = QHBoxLayout(root), QVBoxLayout(side)
        self.dashboard = Dashboard(uid, lambda: self.go(1))
        self.cases = Cases(uid)
        self.evidence = EvidencePage(uid)
        self.analysis = AnalysisPage(uid)
        self.intel = IntelPage(uid)
        self.chat = ChatPage(uid)
        self.reports = ReportsPage(uid)
        self.audit = AuditPage(uid)
        self.settings = SettingsPage(uid)
        self.uid = uid
        self.buttons = {}
        for index, (title, page) in enumerate((("Dashboard", self.dashboard), ("Cases", self.cases), ("Evidence Manager", self.evidence), ("File Analysis", self.analysis), ("Intelligence Analysis", self.intel), ("AI Investigation Chat", self.chat), ("Reports", self.reports), ("Audit Logs", self.audit), ("Settings", self.settings))):
            self.stack.addWidget(page)
            b = QPushButton(title, checkable=True, autoExclusive=True)
            b.clicked.connect(lambda _=False, i=index: self.go(i))
            nav.addWidget(b); self.buttons[title] = b
        out = QPushButton("Logout")
        out.clicked.connect(lambda: self.lock("Logged out."))
        nav.addWidget(out); self.buttons["Logout"] = out
        nav.addStretch()
        layout.addWidget(side); layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.go(0)
        self.idle.start()

    def go(self, index):
        self.stack.setCurrentIndex(index)
        list(self.buttons.values())[index].setChecked(True)
        self.stack.currentWidget().refresh()
