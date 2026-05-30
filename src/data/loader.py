"""Загрузка датасета из каталога файлов.

Имя файла должно содержать подстроку ``_C{N}``, где ``N`` — целое число
клеток на изображении (например ``img_00123_C42.png``). Это число извлекается
регулярным выражением и используется как таргет регрессии.

С версии «inference-mode» поддерживается и загрузка файлов **без разметки**:
если включить флаг ``include_unlabeled=True``, в датасет попадут любые
картинки из папки — у них поле ``Sample.count`` будет ``None``. Такие
образцы пригодны только для прогноза («Прогноз по всем»), но не для
обучения или оценки точности — их нужно фильтровать через
:meth:`CellDataset.labeled_samples`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

_COUNT_RE = re.compile(r"_C(\d+)", re.IGNORECASE)
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def parse_count_from_name(name: str) -> int | None:
    """Извлекает число клеток из имени файла.

    Ищет первое вхождение шаблона ``_C(\\d+)`` (регистр не важен).
    Пример: ``"img_00012_C42.png" -> 42``.

    Args:
        name: Имя файла (с расширением или без).

    Returns:
        Извлечённое число или ``None``, если шаблон не найден.
    """
    m = _COUNT_RE.search(name)
    return int(m.group(1)) if m else None


@dataclass
class Sample:
    """Один образец датасета: путь к файлу + истинное число клеток.

    Attributes:
        path: Абсолютный или относительный путь к изображению на диске.
        count: Истинное число клеток (распознанное из имени файла), либо
            ``None`` — если файл загружен без разметки (inference-режим).
    """
    path: Path
    count: int | None  # None — для изображений без разметки (режим inference)

    def load(self) -> np.ndarray:
        """Читает изображение с диска в полутоновом формате.

        Returns:
            ``numpy`` массив ``uint8`` формы ``(H, W)``.

        Raises:
            IOError: Если файл не существует или не читается через OpenCV.
        """
        img = cv2.imread(str(self.path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise IOError(f"Не удалось прочитать {self.path}")
        return img


def list_samples(folder: str | Path, include_unlabeled: bool = False) -> list[Sample]:
    """Собирает список Sample из директории.

    Args:
        folder: Путь к каталогу с изображениями.
        include_unlabeled: Если ``True``, в датасет включаются и файлы без
            ``_C{N}`` в имени — их ``count`` будет ``None``. Подходит для
            режима inference, когда истинное число клеток заранее не известно.
            По умолчанию ``False`` — поведение совместимо со старым кодом
            (только размеченные файлы).

    Returns:
        Отсортированный по имени список объектов :class:`Sample`. Если папка
        не существует — пустой список (исключение не выбрасывается).
    """
    folder = Path(folder)
    out: list[Sample] = []
    if not folder.exists():
        return out
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in _IMG_EXTS:
            continue
        cnt = parse_count_from_name(p.name)
        if cnt is None and not include_unlabeled:
            continue
        out.append(Sample(p, cnt))
    return out


class CellDataset:
    """Удобная обёртка над списком Sample.

    Поддерживает индексацию, итерирование, случайный train/test split
    и фильтрацию размеченных образцов.

    Attributes:
        folder: Каталог-источник, переданный в конструктор.
        include_unlabeled: Был ли активен режим включения файлов без разметки.
        samples: Список всех загруженных образцов в порядке имён файлов.

    Example:
        Базовое использование::

            ds = CellDataset("data/holdout")
            print(len(ds))             # сколько изображений всего
            img, count = ds[0]         # доступ по индексу
            for img, count in ds:      # итерирование по парам
                ...
            train, test = ds.split(0.8)
    """

    def __init__(self, folder: str | Path, include_unlabeled: bool = False):
        """Загружает датасет из указанной папки.

        Args:
            folder: Путь к каталогу с изображениями.
            include_unlabeled: См. :func:`list_samples`.
        """
        self.folder = Path(folder)
        self.include_unlabeled = include_unlabeled
        self.samples = list_samples(folder, include_unlabeled=include_unlabeled)

    @property
    def n_labeled(self) -> int:
        """Сколько изображений в датасете имеют известное истинное число клеток."""
        return sum(1 for s in self.samples if s.count is not None)

    @property
    def has_any_labels(self) -> bool:
        """``True``, если хотя бы один образец размечен."""
        return self.n_labeled > 0

    @property
    def is_fully_labeled(self) -> bool:
        """``True``, если в датасете нет ни одного образца без разметки."""
        return self.samples and self.n_labeled == len(self.samples)

    def labeled_samples(self) -> list[Sample]:
        """Возвращает только размеченные образцы.

        Используется обучением и тестированием точности — операциями,
        которым требуется истинное значение.

        Returns:
            Новый список из :class:`Sample`, отфильтрованный по ``count is not None``.
        """
        return [s for s in self.samples if s.count is not None]

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[np.ndarray, int]:
        s = self.samples[idx]
        return s.load(), s.count

    def __iter__(self) -> Iterator[tuple[np.ndarray, int]]:
        for s in self.samples:
            yield s.load(), s.count

    def split(self, train_frac: float = 0.8, seed: int = 0) -> tuple[list[Sample], list[Sample]]:
        """Делит датасет на train/test случайным образом.

        Args:
            train_frac: Доля для тренировочной части (0.0–1.0).
            seed: Сид для воспроизводимости перемешивания.

        Returns:
            Кортеж ``(train_samples, test_samples)``.
        """
        import random
        rnd = random.Random(seed)
        idxs = list(range(len(self.samples)))
        rnd.shuffle(idxs)
        cut = int(len(idxs) * train_frac)
        train = [self.samples[i] for i in idxs[:cut]]
        test = [self.samples[i] for i in idxs[cut:]]
        return train, test
