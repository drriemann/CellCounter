"""Прогон алгоритма по выборке и формирование HTML-отчётов.

Модуль предоставляет два сценария оценки:

* :func:`evaluate` — режим тестирования точности. Требует разметку
  (истинное число клеток у каждого образца). Считает relative error,
  сравнивает с порогом и помечает изображения PASS/FAIL.
* :func:`predict_all` — режим inference. Истинное значение не нужно,
  просто возвращается прогноз для каждого изображения. Используется
  для произвольных папок без таргетов.

Критерий ТЗ для одного изображения: относительная погрешность ≤ 10%.
Если истинное значение 0 — допускаем только нулевую абсолютную ошибку.

Сгенерированные HTML-отчёты сохраняются с CSS, поддерживающим
обе темы (через ``@media (prefers-color-scheme: dark)`` и явный
``html[data-theme="..."]`` атрибут).
"""
from __future__ import annotations

import datetime as dt
import html
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

REL_TOL_DEFAULT = 0.10


@dataclass
class ItemResult:
    """Результат проверки одного изображения.

    Attributes:
        name: Имя файла.
        truth: Истинное число клеток (из имени файла).
        pred: Предсказание алгоритма.
        rel_err: Относительная ошибка (``|pred - truth| / truth``).
            Для ``truth == 0`` равна 0 при ``pred == 0`` и +inf иначе.
        passed: ``True``, если ``rel_err <= rel_tol``.
    """
    name: str
    truth: int
    pred: int
    rel_err: float
    passed: bool


@dataclass
class EvalResult:
    """Агрегированный результат тестирования метода.

    Attributes:
        method: Человекочитаемое имя метода (``display_name``).
        rel_tol: Порог относительной ошибки, по которому считался PASS/FAIL.
        items: Список :class:`ItemResult` — по одному на изображение.
    """
    method: str
    rel_tol: float
    items: list[ItemResult] = field(default_factory=list)

    @property
    def n(self) -> int:
        """Общее число оценённых изображений."""
        return len(self.items)

    @property
    def n_passed(self) -> int:
        """Сколько изображений прошли порог."""
        return sum(1 for it in self.items if it.passed)

    @property
    def pass_rate(self) -> float:
        """Доля пройденных изображений в ``[0, 1]``."""
        return self.n_passed / self.n if self.n else 0.0

    @property
    def mae(self) -> float:
        """Средняя абсолютная ошибка ``mean(|pred - truth|)``."""
        if not self.items:
            return 0.0
        return float(np.mean([abs(it.pred - it.truth) for it in self.items]))

    @property
    def mean_rel_err(self) -> float:
        """Средняя относительная ошибка по всем изображениям."""
        if not self.items:
            return 0.0
        return float(np.mean([it.rel_err for it in self.items]))


def _rel_err(truth: int, pred: int) -> float:
    if truth == 0:
        return 0.0 if pred == 0 else float("inf")
    return abs(pred - truth) / truth


def evaluate(counter, samples, rel_tol: float = REL_TOL_DEFAULT,
             progress_cb=None) -> EvalResult:
    """Прогоняет алгоритм по выборке и собирает метрики точности.

    Образцы без разметки (``count is None``) **молча игнорируются** —
    для них нечего сравнивать. Если все образцы без разметки, возвращённый
    ``EvalResult.items`` будет пустым.

    Args:
        counter: Экземпляр :class:`src.algorithms.base.CellCounter` — обученный
            или нет (необученный обычно выдаёт грубую оценку).
        samples: Список ``Sample`` — обычно
            ``CellDataset.labeled_samples()`` или подмножество.
        rel_tol: Порог относительной ошибки для критерия PASS/FAIL.
            По умолчанию 0.10 (требование ТЗ).
        progress_cb: Опциональный коллбэк ``f(processed, total) -> None``,
            вызывается после обработки каждого изображения. Удобно для
            обновления прогресс-бара в UI.

    Returns:
        :class:`EvalResult` с заполненным списком элементов и метриками.
    """
    res = EvalResult(method=getattr(counter, "display_name", type(counter).__name__),
                     rel_tol=rel_tol)
    labeled = [s for s in samples if s.count is not None]
    n = len(labeled)
    for i, s in enumerate(labeled):
        img = s.load()
        pred = int(counter.predict(img))
        rerr = _rel_err(s.count, pred)
        passed = rerr <= rel_tol
        res.items.append(ItemResult(name=s.path.name, truth=s.count, pred=pred,
                                    rel_err=rerr, passed=passed))
        if progress_cb is not None:
            progress_cb(i + 1, n)
    return res


