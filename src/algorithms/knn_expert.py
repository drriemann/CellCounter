"""KNN-регрессор поверх экспертных признаков изображения."""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler

from ._features import extract_features
from .base import CellCounter


class KNNExpert(CellCounter):
    """K-Nearest Neighbors поверх 10-мерного экспертного вектора признаков.

    Признаки извлекаются функцией :func:`src.algorithms._features.extract_features`:
    статистики яркости, доля переднего плана после Otsu-порога, число и
    размеры связных компонент, максимум distance transform. Перед KNN
    признаки нормализуются ``StandardScaler``.

    Attributes:
        k: Число соседей.
        scaler: ``StandardScaler``, обученный вместе с моделью.
        model: ``sklearn.neighbors.KNeighborsRegressor``.
    """

    display_name = "KNN + экспертные признаки"
    requires_training = True

    def __init__(self, k: int = 5):
        """Создаёт необученный KNN-регрессор.

        Args:
            k: Число ближайших соседей. Веса голосов — обратно
                пропорциональны расстоянию (``weights="distance"``).
        """
        self.k = k
        self.scaler = StandardScaler()
        self.model = KNeighborsRegressor(n_neighbors=k, weights="distance")
        self._fitted = False

    def fit(self, samples) -> None:
        """Обучает scaler и KNN на размеченных образцах.

        Args:
            samples: Список :class:`src.data.loader.Sample` с известным
                ``count``. Образцы без разметки должны быть отфильтрованы
                заранее (например, через ``CellDataset.labeled_samples()``).
        """
        X = np.stack([extract_features(s.load()) for s in samples])
        y = np.array([s.count for s in samples], dtype=np.float32)
        Xs = self.scaler.fit_transform(X)
        self.model.fit(Xs, y)
        self._fitted = True

    def predict(self, image: np.ndarray) -> int:
        """Предсказывает число клеток для одного изображения.

        Если модель не обучена, возвращает грубую оценку — число «больших»
        связных компонент из вектора признаков. Это позволяет UI хоть
        что-то показать сразу после установки, до запуска ``scripts/train.py``.

        Args:
            image: Полутоновое изображение ``uint8``.

        Returns:
            Неотрицательное целое — оценка числа клеток.
        """
        if not self._fitted:
            feats = extract_features(image)
            return int(max(0, round(feats[4])))
        x = extract_features(image).reshape(1, -1)
        xs = self.scaler.transform(x)
        return int(max(0, round(float(self.model.predict(xs)[0]))))

    def save(self, path: str | Path) -> None:
        """Сохраняет scaler, модель и гиперпараметр k в joblib-файл."""
        joblib.dump({"scaler": self.scaler, "model": self.model, "k": self.k}, path)
        self._fitted = True

    def load(self, path: str | Path) -> "KNNExpert":
        """Загружает scaler, модель и k из joblib-файла."""
        data = joblib.load(path)
        self.scaler = data["scaler"]
        self.model = data["model"]
        self.k = data["k"]
        self._fitted = True
        return self
