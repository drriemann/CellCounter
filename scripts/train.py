"""Тренировочный пайплайн для всех обучаемых методов проекта.

Скрипт-обёртка, объединяющая:

1. Генерацию датасета (``data/generated/`` — train, ``data/holdout/`` — eval).
2. Train/validation split внутри train.
3. Обучение KNN, Random Forest и ResNet18 через их ``fit()`` методы.
4. Сохранение весов в ``models/``.
5. Печать честных метрик на hold-out — модели этих картинок никогда не видели.

Запуск:
    .venv\\Scripts\\python.exe scripts\\train.py --n-train 400 --epochs 8

Полезные опции:
    --regen          перегенерировать датасет (например, если поменялись параметры
                     генератора в коде)
    --no-resnet      не обучать ResNet18 — например, если PyTorch не установлен
                     или нужно быстро прогнать только классические методы
    --data <path>    альтернативный каталог обучающего датасета
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# чтобы запускать как 'python scripts/train.py' без установки пакета
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.algorithms import REGISTRY  # noqa: E402
from src.algorithms.knn_expert import KNNExpert  # noqa: E402
from src.algorithms.rf_features import RandomForestCounter  # noqa: E402
from src.data.generator import generate_dataset  # noqa: E402
from src.data.loader import CellDataset  # noqa: E402


def main() -> None:
    """Точка входа: парсит CLI-аргументы, обучает модели, печатает метрики."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", default="data/generated",
                   help="каталог обучающего датасета")
    p.add_argument("--n-train", type=int, default=600,
                   help="число изображений в обучающем датасете")
    p.add_argument("--epochs", type=int, default=8,
                   help="число эпох для ResNet18")
    p.add_argument("--no-resnet", action="store_true",
                   help="не обучать ResNet18 (например, если torch не установлен)")
    p.add_argument("--regen", action="store_true",
                   help="перегенерировать датасет, даже если папки уже есть")
    args = p.parse_args()

    data_dir = Path(args.data)
    if args.regen or not data_dir.exists() or not any(data_dir.iterdir()):
        print(f"Генерирую {args.n_train} изображений в {data_dir}…")
        generate_dataset(data_dir, n_images=args.n_train, seed=42)

    # отдельный hold-out: модель никогда не увидит этих изображений.
    # Разный seed гарантирует непересекающиеся выборки.
    holdout_dir = Path("data/holdout")
    if args.regen or not holdout_dir.exists() or not any(holdout_dir.iterdir()):
        n_hold = max(50, args.n_train // 4)
        print(f"Генерирую hold-out: {n_hold} изображений в {holdout_dir}…")
        generate_dataset(holdout_dir, n_images=n_hold, seed=12345)

    ds = CellDataset(data_dir)
    train, test = ds.split(0.8, seed=0)
    holdout = CellDataset(holdout_dir)
    print(f"Train: {len(train)}  | Val (внутри data): {len(test)}  | "
          f"Hold-out: {len(holdout)}")

    models_dir = Path("models"); models_dir.mkdir(exist_ok=True)

    # --- KNN ---
    print("\n[1/3] KNN + экспертные признаки")
    t0 = time.time()
    knn = KNNExpert(k=5)
    knn.fit(train)
    knn.save(models_dir / "KNNExpert.joblib")
    print(f"  обучен за {time.time() - t0:.1f}s")

    # --- RF ---
    print("\n[2/3] Random Forest")
    t0 = time.time()
    rf = RandomForestCounter(n_estimators=200)
    rf.fit(train)
    rf.save(models_dir / "RandomForestCounter.joblib")
    print(f"  обучен за {time.time() - t0:.1f}s")

    # --- ResNet18 ---
    net = None
    if not args.no_resnet:
        print("\n[3/3] ResNet18")
        try:
            from src.algorithms.resnet18 import ResNet18Counter
            net = ResNet18Counter(pretrained=True)
            print(f"  устройство: {net.device}")
            t0 = time.time()
            net.fit(train, epochs=args.epochs, batch_size=16, lr=1e-3)
            net.save(models_dir / "ResNet18Counter.pt")
            print(f"  обучен за {time.time() - t0:.1f}s")
        except Exception as e:
            print(f"  ResNet18 пропущен: {e}")
            net = None
    else:
        print("\n[3/3] ResNet18 — пропущен (--no-resnet)")

    # --- быстрая оценка на hold-out (модель этих картинок не видела) ---
    print("\n=== Оценка на hold-out ===")
    from src.testing import evaluate
    for name, m in [("KNN", knn), ("RF", rf)]:
        r = evaluate(m, holdout.samples)
        print(f"  {name:6s} pass={r.n_passed}/{r.n} ({r.pass_rate * 100:.0f}%) "
              f"MAE={r.mae:.2f} rel_err={r.mean_rel_err * 100:.1f}%")
    if net is not None:
        r = evaluate(net, holdout.samples)
        print(f"  ResNet pass={r.n_passed}/{r.n} ({r.pass_rate * 100:.0f}%) "
              f"MAE={r.mae:.2f} rel_err={r.mean_rel_err * 100:.1f}%")

    print("\nГотово. Модели сохранены в", models_dir.resolve())
    print("Доступные алгоритмы:", list(REGISTRY))


if __name__ == "__main__":
    main()
