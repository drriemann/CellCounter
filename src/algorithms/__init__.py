"""Пакет алгоритмов подсчёта клеток.

Каждый модуль регистрирует наследник :class:`CellCounter` через дескриптор
``__init_subclass__``. UI собирает список доступных методов автоматически —
достаточно положить новый модуль в эту папку и он появится в выпадающем списке.
"""
from .base import CellCounter, REGISTRY, discover

# импорт модулей запускает регистрацию подклассов
from . import knn_expert  # noqa: F401
from . import classical   # noqa: F401
from . import rf_features  # noqa: F401
from . import resnet18    # noqa: F401

discover()

__all__ = ["CellCounter", "REGISTRY", "discover"]
