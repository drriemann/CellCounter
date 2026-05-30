"""Экспертный алгоритм подсчёта без обучения.

Конвейер:
    1. Otsu-порог для отделения клеток от фона.
    2. Морфологическое открытие (3×3 эллипс) для удаления мелкого шума.
    3. Distance transform для поиска «пиков» внутри слипшихся клеток.
    4. Подсчёт компонент: берётся максимум из двух оценок — числа пиков
       distance transform и числа крупных связных компонент.
"""
from __future__ import annotations

import cv2
import numpy as np

from .base import CellCounter


class ClassicalWatershed(CellCounter):
    """Watershed-подсчёт без машинного обучения.

    Алгоритм рассчитан на флуоресцентные снимки в стиле BBBC005, где клетки
    выглядят как светлые пятна на тёмном фоне. На обычных гистологических
    срезах (H&E) точность будет ниже — там потребуется адаптировать порог.

    Attributes:
        min_area: Минимальная площадь связной компоненты в пикселях.
            Компоненты меньшего размера считаются шумом и игнорируются.
    """

    display_name = "Экспертный (watershed)"

    def __init__(self, min_area: int = 30):
        """Создаёт экспертный счётчик.

        Args:
            min_area: Минимальная площадь компоненты — порог отсечения шума.
        """
        self.min_area = min_area

    def predict(self, image: np.ndarray) -> int:
        """Оценивает число клеток.

        Args:
            image: Полутоновое или BGR-изображение ``uint8``. BGR
                автоматически конвертируется в grayscale.

        Returns:
            Неотрицательное целое — максимум из (числа пиков distance
            transform) и (числа больших связных компонент).
        """
        if image.ndim == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # бинаризация: фон тёмный, клетки светлые
        _, bw = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # убираем шум
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, kernel, iterations=1)
        # маркеры для watershed
        dist = cv2.distanceTransform(bw, cv2.DIST_L2, 3)
        if dist.max() <= 0:
            return 0
        _, peaks = cv2.threshold(dist, 0.5 * dist.max(), 255, 0)
        peaks = peaks.astype(np.uint8)
        n_labels, _ = cv2.connectedComponents(peaks)
        # n_labels включает фон
        # отфильтруем по площади на оригинальной бинарке (доп. проверка)
        n_components, _, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
        big = sum(1 for i in range(1, n_components) if stats[i, cv2.CC_STAT_AREA] >= self.min_area)
        # берём максимум — watershed-пики чаще точнее на слипшихся
        return max(n_labels - 1, big)
