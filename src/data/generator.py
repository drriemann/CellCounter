"""Синтетический генератор изображений клеток для обучения и тестирования.

Имитирует флуоресцентные снимки в стиле BBBC005: тёмный фон + светлые
эллиптические "клетки" с небольшим случайным разворотом и шумом. Цель —
получить датасет с **точно известным** числом клеток на каждом изображении,
чтобы можно было обучать и проверять регрессионные модели подсчёта.

Имя файла кодирует число клеток — ``img_{idx:05d}_C{count}.png`` — что
впоследствии разбирается загрузчиком (см. ``src/data/loader.py``).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class GenConfig:
    """Параметры генератора синтетических клеток.

    Все поля имеют разумные значения по умолчанию (256x256, 5–35 клеток),
    подходящие для быстрого прогона на CPU. Для более крупных изображений
    стоит увеличивать ``cell_radius_range`` и ``blur_ksize`` пропорционально.

    Attributes:
        image_size: Сторона квадратного изображения в пикселях.
        min_cells: Минимальное число клеток на изображении (включительно).
        max_cells: Максимальное число клеток (включительно).
        cell_radius_range: ``(min_r, max_r)`` — диапазон радиусов клеток в пикселях.
            Радиус каждой клетки выбирается случайно в этом интервале.
        bg_intensity: Яркость фона (0–255). По умолчанию 15 — почти чёрный.
        cell_intensity_range: Диапазон яркости тела клетки (0–255).
        noise_sigma: Стандартное отклонение гауссова шума, добавляемого поверх.
        blur_ksize: Размер ядра гауссова размытия (нечётное, ≥1).
            При 1 размытие не применяется.
        min_dist_factor: Минимальное расстояние между центрами клеток как
            доля от среднего радиуса. ``1.6`` означает «клетки могут касаться,
            но не сильно сливаются». Меньше — сильнее перекрытие.
        max_placement_attempts: Сколько раз пытаться разместить клетку, прежде
            чем сдаться. Защищает от бесконечного цикла при слишком плотных
            настройках.
    """
    image_size: int = 256
    min_cells: int = 5
    max_cells: int = 35
    cell_radius_range: tuple[int, int] = (7, 12)
    bg_intensity: int = 15
    cell_intensity_range: tuple[int, int] = (140, 230)
    noise_sigma: float = 6.0
    blur_ksize: int = 3
    min_dist_factor: float = 1.6
    max_placement_attempts: int = 100


def _draw_cell(img: np.ndarray, cx: int, cy: int, r: int, intensity: int) -> None:
    """Рисует одну клетку в виде эллипса со случайным разворотом.

    Args:
        img: Целевое полутоновое изображение (in-place изменение).
        cx, cy: Центр эллипса.
        r: Базовый радиус — большая полуось эллипса.
        intensity: Яркость заливки (0–255).
    """
    # эллипс со случайным поворотом — клетки редко идеально круглые
    axes = (r, max(3, int(r * random.uniform(0.7, 1.0))))
    angle = random.randint(0, 180)
    cv2.ellipse(img, (cx, cy), axes, angle, 0, 360, intensity, -1, lineType=cv2.LINE_AA)


def generate_image(count: int | None = None, cfg: GenConfig | None = None,
                   seed: int | None = None) -> tuple[np.ndarray, int]:
    """Создаёт одно синтетическое изображение клеток.

    Использует rejection sampling: для каждой новой клетки пытается найти
    позицию, не пересекающуюся с уже размещёнными, до
    ``cfg.max_placement_attempts`` раз. Если не удаётся — генерация останавливается
    раньше, и возвращённое ``count`` оказывается меньше запрошенного.

    Args:
        count: Желаемое число клеток. Если ``None``, выбирается случайно
            из диапазона ``[cfg.min_cells, cfg.max_cells]``.
        cfg: Параметры генерации. По умолчанию — :class:`GenConfig` со
            значениями из коробки.
        seed: Сид для воспроизводимости. Если ``None`` — используется
            глобальное состояние ``random``/``numpy.random``.

    Returns:
        Кортеж ``(image, num_cells)``:

        * ``image`` — массив ``uint8`` формы ``(image_size, image_size)``,
        * ``num_cells`` — фактически размещённое число клеток
          (может быть меньше запрошенного при плотных настройках).
    """
    cfg = cfg or GenConfig()
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    if count is None:
        count = random.randint(cfg.min_cells, cfg.max_cells)

    img = np.full((cfg.image_size, cfg.image_size), cfg.bg_intensity, dtype=np.uint8)
    margin = cfg.cell_radius_range[1] + 2
    avg_r = sum(cfg.cell_radius_range) / 2
    min_dist = avg_r * cfg.min_dist_factor
    placed: list[tuple[int, int]] = []
    actual = 0
    for _ in range(count):
        for _attempt in range(cfg.max_placement_attempts):
            cx = random.randint(margin, cfg.image_size - margin)
            cy = random.randint(margin, cfg.image_size - margin)
            if all((cx - px) ** 2 + (cy - py) ** 2 >= min_dist ** 2 for px, py in placed):
                break
        else:
            # не удалось разместить — возможно, попросили слишком много клеток
            break
        r = random.randint(*cfg.cell_radius_range)
        inten = random.randint(*cfg.cell_intensity_range)
        _draw_cell(img, cx, cy, r, inten)
        placed.append((cx, cy))
        actual += 1
    count = actual

    if cfg.blur_ksize > 1:
        img = cv2.GaussianBlur(img, (cfg.blur_ksize, cfg.blur_ksize), 0)
    noise = np.random.normal(0, cfg.noise_sigma, img.shape)
    img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return img, count


def generate_dataset(out_dir: str | Path, n_images: int = 200,
                     cfg: GenConfig | None = None, seed: int = 42,
                     clean: bool = True) -> Path:
    """Генерирует датасет PNG-файлов с числом клеток, закодированным в имени.

    Имя каждого файла — ``img_{i:05d}_C{count}.png``, где ``count`` — фактически
    размещённое число клеток. Загрузчик ``CellDataset`` извлекает это число
    регулярным выражением ``_C(\\d+)``.

    Args:
        out_dir: Каталог, куда сохранять файлы. Создаётся при необходимости.
        n_images: Сколько изображений сгенерировать.
        cfg: Параметры генерации. По умолчанию — :class:`GenConfig` из коробки.
        seed: Сид для воспроизводимости. Каждое изображение получает
            ``seed + i`` — два запуска с одинаковым ``seed`` дают одинаковый датасет.
        clean: Если ``True`` (по умолчанию) — удаляет все ``*.png/*.jpg/...``
            из ``out_dir`` перед генерацией. Это страхует от ситуации, когда
            старые файлы «доживают» и попадают в выборку.

    Returns:
        Путь к каталогу с сгенерированным датасетом (равен ``out_dir``).
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if clean:
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.tif", "*.tiff"):
            for old in out_dir.glob(ext):
                old.unlink()
    rnd = random.Random(seed)
    for i in range(n_images):
        target = rnd.randint((cfg or GenConfig()).min_cells,
                             (cfg or GenConfig()).max_cells)
        img, count = generate_image(count=target, cfg=cfg, seed=seed + i)
        fname = out_dir / f"img_{i:05d}_C{count}.png"
        cv2.imwrite(str(fname), img)
    return out_dir


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="data/generated", help="каталог для сохранения")
    p.add_argument("--n", type=int, default=200, help="число изображений")
    args = p.parse_args()
    out = generate_dataset(args.out, n_images=args.n)
    print(f"Сгенерировано {args.n} изображений в {out}")
