from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Any, TypeAlias
import copy
import traceback

# ---- говорящие псевдонимы--------------------------------------------------------------

ColorHex: TypeAlias = str
Rect: TypeAlias = tuple[int, int, int, int]
PointT: TypeAlias = tuple[int, int]
Slot: TypeAlias = Callable[..., None]
WinSize: TypeAlias = tuple[int, int]

# ---- сигнал/наблюдатель--------------------------------------------------------------

class Signal:
    def __init__(self) -> None:
        self._slots: list[Slot] = []

    def connect(self, slot: Slot) -> None:
        if slot not in self._slots:
            self._slots.append(slot)

    def disconnect(self, slot: Slot) -> None:
        if slot in self._slots:
            self._slots.remove(slot)

    def emit(self, *args: Any, **kwargs: Any) -> None:
        for s in list(self._slots):
            try:
                s(*args, **kwargs)
            except Exception:
                traceback.print_exc()

# ---- Примитивы настроек--------------------------------------------------------------

@dataclass
class DrawEssentials:
    pen_color: ColorHex = field(default_factory=lambda: "#000000")
    brush_color: ColorHex = field(default_factory=lambda: "#ffffff")
    pen_width: int = 2
    radius: int = 5

class DrawSettings:
    """модель настроек. Эмитит простых сигналов при изменениях."""
    def __init__(self) -> None:
        self._ess = DrawEssentials()
        self._tool: str | None = None
        self._csize: WinSize = (0, 0)

        # сигналы
        self.pen_color_changed = Signal()
        self.brush_color_changed = Signal()
        self.pen_width_changed = Signal()
        self.tool_changed = Signal()
        self.radius_changed = Signal()
        self.csize_changed = Signal()

    @property
    def ess(self) -> DrawEssentials:
        return copy.deepcopy(self._ess)

    @property
    def pen_color(self) -> ColorHex:
        return self._ess.pen_color

    @pen_color.setter
    def pen_color(self, color: ColorHex) -> None:
        if color != self._ess.pen_color:
            self._ess.pen_color = color
            self.pen_color_changed.emit(color)

    @property
    def brush_color(self) -> ColorHex:
        return self._ess.brush_color

    @brush_color.setter
    def brush_color(self, color: ColorHex) -> None:
        if color != self._ess.brush_color:
            self._ess.brush_color = color
            self.brush_color_changed.emit(color)

    @property
    def pen_width(self) -> int:
        return self._ess.pen_width

    @pen_width.setter
    def pen_width(self, w: int) -> None:
        if w != self._ess.pen_width:
            self._ess.pen_width = int(w)
            self.pen_width_changed.emit(self._ess.pen_width)

    @property
    def radius(self) -> int:
        return self._ess.radius

    @radius.setter
    def radius(self, r: int) -> None:
        if r != self._ess.radius:
            self._ess.radius = int(r)
            self.radius_changed.emit(self._ess.radius)

    @property
    def tool(self) -> str | None:
        return self._tool

    @tool.setter
    def tool(self, t: str | None) -> None:
        if t != self._tool:
            self._tool = t
            self.tool_changed.emit(self._tool)

    @property
    def csize(self) -> WinSize:
        return self._csize

    @csize.setter
    def csize(self, size: WinSize) -> None:
        if size != self._csize:
            self._csize = size
            self.csize_changed.emit(size)

    def broadcast(self) -> None:
        self.pen_color_changed.emit(self._ess.pen_color)
        self.brush_color_changed.emit(self._ess.brush_color)
        self.pen_width_changed.emit(self._ess.pen_width)
        self.tool_changed.emit(self._tool)
        self.radius_changed.emit(self._ess.radius)
        self.csize_changed.emit(self._csize)

# ---- Хранилище фигур --------------------------------------------------------------

class FigureStorage:
    """Хранилище фигур + сигналы. Фигуры — чистые объекты модели."""
    def __init__(self) -> None:
        self._figures: list[Figure] = []
        self.canvas_updated = Signal()

    def add(self, figure: Figure) -> None:
        incomplete = self.get_incomplete()
        if incomplete and type(incomplete) is type(figure):
            # завершение незавершённой фигуры
            incomplete.continue_drawing_point(figure.points[0])
            self.canvas_updated.emit()
            return
        elif incomplete:
            self.delete(incomplete)
        self._figures.append(figure)
        self.canvas_updated.emit()

    def get_all(self) -> list[Figure]:
        return list(self._figures)

    def get_incomplete(self) -> Figure | None:
        for f in self._figures:
            if getattr(f, "finished", True) is False:
                return f
        return None

    def delete(self, figure: Figure) -> None:
        if figure in self._figures:
            self._figures.remove(figure)
            self.canvas_updated.emit()

    def clear_all(self) -> None:
        self._figures.clear()
        self.canvas_updated.emit()

    def find_at(self, x: int, y: int) -> Figure | None:
        for f in reversed(self._figures):
            if f.hit_test(x, y):
                return f
        return None
    
    def clear_all_selection(self) -> None:
        changed = False
        for f in self._figures:
            if f.selected:
                f.selected = False
                changed = True
        if changed:
            self.canvas_updated.emit()
    
