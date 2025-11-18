# __init__.py (или main.py)
import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QColorDialog
from view import CanvasView
from model import DrawSettings, FigureStorage

class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("main.ui", self)
        self.setWindowTitle("Paint")

        # 1) модель и хранилище
        self.settings = DrawSettings()
        self.storage  = FigureStorage()

        # 2) найти плейсхолдер из .ui
        host: QWidget = self.findChild(QWidget, "canvas")
        if host is None:
            raise RuntimeError("В .ui нет QWidget с objectName='canvas'")

        # 3) вставить CanvasView внутрь host
        self.canvas = CanvasView(host)
        lay = host.layout()
        if lay is None:
            lay = QVBoxLayout(host)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
        lay.addWidget(self.canvas)

        # 4) привязать модель
        self.canvas.bind_model(self.settings, self.storage)

        # 5) привязать инструменты из .ui
        self._wire_tools()

        # 6) стартовый инструмент
        self.settings.tool = "line"
        self.settings.broadcast()

    def _wire_tools(self):
        """Пример привязки виджетов из .ui к модели. Переименуй objectName под свои."""
        # Кнопки инструментов:
        btnPoint = self.findChild(QWidget, "btnPoint")   # QPushButton
        btnLine  = self.findChild(QWidget, "btnLine")    # QPushButton
        if btnPoint:
            btnPoint.clicked.connect(lambda: setattr(self.settings, "tool", "point"))
        if btnLine:
            btnLine.clicked.connect(lambda: setattr(self.settings, "tool", "line"))

        # Очистка холста:
        btnClear = self.findChild(QWidget, "btnClear")   # QPushButton
        if btnClear:
            btnClear.clicked.connect(self.storage.clear_all)

        # Толщина пера:
        spinWidth = self.findChild(QWidget, "spinPenWidth")  # QSpinBox
        if spinWidth:
            spinWidth.valueChanged.connect(lambda v: setattr(self.settings, "pen_width", int(v)))

        # Радиус точки:
        spinRadius = self.findChild(QWidget, "spinRadius")   # QSpinBox
        if spinRadius:
            spinRadius.valueChanged.connect(lambda v: setattr(self.settings, "radius", int(v)))

        # Цвет пера:
        btnColor = self.findChild(QWidget, "btnPenColor")  # QPushButton
        if btnColor:
            btnColor.clicked.connect(self._pick_pen_color)

        # Пример с QAction (если у тебя тулбар с actions):
        actPoint = self.findChild(QWidget, "actionPoint")  # QAction
        actLine  = self.findChild(QWidget, "actionLine")   # QAction
        if actPoint:
            actPoint.triggered.connect(lambda: setattr(self.settings, "tool", "point"))
        if actLine:
            actLine.triggered.connect(lambda: setattr(self.settings, "tool", "line"))

    def _pick_pen_color(self):
        col = QColorDialog.getColor(parent=self)
        if col.isValid():
            self.settings.pen_color = col.name()  # '#rrggbb'

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Main()
    w.show()
    sys.exit(app.exec())
