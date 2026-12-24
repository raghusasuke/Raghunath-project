from PySide6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QPushButton, QStackedWidget)
from app.db.database import check_db

# (title, stage that delivers it)
PAGES = [("Dashboard", 1), ("Cases", 2), ("Evidence Manager", 3), ("File Analysis", 4),
         ("AI Investigation Chat", 6), ("Intelligence Analysis", 5), ("Reports", 7),
         ("Audit Logs", 8), ("Settings", 8), ("Logout", 2)]

STYLE = """
QWidget { background:#0a1628; color:#dce8f5; font-family:'Segoe UI'; font-size:14px; }
#side, #side QWidget { background:#0f2038; }
QPushButton { padding:10px 14px; border:0; border-radius:6px; text-align:left; }
QPushButton:hover:enabled { background:#173255; }
QPushButton:checked, #action { background:#14457a; color:#5ee7ff; }
QPushButton:disabled { color:#60758f; }
#title { font-size:24px; font-weight:600; color:#5ee7ff; }
"""

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Investigation Chat & CoWork System")
        self.resize(1100, 700)
        self.setStyleSheet(STYLE)
        root, side, self.stack = QWidget(), QWidget(objectName="side"), QStackedWidget()
        layout, nav = QHBoxLayout(root), QVBoxLayout(side)
        self.buttons = {}
        for title, stage in PAGES:
            b = QPushButton(title)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setEnabled(stage == 1)
            if stage > 1:
                b.setText(f"{title}  · Stage {stage}")
            nav.addWidget(b)
            self.buttons[title] = b
        nav.addStretch()
        page = QWidget()
        body = QVBoxLayout(page)
        body.addWidget(QLabel("Dashboard", objectName="title"))
        self.status = QLabel(wordWrap=True)
        body.addWidget(self.status)
        check = QPushButton("Check database", objectName="action")
        check.clicked.connect(self.refresh)
        body.addWidget(check)
        body.addStretch()
        self.check_button = check
        self.stack.addWidget(page)
        self.buttons["Dashboard"].setChecked(True)
        self.buttons["Dashboard"].clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(side)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.refresh()

    def refresh(self):
        self.status.setText(check_db()[1])
