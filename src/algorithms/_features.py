"""Экспертная перекодировка изображения в вектор признаков.

Используется обоими «классическими» ML-методами: :class:`KNNExpert` и
:class:`RandomForestCounter`. Извлекаемые признаки — это интуитивно
понятные характеристики, относящиеся к подсчёту: яркость, доля переднего
плана после порога, число и размеры связных компонент, distance transform.
"""
from __future__ import annotations

import cv2
import numpy as np


def extract_features(image: np.ndarray) -> np.ndarray:
    """Возвращает 10-мерный вектор признаков для одного изображения.

    Состав вектора (по индексам):

        0. ``mean`` — средняя яркость пикселей.
        1. ``std`` — стандартное отклонение яркости.
        2. ``p90`` — 90-й перцентиль яркости.
        3. ``fg_ratio`` — доля переднего плана после Otsu-порога (0–1).
        4. ``n_big`` — число связных компонент с площадью ≥ 25 пикс.
        5. ``total_area`` — суммарная площадь всех компонент.
        6. ``mean_area`` — средняя площадь компоненты.
        7. ``median_area`` — медианная площадь компоненты.
        8. ``dist_max`` — максимум distance transform после Otsu.
        9. ``dist_mean`` — среднее значение distance transform.

    Признак №4 (``n_big``) сам по себе уже даёт грубую оценку числа клеток
    и используется в качестве fallback-прогноза, когда модель ещё не обучена.

    Args:
        image: Полутоновое или BGR изображение ``uint8``. BGR автоматически
            конвертируется в grayscale.

    Returns:
        Массив ``numpy`` формы ``(10,)`` типа ``float32``.
    """
    if image.ndim == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # глобальные яркостные статистики
    mean = float(image.mean())
    std = float(image.std())
    p90 = float(np.percentile(image, 90))

    # бинаризация Оцу
    _, bw = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    fg_ratio = float(bw.mean()) / 255.0

    # связные компоненты
    n_cc, _, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    areas = stats[1:, cv2.CC_STAT_AREA] if n_cc > 1 else np.array([0])
    n_big = int((areas >= 25).sum())
    total_area = float(areas.sum())
    mean_area = float(areas.mean()) if areas.size else 0.0
    median_area = float(np.median(areas)) if areas.size else 0.0

    # distance transform — пиковая плотность
    dist = cv2.distanceTransform(bw, cv2.DIST_L2, 3)
    dist_max = float(dist.max())
    dist_mean = float(dist.mean())

    return np.array([
        mean, std, p90, fg_ratio,
        n_big, total_area, mean_area, median_area,
        dist_max, dist_mean,
    ], dtype=np.float32)
