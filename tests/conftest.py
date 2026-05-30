"""Pytest конфигурация: общий датасет для тестов."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# чтобы import src.* работал из tests/
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.generator import generate_dataset
from src.data.loader import CellDataset


def pytest_addoption(parser):
    parser.addoption("--data", default="data/test_set",
                     help="каталог с датасетом для тестов")
    parser.addoption("--n-test", type=int, default=10,
                     help="сколько изображений использовать в тесте")
    parser.addoption("--random-pick", action="store_true",
                     help="брать изображения случайно, иначе по порядку")
    parser.addoption("--rel-tol", type=float, default=0.10,
                     help="допустимая относительная ошибка")


@pytest.fixture(scope="session")
def cli_opts(pytestconfig):
    return {
        "data": pytestconfig.getoption("--data"),
        "n_test": pytestconfig.getoption("--n-test"),
        "random_pick": pytestconfig.getoption("--random-pick"),
        "rel_tol": pytestconfig.getoption("--rel-tol"),
    }


@pytest.fixture(scope="session")
def dataset(cli_opts):
    folder = Path(cli_opts["data"])
    if not folder.exists() or not any(folder.iterdir()):
        # стабильная маленькая выборка для CI/локального запуска
        generate_dataset(folder, n_images=30)
    return CellDataset(folder)


@pytest.fixture(scope="session")
def test_samples(dataset, cli_opts):
    import random
    n = min(cli_opts["n_test"], len(dataset))
    if cli_opts["random_pick"]:
        return random.sample(dataset.samples, n)
    return dataset.samples[:n]
