"""Базовый класс алгоритма подсчёта клеток и реестр доступных методов.

Архитектура построена на дескрипторе ``__init_subclass__``: каждый новый
наследник :class:`CellCounter` автоматически попадает в глобальный словарь
:data:`REGISTRY`. UI получает список доступных методов простым обращением
к этому словарю — никакой ручной регистрации не требуется.

Чтобы добавить новый алгоритм, достаточно положить модуль в пакет
``src/algorithms/`` и объявить в нём подкласс :class:`CellCounter`.
Импорт модуля произойдёт при вызове :func:`discover`, после чего класс
сразу появится в выпадающем списке методов.

Example:
    Минимальный пример пользовательского алгоритма::

        from src.algorithms.base import CellCounter

        class AlwaysTen(CellCounter):
            display_name = "Заглушка (всегда 10)"

            def predict(self, image):
                return 10
"""
from __future__ import annotations

import importlib
import pkgutil
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np

REGISTRY: dict[str, type["CellCounter"]] = {}
"""Глобальный реестр всех зарегистрированных алгоритмов.

Ключ — человекочитаемое имя (``display_name`` или ``__name__`` подкласса),
значение — сам класс. Заполняется автоматически через ``__init_subclass__``.
"""


class CellCounter(ABC):
    """Базовый класс алгоритма подсчёта клеток на изображении.

    Подклассы автоматически регистрируются в :data:`REGISTRY` при объявлении —
    благодаря хуку ``__init_subclass__``. Подкласс обязан реализовать метод
    :meth:`predict`. Методы :meth:`fit`, :meth:`save`, :meth:`load`
    переопределяются только для обучаемых моделей.

    Attributes:
        display_name: Имя метода, под которым он отображается в UI и
            фигурирует в HTML-отчётах. Если ``None``, используется
            ``cls.__name__``.
        requires_training: Флаг для UI — нужно ли прогнать ``fit`` перед
            использованием. Чисто информативный, в логике не участвует.
    """

    display_name: str | None = None
    requires_training: bool = False

    def __init_subclass__(cls, **kwargs):
        """Автоматически регистрирует подкласс в глобальном REGISTRY.

        Вызывается интерпретатором единожды при объявлении подкласса.
        Имя ключа берётся из ``cls.display_name``, либо из ``cls.__name__``.
        """
        super().__init_subclass__(**kwargs)
        key = cls.display_name or cls.__name__
        REGISTRY[key] = cls

    # --- API ---
    def fit(self, samples) -> None:
        """Обучает модель на размеченных данных.

        По умолчанию ничего не делает — нужно переопределять только
        в обучаемых алгоритмах.

        Args:
            samples: Список объектов ``Sample`` (из ``src.data.loader``).
                Образцы без разметки (``count is None``) должны быть
                отфильтрованы вызывающей стороной.
        """

    @abstractmethod
    def predict(self, image: np.ndarray) -> int:
        """Предсказывает число клеток на одном изображении.

        Args:
            image: Полутоновое 2D-изображение (``uint8``, ``shape=(H, W)``)
                либо BGR ``(H, W, 3)`` — реализации обычно сами приводят
                к нужному формату.

        Returns:
            Неотрицательное целое — оценка числа клеток.
        """

    def save(self, path: str | Path) -> None:
        """Сохраняет состояние модели на диск.

        По умолчанию ничего не сохраняет (для алгоритмов без параметров).
        Для обучаемых моделей нужно сериализовать веса/гиперпараметры.

        Args:
            path: Путь к файлу, куда писать модель.
        """

    def load(self, path: str | Path) -> "CellCounter":
        """Загружает состояние модели с диска.

        Возвращает ``self``, чтобы можно было использовать в чейне:
        ``counter = MyCounter().load(path)``.

        Args:
            path: Путь к ранее сохранённому файлу модели.

        Returns:
            Сам объект ``CellCounter`` для удобства чейнинга.
        """
        return self


def discover() -> dict[str, type[CellCounter]]:
    """Импортирует все подмодули пакета алгоритмов, чтобы зарегистрировать классы.

    Вызывается из ``src/algorithms/__init__.py``. Любой ``*.py`` файл рядом
    с этим модулем (кроме ``base.py`` и ``__init__.py``) импортируется,
    что запускает срабатывание ``__init_subclass__`` для всех подклассов
    :class:`CellCounter` внутри. Можно расширить функцию, чтобы подхватывать
    плагины из сторонних пакетов.

    Returns:
        Текущее состояние :data:`REGISTRY` после импорта подмодулей.
    """
    pkg_path = Path(__file__).parent
    for mod in pkgutil.iter_modules([str(pkg_path)]):
        if mod.name in {"base", "__init__"}:
            continue
        importlib.import_module(f"{__package__}.{mod.name}")
    return REGISTRY
