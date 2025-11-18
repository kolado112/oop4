from PyQt6.QtCore import QObject, QRect
from PyQt6.QtWidgets import QMessageBox

# завод инструментов: явно, а не через globals()
TOOLS = {
    "point":       lambda cls_dict: cls_dict.get("Point"),
    "line":        lambda cls_dict: cls_dict.get("Line"),
    "rectangle":   lambda cls_dict: cls_dict.get("Rectangle"),
    "circle":      lambda cls_dict: cls_dict.get("Circle"),
    "ellipse":     lambda cls_dict: cls_dict.get("Ellipse"),
    "square":      lambda cls_dict: cls_dict.get("Square"),
    "triangle":    lambda cls_dict: cls_dict.get("Triangle"),
}

class Controller(QObject):
    def __init__(self, window, storage, settings, canvas, tools_dict=None):
        super().__init__()
        self.win = window
        self.storage = storage
        self.settings = settings
        self.canvas = canvas
        self.tools_dict = tools_dict or globals()  # можно передать модуль с классами

        # подписка view -> controller
        canvas.request_add.connect(self.on_canvas_add)
        canvas.request_toggle_select.connect(self.on_canvas_toggle_select)
        canvas.request_move.connect(self.on_canvas_move)

        # обновление view при изменениях модели
        storage.canvas_updated.connect(canvas.update)

    def on_canvas_add(self, tool_name, x, y):
        # безопасная фабрика
        cls = globals().get(tool_name.capitalize())
        print(tool_name.capitalize())
        print(cls)
        if not callable(cls):
            QMessageBox.information(self.win, "info", f"Unknown tool: {tool_name}")
            return
        try:
            # prefer explicit keyword ess
            obj = cls(x, y, ess=self.settings.ess)
        except TypeError:
            obj = cls(x, y, self.settings.ess)
        self.storage.add(obj)

    def on_canvas_toggle_select(self, x, y):
        for fig in reversed(self.storage.get_all()):
            if fig.hit_test(x, y):
                fig.selected = not fig.selected
                self.storage.canvas_updated.emit()
                break

    def on_canvas_move(self, dx, dy):
        moved = False
        cs = self.settings.csize
        bounds = QRect(0, 0, cs.width(), cs.height())
        for fig in self.storage.get_all():
            if fig.selected:
                fig.change_position(dx, dy, bounds)
                moved = True
        if moved:
            self.storage.canvas_updated.emit()

