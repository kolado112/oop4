from dataclasses import dataclass, field
import sys
import os
import json
from PyQt6 import uic
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtWidgets import *
import copy

@dataclass
class DrawEssentials:
    pen_color: QColor = field(default_factory=lambda: QColor(1, 1, 1))
    brush_color: QColor = field(default_factory=lambda: QColor(120, 170, 100, 80))
    pen_width: int = 2
    radius: int = 5

class DrawSettings(QObject):   # убираем наследование от DrawEssentials — используем composition
    penColorChanged   = pyqtSignal(QColor)
    brushColorChanged = pyqtSignal(QColor)
    penWidthChanged   = pyqtSignal(int)
    toolChanged       = pyqtSignal(str)
    radiusChanged     = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        # хранить dataclass как внутренний объект
        self._ess = DrawEssentials()

        self.__tool = None
        self.__csize = QSize(0, 0)

    # --- делегируем свойства на self._ess ---
    @property
    def ess(self): return self._ess

    @property
    def pen_color(self): return self._ess.pen_color
    @pen_color.setter
    def pen_color(self, color: QColor):
        if isinstance(color, QColor) and color.isValid() and color != self._ess.pen_color:
            self._ess.pen_color = color
            print(f"Pen color changed to {color.name()}")
            self.penColorChanged.emit(color)

    @property
    def brush_color(self): return self._ess.brush_color
    @brush_color.setter
    def brush_color(self, color: QColor):
        if isinstance(color, QColor) and color.isValid() and color != self._ess.brush_color:
            self._ess.brush_color = color
            print(f"Brush color changed to {color.name()}")
            self.brushColorChanged.emit(color)

    @property
    def pen_width(self): return self._ess.pen_width
    @pen_width.setter
    def pen_width(self, width: int):
        if width != self._ess.pen_width:
            self._ess.pen_width = width
            print(f"Pen width changed to {width}")
            self.penWidthChanged.emit(width)

    @property
    def radius(self): return self._ess.radius
    @radius.setter
    def radius(self, r: int):
        if r != self._ess.radius:
            self._ess.radius = r
            print(f"Radius changed to {r}")
            self.radiusChanged.emit(r)

    @property
    def tool(self): return self.__tool
    @tool.setter
    def tool(self, t: str):
        if t != self.__tool:
            self.__tool = t
            print(f"Tool changed to {t}")
            self.toolChanged.emit(t)

    @property
    def csize(self): return self.__csize
    @csize.setter
    def csize(self, csize):
        """
        Принимает QSize или (w,h). Всегда сохраняет QSize.
        """
        new_size = None
        if isinstance(csize, QSize):
            new_size = csize
        elif isinstance(csize, (tuple, list)) and len(csize) == 2:
            new_size = QSize(int(csize[0]), int(csize[1]))
        else:
            return
        if new_size != self.__csize:
            self.__csize = new_size
            print(f"Canvas csize changed to {new_size.width(), new_size.height()}")
            # можно добавить сигнал для размера холста

    def broadcast(self):
        """Отправить текущее состояние всем подписчикам UI один раз."""
        self.penColorChanged.emit(self._ess.pen_color)
        self.brushColorChanged.emit(self._ess.brush_color)
        self.penWidthChanged.emit(self._ess.pen_width)
        self.toolChanged.emit(self.__tool)
        self.radiusChanged.emit(self._ess.radius)

class FigureStorage(QObject):
    canvas_updated = pyqtSignal()    # эмитит при обновлении холста

    def __init__(self):
        super().__init__()
        self.__figures = []

    def add(self, figure):
        # добавление либо продолжение незавершённой фигуры
        incomplete = self.get_incomplete()
        if incomplete and type(incomplete) == type(figure):
            # завершаем ранее начатую фигуру того же типа
            incomplete.continue_drawing_point(figure.points[0][0], figure.points[0][1])
            print("Figure continued:", incomplete)
            self.canvas_updated.emit()
            return
        elif incomplete:
            QMessageBox.information(None, "info", "Откат незавершённой фигуры.")
            self.delete(incomplete)
        else:
            self.__figures.append(figure)
            print("Figure added:", figure)
            self.canvas_updated.emit()

    def get_all(self):
        return self.__figures

    def get_incomplete(self):
        for fig in self.__figures:
            if getattr(fig, "finished", True) is False:
                return fig
        return None
    
    def delete(self, figure):
        if figure in self.__figures:
            self.__figures.remove(figure)
            print("Figure deleted:", figure)
            self.canvas_updated.emit()

    def clear_all(self):
        self.__figures.clear()
        print("Storage cleared")
        self.canvas_updated.emit()