# ---------------------------------------------------------------------------
# Inference (без разметки): только подсчёт, без проверки точности
# ---------------------------------------------------------------------------

@dataclass
class PredictionItem:
    """Результат подсчёта на одном изображении в режиме inference.

    Attributes:
        name: Имя файла.
        pred: Предсказанное число клеток.
    """
    name: str
    pred: int


@dataclass
class PredictionResult:
    """Результат прогноза по выборке без разметки.

    Attributes:
        method: Имя использованного метода.
        items: Список :class:`PredictionItem` — по одному на каждое изображение.
    """
    method: str
    items: list[PredictionItem] = field(default_factory=list)

    @property
    def n(self) -> int:
        """Сколько изображений было обработано."""
        return len(self.items)

    @property
    def total_predicted(self) -> int:
        """Сумма всех предсказаний — оценка общего числа клеток в датасете."""
        return sum(it.pred for it in self.items)

    @property
    def mean_pred(self) -> float:
        """Среднее предсказание на одно изображение."""
        return float(np.mean([it.pred for it in self.items])) if self.items else 0.0


def predict_all(counter, samples, progress_cb=None) -> PredictionResult:
    """Прогоняет алгоритм по всем изображениям и возвращает только предсказания.

    Истинное число клеток не требуется и не используется — подходит для
    произвольных изображений из любой папки. Если у образцов есть разметка
    (``count is not None``), она в результат не попадает.

    Args:
        counter: Экземпляр :class:`src.algorithms.base.CellCounter`.
        samples: Список ``Sample`` — может содержать как размеченные,
            так и неразмеченные образцы.
        progress_cb: Опциональный коллбэк ``f(processed, total) -> None``.

    Returns:
        :class:`PredictionResult` со списком предсказаний.
    """
    res = PredictionResult(
        method=getattr(counter, "display_name", type(counter).__name__),
    )
    n = len(samples)
    for i, s in enumerate(samples):
        img = s.load()
        pred = int(counter.predict(img))
        res.items.append(PredictionItem(name=s.path.name, pred=pred))
        if progress_cb is not None:
            progress_cb(i + 1, n)
    return res


def save_predictions_report(result: PredictionResult, out_path: str | Path,
                            theme: str | None = None) -> Path:
    """Сохраняет HTML-отчёт по результату inference (без разметки).

    Args:
        result: Объект :class:`PredictionResult`.
        out_path: Куда сохранить ``*.html`` файл. Родительские папки
            создаются автоматически.
        theme: ``"light"`` / ``"dark"`` / ``None``. Если задано — на корневой
            ``<html>`` тег ставится ``data-theme``, и CSS форсирует эту тему.
            При ``None`` отчёт следует системной теме через
            ``prefers-color-scheme``.

    Returns:
        Абсолютный путь к сохранённому файлу.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for it in result.items:
        rows.append(
            f"<tr><td>{html.escape(it.name)}</td><td>{it.pred}</td></tr>"
        )
    body = f"""<!doctype html>
<html lang='ru'{_theme_attr(theme)}><head><meta charset='utf-8'>
<title>Прогноз: {html.escape(result.method)}</title>
<style>{_CSS}</style></head><body>
<h1>Результаты подсчёта (без проверки точности)</h1>
<div class='meta'>Метод: <b>{html.escape(result.method)}</b> ·
Дата: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} ·
Режим: inference — истинные значения отсутствуют, точность не оценивалась.</div>
<div class='summary'>
  <div class='card'><div class='v'>{result.n}</div><div class='l'>Изображений</div></div>
  <div class='card'><div class='v'>{result.total_predicted}</div><div class='l'>Клеток всего</div></div>
  <div class='card'><div class='v'>{result.mean_pred:.1f}</div><div class='l'>В среднем на фото</div></div>
