# paint_mvc.py
# Python 3.11+, PyQt6
from __future__ import annotations
from dataclasses import dataclass, field
import sys, copy
from typing import Optional, List

from PyQt6.QtCore import (
    QObject, pyqtSignal, QSize, QRect, QPoint, Qt
)
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush, QIcon, QAction
)
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QToolButton,
    QButtonGroup, QSpinBox, QLabel, QPushButton, QColorDialog, QFrame,
    QToolBar, QMessageBox
)

# ================================
# ==========   MODEL   ===========
# ================================

@dataclass
class DrawEssentials:
    pen_color:  QColor = field(default_factory=lambda: QColor(1, 1, 1))
    brush_color: QColor = field(default_factory=lambda: QColor(120, 170, 100, 80))
    pen_width:  int    = 2
    radius:     int    = 5

class DrawSettings(QObject):
    penColorChanged   = pyqtSignal(QColor)
    brushColorChanged = pyqtSignal(QColor)
    penWidthChanged   = pyqtSignal(int)
    radiusChanged     = pyqtSignal(int)
    toolChanged       = pyqtSignal(str)
    canvasSizeChanged = pyqtSignal(QSize)

    def __init__(self):
        super().__init__()
        self._ess = DrawEssentials()
        self._tool: Optional[str] = "select"
        self._csize = QSize(0, 0)

    @property
    def ess(self): return self._ess

    @property
    def pen_color(self): return self._ess.pen_color
    @pen_color.setter
    def pen_color(self, c: QColor):
        if c.isValid() and c != self._ess.pen_color:
            self._ess.pen_color = c
            self.penColorChanged.emit(c)

    @property
    def brush_color(self): return self._ess.brush_color
    @brush_color.setter
    def brush_color(self, c: QColor):
        if c.isValid() and c != self._ess.brush_color:
            self._ess.brush_color = c
            self.brushColorChanged.emit(c)

    @property
    def pen_width(self): return self._ess.pen_width
    @pen_width.setter
    def pen_width(self, v: int):
        if v != self._ess.pen_width:
            self._ess.pen_width = v
            self.penWidthChanged.emit(v)

    @property
    def radius(self): return self._ess.radius
    @radius.setter
    def radius(self, v: int):
        if v != self._ess.radius:
            self._ess.radius = v
            self.radiusChanged.emit(v)

    @property
    def tool(self): return self._tool
    @tool.setter
    def tool(self, name: str):
        if name != self._tool:
            self._tool = name
            self.toolChanged.emit(name)

    @property
    def csize(self): return self._csize
    @csize.setter
    def csize(self, s: QSize):
        if s != self._csize:
            self._csize = s
            self.canvasSizeChanged.emit(s)


class Figure(QObject):
    changed = pyqtSignal()  # когда фигура изменилась (перемещение и т.п.)

    tolerance = 5

    def __init__(self, ess: Optional[DrawEssentials] = None):
        super().__init__()
        self._ess = copy.deepcopy(ess) if isinstance(ess, DrawEssentials) else DrawEssentials()
        self._selected = False

    @property
    def ess(self): return self._ess

    def draw(self, painter: QPainter): raise NotImplementedError
    def bounds(self) -> QRect:        raise NotImplementedError

    @property
    def selected(self): return self._selected
    @selected.setter
    def selected(self, v: bool):
        if v != self._selected:
            self._selected = v
            self.changed.emit()

    @staticmethod
    def rect_fits(inner: QRect, outer: QRect) -> bool:
        if inner.isNull(): return True
        return (inner.left() >= outer.left() and inner.top() >= outer.top() and
                inner.right() <= outer.right() and inner.bottom() <= outer.bottom())


class Point(Figure):
    def __init__(self, x: int, y: int, ess: Optional[DrawEssentials] = None):
        super().__init__(ess)
        self.x, self.y = x, y

    def draw(self, painter: QPainter):
        r = max(1, self.ess.radius)
        painter.setPen(QPen(self.ess.pen_color, max(1, self.ess.pen_width)))
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        painter.drawEllipse(QPoint(self.x, self.y), r, r)

    def bounds(self) -> QRect:
        r = max(self.ess.radius, self.tolerance, self.ess.pen_width)
        return QRect(self.x - r, self.y - r, r*2 + 1, r*2 + 1)

    def move_by(self, dx: int, dy: int, canvas: QRect) -> bool:
        nr = self.bounds().translated(dx, dy)
        if self.rect_fits(nr, canvas):
            self.x += dx; self.y += dy
            self.changed.emit()
            return True
        return False


