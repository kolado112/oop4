# view.py
from __future__ import annotations
from typing import Any
from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import QWidget

# импортируй свои классы, если лежат в model.py
from model import DrawSettings, FigureStorage, Point, Line

def qcolor_from_hex(hex_color: str) -> QColor:
    try:
        return QColor(hex_color)
    except Exception:
        return QColor("#000000")

class CanvasView(QWidget):
    """
    Канва без собственной логики инструментов.
    Модель (settings, storage) подцепляется позже через bind_model().
    """
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

        # пока модели нет
        self._settings: DrawSettings | None = None
        self._storage:  FigureStorage | None = None

    # === поздняя привязка модели ===
    def bind_model(self, settings: DrawSettings, storage: FigureStorage) -> None:
        self._settings = settings
        self._storage  = storage

        # реакция на изменения
        storage.canvas_updated.connect(self.update)
        settings.pen_color_changed.connect(lambda *_: self.update())
        settings.brush_color_changed.connect(lambda *_: self.update())
        settings.pen_width_changed.connect(lambda *_: self.update())
        settings.radius_changed.connect(lambda *_: self.update())
        settings.tool_changed.connect(lambda *_: self.update())
        settings.csize_changed.connect(lambda *_: self.update())

        # актуальный размер
        settings.csize = (self.width(), self.height())

    # --- события мыши ---
    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if not self._settings or not self._storage:
            return

        pos = e.position().toPoint()
        x, y = pos.x(), pos.y()
        tool = self._settings.tool

        if tool == "point":
            self._storage.add(Point(x, y, self._settings.ess))

        elif tool == "line":
            incomplete = self._storage.get_incomplete()
            if incomplete is None:
                self._storage.add(Line(x, y, None, None, self._settings.ess))
            else:
                self._storage.add(Line(x, y, None, None, self._settings.ess))

    def mouseMoveEvent(self, e) -> None:
        if not self._settings or not self._storage:
            return
        if self._settings.tool != "line":
            return

        pos: QPoint = e.position().toPoint()
        x, y = pos.x(), pos.y()

        incomplete = self._storage.get_incomplete()
        if incomplete is None:
            return

        pts = getattr(incomplete, "points", None)
        if pts and len(pts) >= 2:
            pts[1] = (x, y)  # временная 2-я точка
            self._storage.canvas_updated.emit()

    def resizeEvent(self, e) -> None:
        if self._settings:
            self._settings.csize = (self.width(), self.height())
        super().resizeEvent(e)

    # --- рисование ---
    def paintEvent(self, e) -> None:
        if not self._storage:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        for fig in self._storage.get_all():
            ops: dict[str, Any] = fig.draw_ops()
            t = ops.get("type")
            if t == "point":
                self._paint_point(painter, ops)
            elif t in ("line", "line_temp"):
                self._paint_line(painter, ops)
        painter.end()

    def _paint_point(self, p: QPainter, ops: dict[str, Any]) -> None:
        pos = ops.get("pos", (0, 0))
        pen_hex = ops.get("pen", "#000")
        width = int(ops.get("width", 2))
        color = qcolor_from_hex(pen_hex)
        p.setPen(QPen(color, max(1, width)))
        r = max(2, width)
        p.drawEllipse(pos[0] - r, pos[1] - r, r * 2, r * 2)

    def _paint_line(self, p: QPainter, ops: dict[str, Any]) -> None:
        frm = ops.get("from")
        to  = ops.get("to")
        pen_hex = ops.get("pen", "#000")
        width   = int(ops.get("width", 2))
        color = qcolor_from_hex(pen_hex)
        pen = QPen(color, max(1, width))
        if ops.get("type") == "line_temp":
            pen = QPen(QColor(150, 150, 150), 1)
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        if frm and to and frm[0] is not None and to[0] is not None:
            p.drawLine(frm[0], frm[1], to[0], to[1])