class Figure(QObject):
    tolerance = 5  # допустимое отклонение
    """Базовый класс для всех фигур. Хранит snapshot стилей (ess)."""
    def __init__(self, ess: DrawEssentials | None = None):
        super().__init__()
        if isinstance(ess, DrawEssentials):
            # snapshot по умолчанию — чтобы каждая фигура имела свои настройки
            self._ess = copy.deepcopy(ess)
        else:
            self._ess = DrawEssentials()
        
        self._selected = False
        self._old_pen_color = None
        self._old_brush_color = None

    @property
    def ess(self) -> DrawEssentials:
        return self._ess

    @ess.setter
    def ess(self, value: DrawEssentials):
        if isinstance(value, DrawEssentials):
            self._ess = value

    def draw(self, painter: QPainter):
        raise NotImplementedError("draw must be implemented by subclasses")

    def bounds(self) -> QRect:
        """Возвращает QRect с областью, которую занимает фигура (включая толщину пера).
        """
        raise NotImplementedError
    
    @property
    def selected(self) -> bool:
        return self._selected
    @selected.setter
    def selected(self, value: bool):
        # false - > true - выделена
        if value == True and self._selected == False:
            self._selected = value
            self._old_pen_color = self._ess.pen_color
            self._old_brush_color = self._ess.brush_color
            
            self._ess.pen_color = QColor(255, 0, 0)
            self._ess.brush_color = QColor(255, 0, 0, 100)
        elif value == False and self._selected == True:
            self._selected = value
            self._ess.pen_color = self._old_pen_color
            self._ess.brush_color = self._old_brush_color

    #универсальная проверка bounds
    @staticmethod
    def is_fit_in_bounds(rect1: QRect, rect2: QRect) -> bool:
        b = rect1
        if b.isNull():
            return True
        return (b.left() >= rect2.left() and
                b.top() >= rect2.top() and
                b.right() <= rect2.right() and
                b.bottom() <= rect2.bottom())

    def hit_test(self, x: int, y: int) -> bool:
        """Проверяет, попадает ли точка (x, y) ч\з bounds в фигуру."""
        xy_bounds = QRect(x, y, 1, 1)
        return self.is_fit_in_bounds(xy_bounds, QRect(self.bounds()))

class Point(Figure):
    def __init__(self, x: int, y: int, ess: DrawEssentials | None = None):
        super().__init__(ess)
        self.__x = x
        self.__y = y
        
    radius = 1
    pen_width = 2

    @property
    def x(self): return self.__x
    @property
    def y(self): return self.__y

    def draw(self, painter: QPainter):
        pen = QPen(self._ess.pen_color, self.pen_width)
        brush = QBrush()
        painter.setPen(pen)
        painter.setBrush(brush)
        painter.drawEllipse(QPoint(self.__x, self.__y), self.radius, self.radius)

    # def hit_test(self, x: int, y: int) -> bool:
    #     # простое попадание в точку с некоторым радиусом
    #     hit_radius = self.tolerance
    #     return (self.__x - x) ** 2 + (self.__y - y) ** 2 <= hit_radius ** 2

    def bounds(self) -> QRect:
        r = max(1, self.pen_width, self.tolerance)
        return QRect(self.__x - r, self.__y - r, r * 2 + 1, r * 2 + 1)

    def change_position(self, delta_x: int, delta_y, bounds: QRect = None):
        new_rect = QRect(self.__x + delta_x - self.tolerance,
                         self.__y + delta_y - self.tolerance,
                         self.tolerance * 2 + 1, self.tolerance * 2 + 1)
        if bounds is None or self.is_fit_in_bounds(new_rect, bounds):
            self.__x += delta_x
            self.__y += delta_y