</div>
<table>
  <thead><tr><th>Файл</th><th>Прогноз клеток</th></tr></thead>
  <tbody>
    {''.join(rows)}
  </tbody>
</table>
</body></html>"""
    out_path.write_text(body, encoding="utf-8")
    return out_path


# --- HTML отчёт ---
# CSS поддерживает обе темы:
#   1) browser: @media (prefers-color-scheme: dark) — следует системной;
#   2) явно: html[data-theme="dark"] — для принудительного выбора из UI.

_CSS = """
:root {
  --bg: #ffffff;
  --fg: #222222;
  --muted: #555555;
  --card-bg: #f7f7f8;
  --border: #e3e3e6;
  --thead-bg: #fafafa;
  --pass: #16794c;
  --fail: #b42318;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1e1e1e;
    --fg: #e6e6e6;
    --muted: #a0a0a0;
    --card-bg: #2a2a2a;
    --border: #3a3a3a;
    --thead-bg: #262626;
    --pass: #4ade80;
    --fail: #f87171;
  }
}
html[data-theme="light"] {
  --bg: #ffffff; --fg: #222222; --muted: #555555;
  --card-bg: #f7f7f8; --border: #e3e3e6; --thead-bg: #fafafa;
  --pass: #16794c; --fail: #b42318;
}
html[data-theme="dark"] {
  --bg: #1e1e1e; --fg: #e6e6e6; --muted: #a0a0a0;
  --card-bg: #2a2a2a; --border: #3a3a3a; --thead-bg: #262626;
  --pass: #4ade80; --fail: #f87171;
}
html, body { background: var(--bg); color: var(--fg); }
body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px; }
h1 { font-weight: 500; margin: 0 0 8px 0; color: var(--fg); }
.meta { color: var(--muted); margin-bottom: 24px; }
.summary { display:flex; gap:24px; margin-bottom: 16px; flex-wrap:wrap;}
.card { background: var(--card-bg); border:1px solid var(--border); border-radius:8px;
        padding:12px 16px; min-width:120px; color: var(--fg); }
.card .v { font-size: 22px; font-weight:600; color: var(--fg); }
.card .l { font-size: 12px; color: var(--muted); text-transform:uppercase; letter-spacing: .5px;}
table { border-collapse: collapse; width: 100%; margin-top: 12px; font-size: 13px;
        background: var(--bg); color: var(--fg); }
th, td { border-bottom: 1px solid var(--border); padding: 6px 10px; text-align: left; }
th { background: var(--thead-bg); font-weight:500; color: var(--fg); }
.pass { color: var(--pass); font-weight: 600; }
.fail { color: var(--fail); font-weight: 600; }
"""


def _theme_attr(theme: str | None) -> str:
    """Возвращает атрибут html data-theme, либо пустую строку для авто-режима."""
    if theme in ("light", "dark"):
        return f" data-theme='{theme}'"
    return ""


def save_comparison_report(results: list[EvalResult], out_path: str | Path,
                           theme: str | None = None) -> Path:
    """Сохраняет сводный HTML-отчёт по нескольким методам.

    Отчёт содержит:
        * сводную таблицу со столбцами N, PASS, Pass rate, MAE, средняя
          относительная ошибка для каждого метода;
        * блоки с карточками метрик отдельно по каждому методу.

    Args:
        results: Список :class:`EvalResult` — по одному на каждый метод.
            Все результаты должны быть получены на одной и той же выборке,
            иначе сравнение некорректно.
        out_path: Путь к ``*.html`` файлу.
        theme: ``"light"`` / ``"dark"`` / ``None`` — см. :func:`save_html_report`.

    Returns:
        Абсолютный путь к сохранённому файлу.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # карточки на каждый метод
    blocks = []
    for r in results:
        blocks.append(f"""
        <div class='method'>
          <h2>{html.escape(r.method)}</h2>
          <div class='summary'>
            <div class='card'><div class='v'>{r.n}</div><div class='l'>Изображений</div></div>
            <div class='card'><div class='v'>{r.n_passed}</div><div class='l'>Пройдено</div></div>
            <div class='card'><div class='v'>{r.pass_rate * 100:.1f}%</div><div class='l'>Pass rate</div></div>
            <div class='card'><div class='v'>{r.mae:.2f}</div><div class='l'>MAE</div></div>
            <div class='card'><div class='v'>{r.mean_rel_err * 100:.1f}%</div><div class='l'>Сред. отн. ошибка</div></div>
          </div>
        </div>""")
    # общая таблица
    rows = [
        f"<tr><td>{html.escape(r.method)}</td>"
        f"<td>{r.n}</td>"
        f"<td>{r.n_passed}</td>"
        f"<td>{r.pass_rate * 100:.1f}%</td>"
        f"<td>{r.mae:.2f}</td>"
        f"<td>{r.mean_rel_err * 100:.1f}%</td></tr>"
        for r in results
    ]
    body = f"""<!doctype html>
<html lang='ru'{_theme_attr(theme)}><head><meta charset='utf-8'>
<title>Сравнение методов</title>
<style>{_CSS}
.method {{ margin-bottom: 28px; border-top: 1px solid var(--border); padding-top: 8px; }}
.method h2 {{ font-size: 16px; font-weight: 500; margin: 4px 0 8px 0; }}
</style></head><body>
<h1>Сравнение методов</h1>
<div class='meta'>Дата: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} ·
Порог: {results[0].rel_tol * 100:.0f}%</div>

<table>
  <thead><tr><th>Метод</th><th>N</th><th>PASS</th><th>Pass rate</th><th>MAE</th><th>Сред. отн. ошибка</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>

{''.join(blocks)}
</body></html>"""
    out_path.write_text(body, encoding="utf-8")
    return out_path


