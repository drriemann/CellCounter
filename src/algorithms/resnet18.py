"""ResNet18-регрессор для подсчёта клеток (с поддержкой GPU/CUDA).

ImageNet-предобученный ResNet18 (с заменой первого слоя на grayscale-вход
и последнего на регрессионный выход) дообучается на синтетических данных.
Если установлен PyTorch с CUDA и в системе есть NVIDIA GPU — тренировка
и инференс идут на GPU автоматически.

Импорт torch выполняется лениво, чтобы остальная часть проекта работала
даже без установленного PyTorch (например, в облегчённой CPU-only сборке).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .base import CellCounter

# torch импортируем лениво — чтобы алгоритмы на классике работали без torch
_torch = None
_models = None


def _lazy_torch():
    global _torch, _models
    if _torch is None:
        import torch
        from torchvision import models
        _torch = torch
        _models = models
    return _torch, _models


def _build_model(weights: bool = False):
    torch, models = _lazy_torch()
    w = models.ResNet18_Weights.DEFAULT if weights else None
    net = models.resnet18(weights=w)
    # один вход (grayscale)
    old = net.conv1
    net.conv1 = torch.nn.Conv2d(1, old.out_channels, kernel_size=old.kernel_size,
                                stride=old.stride, padding=old.padding, bias=False)
    # один выход — регрессия числа клеток
    net.fc = torch.nn.Linear(net.fc.in_features, 1)
    return net


def _preprocess(image: np.ndarray, size: int = 224):
    torch, _ = _lazy_torch()
    import cv2
    if image.ndim == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    img = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
    t = torch.from_numpy(img).float().unsqueeze(0).unsqueeze(0) / 255.0
    return t


class ResNet18Counter(CellCounter):
    """ResNet18 в режиме регрессии числа клеток.

    Первый свёрточный слой переинициализирован под одноканальный вход
    (grayscale), последний полносвязный заменён на ``Linear(512, 1)`` —
    регрессионный выход. Можно стартовать с ImageNet-весов
    (``pretrained=True``) или с нуля.

    Attributes:
        device: Устройство — ``"cuda"`` или ``"cpu"``.
        net: PyTorch-модель ``torchvision.models.ResNet``.
    """

    display_name = "ResNet18 (CNN)"
    requires_training = True

    def __init__(self, device: str | None = None, pretrained: bool = True):
        """Создаёт модель и переносит её на выбранное устройство.

        Args:
            device: ``"cuda"`` / ``"cpu"`` / ``None``. При ``None``
                выбирается ``"cuda"``, если доступно, иначе ``"cpu"``.
            pretrained: Если ``True`` — стартует с ImageNet-весов, иначе
                со случайной инициализацией.
        """
        torch, _ = _lazy_torch()
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.net = _build_model(weights=pretrained).to(self.device)
        self._fitted = False

    def fit(self, samples, epochs: int = 8, batch_size: int = 16, lr: float = 1e-3,
            log_fn=print) -> None:
        """Дообучает сеть на размеченных образцах.

        Используется ``SmoothL1Loss`` (Huber) — устойчивая к выбросам
        регрессионная функция потерь. Оптимизатор — Adam.

        Args:
            samples: Список :class:`src.data.loader.Sample` с известным ``count``.
            epochs: Число эпох обучения.
            batch_size: Размер мини-батча. На 4 ГБ VRAM 16 — комфортно.
            lr: Скорость обучения для Adam.
            log_fn: Колбэк для вывода прогресса — по умолчанию ``print``.
                В UI передаём собственный логгер, чтобы текст уходил в окно лога.
        """
        torch, _ = _lazy_torch()
        from torch.utils.data import DataLoader, Dataset

        class _DS(Dataset):
            def __init__(self, samples):
                self.samples = samples
            def __len__(self):
                return len(self.samples)
            def __getitem__(self, i):
                s = self.samples[i]
                x = _preprocess(s.load()).squeeze(0)  # (1,H,W)
                y = torch.tensor([float(s.count)])
                return x, y

        dl = DataLoader(_DS(samples), batch_size=batch_size, shuffle=True, num_workers=0)
        opt = torch.optim.Adam(self.net.parameters(), lr=lr)
        loss_fn = torch.nn.SmoothL1Loss()
        self.net.train()
        for ep in range(epochs):
            running = 0.0
            n = 0
            for x, y in dl:
                x = x.to(self.device, non_blocking=True)
                y = y.to(self.device, non_blocking=True)
                opt.zero_grad()
                pred = self.net(x)
                loss = loss_fn(pred, y)
                loss.backward()
                opt.step()
                running += loss.item() * x.size(0)
                n += x.size(0)
            log_fn(f"epoch {ep + 1}/{epochs}  loss={running / max(n, 1):.3f}")
        self._fitted = True

    @staticmethod
    def _torch_no_grad():
        torch, _ = _lazy_torch()
        return torch.no_grad()

    def predict(self, image: np.ndarray) -> int:
        """Предсказывает число клеток на одном изображении.

        Args:
            image: Полутоновое или BGR изображение ``uint8``. Любой размер —
                будет приведено к 224×224 через ``cv2.resize``.

        Returns:
            Округлённое до целого неотрицательное предсказание.
        """
        torch, _ = _lazy_torch()
        self.net.eval()
        x = _preprocess(image).to(self.device)
        with torch.no_grad():
            y = self.net(x).item()
        return int(max(0, round(y)))

    def save(self, path: str | Path) -> None:
        """Сохраняет state_dict модели в ``*.pt`` файл."""
        torch, _ = _lazy_torch()
        torch.save(self.net.state_dict(), path)
        self._fitted = True

    def load(self, path: str | Path) -> "ResNet18Counter":
        """Загружает state_dict модели из ``*.pt`` файла.

        Args:
            path: Путь к сохранённому ``state_dict``.

        Returns:
            Сам объект для удобства чейнинга.
        """
        torch, _ = _lazy_torch()
        state = torch.load(path, map_location=self.device)
        self.net.load_state_dict(state)
        self.net.to(self.device)
        self._fitted = True
        return self
