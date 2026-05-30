"""Базовые тесты: для каждого алгоритма проверяем, что доля изображений с
относительной ошибкой <= rel_tol достаточно высокая.

По умолчанию rel_tol=10% (требование ТЗ). Тест на отдельном изображении проходит,
если его относительная погрешность <= 10%.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.algorithms import REGISTRY
from src.testing import evaluate, save_html_report

MODELS_DIR = Path("models")
# минимальная доля пройденных изображений, чтобы тест метода считался удачным
MIN_PASS_RATE = 0.5


def _load(name: str):
    cls = REGISTRY[name]
    counter = cls()
    suffix = {"KNNExpert": ".joblib",
              "RandomForestCounter": ".joblib",
              "ResNet18Counter": ".pt"}.get(cls.__name__)
    if suffix:
        path = MODELS_DIR / f"{cls.__name__}{suffix}"
        if path.exists():
            counter.load(path)
    return counter


@pytest.mark.parametrize("method", list(REGISTRY))
def test_algorithm_accuracy(method, test_samples, cli_opts, tmp_path_factory):
    counter = _load(method)
    result = evaluate(counter, test_samples, rel_tol=cli_opts["rel_tol"])
    # сохраняем HTML-отчёт рядом с обычным pytest-html
    out = Path("reports") / f"report_{method.replace(' ', '_')}.html"
    save_html_report(result, out)
    assert result.pass_rate >= MIN_PASS_RATE, (
        f"{method}: pass_rate={result.pass_rate:.2f}, MAE={result.mae:.2f}, "
        f"mean_rel_err={result.mean_rel_err:.2f}"
    )


def test_dataset_not_empty(dataset):
    assert len(dataset) > 0, "Датасет пуст"


def test_registry_not_empty():
    assert len(REGISTRY) > 0, "Не зарегистрирован ни один алгоритм"
