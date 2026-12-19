"""Модульные тесты логики игры «Жизнь» (класс LifeModel).

Запуск из корня проекта:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from life import MAX_SIZE, MIN_SIZE, LifeModel  # noqa: E402


class LifeModelTest(unittest.TestCase):
    """Проверка правил, границ и сериализации модели."""

    def setUp(self):
        """Создать пустое поле 10x10 перед каждым тестом."""
        self.model = LifeModel(10, 10)

    def fill(self, cells):
        """Вспомогательный метод: оживить клетки из списка."""
        for row, col in cells:
            self.model.set_cell(row, col, True)

    def test_empty_field_stays_empty(self):
        """Пустое поле остаётся пустым."""
        self.model.step()
        self.assertEqual(self.model.cells, set())
        self.assertEqual(self.model.generation, 1)

    def test_single_cell_dies(self):
        """Одинокая клетка умирает."""
        self.fill([(5, 5)])
        self.model.step()
        self.assertEqual(self.model.cells, set())

    def test_block_is_stable(self):
        """«Блок» 2x2 не меняется."""
        block = {(4, 4), (4, 5), (5, 4), (5, 5)}
        self.fill(block)
        self.model.step()
        self.assertEqual(self.model.cells, block)

    def test_blinker_oscillates(self):
        """«Мигалка» имеет период 2."""
        horizontal = {(5, 4), (5, 5), (5, 6)}
        vertical = {(4, 5), (5, 5), (6, 5)}
        self.fill(horizontal)
        self.model.step()
        self.assertEqual(self.model.cells, vertical)
        self.model.step()
        self.assertEqual(self.model.cells, horizontal)

    def test_birth_with_three_neighbours(self):
        """Мёртвая клетка с тремя соседями оживает."""
        self.fill([(4, 4), (4, 6), (6, 5)])
        self.model.step()
        self.assertIn((5, 5), self.model.cells)

    def test_glider_moves_diagonally(self):
        """За 4 шага глайдер сдвигается на (1, 1)."""
        glider = {(1, 2), (2, 3), (3, 1), (3, 2), (3, 3)}
        self.fill(glider)
        for _ in range(4):
            self.model.step()
        self.assertEqual(self.model.cells,
                         {(r + 1, c + 1) for r, c in glider})

    def test_torus_wrap(self):
        """Края поля «склеены»: мигалка на границе работает."""
        self.fill([(0, 4), (0, 5), (0, 6)])
        self.model.step()
        self.assertEqual(self.model.cells, {(9, 5), (0, 5), (1, 5)})

    def test_set_cell_outside_is_ignored(self):
        """Клетки вне поля игнорируются без ошибок."""
        self.model.set_cell(-1, 0, True)
        self.model.set_cell(0, 10, True)
        self.assertEqual(self.model.cells, set())

    def test_clear_resets_generation(self):
        """Очистка обнуляет поле и счётчик поколений."""
        self.fill([(1, 1)])
        self.model.step()
        self.model.clear()
        self.assertEqual((self.model.cells, self.model.generation),
                         (set(), 0))

    def test_resize_validation(self):
        """Недопустимые размеры вызывают ValueError."""
        with self.assertRaises(ValueError):
            self.model.resize(MIN_SIZE - 1, MIN_SIZE)
        with self.assertRaises(ValueError):
            self.model.resize(MIN_SIZE, MAX_SIZE + 1)

    def test_resize_drops_outside_cells(self):
        """При уменьшении поля клетки вне границ удаляются."""
        big = LifeModel(20, 20)
        big.set_cell(1, 1, True)
        big.set_cell(15, 15, True)
        big.resize(10, 10)
        self.assertEqual(big.cells, {(1, 1)})

    def test_save_load_roundtrip(self):
        """Сохранение и загрузка возвращают то же поле."""
        self.fill([(1, 2), (3, 4)])
        data = self.model.to_dict()
        other = LifeModel(30, 30)
        other.load_dict(data)
        self.assertEqual(other.cells, self.model.cells)
        self.assertEqual((other.rows, other.cols), (10, 10))

    def test_load_rejects_bad_data(self):
        """Некорректные данные файла отклоняются и поле не меняется."""
        self.fill([(1, 1)])
        with self.assertRaises(ValueError):
            self.model.load_dict({"rows": 10, "cols": 10, "cells": [[50, 1]]})
        with self.assertRaises(KeyError):
            self.model.load_dict({"rows": 10})
        self.assertEqual(self.model.cells, {(1, 1)})

    def test_randomize_within_bounds(self):
        """Случайное заполнение не выходит за границы поля."""
        self.model.randomize(0.5)
        self.assertTrue(all(0 <= r < 10 and 0 <= c < 10
                            for r, c in self.model.cells))


if __name__ == "__main__":
    unittest.main()