class Line(Figure):
    def __init__(self, x1: int, y1: int, x2: int = None, y2: int = None, ess: DrawEssentials | None = None):
        super().__init__(ess)
        self.points = [[x1, y1], [x2, y2]]
        self.finished = False if x2 is None or y2 is None else True

    def draw(self, painter: QPainter):
        if not self.finished:
            return
        pen = QPen(self._ess.pen_color, self._ess.pen_width)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPoint(self.points[0][0], self.points[0][1]), QPoint(self.points[1][0], self.points[1][1]))

    def continue_drawing_point(self, point_x: int, point_y: int):
        # исправленный цикл
        for p in range(len(self.points)):
            if self.points[p][0] is None or self.points[p][1] is None:
                self.points[p][0] = point_x
                self.points[p][1] = point_y
                if p == len(self.points) - 1:
                    self.finished = True
                break

    # def hit_test(self, x: int, y: int) -> bool:
    #     # простое попадание в линию с некоторым допуском
    #     if not self.finished:
    #         return False
    #     xy_bounds = QRect(x, y, 1, 1)
    #     line_bounds = self.bounds()


    def bounds(self) -> QRect:
        # возвращаем прямоугольник, покрывающий оба конца + запас по толщине пера/tolerance
        x1, y1 = self.points[0]
        x2, y2 = self.points[1]
        if x1 is None or y1 is None:
            return QRect()
        if x2 is None or y2 is None:
            r = max(self._ess.pen_width, self.tolerance)
            return QRect(x1 - r, y1 - r, r * 2 + 1, r * 2 + 1)
        left = min(x1, x2)
        top = min(y1, y2)
        right = max(x1, x2)
        bottom = max(y1, y2)
        r = max(self._ess.pen_width, self.tolerance)
        return QRect(left - r, top - r, (right - left) + r * 2 + 1, (bottom - top) + r * 2 + 1)
    
    def change_position(self, delta_x: int, delta_y, bounds: QRect):
        x1, y1 = self.points[0]
        x2, y2 = self.points[1]
        new_x1 = x1 + delta_x
        new_y1 = y1 + delta_y
        new_x2 = x2 + delta_x
        new_y2 = y2 + delta_y

        if self.is_fit_in_bounds(QRect(min(new_x1, new_x2) - self.tolerance,
                                       min(new_y1, new_y2) - self.tolerance,
                                       abs(new_x2 - new_x1) + self.tolerance * 2 + 1,
                                       abs(new_y2 - new_y1) + self.tolerance * 2 + 1), bounds):
            self.points[0][0] = new_x1
            self.points[0][1] = new_y1
            self.points[1][0] = new_x2
            self.points[1][1] = new_y2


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

