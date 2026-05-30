<div align="center">

<img src="docs/images/banner.png" width="720" alt="Cell Counter banner">

# Cell Counter

**Система подсчёта клеток на гистологических изображениях**
PyQt-приложение · 4 метода (KNN / RF / ResNet18 / Watershed) · HTML-отчёты · GPU/CUDA

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.6+cu124-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![PyQt6](https://img.shields.io/badge/PyQt-6-41CD52?logo=qt&logoColor=white)](https://www.riverbankcomputing.com/software/pyqt/)
[![CUDA](https://img.shields.io/badge/CUDA-12.4-76B900?logo=nvidia&logoColor=white)](https://developer.nvidia.com/cuda-toolkit)
[![Tests](https://img.shields.io/badge/pytest-6%2F6%20passed-2ea44f)](#тестирование)
[![License](https://img.shields.io/badge/license-Academic-blue)](#лицензия)

<img src="docs/images/demo.gif" width="720" alt="Демонстрация работы Cell Counter">

</div>

---

## Содержание

- [Описание](#описание)
- [Возможности](#возможности)
- [Скриншоты](#скриншоты)
- [Архитектура](#архитектура)
- [Установка](#установка)
- [Быстрый старт](#быстрый-старт)
- [Доступные алгоритмы](#доступные-алгоритмы)
- [Тестирование](#тестирование)
- [Параметры генератора](#параметры-генератора)
- [Расширение: свой алгоритм](#расширение-свой-алгоритм)
- [Структура проекта](#структура-проекта)
- [Команда](#команда)
- [Лицензия](#лицензия)

---

## Описание

**Cell Counter** — учебный проект, реализующий задачу подсчёта количества клеток на
синтетических флуоресцентных изображениях в стиле BBBC005. Цель — сравнить четыре
принципиально разных подхода на одной задаче:

- **Экспертный** (без обучения): OpenCV watershed на distance transform.
- **KNN + экспертные признаки**: 10-мерный признаковый вектор → KNN-регрессор.
- **Random Forest**: тот же признаковый вектор → ансамбль деревьев.
- **ResNet18 (CNN)**: предобученная на ImageNet сеть, fine-tune под регрессию.

Все методы соответствуют единому интерфейсу `CellCounter` и автоматически
регистрируются в реестре через `__init_subclass__` — для добавления нового метода
достаточно положить модуль в `src/algorithms/` (см. [Расширение](#расширение-свой-алгоритм)).

## Возможности

- 🖼 **Два источника данных**: загрузка из каталога (любая папка с PNG/JPG/TIF,
  число клеток в имени файла) и встроенный **синтетический генератор** с
  настраиваемыми параметрами (размер фото, диапазон числа клеток).
- 🧠 **Авто-обнаружение методов**: выпадающий список в UI заполняется через
  дескриптор-паттерн — никакой ручной регистрации.
- 🎯 **Тестирование точности**: критерий ТЗ — относительная погрешность ≤ 10%
  на изображение. Можно выбрать N тестов, по порядку или случайно.
- 📊 **HTML-отчёты**: автоматически сохраняются в `reports/`, доступна история
  и сводный отчёт **«Сравнить все методы»** на одной выборке.
- 🌗 **Светлая / тёмная тема** — переключается одной кнопкой, синхронизировано
  для интерфейса и просмотра отчётов; сторонние HTML (например, pytest-html)
  также адаптируются.
- 🚀 **GPU**: ResNet18 автоматически использует CUDA, если доступна
  (RTX 3050 4 GB → ~15 секунд на 6 эпох).
- 🧪 **pytest + HTML report**: 6/6 проходят на hold-out выборке.

## Скриншоты

<div align="center">

<table>
<tr>
<td align="center"><b>Главное окно — тёмная тема</b></td>
<td align="center"><b>Главное окно — светлая тема</b></td>
</tr>
<tr>
<td><img src="docs/images/main_window_dark.png" alt="Главное окно, тёмная тема"></td>
<td><img src="docs/images/main_window_light.png" alt="Главное окно, светлая тема"></td>
</tr>
<tr>
<td align="center"><b>Вкладка «Отчёт»</b></td>
<td align="center"><b>Сравнение методов</b></td>
</tr>
<tr>
<td><img src="docs/images/report_tab.png" alt="Вкладка с HTML-отчётом теста"></td>
<td><img src="docs/images/comparison_report.png" alt="Сводный отчёт сравнения методов"></td>
</tr>
</table>

</div>

## Архитектура

```text
                     ┌─────────────────────────────────────────────┐
                     │              PyQt6 GUI (main.py)            │
                     │   ┌──────────┐    ┌──────────────────────┐  │
                     │   │  «Демо»  │    │      «Отчёт»         │  │
                     │   └──────────┘    └──────────────────────┘  │
                     └────────┬────────────────────┬───────────────┘
                              │                    │
              ┌───────────────┼────────────┐       │
              ▼               ▼            ▼       ▼
        ┌──────────┐    ┌──────────┐  ┌────────────────────┐
        │  data/   │    │ algorithms│  │     testing/      │
        │          │    │           │  │                    │
        │ generator│    │ REGISTRY  │  │  evaluate()        │
        │ loader   │    │ ───────── │  │  predict_all()     │
        │          │    │ knn       │  │  save_html_report  │
        └────┬─────┘    │ rf        │  └─────────┬──────────┘
             │          │ resnet18  │            │
             │          │ watershed │            ▼
             │          └─────┬─────┘     ┌──────────────┐
             │                │           │  reports/    │
             ▼                ▼           │  *.html      │
        ┌──────────┐    ┌──────────┐      └──────────────┘
        │  data/   │    │  models/ │
        │ holdout  │    │  *.pt    │
        │ generated│    │  *.joblib│
        └──────────┘    └──────────┘
```

**Ключевые решения:**

- **Descriptor-pattern для алгоритмов.** `CellCounter.__init_subclass__` автоматически
  регистрирует подклассы в глобальном `REGISTRY: dict[str, type[CellCounter]]`. UI
  читает `REGISTRY` для заполнения комбобокса — никакого hard-coded списка методов.
- **Hold-out изоляция.** `scripts/train.py` генерирует **две** папки: `data/generated/`
  для обучения и `data/holdout/` для честной оценки (разные seed-ы). UI по умолчанию
  открывает `data/holdout/`.
- **Тематизация отчётов.** Наши HTML используют CSS-переменные + `@media
  (prefers-color-scheme: dark)`. Сторонние HTML (pytest_report) в тёмной теме
  получают inline-инжект `!important`-CSS поверх своей стилизации.

## Установка

### Требования

- Windows / Linux / macOS
- **Python 3.11+** (тестировалось на 3.11.4)
- ~3 GB свободного места (Torch + WebEngine)
- *Опционально:* NVIDIA GPU с CUDA 12.4+ для ускорения ResNet18

### Шаги

```bash
# 1. Клонировать репозиторий
git clone https://github.com/phyalexander/cell-counter.git
cd cell-counter

# 2. Создать и активировать виртуальное окружение
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# 3. Установить базовые зависимости
pip install --upgrade pip
pip install -r requirements.txt

# 4. Установить PyTorch
# С CUDA (рекомендуется при наличии NVIDIA GPU):
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
# Только CPU:
pip install torch torchvision
```

### Проверка GPU (опционально)

```bash
python -c "import torch; print('CUDA:', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
```

Ожидаемый вывод при наличии GPU:
```
CUDA: True NVIDIA GeForce RTX 3050 Laptop GPU
```

## Быстрый старт

### 1. Сгенерировать датасет и обучить модели

```bash
python scripts/train.py --n-train 400 --epochs 8
```

Скрипт создаст `data/generated/` (train) и `data/holdout/` (eval), обучит KNN +
Random Forest + ResNet18, сохранит веса в `models/` и напечатает метрики на
hold-out:

```text
=== Оценка на hold-out ===
  KNN    pass=85/100 (85%) MAE=0.92 rel_err=7.0%
  RF     pass=96/100 (96%) MAE=0.71 rel_err=3.6%
  ResNet pass=86/100 (86%) MAE=1.04 rel_err=5.8%
```

### 2. Запустить GUI

```bash
python main.py
```

В окне:

1. Выберите источник: **«Загрузка из каталога»** (по умолчанию `data/holdout/`)
   или **«Генератор»** с параметрами.
2. **«Случайное изображение»** → откроется случайный сэмпл, показывается истинное число.
3. Выберите **метод** из выпадающего списка (при наведении — описание алгоритма).
4. **«Посчитать клетки»** → прогноз и отн. ошибка отображаются под картинкой.
5. **«Запустить тест»** или **«Сравнить все методы»** → HTML-отчёт во вкладке «Отчёт».

### 3. Прогнать pytest

```bash
pytest                              # дефолтные параметры
pytest --n-test 50 --random-pick    # 50 случайных, порог 10%
```

## Доступные алгоритмы

| Метод | Тип | Признаки / Архитектура | Файл |
|---|---|---|---|
| **KNN + экспертные признаки** | k-NN регрессор | 10-D: яркость, площади CC, distance transform | [`knn_expert.py`](src/algorithms/knn_expert.py) |
| **Random Forest** | Ансамбль деревьев | те же 10 признаков, 200 деревьев | [`rf_features.py`](src/algorithms/rf_features.py) |
| **ResNet18 (CNN)** | Глубокая сеть | ImageNet pretrained → 1-канал вход, 1-нейрон выход | [`resnet18.py`](src/algorithms/resnet18.py) |
| **Экспертный (watershed)** | Без обучения | Otsu + морфология + distance peaks | [`classical.py`](src/algorithms/classical.py) |

## Тестирование

Pytest проверяет точность каждого метода на отдельной выборке. Тест для **одного
изображения** считается пройденным, если относительная погрешность **≤ 10%** —
это требование ТЗ.

```bash
pytest                                              # 6 тестов
pytest --n-test 50 --random-pick --rel-tol 0.10     # с параметрами
```

CLI-опции (из [`tests/conftest.py`](tests/conftest.py)):

| Опция | По умолчанию | Что значит |
|---|---|---|
| `--n-test` | 10 | Сколько изображений включать в тест |
| `--random-pick` | off | Случайная выборка вместо первых N |
| `--rel-tol` | 0.10 | Порог относительной ошибки на изображение |
| `--data` | `data/test_set` | Папка с тестовым датасетом |

Результаты сохраняются в `reports/pytest_report.html` (общий) и `reports/report_<метод>_<ts>.html`
(по каждому методу). Все отчёты автоматически отображаются во вкладке «Отчёт» GUI.

## Параметры генератора

В UI на левой панели можно настроить:

| Параметр | Диапазон | По умолчанию |
|---|---|---|
| N изображений | 10 – 5000 | 150 |
| Размер фото, px | 64 – 1024 (шаг 32) | 256 |
| Клеток мин / макс | 0 – 500 | 5 / 35 |

Радиус клеток и блюр автомасштабируются под `image_size`. Каждое нажатие
«Сгенерировать датасет» использует свежий seed — гарантированно новые изображения.

## Расширение: свой алгоритм

Добавить новый метод подсчёта — три строчки:

```python
# src/algorithms/my_method.py
from .base import CellCounter

class MyMethod(CellCounter):
    display_name = "Мой метод"

    def predict(self, image):
        # ваша логика
        return count
```

И всё — метод **автоматически** появится в:

- выпадающем списке UI;
- параметризации pytest;
- сводном отчёте «Сравнить все методы».

Это работает благодаря дескриптор-паттерну в [`base.py`](src/algorithms/base.py):
подкласс регистрируется при объявлении через `__init_subclass__`, а
[`discover()`](src/algorithms/base.py) импортирует все модули рядом с собой.

## Структура проекта

```text
APython_0526/
├── main.py                       # точка входа PyQt
├── pytest.ini                    # настройки pytest + HTML-отчёт
├── requirements.txt
├── README.md                     # этот файл
├── docs/
│   └── images/                   # скриншоты и GIF для README (см. docs/images/README.md)
├── src/
│   ├── algorithms/               # автообнаруживаемые методы подсчёта
│   │   ├── base.py               # CellCounter + REGISTRY (__init_subclass__)
│   │   ├── _features.py          # общий 10-D признаковый вектор
│   │   ├── knn_expert.py
│   │   ├── rf_features.py
│   │   ├── resnet18.py
│   │   └── classical.py
│   ├── data/
│   │   ├── generator.py          # синтетический генератор клеток
│   │   └── loader.py             # CellDataset, парсинг C{N} из имени
│   ├── testing/
│   │   └── runner.py             # evaluate(), predict_all(), save_*_report()
│   └── ui/
│       └── main_window.py        # PyQt-окно
├── scripts/
│   └── train.py                  # обучение KNN / RF / ResNet18
├── tests/
│   ├── conftest.py
│   └── test_algorithms.py
├── models/                       # сохранённые веса (.joblib, .pt)
├── data/
│   ├── generated/                # обучающий набор
│   └── holdout/                  # независимый тестовый набор
└── reports/                      # HTML-отчёты (свои и pytest-html)
```

## Команда


1. 👤 Человек 1 – Александр Иванов https://github.com/drriemann
2. 👤 Человек 2 — Александр Федоров https://github.com/phyalexander
3. 👤 Человек 3 — Глеб Фридман https://github.com/Gorshok-Undead


## Лицензия

[MIT](https://github.com/phyalexander/histology_cell_counter/blob/main/LICENSE) License
