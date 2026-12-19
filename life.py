"""Лабораторная работа № 3. Приложение с графическим интерфейсом.

Игра «Жизнь» (клеточный автомат Конвея) на Python + Tkinter.

Возможности:
    * меню приложения (Файл, Игра, Настройки, Справка);
    * изменение размера окна (мышью, через пресеты и диалог);
    * рисование клеток мышью (ЛКМ - поставить/убрать, ПКМ - убрать);
    * сохранение и загрузка поля в JSON-файл;
    * обработка исключений: ошибки не приводят к закрытию программы.
"""

import json
import random
import tkinter as tk
from collections import Counter
from tkinter import filedialog, messagebox, simpledialog

# Ограничения параметров, чтобы пользователь не мог задать некорректные
MIN_SIZE, MAX_SIZE = 10, 100          # размер поля (клеток по стороне)
MIN_DELAY, MAX_DELAY = 20, 2000       # задержка между поколениями, мс
MIN_WIN, MAX_WIN = 400, 1600          # размер окна, пикселей

COLOR_BG = "#1e1e2e"
COLOR_GRID = "#313244"
COLOR_CELL = "#a6e3a1"


class LifeModel:
    """Логика игры. Поле тороидальное (края «склеены»)."""

    def __init__(self, rows=40, cols=40):
        """Создать пустое поле заданного размера."""
        self.rows = rows
        self.cols = cols
        self.cells = set()            # множество живых клеток (row, col)
        self.generation = 0

    def resize(self, rows, cols):
        """Изменить размер поля, сохранив клетки, попавшие в новые границы."""
        if not (MIN_SIZE <= rows <= MAX_SIZE and MIN_SIZE <= cols <= MAX_SIZE):
            raise ValueError(
                f"Размер поля должен быть от {MIN_SIZE} до {MAX_SIZE}")
        self.rows, self.cols = rows, cols
        self.cells = {(r, c) for r, c in self.cells if r < rows and c < cols}

    def set_cell(self, row, col, alive):
        """Сделать клетку живой или мёртвой."""
        if 0 <= row < self.rows and 0 <= col < self.cols:
            if alive:
                self.cells.add((row, col))
            else:
                self.cells.discard((row, col))

    def clear(self):
        """Очистить поле."""
        self.cells.clear()
        self.generation = 0

    def randomize(self, density=0.25):
        """Заполнить поле случайным образом."""
        self.cells = {(r, c) for r in range(self.rows)
                      for c in range(self.cols) if random.random() < density}
        self.generation = 0

    def step(self):
        """Вычислить следующее поколение по правилам Конвея (B3/S23)."""
        neighbours = Counter(
            ((r + dr) % self.rows, (c + dc) % self.cols)
            for r, c in self.cells
            for dr in (-1, 0, 1)
            for dc in (-1, 0, 1)
            if dr or dc
        )
        self.cells = {pos for pos, n in neighbours.items()
                      if n == 3 or (n == 2 and pos in self.cells)}
        self.generation += 1

    def to_dict(self):
        """Представление поля для сохранения в файл."""
        return {"rows": self.rows, "cols": self.cols,
                "generation": self.generation,
                "cells": sorted([r, c] for r, c in self.cells)}

    def load_dict(self, data):
        """Загрузить поле из словаря с проверкой корректности данных."""
        rows, cols = int(data["rows"]), int(data["cols"])
        cells = {(int(r), int(c)) for r, c in data["cells"]}
        self.resize(rows, cols)
        if any(not (0 <= r < rows and 0 <= c < cols) for r, c in cells):
            raise ValueError("Клетки выходят за границы поля")
        self.cells = cells
        self.generation = int(data.get("generation", 0))