# ---- Figure (чистая геометрия, нет Qt) ---------------------------------------

class Figure:
    tolerance = 5

    def __init__(self, ess: DrawEssentials = DrawEssentials()) -> None:
        self._ess = copy.deepcopy(ess)
        self._selected = False

    @property
    def ess(self) -> DrawEssentials:
        return copy.deepcopy(self._ess)

    @ess.setter
    def ess(self, e: DrawEssentials) -> None:
        if isinstance(e, DrawEssentials):
            self._ess = copy.deepcopy(e)

    def draw_ops(self) -> dict[str, Any]:
        """Возвращает примитивное описание операций рисования (для View/Controller)."""
        raise NotImplementedError

    def bounds(self) -> Rect:
        raise NotImplementedError

    @property
    def selected(self) -> bool:
        return self._selected

    @selected.setter
    def selected(self, v: bool) -> None:
        self._selected = v

    @staticmethod
    def rect_contains(outer: Rect, inner: Rect) -> bool:
        """Проверяет, что прямоугольник inner целиком внутри outer."""
        ox, oy, ow, oh = outer
        ix, iy, iw, ih = inner
        return ix >= ox and iy >= oy and (ix + iw) <= (ox + ow) and (iy + ih) <= (oy + oh)

    def hit_test(self, x: int, y: int) -> bool:
        bx, by, bw, bh = self.bounds()
        return (x >= bx and y >= by and x <= bx + bw and y <= by + bh)

class Point(Figure):
    def __init__(self, x: int, y: int, ess: DrawEssentials | None = None) -> None:
        super().__init__(ess)
        self._x = int(x)
        self._y = int(y)
        self.radius = max(1, self._ess.radius)
        self.pen_width = max(1, self._ess.pen_width)

    def draw_ops(self) -> dict[str, Any]:
        return {"type": "point", "pos": (self._x, self._y), "pen": self._ess.pen_color, "width": self.pen_width}

    def bounds(self) -> Rect:
        r = max(self.pen_width, self.tolerance)
        return (self._x - r, self._y - r, r * 2 + 1, r * 2 + 1)

    def change_position(self, dx: int, dy: int, bounds: Rect | None = None) -> None:
        new_rect: Rect = (self._x + dx - self.tolerance, self._y + dy - self.tolerance,
                          self.tolerance * 2 + 1, self.tolerance * 2 + 1)
        if bounds is None or Figure.rect_contains(bounds, new_rect):
            self._x += dx
            self._y += dy

class Line(Figure):
    def __init__(self, x1: int, y1: int, x2: int | None = None, y2: int | None = None, ess: DrawEssentials | None = None) -> None:
        super().__init__(ess)
        self.points: list[PointT] = [
            (int(x1), int(y1)),
            (int(x2) if x2 is not None else None, int(y2) if y2 is not None else None)
        ]
        self.finished: bool = not (self.points[1][0] is None or self.points[1][1] is None)

    def draw_ops(self) -> dict[str, Any]:
        if not self.finished:
            return {"type": "line_temp", "from": self.points[0], "to": self.points[1]}
        return {"type": "line", "from": self.points[0], "to": self.points[1], "pen": self._ess.pen_color, "width": self._ess.pen_width}

    def continue_drawing_point(self, pt: PointT) -> None:
        for i in range(len(self.points)):
            p = self.points[i]
            if p is None or p[0] is None or p[1] is None:
                self.points[i] = (int(pt[0]), int(pt[1]))
                if i == len(self.points) - 1:
                    self.finished = True
                break

    def bounds(self) -> Rect:
        # вычисляем ограничивающий прямоугольник линии
        x1y1 = self.points[0]
        x2y2 = self.points[1]
        if x1y1 is None or x1y1[0] is None or x1y1[1] is None:
            return (0, 0, 0, 0)
        if x2y2 is None or x2y2[0] is None or x2y2[1] is None:
            r = max(self._ess.pen_width, self.tolerance)
            return (x1y1[0] - r, x1y1[1] - r, r * 2 + 1, r * 2 + 1)
        x1, y1 = x1y1
        x2, y2 = x2y2
        left = min(x1, x2)
        top = min(y1, y2)
        right = max(x1, x2)
        bottom = max(y1, y2)
        r = max(self._ess.pen_width, self.tolerance)
        return (left - r, top - r, (right - left) + r * 2 + 1, (bottom - top) + r * 2 + 1)

    def change_position(self, dx: int, dy: int, bounds: Rect) -> None:
        p0, p1 = self.points
        if p0 is None or p1 is None or p0[0] is None or p1[0] is None:
            return
        x1, y1 = p0
        x2, y2 = p1
        new_x1, new_y1 = x1 + dx, y1 + dy
        new_x2, new_y2 = x2 + dx, y2 + dy
        new_rect: Rect = (
            min(new_x1, new_x2) - self.tolerance,
            min(new_y1, new_y2) - self.tolerance,
            abs(new_x2 - new_x1) + self.tolerance * 2 + 1,
            abs(new_y2 - new_y1) + self.tolerance * 2 + 1,
        )
        if Figure.rect_contains(bounds, new_rect):
            self.points[0] = (new_x1, new_y1)
            self.points[1] = (new_x2, new_y2)