class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("main.ui", self)
        self.setWindowTitle("Paint")
        # сохранить предыдущее корректное состояние размеров
        self._last_window_size = self.size()
        self._last_canvas_size = QSize(0, 0)

        #----------------------------------------------- Панель настроек
        self.settings = DrawSettings()
        print("Initial settings:", self.settings.radius)

        # ======  settings -> UI
        self.settings.penColorChanged.connect(
            lambda c: self.outlinecolor.setStyleSheet(f"background-color: {c.name()}"))
        self.settings.brushColorChanged.connect(
            lambda c: self.innercolor.setStyleSheet(f"background-color: {c.name()}"))
        self.settings.penWidthChanged.connect(self.pen_width.setValue)
        self.settings.toolChanged.connect(lambda name: getattr(self, name).setChecked(True)
                                          if hasattr(self, name) else None)
        self.settings.radiusChanged.connect(self.spinBox_radius.setValue)

        # разовое обновление UI
        self.settings.broadcast()

        # ======  UI -> settings
        self.pen_width.valueChanged.connect(lambda v: setattr(self.settings, "pen_width", v))
        self.pushButton_outlinecolor.clicked.connect(
            lambda: setattr(self.settings, "pen_color",
                            QColorDialog.getColor(self.settings.pen_color, self)))
        self.pushButton_innercolor.clicked.connect(
            lambda: setattr(self.settings, "brush_color",
                            QColorDialog.getColor(self.settings.brush_color, self)))
        self.spinBox_radius.valueChanged.connect(lambda v: setattr(self.settings, "radius", v))
        
        for name in ["circle","ellipse","line","rectangle","square","triangle","point"]:
            btn = getattr(self, name, None)
            if btn:
                btn.clicked.connect(lambda checked, n=name: setattr(self.settings, "tool", n))
        
        #----------------------------------------------- Панель рисования
        self.storage = FigureStorage()
        self.canvas = getattr(self, "canvas", None)
        # canvas -> UI
        if self.canvas:
            self.canvas.installEventFilter(self)
            self.canvas.setMouseTracking(True) 
            # подключаемся к сигналам хранилища
            self.storage.canvas_updated.connect(lambda: self.canvas.update())
        # вспомогательное состояние для вычисления дельты при перетаскивании
        self._last_mouse_pos = None

        # UI -> canvas
        # идет обработка событий через eventFilter

        self.show()

    def showEvent(self, event):
        super().showEvent(event)
        # Размер холста только после show:
        if self.canvas:
            self.settings.csize = self.canvas.size()
            # инициализируем "последний корректный" размер только после первого показа
            self._last_canvas_size = self.canvas.size()
            self._last_window_size = self.size()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.canvas:
            new_canvas_size = self.canvas.size()
            # проверяем, помещаются ли все законченные фигуры в новый размер
            w, h = new_canvas_size.width(), new_canvas_size.height()
            fits = True
            for fig in self.storage.get_all():
                # игнорируем незавершённые фигуры при проверке
                if getattr(fig, "finished", True) is False:
                    continue
                if fig.is_fit_in_bounds(QRect(fig.bounds()), QRect(0, 0, w, h)) is False:
                    fits = False
                    break
            if not fits:
                # восстанавливаем предыдущий размер окна/холста и информируем пользователя
                QMessageBox.information(self, "Размер", "Нельзя уменьшить окно: фигуры не помещаются.")
                self.resize(self._last_window_size)
                # восстановим last canvas size (resize вызовет очередной resizeEvent)
                return
            # всё ок — сохраняем размер как последний корректный
            self.settings.csize = new_canvas_size
            self._last_canvas_size = new_canvas_size
            self._last_window_size = self.size()
            


    def eventFilter(self, obj, event):
        if obj is getattr(self, "canvas", None):
            # --- MouseMove: перетаскивание (когда кнопка зажата) и hover (когда нет) ---
            if event.type() == QEvent.Type.MouseMove:
                pos = event.position().toPoint()
                # перемещение выбранных фигур при зажатой левой кнопке
                if event.buttons() & Qt.MouseButton.LeftButton:
                    # вычисляем дельту относительно последней известной позиции мыши
                    if self._last_mouse_pos is None:
                        self._last_mouse_pos = pos
                    dx = pos.x() - self._last_mouse_pos.x()
                    dy = pos.y() - self._last_mouse_pos.y()
                    # обновим последнюю позицию
                    self._last_mouse_pos = pos
                    

                    moved = False
                    for fig in self.storage.get_all():
                        if fig.selected:
                            # корректно строим QRect из QSize
                            canvas_size = self.settings.csize
                            bounds = QRect(0, 0, canvas_size.width(), canvas_size.height())
                            fig.change_position(dx, dy, bounds)
                            moved = True
                    if moved:
                        self.canvas.update()
                        print("Figure(s) moved by", dx, dy)
                        return True
                # hover (без зажатых кнопок) — смена курсора
                else:
                    # при обычном движении без кнопок сбрасываем last pos
                    self._last_mouse_pos = None
                    

                    if any(fig.hit_test(pos.x(), pos.y()) for fig in self.storage.get_all()):
                        self.canvas.setCursor(Qt.CursorShape.PointingHandCursor)
                        print("Mouse move on canvas: hovering over a figure at", pos.x(), pos.y())
                    else:
                        self.canvas.setCursor(Qt.CursorShape.ArrowCursor)
                        print("Mouse move on canvas: no figure at", pos.x(), pos.y())
                    return True

            # --- MouseButtonPress: выделение или создание фигуры ---
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                pos = event.position().toPoint()
                # запомним позицию — начало возможного перетаскивания
                self._last_mouse_pos = pos
                print("Mouse press on canvas:", pos.x(), pos.y())

                # проверка на попадание в существующую фигуру (выделение)
                for fig in reversed(self.storage.get_all()):
                    if fig.hit_test(pos.x(), pos.y()):
                        fig.selected = not fig.selected
                        self.canvas.update()
                        print("Figure selected toggled:", fig, "Now selected:", fig.selected)
                        return True

                # создание фигуры
                tool_name = self.settings.tool
                if not tool_name:
                    return True
                cls = globals().get(tool_name.capitalize())
                if not callable(cls):
                    QMessageBox.information(self, "info", f"Unknown tool: {tool_name}")
                    return True
                # пытаемся передать ess по имени, иначе — positional fallback
                try:
                    self.storage.add(cls(pos.x(), pos.y(), ess=self.settings.ess))
                except TypeError:
                    self.storage.add(cls(pos.x(), pos.y(), self.settings.ess))
                return True

            # --- MouseButtonRelease: при необходимости финализация (пустая заглушка) ---
            if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
                # конец перетаскивания — сбросим накопленную позицию
                self._last_mouse_pos = None
                return True

            # --- Paint ---
            if event.type() == QEvent.Type.Paint:
                painter = QPainter(self.canvas)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                figures_count = 0
                for fig in self.storage.get_all():
                    fig.draw(painter)
                    figures_count += 1
                painter.end()
                print("Paint event on canvas", "Figures drawn:", figures_count)
                return True

        return super().eventFilter(obj, event)
        

if __name__ == "__main__":

    app = QApplication(sys.argv)
    window = Main()
    sys.exit(app.exec())