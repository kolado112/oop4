from __future__ import annotations

from typing import Callable
from model import DrawSettings, FigureStorage, Figure


class DrawController:
    """
    Посредник между UI-виджетами и моделью (DrawSettings/FigureStorage).
    Здесь только «бизнес-действия», без QPainter/Qt-отрисовки.
    """
    def __init__(self, settings: DrawSettings, storage: FigureStorage) -> None:
        self.settings = settings
        self.storage = storage

    # --- настройки инструмента/перьев ---

    def set_tool(self, name: str | None) -> None:
        self.settings.tool = name

    def set_pen_color(self, hex_color: str) -> None:
        self.settings.pen_color = hex_color

    def set_brush_color(self, hex_color: str) -> None:
        self.settings.brush_color = hex_color

    def set_pen_width(self, w: int) -> None:
        self.settings.pen_width = max(1, int(w))

    def set_radius(self, r: int) -> None:
        self.settings.radius = max(1, int(r))

    # --- операции с холстом/фигурами ---

    def clear_canvas(self) -> None:
        self.storage.clear_all()

    def delete_figure(self, figure) -> None:
        self.storage.delete(figure)

    def clear_selection(self) -> None:
        self.storage.clear_all_selection()

    def find_figure_at(self, x: int, y: int) -> Figure | None:
        return self.storage.find_figure_at(x, y)

    def broadcast_settings(self) -> None:
        """Разослать текущие настройки всем подписчикам (для синхронизации UI)."""
        self.settings.broadcast()