class Line(Figure):
    def __init__(self, x1: int, y1: int, x2: Optional[int] = None, y2: Optional[int] = None,
                 ess: Optional[DrawEssentials] = None):
        super().__init__(ess)
        self.p1 = [x1, y1]
        self.p2 = [x2, y2]
        self.finished = (x2 is not None and y2 is not None)

    def draw(self, painter: QPainter):
        if not self.finished: return
        painter.setPen(QPen(self.ess.pen_color, self.ess.pen_width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPoint(*self.p1), QPoint(*self.p2))

    def continue_with(self, x: int, y: int):
        if not self.finished:
            self.p2 = [x, y]
            self.finished = True
            self.changed.emit()

    def bounds(self) -> QRect:
        x1, y1 = self.p1; x2, y2 = self.p2
        if x2 is None or y2 is None:
            r = max(self.ess.pen_width, self.tolerance)
            return QRect(x1 - r, y1 - r, r*2 + 1, r*2 + 1)
        left, right = sorted([x1, x2])
        top, bottom = sorted([y1, y2])
        r = max(self.ess.pen_width, self.tolerance)
        return QRect(left - r, top - r, (right-left) + r*2 + 1, (bottom-top) + r*2 + 1)

    def move_by(self, dx: int, dy: int, canvas: QRect) -> bool:
        nr = self.bounds().translated(dx, dy)
        if self.rect_fits(nr, canvas):
            self.p1[0]+=dx; self.p1[1]+=dy
            if self.p2[0] is not None: self.p2[0]+=dx; self.p2[1]+=dy
            self.changed.emit()
            return True
        return False


class FigureModel(QObject):
    reset = pyqtSignal()
    figureAdded = pyqtSignal(Figure)
    figureRemoved = pyqtSignal(Figure)
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._list: List[Figure] = []
        self._undo: List[List[Figure]] = []
        self._redo: List[List[Figure]] = []

    def all(self) -> List[Figure]: return self._list

    def _snapshot(self):
        self._undo.append(copy.deepcopy(self._list))
        self._redo.clear()

    def add(self, fig: Figure):
        self._snapshot()
        self._list.append(fig)
        fig.changed.connect(self.changed.emit)
        self.figureAdded.emit(fig)
        self.changed.emit()

    def remove(self, fig: Figure):
        if fig in self._list:
            self._snapshot()
            self._list.remove(fig)
            self.figureRemoved.emit(fig)
            self.changed.emit()

    def clear(self):
        if not self._list: return
        self._snapshot()
        self._list.clear()
        self.reset.emit()
        self.changed.emit()

    def first_hit(self, x: int, y: int) -> Optional[Figure]:
        pt = QRect(x, y, 1, 1)
        for f in reversed(self._list):
            if Figure.rect_fits(pt, f.bounds()):
                return f
        return None

    def undo(self):
        if not self._undo: return
        self._redo.append(copy.deepcopy(self._list))
        self._list = self._undo.pop()
        self.reset.emit(); self.changed.emit()

    def redo(self):
        if not self._redo: return
        self._undo.append(copy.deepcopy(self._list))
        self._list = self._redo.pop()
        self.reset.emit(); self.changed.emit()

# ================================
# =========   TOOLS   ============
# ================================

class ITool:
    def press(self, pos: QPoint, canvasRect: QRect): ...
    def move(self, pos: QPoint, canvasRect: QRect, last_pos: Optional[QPoint]=None,
             buttons: Qt.MouseButton=Qt.MouseButton.NoButton): ...
    def release(self, pos: QPoint, canvasRect: QRect): ...
    def paintOverlay(self, painter: QPainter): ...

class SelectMoveTool(ITool):
    def __init__(self, model: FigureModel):
        self.m = model
        self._dragging = False
        self._active: Optional[Figure] = None

    def press(self, pos, canvasRect):
        hit = self.m.first_hit(pos.x(), pos.y())
        if hit:
            hit.selected = not hit.selected
            self._active = hit if hit.selected else None
            self._dragging = self._active is not None
        else:
            # клик в пустоту — снять выделение
            for f in self.m.all():
                if f.selected: f.selected = False

    def move(self, pos, canvasRect, last_pos=None, buttons=Qt.MouseButton.NoButton):
        if self._dragging and self._active and (buttons & Qt.MouseButton.LeftButton) and last_pos:
            dx = pos.x() - last_pos.x()
            dy = pos.y() - last_pos.y()
            self._active.move_by(dx, dy, canvasRect)

    def release(self, pos, canvasRect):
        self._dragging = False
        self._active = None

    def paintOverlay(self, painter: QPainter): pass


class CreatePointTool(ITool):
    def __init__(self, model: FigureModel, settings: DrawSettings):
        self.m = model
        self.s = settings

    def press(self, pos, canvasRect):
        self.m.add(Point(pos.x(), pos.y(), ess=self.s.ess))

    def move(self, pos, canvasRect, last_pos=None, buttons=Qt.MouseButton.NoButton): pass
    def release(self, pos, canvasRect): pass
    def paintOverlay(self, painter: QPainter): pass


class CreateLineTool(ITool):
    def __init__(self, model: FigureModel, settings: DrawSettings):
        self.m = model
        self.s = settings
        self._draft: Optional[Line] = None

    def press(self, pos, canvasRect):
        if self._draft and not self._draft.finished:
            self._draft.continue_with(pos.x(), pos.y())
            self._draft = None
        else:
            ln = Line(pos.x(), pos.y(), None, None, ess=self.s.ess)
            self.m.add(ln)
            self._draft = ln

    def move(self, pos, canvasRect, last_pos=None, buttons=Qt.MouseButton.NoButton): pass
    def release(self, pos, canvasRect): pass
    def paintOverlay(self, painter: QPainter): pass

# ================================
# ==========   VIEW   ============
# ================================

class CanvasWidget(QFrame):
    def __init__(self, model: FigureModel, settings: DrawSettings, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self._m = model
        self._s = settings
        self._tool: Optional[ITool] = None
        self._last_pos: Optional[QPoint] = None

        self._m.changed.connect(self.update)
        self._m.reset.connect(self.update)
        self._m.figureAdded.connect(lambda _: self.update())
        self._m.figureRemoved.connect(lambda _: self.update())

    def setTool(self, tool: Optional[ITool]):
        self._tool = tool
        self.update()

    def _canvasRect(self) -> QRect:
        return QRect(0, 0, self.width(), self.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._s.csize = self.size()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._tool:
            self._tool.press(e.position().toPoint(), self._canvasRect())
        self._last_pos = e.position().toPoint()

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if self._tool:
            self._tool.move(pos, self._canvasRect(), last_pos=self._last_pos, buttons=e.buttons())
        self._last_pos = pos

        # курсор по наведению
        if not (e.buttons() & Qt.MouseButton.LeftButton):
            hit = self._m.first_hit(pos.x(), pos.y())
            self.setCursor(Qt.CursorShape.PointingHandCursor if hit else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._tool:
            self._tool.release(e.position().toPoint(), self._canvasRect())
        self._last_pos = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # фигуры
        for f in self._m.all():
            f.draw(p)
            if f.selected:
                p.setPen(QPen(Qt.GlobalColor.red, 1, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(f.bounds())

        # оверлей активного инструмента
        if self._tool:
            self._tool.paintOverlay(p)

        p.end()

# ================================
# ========   CONTROLLER   ========
# ================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Paint MVC (PyQt6)")
        self.resize(900, 600)

        # Model / Settings
        self.model = FigureModel()
        self.settings = DrawSettings()

        # Central canvas
        central = QWidget()
        hbox = QHBoxLayout(central); hbox.setContentsMargins(8,8,8,8); hbox.setSpacing(8)
        self.canvas = CanvasWidget(self.model, self.settings, central)
        self.canvas.setFrameStyle(QFrame.Shape.Panel | QFrame.Shadow.Sunken)
        hbox.addWidget(self.canvas, 1)

        # Right panel (settings)
        self.panel = self._buildRightPanel()
        hbox.addWidget(self.panel, 0)

        self.setCentralWidget(central)

        # Tools
        self.tools = {
            "select": SelectMoveTool(self.model),
            "point":  CreatePointTool(self.model, self.settings),
            "line":   CreateLineTool(self.model, self.settings),
        }
        self.setTool("select")

        # Toolbar + actions
        self._buildToolbar()

        # track last sizes to forbid shrink if figures don't fit
        self._last_window_size = self.size()

    # ---- UI
    def _buildRightPanel(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w); v.setSpacing(8)

        # Tool buttons
        v.addWidget(QLabel("Инструменты:"))
        self.btn_select = QToolButton(text="Выделение"); self.btn_select.setCheckable(True)
        self.btn_point  = QToolButton(text="Точка");     self.btn_point.setCheckable(True)
        self.btn_line   = QToolButton(text="Линия");     self.btn_line.setCheckable(True)
        grp = QButtonGroup(w)
        for b in (self.btn_select, self.btn_point, self.btn_line):
            grp.addButton(b)
            v.addWidget(b)
        self.btn_select.clicked.connect(lambda: self.setTool("select"))
        self.btn_point.clicked.connect(lambda: self.setTool("point"))
        self.btn_line.clicked.connect(lambda: self.setTool("line"))

        # Pen width
        v.addWidget(QLabel("Толщина пера:"))
        self.spin_pen = QSpinBox(); self.spin_pen.setRange(1, 50); self.spin_pen.setValue(self.settings.pen_width)
        v.addWidget(self.spin_pen)
        self.spin_pen.valueChanged.connect(lambda v_: setattr(self.settings, "pen_width", v_))

        # Radius
        v.addWidget(QLabel("Радиус точки:"))
        self.spin_radius = QSpinBox(); self.spin_radius.setRange(1, 100); self.spin_radius.setValue(self.settings.radius)
        v.addWidget(self.spin_radius)
        self.spin_radius.valueChanged.connect(lambda v_: setattr(self.settings, "radius", v_))

        # Colors
        v.addWidget(QLabel("Цвет контура:"))
        self.btn_pen = QPushButton("Выбрать цвет")
        v.addWidget(self.btn_pen)
        self.btn_pen.clicked.connect(self._pickPenColor)

        v.addWidget(QLabel("Цвет заливки:"))
        self.btn_brush = QPushButton("Выбрать цвет")
        v.addWidget(self.btn_brush)
        self.btn_brush.clicked.connect(self._pickBrushColor)

        v.addStretch(1)
        return w

    def _buildToolbar(self):
        tb = QToolBar("Правка")
        self.addToolBar(tb)
        act_undo = QAction(QIcon(), "Undo", self); act_undo.setShortcut("Ctrl+Z")
        act_redo = QAction(QIcon(), "Redo", self); act_redo.setShortcut("Ctrl+Y")
        act_clear = QAction("Очистить", self)
        tb.addAction(act_undo); tb.addAction(act_redo); tb.addSeparator(); tb.addAction(act_clear)
        act_undo.triggered.connect(self.model.undo)
        act_redo.triggered.connect(self.model.redo)
        act_clear.triggered.connect(self._clearAll)

    # ---- actions
    def _pickPenColor(self):
        c = QColorDialog.getColor(self.settings.pen_color, self)
        if c.isValid():
            self.settings.pen_color = c

    def _pickBrushColor(self):
        c = QColorDialog.getColor(self.settings.brush_color, self)
        if c.isValid():
            self.settings.brush_color = c

    def _clearAll(self):
        if self.model.all():
            self.model.clear()

    def setTool(self, name: str):
        tool = self.tools.get(name)
        if tool:
            self.canvas.setTool(tool)
            self.settings.tool = name
            # toggle UI buttons to reflect the tool
            self.btn_select.setChecked(name == "select")
            self.btn_point.setChecked(name == "point")
            self.btn_line.setChecked(name  == "line")

    # ---- guard against shrinking when figures don't fit
    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        w, h = self.canvas.width(), self.canvas.height()
        fits = True
        canvas_rect = QRect(0, 0, w, h)
        for f in self.model.all():
            if not f.bounds().isNull() and not Figure.rect_fits(f.bounds(), canvas_rect):
                fits = False; break
        if not fits:
            QMessageBox.information(self, "Размер", "Нельзя уменьшить окно: фигуры не помещаются.")
            self.resize(self._last_window_size)
            return
        self._last_window_size = self.size()

# ================================
# ===========  MAIN  =============
# ================================

def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
