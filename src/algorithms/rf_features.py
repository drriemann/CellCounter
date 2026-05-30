"""Random Forest регрессор поверх тех же экспертных признаков, что и KNN."""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor

from ._features import extract_features
from .base import CellCounter


class RandomForestCounter(CellCounter):
    """Случайный лес поверх 10-мерного вектора экспертных признаков.

    Использует тот же признаковый набор, что и :class:`KNNExpert`
    (см. :func:`src.algorithms._features.extract_features`), но в отличие
    от KNN не требует нормализации — деревья нечувствительны к масштабам.

    Attributes:
        model: ``sklearn.ensemble.RandomForestRegressor``.
    """

    display_name = "Random Forest"
    requires_training = True

    def __init__(self, n_estimators: int = 200, random_state: int = 0):
        """Создаёт необученный регрессор Random Forest.

        Args:
            n_estimators: Число деревьев в ансамбле.
            random_state: Сид генератора для воспроизводимости.
        """
        self.model = RandomForestRegressor(
            n_estimators=n_estimators, random_state=random_state, n_jobs=-1
        )
        self._fitted = False

    def fit(self, samples) -> None:
        """Обучает лес на размеченных образцах.

        Args:
            samples: Список :class:`src.data.loader.Sample` с известным ``count``.
        """
        X = np.stack([extract_features(s.load()) for s in samples])
        y = np.array([s.count for s in samples], dtype=np.float32)
        self.model.fit(X, y)
        self._fitted = True

    def predict(self, image: np.ndarray) -> int:
        """Предсказывает число клеток.

        Если модель не обучена — возвращает грубую оценку по числу больших
        связных компонент. Это позволяет UI работать сразу после установки.

        Args:
            image: Полутоновое изображение ``uint8``.

        Returns:
            Неотрицательное целое.
        """
        if not self._fitted:
            feats = extract_features(image)
            return int(max(0, round(feats[4])))
        x = extract_features(image).reshape(1, -1)
        return int(max(0, round(float(self.model.predict(x)[0]))))

    def save(self, path: str | Path) -> None:
        """Сериализует лес в joblib-файл."""
        joblib.dump(self.model, path)
        self._fitted = True

    def load(self, path: str | Path) -> "RandomForestCounter":
        """Загружает лес из joblib-файла."""
        self.model = joblib.load(path)
        self._fitted = True
        return self