class LifeApp(tk.Tk):
    """Главное окно приложения."""

    def __init__(self):
        """Создать окно, меню, виджеты и заполнить поле случайно."""
        super().__init__()
        self.title("Жизнь — игра Конвея")
        self.geometry("720x780")
        self.minsize(MIN_WIN // 2, MIN_WIN // 2)
        self.resizable(True, True)

        self.model = LifeModel()
        self.delay = 150
        self.running = False
        self._timer_id = None
        self._paint_value = True      # что рисуем при перетаскивании мыши
        self.show_grid = tk.BooleanVar(value=True)

        self._build_menu()
        self._build_widgets()
        self._bind_events()
        self.model.randomize()
        self.redraw()

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    def _build_menu(self):
        """Создать главное меню."""
        menubar = tk.Menu(self)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Новое поле", accelerator="Ctrl+N",
                              command=self.new_field)
        file_menu.add_command(label="Открыть...", accelerator="Ctrl+O",
                              command=self.load_file)
        file_menu.add_command(label="Сохранить...", accelerator="Ctrl+S",
                              command=self.save_file)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.quit_app)
        menubar.add_cascade(label="Файл", menu=file_menu)

        game_menu = tk.Menu(menubar, tearoff=False)
        game_menu.add_command(label="Старт / Стоп", accelerator="Пробел",
                              command=self.toggle_run)
        game_menu.add_command(label="Шаг", accelerator="Enter",
                              command=self.single_step)
        game_menu.add_separator()
        game_menu.add_command(label="Случайное заполнение",
                              accelerator="R / К", command=self.randomize)
        game_menu.add_command(label="Очистить", accelerator="C / С",
                              command=self.clear)
        menubar.add_cascade(label="Игра", menu=game_menu)

        settings_menu = tk.Menu(menubar, tearoff=False)
        settings_menu.add_command(label="Размер поля...",
                                  command=self.ask_field_size)
        settings_menu.add_command(label="Скорость...",
                                  command=self.ask_speed)
        settings_menu.add_checkbutton(label="Показывать сетку",
                                      variable=self.show_grid,
                                      command=self.redraw)
        settings_menu.add_separator()
        size_menu = tk.Menu(settings_menu, tearoff=False)
        for w, h in ((500, 560), (720, 780), (900, 960)):
            size_menu.add_command(
                label=f"{w} × {h}",
                command=lambda w=w, h=h: self.set_window_size(w, h))
        size_menu.add_command(label="Другой...", command=self.ask_window_size)
        settings_menu.add_cascade(label="Размер окна", menu=size_menu)
        menubar.add_cascade(label="Настройки", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="Правила игры", command=self.show_rules)
        help_menu.add_command(label="О программе", command=self.show_about)
        menubar.add_cascade(label="Справка", menu=help_menu)

        self.config(menu=menubar)

    def _build_widgets(self):
        """Создать панель кнопок, холст и строку состояния."""
        toolbar = tk.Frame(self, padx=4, pady=4)
        toolbar.pack(side=tk.TOP, fill=tk.X)
        # takefocus=False: кнопки не перехватывают клавиши (Пробел, Enter),
        # иначе горячие клавиши срабатывали бы дважды
        self.btn_run = tk.Button(toolbar, text="▶ Старт", width=10,
                                 takefocus=False, command=self.toggle_run)
        self.btn_run.pack(side=tk.LEFT, padx=2)
        for text, command in (("Шаг", self.single_step),
                              ("Случайно", self.randomize),
                              ("Очистить", self.clear)):
            tk.Button(toolbar, text=text, width=8, takefocus=False,
                      command=command).pack(side=tk.LEFT, padx=2)

        self.status = tk.StringVar()
        tk.Label(self, textvariable=self.status, anchor=tk.W, relief=tk.SUNKEN,
                 padx=6).pack(side=tk.BOTTOM, fill=tk.X)

        self.canvas = tk.Canvas(self, bg=COLOR_BG, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

    def _bind_events(self):
        """Привязать события мыши, клавиатуры и окна."""
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<Button-1>", self.on_left_press)
        self.canvas.bind("<B1-Motion>", self.on_left_drag)
        self.canvas.bind("<Button-3>", self.on_right)
        self.canvas.bind("<B3-Motion>", self.on_right)
        self.bind("<space>", lambda e: self.toggle_run())
        self.bind("<Return>", lambda e: self.single_step())
        # латинская и русская раскладки (R / К, C / С)
        for key in ("r", "R", "Cyrillic_ka", "Cyrillic_KA"):
            self.bind(f"<Key-{key}>", lambda e: self.randomize())
        for key in ("c", "C", "Cyrillic_es", "Cyrillic_ES"):
            self.bind(f"<Key-{key}>", lambda e: self.clear())
        self.bind("<Control-n>", lambda e: self.new_field())
        self.bind("<Control-o>", lambda e: self.load_file())
        self.bind("<Control-s>", lambda e: self.save_file())
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    # ------------------------------------------------------------------
    # Отрисовка
    # ------------------------------------------------------------------
    def _geometry(self):
        """Вернуть (размер клетки, смещение по x, смещение по y)."""
        w = max(self.canvas.winfo_width(), 1)
        h = max(self.canvas.winfo_height(), 1)
        size = max(min(w // self.model.cols, h // self.model.rows), 1)
        off_x = (w - size * self.model.cols) // 2
        off_y = (h - size * self.model.rows) // 2
        return size, off_x, off_y

    def redraw(self):
        """Перерисовать поле целиком."""
        size, ox, oy = self._geometry()
        m = self.model
        self.canvas.delete("all")
        if self.show_grid.get() and size >= 6:
            for r in range(m.rows + 1):
                y = oy + r * size
                self.canvas.create_line(ox, y, ox + m.cols * size, y,
                                        fill=COLOR_GRID)
            for c in range(m.cols + 1):
                x = ox + c * size
                self.canvas.create_line(x, oy, x, oy + m.rows * size,
                                        fill=COLOR_GRID)
        pad = 1 if size >= 6 else 0
        for r, c in m.cells:
            x, y = ox + c * size, oy + r * size
            self.canvas.create_rectangle(
                x + pad, y + pad, x + size - pad, y + size - pad,
                fill=COLOR_CELL, outline="")
        self.status.set(
            f"Поколение: {m.generation}   Живых клеток: {len(m.cells)}   "
            f"Поле: {m.cols}×{m.rows}   Задержка: {self.delay} мс   "
            f"{'Идёт симуляция' if self.running else 'Пауза'}")

    # ------------------------------------------------------------------
    # Обработчики событий мыши
    # ------------------------------------------------------------------
    def _cell_at(self, event):
        """Координаты клетки под курсором или None, если курсор вне поля."""
        size, ox, oy = self._geometry()
        col, row = (event.x - ox) // size, (event.y - oy) // size
        if 0 <= row < self.model.rows and 0 <= col < self.model.cols:
            return row, col
        return None

    def on_left_press(self, event):
        """ЛКМ: инвертировать клетку и запомнить режим рисования."""
        pos = self._cell_at(event)
        if pos:
            self._paint_value = pos not in self.model.cells
            self.model.set_cell(*pos, self._paint_value)
            self.redraw()

    def on_left_drag(self, event):
        """Перетаскивание ЛКМ: рисовать/стирать клетки."""
        pos = self._cell_at(event)
        if pos:
            self.model.set_cell(*pos, self._paint_value)
            self.redraw()

    def on_right(self, event):
        """ПКМ: стереть клетку."""
        pos = self._cell_at(event)
        if pos:
            self.model.set_cell(*pos, False)
            self.redraw()

    # ------------------------------------------------------------------
    # Управление игрой
    # ------------------------------------------------------------------
    def toggle_run(self):
        """Запустить или остановить симуляцию."""
        self.running = not self.running
        self.btn_run.config(text="⏸ Стоп" if self.running else "▶ Старт")
        if self.running:
            self._tick()
        else:
            self._stop_timer()
            self.redraw()

    def _stop_timer(self):
        """Отменить запланированный шаг."""
        if self._timer_id is not None:
            self.after_cancel(self._timer_id)
            self._timer_id = None

    def _tick(self):
        """Один шаг симуляции и планирование следующего."""
        if not self.running:
            return
        self.model.step()
        self.redraw()
        self._timer_id = self.after(self.delay, self._tick)

    def single_step(self):
        """Выполнить один шаг вручную (только на паузе)."""
        if not self.running:
            self.model.step()
            self.redraw()

    def randomize(self):
        """Случайное заполнение поля."""
        self.model.randomize()
        self.redraw()

    def clear(self):
        """Очистить поле."""
        self.model.clear()
        self.redraw()

    def new_field(self):
        """Новое пустое поле."""
        if self.running:
            self.toggle_run()
        self.clear()

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def ask_field_size(self):
        """Диалог изменения размера поля."""
        try:
            value = simpledialog.askinteger(
                "Размер поля",
                f"Клеток по стороне ({MIN_SIZE}–{MAX_SIZE}):",
                initialvalue=self.model.cols, parent=self,
                minvalue=MIN_SIZE, maxvalue=MAX_SIZE)
            if value is not None:
                self.model.resize(value, value)
                self.redraw()
        except ValueError as err:
            messagebox.showerror("Ошибка", str(err))

    def ask_speed(self):
        """Диалог изменения задержки между поколениями."""
        value = simpledialog.askinteger(
            "Скорость", f"Задержка, мс ({MIN_DELAY}–{MAX_DELAY}):",
            initialvalue=self.delay, parent=self,
            minvalue=MIN_DELAY, maxvalue=MAX_DELAY)
        if value is not None:
            self.delay = value
            self.redraw()

    def set_window_size(self, width, height):
        """Установить размер окна с проверкой границ экрана."""
        if not (MIN_WIN <= width <= MAX_WIN and MIN_WIN <= height <= MAX_WIN):
            raise ValueError(
                f"Размер окна должен быть от {MIN_WIN} до {MAX_WIN} пикселей")
        width = min(width, self.winfo_screenwidth())
        height = min(height, self.winfo_screenheight())
        self.geometry(f"{width}x{height}")

    def ask_window_size(self):
        """Диалог ввода произвольного размера окна."""
        try:
            width = simpledialog.askinteger(
                "Размер окна", f"Ширина ({MIN_WIN}–{MAX_WIN}):",
                parent=self, minvalue=MIN_WIN, maxvalue=MAX_WIN,
                initialvalue=self.winfo_width())
            if width is None:
                return
            height = simpledialog.askinteger(
                "Размер окна", f"Высота ({MIN_WIN}–{MAX_WIN}):",
                parent=self, minvalue=MIN_WIN, maxvalue=MAX_WIN,
                initialvalue=self.winfo_height())
            if height is not None:
                self.set_window_size(width, height)
        except ValueError as err:
            messagebox.showerror("Ошибка", str(err))

    # ------------------------------------------------------------------
    # Файлы
    # ------------------------------------------------------------------
    def save_file(self):
        """Сохранить поле в JSON."""
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as file:
                json.dump(self.model.to_dict(), file, ensure_ascii=False)
            messagebox.showinfo("Сохранение", "Поле успешно сохранено.")
        except OSError as err:
            messagebox.showerror("Ошибка сохранения", str(err))

    def load_file(self):
        """Загрузить поле из JSON."""
        path = filedialog.askopenfilename(
            filetypes=[("JSON", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
            if self.running:
                self.toggle_run()
            self.model.load_dict(data)
            self.redraw()
        except FileNotFoundError:
            messagebox.showerror("Ошибка", "Файл не найден.")
        except (json.JSONDecodeError, KeyError, TypeError) as err:
            messagebox.showerror(
                "Ошибка", f"Файл имеет неверный формат: {err!r}")
        except (OSError, ValueError) as err:
            messagebox.showerror("Ошибка", str(err))

    # ------------------------------------------------------------------
    # Справка и выход
    # ------------------------------------------------------------------
    @staticmethod
    def show_rules():
        """Показать правила игры."""
        messagebox.showinfo(
            "Правила игры",
            "• Живая клетка с 2 или 3 соседями выживает.\n"
            "• Мёртвая клетка с ровно 3 соседями оживает.\n"
            "• Во всех остальных случаях клетка умирает или остаётся пустой.\n"
            "\nЛКМ — рисовать, ПКМ — стирать.")

    @staticmethod
    def show_about():
        """Показать сведения о программе."""
        messagebox.showinfo(
            "О программе",
            "Игра «Жизнь» (Конвей)\nЛабораторная работа № 3\nPython + Tkinter")

    def quit_app(self):
        """Корректно завершить приложение."""
        self._stop_timer()
        self.destroy()

    def report_callback_exception(self, exc, val, tb):
        """Перехват любых необработанных ошибок в обработчиках Tkinter.

        Вместо аварийного завершения показываем сообщение и продолжаем работу.
        """
        if self.running:
            self.toggle_run()
        messagebox.showerror("Непредвиденная ошибка",
                             f"{exc.__name__}: {val}\n\nПрограмма продолжит "
                             "работу.")


def main():
    """Точка входа."""
    LifeApp().mainloop()


if __name__ == "__main__":
    main()
