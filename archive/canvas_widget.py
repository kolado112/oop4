from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QPainter, QMouseEvent

class CanvasWidget(QWidget):
    # сигналы, которые view посылает контроллеру
    request_add = pyqtSignal(str, int, int)        # tool_name, x, y
    request_toggle_select = pyqtSignal(int, int)   # x, y
    request_move = pyqtSignal(int, int)            # dx, dy

    def __init__(self, storage, settings, parent=None):
        super().__init__(parent)
        self.storage = storage      # view читает модель только для рисования/ховера
        self.settings = settings
        self.setMouseTracking(True)
        self._last_mouse_pos = None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for fig in self.storage.get_all():
            fig.draw(painter)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        self._last_mouse_pos = pos
        # проверка попадания в фигуру — view сигнализирует контроллеру
        for fig in reversed(self.storage.get_all()):
            if fig.hit_test(pos.x(), pos.y()):
                self.request_toggle_select.emit(pos.x(), pos.y())
                return
        # если ничего не попало — запрос на создание
        tool = self.settings.tool
        if tool:
            self.request_add.emit(tool, pos.x(), pos.y())

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position().toPoint()
        if event.buttons() & Qt.MouseButton.LeftButton:
            if self._last_mouse_pos is None:
                self._last_mouse_pos = pos
            dx = pos.x() - self._last_mouse_pos.x()
            dy = pos.y() - self._last_mouse_pos.y()
            self._last_mouse_pos = pos
            self.request_move.emit(dx, dy)
        else:
            # hover: изменить курсор, используя модель для попадания
            if any(fig.hit_test(pos.x(), pos.y()) for fig in self.storage.get_all()):
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):
        self._last_mouse_pos = None