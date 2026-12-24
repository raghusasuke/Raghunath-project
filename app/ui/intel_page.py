from PySide6.QtCharts import QChart, QChartView, QBarSeries, QBarSet, QBarCategoryAxis, QValueAxis
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox
from app.analysis.indicators import analyse
from app.core import cases
from app.ui.pages import guard, button, grid, fill
from app.ui.analysis_page import AnalysisPage

NOTE = ("Unverified indicators: check each against its source rows. A match or spike is not proof of "
        "wrongdoing. Totals combine all imported files, so overlapping files are counted twice.")

class IntelPage(QWidget):
    def __init__(self, uid):
        super().__init__()
        self.uid, self.result = uid, {}
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Intelligence Analysis", objectName="title"))
        box.addWidget(QLabel(NOTE, wordWrap=True))
        self.case, self.view = QComboBox(), QComboBox()
        box.addWidget(self.case)
        row = QHBoxLayout(); box.addLayout(row)
        row.addWidget(self.view, 1)
        self.run_button = button("Analyse", self.run, row)
        self.chart = QChartView(); self.chart.setMinimumHeight(260); box.addWidget(self.chart)
        self.table = grid(["Result"]); box.addWidget(self.table)
        self.view.currentTextChanged.connect(lambda _: self.show_view())
        self.case.currentIndexChanged.connect(lambda _: self.clear())

    def refresh(self):
        def run():
            AnalysisPage.reload(self.case, [(f"{c.crime_number} | {c.police_station}", c.id)
                                            for c in cases.list_cases(self.uid)])
            self.clear()  # never show results that may be stale or from another case
        guard(self, run)

    def clear(self):
        self.result = {}
        self.view.clear()
        self.table.setRowCount(0)
        self.chart.setChart(QChart())

    def run(self):
        def go():
            if self.case.currentData() is None:
                raise ValueError("Create a case first.")
            result = analyse(self.uid, self.case.currentData())
            self.clear()
            self.result = result
            self.view.addItems(list(result))
        guard(self, go)

    def show_view(self):
        if self.view.currentText() not in self.result:
            return
        headers, rows, data = self.result[self.view.currentText()]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        fill(self.table, rows)
        self.table.resizeColumnsToContents()
        chart = QChart()
        chart.setTheme(QChart.ChartThemeBlueCerulean)
        chart.legend().hide()
        chart.setTitle(self.view.currentText() if data else "No chart for this view")
        if data:
            values = QBarSet("Value"); values.append([v for _, v in data])
            series = QBarSeries(); series.append(values); chart.addSeries(series)
            x = QBarCategoryAxis(); x.append([k for k, _ in data])
            y = QValueAxis(); y.setRange(0, max(1, max(v for _, v in data))); y.setLabelFormat("%.0f")
            for axis, side in ((x, Qt.AlignBottom), (y, Qt.AlignLeft)):
                chart.addAxis(axis, side); series.attachAxis(axis)
        self.chart.setChart(chart)