def save_html_report(result: EvalResult, out_path: str | Path,
                     theme: str | None = None) -> Path:
    """Сохраняет HTML-отчёт по результату тестирования точности.

    Содержит карточки сводных метрик (N изображений, число пройденных,
    Pass rate, MAE, средняя отн. ошибка) и таблицу со всеми образцами:
    имя файла, истинное и предсказанное значения, отн. ошибка, статус PASS/FAIL.

    Args:
        result: Заполненный :class:`EvalResult`.
        out_path: Путь к выходному ``*.html``.
        theme: ``"light"`` / ``"dark"`` / ``None``. См. :func:`save_predictions_report`.

    Returns:
        Абсолютный путь к сохранённому файлу.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for it in result.items:
        cls = "pass" if it.passed else "fail"
        mark = "PASS" if it.passed else "FAIL"
        rerr = "∞" if it.rel_err == float("inf") else f"{it.rel_err * 100:.1f}%"
        rows.append(
            f"<tr><td>{html.escape(it.name)}</td><td>{it.truth}</td>"
            f"<td>{it.pred}</td><td>{rerr}</td>"
            f"<td class='{cls}'>{mark}</td></tr>"
        )
    body = f"""<!doctype html>
<html lang='ru'{_theme_attr(theme)}><head><meta charset='utf-8'>
<title>Отчёт: {html.escape(result.method)}</title>
<style>{_CSS}</style></head><body>
<h1>Отчёт по тестированию</h1>
<div class='meta'>Метод: <b>{html.escape(result.method)}</b> ·
Дата: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} ·
Порог: {result.rel_tol * 100:.0f}%</div>
<div class='summary'>
  <div class='card'><div class='v'>{result.n}</div><div class='l'>Изображений</div></div>
  <div class='card'><div class='v'>{result.n_passed}</div><div class='l'>Пройдено</div></div>
  <div class='card'><div class='v'>{result.pass_rate * 100:.1f}%</div><div class='l'>Pass rate</div></div>
  <div class='card'><div class='v'>{result.mae:.2f}</div><div class='l'>MAE</div></div>
  <div class='card'><div class='v'>{result.mean_rel_err * 100:.1f}%</div><div class='l'>Сред. отн. ошибка</div></div>
</div>
<table>
  <thead><tr><th>Файл</th><th>Истинно</th><th>Прогноз</th><th>Отн. ошибка</th><th>Статус</th></tr></thead>
  <tbody>
    {''.join(rows)}
  </tbody>
</table>
</body></html>"""
    out_path.write_text(body, encoding="utf-8")
    return out_path
