# """Главное окно PyQt-приложения.

# Минимальный, спокойный дизайн: слева панель управления, в центре изображение,
# снизу лог, отдельная вкладка с HTML-отчётом.
# """
# from __future__ import annotations

# import random
# import re
# from pathlib import Path

# import numpy as np
# from PyQt6.QtCore import Qt, QUrl
# from PyQt6.QtGui import QColor, QImage, QPalette, QPixmap
# from PyQt6.QtWidgets import (
#     QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
#     QLabel, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
#     QRadioButton, QSpinBox, QSplitter, QTabWidget, QVBoxLayout, QWidget,
# )

# from ..algorithms import REGISTRY
# from ..data import GenConfig, generate_dataset
# from ..data.loader import CellDataset, Sample
# from ..testing import (
#     evaluate, save_comparison_report, save_html_report,
#     predict_all, save_predictions_report,
# )


# # --- цвета тем для подмены var(--xxx) в HTML отчётах (QTextBrowser не понимает CSS-переменные) ---
# _VAR_LIGHT = {
#     "--bg": "#ffffff", "--fg": "#222222", "--muted": "#555555",
#     "--card-bg": "#f7f7f8", "--border": "#e3e3e6", "--thead-bg": "#fafafa",
#     "--pass": "#16794c", "--fail": "#b42318",
# }
# _VAR_DARK = {
#     "--bg": "#1e1e1e", "--fg": "#e6e6e6", "--muted": "#a0a0a0",
#     "--card-bg": "#2a2a2a", "--border": "#3a3a3a", "--thead-bg": "#262626",
#     "--pass": "#4ade80", "--fail": "#f87171",
# }


# def _resolve_css_vars(content: str, theme: str) -> str:
#     """Подменяет var(--xxx) на конкретные цвета — для встроенного просмотрщика."""
#     table = _VAR_DARK if theme == "dark" else _VAR_LIGHT
#     return re.sub(
#         r"var\(\s*(--[\w-]+)\s*\)",
#         lambda m: table.get(m.group(1).strip(), m.group(0)),
#         content,
#     )


# def _inject_theme_attr(content: str, theme: str) -> str:
#     """Добавляет/заменяет data-theme на <html> теге, чтобы CSS [data-theme=...] селекторы сработали."""
#     def _rep(m):
#         tag = m.group(0)
#         tag = re.sub(r"\s+data-theme=[\"'][^\"']*[\"']", "", tag)
#         return tag[:-1] + f' data-theme="{theme}">'
#     return re.sub(r"<html\b[^>]*>", _rep, content, count=1, flags=re.IGNORECASE)


# def _dark_qss() -> str:
#     """Глобальный стиль для тёмной темы PyQt."""
#     return """
#     QMainWindow, QWidget { background:#1e1e1e; color:#e6e6e6; }
#     QPlainTextEdit, QTextBrowser, QListWidget { background:#262626; color:#e6e6e6; border:1px solid #3a3a3a; }
#     QPushButton { background:#2a2a2a; color:#e6e6e6; border:1px solid #3a3a3a; padding:5px 10px; border-radius:3px; }
#     QPushButton:hover { background:#333333; }
#     QPushButton:pressed { background:#202020; }
#     QPushButton:disabled { color:#666666; background:#262626; }
#     QLineEdit, QSpinBox, QComboBox { background:#262626; color:#e6e6e6; border:1px solid #3a3a3a; padding:2px; }
#     QComboBox QAbstractItemView { background:#262626; color:#e6e6e6; selection-background-color:#3b82f6; }
#     QRadioButton, QCheckBox { color:#e6e6e6; }
#     QTabWidget::pane { border:1px solid #3a3a3a; background:#1e1e1e; }
#     QTabBar::tab { background:#1e1e1e; color:#e6e6e6; padding:6px 14px; border:1px solid #3a3a3a; }
#     QTabBar::tab:selected { background:#2a2a2a; }
#     QSplitter::handle { background:#3a3a3a; }
#     QLabel { color:#e6e6e6; }
#     """


# def _qimage_from_gray(arr: np.ndarray) -> QImage:
#     if arr.ndim == 3:
#         h, w, _ = arr.shape
#         return QImage(arr.tobytes(), w, h, 3 * w, QImage.Format.Format_BGR888).copy()
#     h, w = arr.shape
#     return QImage(arr.tobytes(), w, h, w, QImage.Format.Format_Grayscale8).copy()


# class MainWindow(QMainWindow):
#     def __init__(self, models_dir: str | Path = "models"):
#         super().__init__()
#         self.setWindowTitle("Cell Counter")
#         self.resize(1100, 700)

#         self.models_dir = Path(models_dir)
#         self.dataset: CellDataset | None = None
#         self.current_sample: Sample | None = None
#         self._report_path: Path | None = None
#         self._theme: str = "light"  # "light" | "dark"
#         self._log_visible: bool = True

#         self._build_ui()

#         # по умолчанию открываем hold-out, чтобы пользователь сразу мог честно тестировать
#         for default in ("data/holdout", "data/generated"):
#             p = Path(default)
#             if p.exists() and any(p.iterdir()):
#                 self._set_dataset(p)
#                 break

#     # ------------------------------------------------------------------ UI
#     def _build_ui(self) -> None:
#         tabs = QTabWidget()
#         tabs.addTab(self._build_main_tab(), "Демо")
#         tabs.addTab(self._build_report_tab(), "Отчёт")
#         self.tabs = tabs
#         self.setCentralWidget(tabs)

#     def _build_main_tab(self) -> QWidget:
#         # --- переключатель темы (общая верхняя кнопка) ---
#         self.btn_theme = QPushButton("🌙 Тёмная тема")
#         self.btn_theme.setToolTip("Переключить светлую / тёмную тему интерфейса и отчётов")
#         self.btn_theme.clicked.connect(self._toggle_theme)

#         # --- левая панель ---
#         self.rb_folder = QRadioButton("Загрузка из каталога")
#         self.rb_gen = QRadioButton("Генератор")
#         self.rb_folder.setChecked(True)
#         self.btn_choose = QPushButton("Выбрать каталог…")
#         self.btn_choose.clicked.connect(self.on_choose_folder)
#         self.btn_gen = QPushButton("Сгенерировать датасет")
#         self.btn_gen.clicked.connect(self.on_generate)

#         # параметры генератора
#         self.spin_gen = QSpinBox(); self.spin_gen.setRange(10, 5000); self.spin_gen.setValue(150)
#         self.spin_img_size = QSpinBox()
#         self.spin_img_size.setRange(64, 1024); self.spin_img_size.setSingleStep(32)
#         self.spin_img_size.setValue(256)
#         self.spin_img_size.setToolTip("Сторона квадратного изображения, пикс.")
#         self.spin_cells_min = QSpinBox()
#         self.spin_cells_min.setRange(0, 500); self.spin_cells_min.setValue(5)
#         self.spin_cells_max = QSpinBox()
#         self.spin_cells_max.setRange(1, 500); self.spin_cells_max.setValue(35)
#         # min <= max
#         self.spin_cells_min.valueChanged.connect(
#             lambda v: self.spin_cells_max.setValue(max(v, self.spin_cells_max.value()))
#         )
#         self.spin_cells_max.valueChanged.connect(
#             lambda v: self.spin_cells_min.setValue(min(v, self.spin_cells_min.value()))
#         )

#         # Чекбокс «без разметки»: разрешает грузить любые фото без шаблона _C{N} в имени.
#         # В этом режиме истинное число клеток неизвестно — тестирование точности
#         # становится недоступным, остаётся только прогноз («Посчитать клетки»,
#         # «Прогноз по всем»).
#         self.cb_unlabeled = QCheckBox("Загружать файлы без разметки")
#         self.cb_unlabeled.setToolTip(
#             "Если включено, в датасет попадут файлы без _C{N} в имени.\n"
#             "Истинное число клеток для них неизвестно, поэтому тестирование\n"
#             "точности и сравнение методов работают только по тем файлам,\n"
#             "у которых разметка есть."
#         )

#         self.lbl_ds = QLabel("Датасет: не выбран")
#         self.btn_random = QPushButton("Случайное изображение")
#         self.btn_random.clicked.connect(self.on_random)

#         self.cb_method = QComboBox()
#         for name in REGISTRY:
#             self.cb_method.addItem(name)
#         self.btn_predict = QPushButton("Посчитать клетки")
#         self.btn_predict.clicked.connect(self.on_predict)

#         # Прогноз по всему датасету без сверки с разметкой — для inference-режима
#         self.btn_predict_all = QPushButton("Прогноз по всем (без проверки)")
#         self.btn_predict_all.setToolTip(
#             "Прогоняет выбранный метод по всем изображениям датасета и\n"
#             "формирует HTML-отчёт с одной колонкой предсказаний.\n"
#             "Истинные значения и точность не требуются и не вычисляются."
#         )
#         self.btn_predict_all.clicked.connect(self.on_predict_all)

#         self.spin_n_test = QSpinBox(); self.spin_n_test.setRange(1, 10000); self.spin_n_test.setValue(20)
#         self.rb_seq = QRadioButton("По порядку")
#         self.rb_rand = QRadioButton("Случайно")
#         self.rb_seq.setChecked(True)
#         self.btn_test = QPushButton("Запустить тест")
#         self.btn_test.clicked.connect(self.on_run_test)

#         # кнопка показать/скрыть лог — в левой панели, всегда доступна
#         self.btn_toggle_log = QPushButton("Скрыть лог")
#         self.btn_toggle_log.setCheckable(False)
#         self.btn_toggle_log.clicked.connect(self._toggle_log)

#         left = QVBoxLayout()
#         for w in [self.btn_theme,
#                   QLabel("<b>Источник данных</b>"),
#                   self.rb_folder, self.btn_choose, self.cb_unlabeled,
#                   self.rb_gen,
#                   self._row(QLabel("N изображений:"), self.spin_gen),
#                   self._row(QLabel("Размер фото, px:"), self.spin_img_size),
#                   self._row(QLabel("Клеток мин:"), self.spin_cells_min),
#                   self._row(QLabel("Клеток макс:"), self.spin_cells_max),
#                   self.btn_gen, self.lbl_ds,
#                   QLabel(""),
#                   QLabel("<b>Метод</b>"), self.cb_method,
#                   self.btn_random, self.btn_predict, self.btn_predict_all,
#                   QLabel(""),
#                   QLabel("<b>Тестирование точности</b>"),
#                   self._row(QLabel("N тестов:"), self.spin_n_test),
#                   self.rb_seq, self.rb_rand, self.btn_test,
#                   QLabel(""),
#                   self.btn_toggle_log]:
#             left.addWidget(w)
#         left.addStretch(1)
#         left_w = QWidget(); left_w.setLayout(left)
#         # минимальная ширина, но позволяем тянуть сплиттером
#         left_w.setMinimumWidth(220)
#         left_w.setMaximumWidth(500)

#         # --- центр: картинка/подпись (верх) + лог (низ) через вертикальный сплиттер ---
#         self.image_label = QLabel("Изображение появится здесь")
#         self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
#         self.image_label.setObjectName("imageLabel")
#         self._apply_image_label_style()
#         self.image_label.setMinimumSize(400, 300)

#         self.lbl_result = QLabel("—")
#         self.lbl_result.setStyleSheet("font-size:14px; padding:6px;")

#         top_lay = QVBoxLayout()
#         top_lay.setContentsMargins(0, 0, 0, 0)
#         top_lay.addWidget(self.image_label, 1)
#         top_lay.addWidget(self.lbl_result)
#         top_w = QWidget(); top_w.setLayout(top_lay)
#         top_w.setMinimumHeight(220)

#         self.log = QPlainTextEdit()
#         self.log.setReadOnly(True)
#         self.log.setMaximumBlockCount(2000)

#         bot_lay = QVBoxLayout()
#         bot_lay.setContentsMargins(0, 6, 0, 0)  # вертикальный отступ от картинки
#         bot_lay.addWidget(QLabel("Лог:"))
#         bot_lay.addWidget(self.log, 1)
#         self._log_panel = QWidget(); self._log_panel.setLayout(bot_lay)
#         self._log_panel.setMinimumHeight(60)

#         self._vsplit = QSplitter(Qt.Orientation.Vertical)
#         self._vsplit.addWidget(top_w)
#         self._vsplit.addWidget(self._log_panel)
#         self._vsplit.setStretchFactor(0, 3)
#         self._vsplit.setStretchFactor(1, 1)
#         self._vsplit.setSizes([520, 160])
#         self._vsplit.setHandleWidth(6)
#         self._vsplit.setChildrenCollapsible(False)

#         center_w = QWidget()
#         center_lay = QVBoxLayout(center_w); center_lay.setContentsMargins(0, 0, 0, 0)
#         center_lay.addWidget(self._vsplit)

#         splitter = QSplitter(Qt.Orientation.Horizontal)
#         splitter.addWidget(left_w); splitter.addWidget(center_w)
#         splitter.setStretchFactor(0, 0)
#         splitter.setStretchFactor(1, 1)
#         splitter.setSizes([260, 840])
#         splitter.setHandleWidth(6)  # шире — легче схватить мышью
#         splitter.setChildrenCollapsible(False)
#         return splitter

#     def _build_report_tab(self) -> QWidget:
#         # пробуем подгрузить QWebEngineView; иначе показываем сырой HTML
#         self._has_webengine = False
#         try:
#             from PyQt6.QtWebEngineWidgets import QWebEngineView  # type: ignore
#             self.report_view = QWebEngineView()
#             self._has_webengine = True
#         except Exception:
#             from PyQt6.QtGui import QPalette, QColor
#             from PyQt6.QtWidgets import QTextBrowser
#             self.report_view = QTextBrowser()
#             self.report_view.setOpenExternalLinks(True)
#             pal = self.report_view.palette()
#             pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
#             pal.setColor(QPalette.ColorRole.Text, QColor("#222222"))
#             pal.setColor(QPalette.ColorRole.Window, QColor("#ffffff"))
#             pal.setColor(QPalette.ColorRole.WindowText, QColor("#222222"))
#             self.report_view.setPalette(pal)
#             self.report_view.setStyleSheet(
#                 "QTextBrowser { background:#ffffff; color:#222222; }"
#             )

#         # --- левая колонка вкладки: список отчётов + кнопки ---
#         self.report_list = QListWidget()
#         self.report_list.itemSelectionChanged.connect(self._on_report_selected)

#         self.btn_refresh_reports = QPushButton("Обновить список")
#         self.btn_refresh_reports.clicked.connect(self._refresh_reports)

#         self.btn_compare = QPushButton("Сравнить все методы")
#         self.btn_compare.setToolTip(
#             "Прогонит все доступные методы на текущем датасете "
#             "(тем же N, что в Демо) и создаст сводный отчёт."
#         )
#         self.btn_compare.clicked.connect(self.on_compare_all)

#         self.btn_open_report = QPushButton("Открыть в браузере")
#         self.btn_open_report.setEnabled(False)
#         self.btn_open_report.clicked.connect(self.on_open_report)

#         self.btn_delete_report = QPushButton("Удалить отчёт")
#         self.btn_delete_report.clicked.connect(self._on_delete_report)

#         left_lay = QVBoxLayout()
#         left_lay.addWidget(QLabel("<b>Сохранённые отчёты</b>"))
#         left_lay.addWidget(self.report_list, 1)
#         for b in (self.btn_refresh_reports, self.btn_compare,
#                   self.btn_open_report, self.btn_delete_report):
#             left_lay.addWidget(b)
#         left_w = QWidget(); left_w.setLayout(left_lay)
#         left_w.setMinimumWidth(220); left_w.setMaximumWidth(420)

#         # --- сплиттер вкладки ---
#         splitter = QSplitter(Qt.Orientation.Horizontal)
#         splitter.addWidget(left_w)
#         splitter.addWidget(self.report_view)
#         splitter.setStretchFactor(0, 0)
#         splitter.setStretchFactor(1, 1)
#         splitter.setSizes([260, 840])
#         splitter.setHandleWidth(6)
#         splitter.setChildrenCollapsible(False)

#         self._refresh_reports()
#         return splitter

#     # ---------- работа со списком отчётов ----------
#     def _refresh_reports(self) -> None:
#         self.report_list.clear()
#         rdir = Path("reports")
#         if not rdir.exists():
#             return
#         files = sorted(rdir.glob("*.html"),
#                        key=lambda p: p.stat().st_mtime, reverse=True)
#         for f in files:
#             self.report_list.addItem(f.name)

#     def _on_report_selected(self) -> None:
#         it = self.report_list.currentItem()
#         if not it:
#             self.btn_open_report.setEnabled(False)
#             return
#         path = Path("reports") / it.text()
#         self._report_path = path
#         self._show_report(path)
#         self.btn_open_report.setEnabled(True)

#     def _on_delete_report(self) -> None:
#         it = self.report_list.currentItem()
#         if not it:
#             return
#         path = Path("reports") / it.text()
#         if QMessageBox.question(self, "Удалить?", f"Удалить {it.text()}?") \
#                 != QMessageBox.StandardButton.Yes:
#             return
#         try:
#             path.unlink()
#         except Exception as e:
#             QMessageBox.warning(self, "Ошибка", str(e))
#             return
#         self._refresh_reports()

#     @staticmethod
#     def _row(*widgets) -> QWidget:
#         w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
#         for x in widgets:
#             h.addWidget(x)
#         return w

#     # ------------------------------------------------------------ helpers
#     def _log(self, msg: str) -> None:
#         self.log.appendPlainText(msg)

#     # ---------- тема / лог ----------
#     def _apply_image_label_style(self) -> None:
#         """Стиль рамки картинки под текущую тему."""
#         if self._theme == "dark":
#             self.image_label.setStyleSheet(
#                 "background:#262626; border:1px solid #3a3a3a; color:#888;"
#             )
#         else:
#             self.image_label.setStyleSheet(
#                 "background:#fafafa; border:1px solid #e3e3e6; color:#666;"
#             )

#     def _toggle_log(self) -> None:
#         self._log_visible = not self._log_visible
#         if self._log_visible:
#             self._log_panel.show()
#             self.btn_toggle_log.setText("Скрыть лог")
#         else:
#             self._log_panel.hide()
#             self.btn_toggle_log.setText("Показать лог")

#     def _toggle_theme(self) -> None:
#         self._theme = "dark" if self._theme == "light" else "light"
#         self._apply_theme()

#     def _apply_theme(self) -> None:
#         app = QApplication.instance()
#         if app is None:
#             return
#         if self._theme == "dark":
#             # тёмная палитра + QSS
#             pal = QPalette()
#             pal.setColor(QPalette.ColorRole.Window, QColor("#1e1e1e"))
#             pal.setColor(QPalette.ColorRole.WindowText, QColor("#e6e6e6"))
#             pal.setColor(QPalette.ColorRole.Base, QColor("#262626"))
#             pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#2a2a2a"))
#             pal.setColor(QPalette.ColorRole.Text, QColor("#e6e6e6"))
#             pal.setColor(QPalette.ColorRole.Button, QColor("#2a2a2a"))
#             pal.setColor(QPalette.ColorRole.ButtonText, QColor("#e6e6e6"))
#             pal.setColor(QPalette.ColorRole.Highlight, QColor("#3b82f6"))
#             pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
#             pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#2a2a2a"))
#             pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#e6e6e6"))
#             app.setPalette(pal)
#             app.setStyleSheet(_dark_qss())
#             self.btn_theme.setText("☀ Светлая тема")
#         else:
#             app.setPalette(app.style().standardPalette())
#             app.setStyleSheet("")
#             self.btn_theme.setText("🌙 Тёмная тема")
#         self._apply_image_label_style()
#         # синхронизируем встроенный просмотрщик отчёта (палитра + перерисовка)
#         self._apply_report_view_theme()
#         if self._report_path and self._report_path.exists():
#             self._show_report(self._report_path)

#     def _apply_report_view_theme(self) -> None:
#         """Палитра встроенного QTextBrowser под текущую тему."""
#         if self._has_webengine:
#             return
#         bg = "#1e1e1e" if self._theme == "dark" else "#ffffff"
#         fg = "#e6e6e6" if self._theme == "dark" else "#222222"
#         pal = self.report_view.palette()
#         pal.setColor(QPalette.ColorRole.Base, QColor(bg))
#         pal.setColor(QPalette.ColorRole.Text, QColor(fg))
#         pal.setColor(QPalette.ColorRole.Window, QColor(bg))
#         pal.setColor(QPalette.ColorRole.WindowText, QColor(fg))
#         self.report_view.setPalette(pal)
#         self.report_view.setStyleSheet(
#             f"QTextBrowser {{ background:{bg}; color:{fg}; border:1px solid #3a3a3a; }}"
#         )

#     def _set_dataset(self, folder: Path) -> None:
#         include_unlabeled = self.cb_unlabeled.isChecked()
#         self.dataset = CellDataset(folder, include_unlabeled=include_unlabeled)
#         n = len(self.dataset)
#         n_lab = self.dataset.n_labeled
#         warn = ""
#         # папка data/generated/ используется для обучения — предупреждаем
#         if folder.resolve() == Path("data/generated").resolve():
#             warn = " это train-набор"
#         if include_unlabeled and n > 0:
#             tag = f"{n} изобр., с разметкой: {n_lab}"
#         else:
#             tag = f"{n} изобр."
#         self.lbl_ds.setText(f"Датасет: {folder.name} ({tag}){warn}")
#         self._log(f"Загружен датасет: {folder} — {tag}{warn}")
#         if include_unlabeled and n > 0 and n_lab == 0:
#             self._log(
#                 "В выбранной папке нет файлов с разметкой (_C{N} в имени). "
#                 "Доступен только прогноз; кнопка «Запустить тест» не сработает."
#             )

#     def _show_image(self, arr: np.ndarray, caption: str = "") -> None:
#         qimg = _qimage_from_gray(arr)
#         pix = QPixmap.fromImage(qimg).scaled(
#             self.image_label.width(), self.image_label.height(),
#             Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
#         )
#         self.image_label.setPixmap(pix)
#         if caption:
#             self.lbl_result.setText(caption)

#     def _load_counter(self, name: str):
#         cls = REGISTRY[name]
#         counter = cls()
#         # пробуем подгрузить веса
#         suffix = {"KNNExpert": ".joblib", "RandomForestCounter": ".joblib",
#                   "ResNet18Counter": ".pt"}.get(cls.__name__, "")
#         if suffix:
#             path = self.models_dir / f"{cls.__name__}{suffix}"
#             if path.exists():
#                 try:
#                     counter.load(path)
#                     self._log(f"Загружены веса: {path.name}")
#                 except Exception as e:
#                     self._log(f"Не удалось загрузить {path.name}: {e}")
#         return counter

#     # ------------------------------------------------------------- slots
#     def on_choose_folder(self) -> None:
#         d = QFileDialog.getExistingDirectory(self, "Выберите каталог с изображениями")
#         if d:
#             self._set_dataset(Path(d))

#     def on_generate(self) -> None:
#         n = self.spin_gen.value()
#         img_size = self.spin_img_size.value()
#         cmin = self.spin_cells_min.value()
#         cmax = max(self.spin_cells_max.value(), cmin)
#         # радиус клетки масштабируется относительно базового 256x256 (радиус 7-12)
#         scale = img_size / 256.0
#         rmin = max(3, int(round(7 * scale)))
#         rmax = max(rmin + 1, int(round(12 * scale)))
#         # размытие тоже подстраиваем под размер, иначе на больших картинках клетки выглядят рваными
#         blur = 3 if img_size <= 320 else 5 if img_size <= 640 else 7
#         cfg = GenConfig(
#             image_size=img_size,
#             min_cells=cmin,
#             max_cells=cmax,
#             cell_radius_range=(rmin, rmax),
#             blur_ksize=blur,
#         )
#         out = Path("data") / "ui_generated"
#         self._log(
#             f"Генерирую {n} изображений {img_size}x{img_size}, "
#             f"клеток {cmin}-{cmax}, радиус {rmin}-{rmax} → {out}"
#         )
#         QApplication.processEvents()
#         import time
#         generate_dataset(out, n_images=n, cfg=cfg,
#                          seed=int(time.time()) & 0xFFFF, clean=True)
#         self._set_dataset(out)
#         if self.dataset and len(self.dataset) > 0:
#             self.current_sample = self.dataset.samples[0]
#             img = self.current_sample.load()
#             self._show_image(img, self._caption_for(self.current_sample))

#     @staticmethod
#     def _caption_for(s: Sample) -> str:
#         """Подпись под картинкой: с истиной, если она есть, иначе только имя."""
#         truth = "—" if s.count is None else str(s.count)
#         return f"Файл: {s.path.name} · истинно: {truth}"

#     def on_random(self) -> None:
#         if not self.dataset or len(self.dataset) == 0:
#             QMessageBox.information(self, "Cell Counter", "Сначала загрузите или сгенерируйте датасет.")
#             return
#         s = random.choice(self.dataset.samples)
#         self.current_sample = s
#         img = s.load()
#         self._show_image(img, self._caption_for(s))

#     def on_predict(self) -> None:
#         if self.current_sample is None:
#             QMessageBox.information(self, "Cell Counter", "Выберите изображение (кнопка «Случайное»).")
#             return
#         name = self.cb_method.currentText()
#         try:
#             counter = self._load_counter(name)
#             pred = int(counter.predict(self.current_sample.load()))
#         except Exception as e:
#             QMessageBox.critical(self, "Ошибка", str(e))
#             return
#         s = self.current_sample
#         if s.count is None:
#             # Inference-режим: истины нет, ошибку считать не от чего
#             self.lbl_result.setText(
#                 f"Файл: {s.path.name} · прогноз: {pred}"
#             )
#             self._log(f"[{name}] {s.path.name}: pred={pred} (без разметки)")
#         else:
#             rerr = 0.0 if s.count == 0 else abs(pred - s.count) / s.count * 100
#             self.lbl_result.setText(
#                 f"Файл: {s.path.name} · истинно: {s.count} · прогноз: {pred} · отн. ошибка: {rerr:.1f}%"
#             )
#             self._log(f"[{name}] {s.path.name}: true={s.count}, pred={pred}, err={rerr:.1f}%")

#     def on_predict_all(self) -> None:
#         """Прогон выбранного метода по всему датасету без сверки с истиной."""
#         if not self.dataset or len(self.dataset) == 0:
#             QMessageBox.information(self, "Cell Counter",
#                                     "Сначала загрузите или сгенерируйте датасет.")
#             return
#         name = self.cb_method.currentText()
#         samples = self.dataset.samples
#         self._log(f"Прогноз [{name}] по {len(samples)} изображениям (без проверки)…")
#         QApplication.processEvents()
#         try:
#             counter = self._load_counter(name)
#             result = predict_all(counter, samples,
#                                  progress_cb=lambda i, t: QApplication.processEvents())
#         except Exception as e:
#             QMessageBox.critical(self, "Ошибка", str(e))
#             return
#         self._log(
#             f"Готово. Всего предсказано клеток: {result.total_predicted}, "
#             f"среднее на фото: {result.mean_pred:.1f}"
#         )
#         import datetime as dt
#         ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
#         safe = name.replace(" ", "_").replace("/", "_")
#         out = Path("reports") / f"predictions_{safe}_{ts}.html"
#         save_predictions_report(result, out, theme=self._theme)
#         self._report_path = out
#         self._refresh_reports()
#         for i in range(self.report_list.count()):
#             if self.report_list.item(i).text() == out.name:
#                 self.report_list.setCurrentRow(i)
#                 break
#         self.btn_open_report.setEnabled(True)
#         self.tabs.setCurrentIndex(1)

#     def on_run_test(self) -> None:
#         if not self.dataset or len(self.dataset) == 0:
#             QMessageBox.information(self, "Cell Counter", "Сначала загрузите или сгенерируйте датасет.")
#             return
#         # Тестирование точности невозможно без разметки.
#         labeled = self.dataset.labeled_samples()
#         if not labeled:
#             QMessageBox.information(
#                 self, "Cell Counter",
#                 "В датасете нет файлов с разметкой (_C{N} в имени).\n"
#                 "Тестирование точности невозможно.\n"
#                 "Для подсчёта используйте «Прогноз по всем (без проверки)»."
#             )
#             return
#         name = self.cb_method.currentText()
#         n = min(self.spin_n_test.value(), len(labeled))
#         if self.rb_rand.isChecked():
#             samples = random.sample(labeled, n)
#         else:
#             samples = labeled[:n]
#         self._log(f"Тестирую [{name}] на {n} изображениях…")
#         QApplication.processEvents()
#         try:
#             counter = self._load_counter(name)
#             result = evaluate(counter, samples,
#                               progress_cb=lambda i, t: QApplication.processEvents())
#         except Exception as e:
#             QMessageBox.critical(self, "Ошибка", str(e))
#             return
#         self._log(
#             f"Готово. PASS {result.n_passed}/{result.n} "
#             f"({result.pass_rate * 100:.1f}%), MAE={result.mae:.2f}"
#         )
#         # имя с таймстампом — чтобы каждый прогон оставался в истории и не перезаписывался
#         import datetime as dt
#         ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
#         safe = name.replace(" ", "_").replace("/", "_")
#         out = Path("reports") / f"report_{safe}_{ts}.html"
#         save_html_report(result, out, theme=self._theme)
#         self._report_path = out
#         self._refresh_reports()
#         # выделяем только что созданный отчёт в списке
#         for i in range(self.report_list.count()):
#             if self.report_list.item(i).text() == out.name:
#                 self.report_list.setCurrentRow(i)
#                 break
#         self.btn_open_report.setEnabled(True)
#         self.tabs.setCurrentIndex(1)

#     def on_compare_all(self) -> None:
#         if not self.dataset or len(self.dataset) == 0:
#             QMessageBox.information(self, "Cell Counter",
#                                     "Сначала загрузите или сгенерируйте датасет.")
#             return
#         labeled = self.dataset.labeled_samples()
#         if not labeled:
#             QMessageBox.information(
#                 self, "Cell Counter",
#                 "В датасете нет файлов с разметкой (_C{N} в имени).\n"
#                 "Сравнение методов невозможно — для него нужна истинная разметка."
#             )
#             return
#         n = min(self.spin_n_test.value(), len(labeled))
#         if self.rb_rand.isChecked():
#             samples = random.sample(labeled, n)
#         else:
#             samples = labeled[:n]
#         self._log(f"Сравнение всех методов на {n} изображениях…")
#         QApplication.processEvents()
#         results = []
#         for name in REGISTRY:
#             try:
#                 counter = self._load_counter(name)
#                 r = evaluate(counter, samples,
#                              progress_cb=lambda i, t: QApplication.processEvents())
#                 results.append(r)
#                 self._log(f"  [{name}] PASS {r.n_passed}/{r.n} "
#                           f"({r.pass_rate * 100:.1f}%), MAE={r.mae:.2f}")
#             except Exception as e:
#                 self._log(f"  [{name}] ошибка: {e}")
#         if not results:
#             QMessageBox.warning(self, "Cell Counter", "Не удалось получить ни одного результата.")
#             return
#         import datetime as dt
#         ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
#         out = Path("reports") / f"compare_{ts}.html"
#         save_comparison_report(results, out, theme=self._theme)
#         self._report_path = out
#         self._refresh_reports()
#         for i in range(self.report_list.count()):
#             if self.report_list.item(i).text() == out.name:
#                 self.report_list.setCurrentRow(i)
#                 break
#         self.btn_open_report.setEnabled(True)

#     def _show_report(self, path: Path) -> None:
#         # читаем html файла и подкладываем data-theme + резолвим var(--xxx)
#         try:
#             content = path.read_text(encoding="utf-8")
#         except Exception:
#             # fallback: просто открываем по url
#             url = QUrl.fromLocalFile(str(path.resolve()))
#             if self._has_webengine:
#                 self.report_view.load(url)
#             else:
#                 self.report_view.setSource(url)
#             return
#         themed = _inject_theme_attr(content, self._theme)
#         # QTextBrowser не понимает var(--xxx) — подменяем на конкретные цвета
#         if not self._has_webengine:
#             themed = _resolve_css_vars(themed, self._theme)
#         base_url = QUrl.fromLocalFile(str(path.parent.resolve()) + "/")
#         if self._has_webengine:
#             self.report_view.setHtml(themed, base_url)
#         else:
#             self.report_view.setHtml(themed)

#     def on_open_report(self) -> None:
#         if not self._report_path:
#             return
#         path = str(self._report_path.resolve())
#         # на Windows webbrowser.open(file://...) иногда уходит в Edge-поиск/новости;
#         # os.startfile открывает .html ассоциированным приложением напрямую
#         import os, sys
#         try:
#             if sys.platform == "win32":
#                 os.startfile(path)  # type: ignore[attr-defined]
#             else:
#                 import webbrowser
#                 webbrowser.open(self._report_path.resolve().as_uri())
#         except Exception as e:
#             self._log(f"Не удалось открыть отчёт: {e}")
#             QMessageBox.information(self, "Cell Counter",
#                                     f"Отчёт сохранён:\n{path}")


# def main() -> int:
#     import sys
#     app = QApplication(sys.argv)
#     w = MainWindow()
#     w.show()
#     return app.exec()





"""Главное окно PyQt-приложения.

Минимальный, спокойный дизайн: слева панель управления, в центре изображение,
снизу лог, отдельная вкладка с HTML-отчётом.
"""
from __future__ import annotations

import random
import re
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QImage, QPalette, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QApplication, QButtonGroup,
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit,
    QPushButton, QRadioButton, QSizePolicy, QSpinBox, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from ..algorithms import REGISTRY
from ..data import GenConfig, generate_dataset
from ..data.loader import CellDataset, Sample
from ..testing import (
    evaluate, save_comparison_report, save_html_report,
    predict_all, save_predictions_report,
)


# --- описания алгоритмов для всплывающих подсказок в выпадающем списке методов ---
# Ключ — display_name из подкласса CellCounter. Если метод сюда не добавлен,
# tooltip покажется только с именем (см. on_method_changed).
METHOD_DESCRIPTIONS: dict[str, str] = {
    "KNN + экспертные признаки": (
        "K-Nearest Neighbors поверх 10 экспертных признаков "
        "(яркость, площадь связных компонент,\nраспределение distance "
        "transform). Признаки нормализуются StandardScaler, k=5."
    ),
    "Экспертный (watershed)": (
        "Классический алгоритм без обучения: Otsu-порог +\n"
        "морфология + пики distance transform. Считает\n"
        "и связные компоненты, и пики — берёт максимум."
    ),
    "Random Forest": (
        "Случайный лес (200 деревьев) поверх тех же 10\n"
        "экспертных признаков, что и KNN. Не требует\n"
        "нормализации, устойчив к выбросам."
    ),
    "ResNet18 (CNN)": (
        "ResNet18, предобученный на ImageNet, fine-tune\n"
        "под регрессию числа клеток. Один канал на вход,\n"
        "один выход. На GPU обучается за ~15 секунд."
    ),
}


def _tip(text: str) -> str:
    """Оборачивает текст подсказки, чтобы Qt автоматически переносил длинные строки.

    Если в тексте уже есть ``\\n``, Qt отображает их как переводы строк.
    Иначе текст оборачивается в ``<p>`` и Qt рендерит его как rich text
    с переносами по словам — это убирает «телеграфные» горизонтальные подсказки.
    """
    if "\n" in text:
        return text
    return f"<p>{text}</p>"


# --- цвета тем для подмены var(--xxx) в HTML отчётах (QTextBrowser не понимает CSS-переменные) ---
_VAR_LIGHT = {
    "--bg": "#ffffff", "--fg": "#222222", "--muted": "#555555",
    "--card-bg": "#f7f7f8", "--border": "#e3e3e6", "--thead-bg": "#fafafa",
    "--pass": "#16794c", "--fail": "#b42318",
}
_VAR_DARK = {
    "--bg": "#1e1e1e", "--fg": "#e6e6e6", "--muted": "#a0a0a0",
    "--card-bg": "#2a2a2a", "--border": "#3a3a3a", "--thead-bg": "#262626",
    "--pass": "#4ade80", "--fail": "#f87171",
}


def _resolve_css_vars(content: str, theme: str) -> str:
    """Подменяет var(--xxx) на конкретные цвета — для встроенного просмотрщика."""
    table = _VAR_DARK if theme == "dark" else _VAR_LIGHT
    return re.sub(
        r"var\(\s*(--[\w-]+)\s*\)",
        lambda m: table.get(m.group(1).strip(), m.group(0)),
        content,
    )


def _inject_theme_attr(content: str, theme: str) -> str:
    """Добавляет/заменяет data-theme на <html> теге, чтобы CSS [data-theme=...] селекторы сработали."""
    def _rep(m):
        tag = m.group(0)
        tag = re.sub(r"\s+data-theme=[\"'][^\"']*[\"']", "", tag)
        return tag[:-1] + f' data-theme="{theme}">'
    return re.sub(r"<html\b[^>]*>", _rep, content, count=1, flags=re.IGNORECASE)


# --- Dark CSS override для сторонних HTML отчётов (например pytest-html) ---
# Применяется только если HTML не содержит наш маркер var(--bg).
# Используется !important, чтобы перекрыть собственную светлую тему отчёта.
_DARK_OVERRIDE_CSS = """
<style>
html, body { background:#1e1e1e !important; color:#e6e6e6 !important; }
h1, h2, h3, h4, h5, h6, p, span, div, li, dd, dt { color:#e6e6e6 !important; }
table { background:#262626 !important; border-color:#3a3a3a !important; }
tr { background:transparent !important; }
td, th { color:#e6e6e6 !important; border-color:#3a3a3a !important;
         background-color: transparent !important; }
th { background:#2a2a2a !important; }
a, a:visited { color:#6fa8ff !important; }
hr { border-color:#3a3a3a !important; }
input, button, select, textarea { background:#262626 !important; color:#e6e6e6 !important;
                                  border:1px solid #3a3a3a !important; }
code, pre { background:#262626 !important; color:#e6e6e6 !important; }
</style>
"""


def _inject_dark_override(content: str) -> str:
    """Добавляет блок dark-override-CSS в HTML сторонних отчётов.

    Вставляется перед ``</head>`` (предпочтительно) или перед ``<body``,
    либо в начало документа, если ни того, ни другого не найдено.
    """
    if "</head>" in content:
        return content.replace("</head>", _DARK_OVERRIDE_CSS + "</head>", 1)
    m = re.search(r"<body\b", content, flags=re.IGNORECASE)
    if m:
        return content[:m.start()] + _DARK_OVERRIDE_CSS + content[m.start():]
    return _DARK_OVERRIDE_CSS + content


def _dark_qss() -> str:
    """Глобальный QSS для тёмной темы.

    Стилизуем только «контейнеры» (формы, кнопки, поля ввода, скроллбары, вкладки).
    Индикаторы QCheckBox/QRadioButton и стрелки QSpinBox/QComboBox оставлены
    нативному рендеру Fusion-стиля — он сам подхватит QPalette и нарисует
    видимые галочки/точки/стрелки без хака с SVG-в-QSS.
    """
    return """
    QMainWindow, QWidget { background:#1e1e1e; color:#e6e6e6; }
    QPlainTextEdit, QTextBrowser, QListWidget, QTableWidget { background:#262626; color:#e6e6e6;
                                                              border:1px solid #3a3a3a; }
    QHeaderView::section { background:#2a2a2a; color:#e6e6e6;
                           border:1px solid #3a3a3a; padding:4px 6px; }
    QPushButton { background:#2a2a2a; color:#e6e6e6; border:1px solid #3a3a3a;
                  padding:5px 10px; border-radius:3px;
                  text-align:left; }
    QPushButton:hover { background:#333333; }
    QPushButton:pressed { background:#202020; }
    QPushButton:disabled { color:#666666; background:#262626; }

    QLineEdit { background:#262626; color:#e6e6e6; border:1px solid #3a3a3a;
                padding:3px 6px; selection-background-color:#3b82f6; }

    QRadioButton, QCheckBox { color:#e6e6e6; spacing:6px; background:transparent; }

    QTabWidget::pane { border:1px solid #3a3a3a; background:#1e1e1e; }
    QTabBar::tab { background:#1e1e1e; color:#e6e6e6; padding:6px 14px;
                   border:1px solid #3a3a3a; }
    QTabBar::tab:selected { background:#2a2a2a; }
    QSplitter::handle { background:#3a3a3a; }
    QLabel { color:#e6e6e6; background:transparent; }

    QScrollBar:vertical { background:#1e1e1e; width:12px; margin:0; border:none; }
    QScrollBar::handle:vertical { background:#3a3a3a; border-radius:4px; min-height:24px; margin:2px; }
    QScrollBar::handle:vertical:hover { background:#4a4a4a; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; background:none; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }
    QScrollBar:horizontal { background:#1e1e1e; height:12px; margin:0; border:none; }
    QScrollBar::handle:horizontal { background:#3a3a3a; border-radius:4px; min-width:24px; margin:2px; }
    QScrollBar::handle:horizontal:hover { background:#4a4a4a; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; background:none; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background:none; }

    QToolTip { background:#2a2a2a; color:#e6e6e6; border:1px solid #4a4a4a; padding:4px 6px; }
    """


def _light_qss() -> str:
    """Глобальный QSS для светлой темы. Аналогично _dark_qss, без QSS-индикаторов.

    На Windows с системной тёмной темой стандартная палитра «протекает»: явный QSS
    + явная QPalette + Fusion-стиль вместе дают предсказуемо светлый вид независимо от ОС.
    """
    return """
    QMainWindow, QWidget { background:#f7f7f8; color:#222222; }
    QPlainTextEdit, QTextBrowser, QListWidget, QTableWidget { background:#ffffff; color:#222222;
                                                              border:1px solid #d0d0d4; }
    QHeaderView::section { background:#f0f0f2; color:#222222;
                           border:1px solid #d0d0d4; padding:4px 6px; }
    QPushButton { background:#ffffff; color:#222222; border:1px solid #c0c0c4;
                  padding:5px 10px; border-radius:3px;
                  text-align:left; }
    QPushButton:hover { background:#eeeef0; }
    QPushButton:pressed { background:#e0e0e3; }
    QPushButton:disabled { color:#a0a0a0; background:#f0f0f2; }

    QLineEdit { background:#ffffff; color:#222222; border:1px solid #c0c0c4;
                padding:3px 6px; selection-background-color:#3b82f6;
                selection-color:#ffffff; }

    QRadioButton, QCheckBox { color:#222222; spacing:6px; background:transparent; }

    QTabWidget::pane { border:1px solid #d0d0d4; background:#f7f7f8; }
    QTabBar::tab { background:#ececef; color:#222222; padding:6px 14px;
                   border:1px solid #d0d0d4; }
    QTabBar::tab:selected { background:#ffffff; }
    QSplitter::handle { background:#d0d0d4; }
    QLabel { color:#222222; background:transparent; }

    QScrollBar:vertical { background:#f0f0f2; width:12px; margin:0; border:none; }
    QScrollBar::handle:vertical { background:#c0c0c4; border-radius:4px; min-height:24px; margin:2px; }
    QScrollBar::handle:vertical:hover { background:#a8a8ac; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; background:none; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }
    QScrollBar:horizontal { background:#f0f0f2; height:12px; margin:0; border:none; }
    QScrollBar::handle:horizontal { background:#c0c0c4; border-radius:4px; min-width:24px; margin:2px; }
    QScrollBar::handle:horizontal:hover { background:#a8a8ac; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; background:none; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background:none; }

    QToolTip { background:#ffffe1; color:#222222; border:1px solid #c0c0c4; padding:4px 6px; }
    """


def _qimage_from_gray(arr: np.ndarray) -> QImage:
    if arr.ndim == 3:
        h, w, _ = arr.shape
        return QImage(arr.tobytes(), w, h, 3 * w, QImage.Format.Format_BGR888).copy()
    h, w = arr.shape
    return QImage(arr.tobytes(), w, h, w, QImage.Format.Format_Grayscale8).copy()


class _FirstTableParser(HTMLParser):
    """Extracts the first HTML table so the report tab can show it as native Qt rows."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[list[str], bool]] = []
        self._in_table = False
        self._done = False
        self._row: list[str] | None = None
        self._row_has_header = False
        self._cell: list[str] | None = None
        self._cell_is_header = False

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if self._done:
            return
        if tag == "table" and not self._in_table:
            self._in_table = True
            return
        if not self._in_table:
            return
        if tag == "tr":
            self._row = []
            self._row_has_header = False
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            self._cell_is_header = tag == "th"

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if not self._in_table:
            return
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            value = " ".join("".join(self._cell).split())
            self._row.append(value)
            self._row_has_header = self._row_has_header or self._cell_is_header
            self._cell = None
            self._cell_is_header = False
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.rows.append((self._row, self._row_has_header))
            self._row = None
            self._row_has_header = False
        elif tag == "table":
            self._in_table = False
            self._done = True


def _extract_first_table(content: str) -> tuple[list[str], list[list[str]]]:
    parser = _FirstTableParser()
    parser.feed(content)
    rows = parser.rows
    if not rows:
        return [], []
    headers: list[str]
    data_rows: list[list[str]]
    if rows[0][1]:
        headers = rows[0][0]
        data_rows = [row for row, _ in rows[1:]]
    else:
        width = max(len(row) for row, _ in rows)
        headers = [f"Column {i + 1}" for i in range(width)]
        data_rows = [row for row, _ in rows]
    return headers, data_rows


class MainWindow(QMainWindow):
    def __init__(self, models_dir: str | Path = "models"):
        super().__init__()
        self.setWindowTitle("Cell Counter")
        self.resize(1100, 700)

        self.models_dir = Path(models_dir)
        self.dataset: CellDataset | None = None
        self.current_sample: Sample | None = None
        self._report_path: Path | None = None
        self._theme: str = "light"  # "light" | "dark"
        self._log_visible: bool = True

        self._build_ui()
        # сразу применяем светлую тему явно — иначе на Windows с системной тёмной темой
        # кнопки оказываются белым по белому (palette перемешивается)
        self._apply_theme()

        # по умолчанию открываем hold-out, чтобы пользователь сразу мог честно тестировать
        for default in ("data/holdout", "data/generated"):
            p = Path(default)
            if p.exists() and any(p.iterdir()):
                self._set_dataset(p)
                break

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        tabs = QTabWidget()
        tabs.addTab(self._build_main_tab(), "Демо")
        tabs.addTab(self._build_report_tab(), "Отчёт")
        self.tabs = tabs
        self.setCentralWidget(tabs)

    def _build_main_tab(self) -> QWidget:
        # --- переключатель темы (общая верхняя кнопка) ---
        self.btn_theme = QPushButton("Тёмная тема")
        self.btn_theme.setToolTip(_tip(
            "Переключить светлую / тёмную тему\nинтерфейса и отчётов"
        ))
        self.btn_theme.clicked.connect(self._toggle_theme)

        # --- левая панель ---
        self.rb_folder = QRadioButton("Загрузка из каталога")
        self.rb_folder.setToolTip(_tip(
            "Прочитать изображения из выбранной папки.\n"
            "Имя файла должно содержать _C{N} —\nчисло клеток."
        ))
        self.rb_gen = QRadioButton("Генератор")
        self.rb_gen.setToolTip(_tip(
            "Создать синтетический датасет\nс параметрами ниже.\n"
            "Число клеток в имени файла —\nточная истина."
        ))
        self.rb_folder.setChecked(True)
        # явная группа — гарантирует взаимоисключение в любой Qt-версии
        self._src_group = QButtonGroup(self)
        self._src_group.setExclusive(True)
        self._src_group.addButton(self.rb_folder)
        self._src_group.addButton(self.rb_gen)

        self.btn_choose = QPushButton("Выбрать каталог…")
        self.btn_choose.setToolTip(_tip(
            "Открыть диалог выбора папки\nс изображениями"
        ))
        self.btn_choose.clicked.connect(self.on_choose_folder)
        self.btn_gen = QPushButton("Сгенерировать датасет")
        self.btn_gen.setToolTip(
            "Создать новые синтетические изображения\n"
            "с параметрами ниже. Сохраняются в\n"
            "data/ui_generated/ (старые файлы\n"
            "перезаписываются)."
        )
        self.btn_gen.clicked.connect(self.on_generate)

        # параметры генератора
        self.spin_gen = QSpinBox()
        self.spin_gen.setRange(10, 5000); self.spin_gen.setValue(150)
        self.spin_gen.setToolTip(_tip("Сколько изображений создать"))
        self.spin_img_size = QSpinBox()
        self.spin_img_size.setRange(64, 1024); self.spin_img_size.setSingleStep(32)
        self.spin_img_size.setValue(256)
        self.spin_img_size.setToolTip(
            "Сторона квадратного фото, px.\n"
            "Диапазон 64–1024, шаг 32.\n"
            "Радиус клеток масштабируется\nавтоматически."
        )
        self.spin_cells_min = QSpinBox()
        self.spin_cells_min.setRange(0, 500); self.spin_cells_min.setValue(5)
        self.spin_cells_min.setToolTip(_tip("Минимальное число клеток\nна одно изображение"))
        self.spin_cells_max = QSpinBox()
        self.spin_cells_max.setRange(1, 500); self.spin_cells_max.setValue(35)
        self.spin_cells_max.setToolTip(_tip("Максимальное число клеток\nна одно изображение"))

        # явно включаем нативные up/down-стрелки во всех спинбоксах (это default,
        # но указываем явно — на случай если стиль виджета его перезатёр)
        for sb in (self.spin_gen, self.spin_img_size,
                   self.spin_cells_min, self.spin_cells_max):
            sb.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)
        # min <= max
        self.spin_cells_min.valueChanged.connect(
            lambda v: self.spin_cells_max.setValue(max(v, self.spin_cells_max.value()))
        )
        self.spin_cells_max.valueChanged.connect(
            lambda v: self.spin_cells_min.setValue(min(v, self.spin_cells_min.value()))
        )

        # Чекбокс «без разметки»: разрешает грузить любые фото без шаблона _C{N} в имени.
        # В этом режиме истинное число клеток неизвестно — тестирование точности
        # становится недоступным, остаётся только прогноз («Посчитать клетки»,
        # «Прогноз по всем»).
        self.cb_unlabeled = QCheckBox("Загружать файлы без разметки")
        self.cb_unlabeled.setToolTip(
            "Если включено — в датасет попадут\n"
            "файлы без _C{N} в имени.\n"
            "Истинное число клеток для них\n"
            "неизвестно, поэтому тестирование\n"
            "и сравнение работают только по тем,\n"
            "у которых разметка есть."
        )
        # Прогноз по всему датасету без сверки с разметкой — для inference-режима
        self.btn_predict_all = QPushButton("Прогноз по всем (без проверки)")
        self.btn_predict_all.setToolTip(
            "Прогнать выбранный метод по всем\n"
            "изображениям датасета и сохранить\n"
            "HTML-отчёт с колонкой предсказаний.\n"
            "Режим inference — истина не нужна."
        )
        self.btn_predict_all.clicked.connect(self.on_predict_all)

        self.lbl_ds = QLabel("Датасет: не выбран")
        self.lbl_ds.setToolTip(_tip("Текущий загруженный датасет"))
        self.btn_random = QPushButton("Случайное изображение")
        self.btn_random.setToolTip(_tip(
            "Показать случайное изображение\nиз текущего датасета"
        ))
        self.btn_random.clicked.connect(self.on_random)

        self.cb_method = QComboBox()
        # tooltip контейнера и per-item tooltips с описанием каждого алгоритма
        for i, name in enumerate(REGISTRY):
            self.cb_method.addItem(name)
            desc = METHOD_DESCRIPTIONS.get(name, name)
            self.cb_method.setItemData(i, desc, Qt.ItemDataRole.ToolTipRole)
        self.cb_method.currentIndexChanged.connect(self._on_method_changed)
        self._on_method_changed(self.cb_method.currentIndex())  # тултип на выбранный

        self.btn_predict = QPushButton("Посчитать клетки")
        self.btn_predict.setToolTip(_tip(
            "Применить выбранный метод\nк показанному изображению\nи вывести прогноз"
        ))
        self.btn_predict.clicked.connect(self.on_predict)

        self.spin_n_test = QSpinBox()
        self.spin_n_test.setRange(1, 10000); self.spin_n_test.setValue(20)
        self.spin_n_test.setToolTip(_tip(
            "Сколько изображений из датасета\nиспользовать в тесте"
        ))
        self.spin_n_test.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)
        self.rb_seq = QRadioButton("По порядку")
        self.rb_seq.setToolTip(_tip(
            "Брать первые N изображений\nв алфавитном порядке имени файла"
        ))
        self.rb_rand = QRadioButton("Случайно")
        self.rb_rand.setToolTip(_tip("Случайная выборка\nиз всего датасета"))
        self.rb_seq.setChecked(True)
        # явная группа для радиокнопок выборки
        self._pick_group = QButtonGroup(self)
        self._pick_group.setExclusive(True)
        self._pick_group.addButton(self.rb_seq)
        self._pick_group.addButton(self.rb_rand)

        self.btn_test = QPushButton("Запустить тест")
        self.btn_test.setToolTip(
            "Прогнать выбранный метод\n"
            "по N изображениям с разметкой\n"
            "и собрать HTML-отчёт"
        )
        self.btn_test.clicked.connect(self.on_run_test)

        # кнопка показать/скрыть лог — в левой панели, всегда доступна
        self.btn_toggle_log = QPushButton("Скрыть лог")
        self.btn_toggle_log.setToolTip(_tip("Скрыть или показать\nнижнюю панель лога"))
        self.btn_toggle_log.setCheckable(False)
        self.btn_toggle_log.clicked.connect(self._toggle_log)

        left = QVBoxLayout()
        for w in [self.btn_theme,
                  QLabel("<b>Источник данных</b>"),
                  self.rb_folder, self.btn_choose, self.cb_unlabeled,
                  self.rb_gen,
                  self._row(QLabel("N изображений:"), self.spin_gen),
                  self._row(QLabel("Размер фото, px:"), self.spin_img_size),
                  self._row(QLabel("Клеток мин:"), self.spin_cells_min),
                  self._row(QLabel("Клеток макс:"), self.spin_cells_max),
                  self.btn_gen, self.lbl_ds,
                  QLabel(""),
                  QLabel("<b>Метод</b>"), self.cb_method,
                  self.btn_random, self.btn_predict, self.btn_predict_all,
                  QLabel(""),
                  QLabel("<b>Тестирование точности</b>"),
                  self._row(QLabel("N тестов:"), self.spin_n_test),
                  self.rb_seq, self.rb_rand, self.btn_test,
                  QLabel(""),
                  self.btn_toggle_log]:
            left.addWidget(w)
        left.addStretch(1)
        left_w = QWidget(); left_w.setLayout(left)
        # минимальная ширина, но позволяем тянуть сплиттером
        # 280 px — чтобы поместился текст самой длинной кнопки "Прогноз по всем (без проверки)"
        left_w.setMinimumWidth(280)
        left_w.setMaximumWidth(500)

        # --- центр: картинка/подпись (верх) + лог (низ) через вертикальный сплиттер ---
        self.image_label = QLabel("Изображение появится здесь")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setObjectName("imageLabel")
        self._apply_image_label_style()
        self.image_label.setMinimumSize(400, 300)

        self.lbl_result = QLabel("—")
        self.lbl_result.setStyleSheet("font-size:14px; padding:6px;")
        # без этого длинная подпись («Файл: ... · истинно: ... · прогноз: ... · отн. ошибка: ...»)
        # пушит размер всей формы; word wrap + Ignored ширина решают проблему
        self.lbl_result.setWordWrap(True)
        self.lbl_result.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_result.setMinimumWidth(0)

        top_lay = QVBoxLayout()
        top_lay.setContentsMargins(0, 0, 0, 0)
        top_lay.addWidget(self.image_label, 1)
        top_lay.addWidget(self.lbl_result)
        top_w = QWidget(); top_w.setLayout(top_lay)
        top_w.setMinimumHeight(220)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)

        bot_lay = QVBoxLayout()
        bot_lay.setContentsMargins(0, 6, 0, 0)  # вертикальный отступ от картинки
        bot_lay.addWidget(QLabel("Лог:"))
        bot_lay.addWidget(self.log, 1)
        self._log_panel = QWidget(); self._log_panel.setLayout(bot_lay)
        self._log_panel.setMinimumHeight(60)

        self._vsplit = QSplitter(Qt.Orientation.Vertical)
        self._vsplit.addWidget(top_w)
        self._vsplit.addWidget(self._log_panel)
        self._vsplit.setStretchFactor(0, 3)
        self._vsplit.setStretchFactor(1, 1)
        self._vsplit.setSizes([520, 160])
        self._vsplit.setHandleWidth(6)
        self._vsplit.setChildrenCollapsible(False)

        center_w = QWidget()
        center_lay = QVBoxLayout(center_w); center_lay.setContentsMargins(0, 0, 0, 0)
        center_lay.addWidget(self._vsplit)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_w); splitter.addWidget(center_w)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 840])
        splitter.setHandleWidth(6)  # шире — легче схватить мышью
        splitter.setChildrenCollapsible(False)
        return splitter

    def _build_report_tab(self) -> QWidget:
        # пробуем подгрузить QWebEngineView; иначе показываем сырой HTML
        self._has_webengine = False
        try:
            from PyQt6.QtWebEngineWidgets import QWebEngineView  # type: ignore
            self.report_view = QWebEngineView()
            self._has_webengine = True
        except Exception:
            from PyQt6.QtGui import QPalette, QColor
            from PyQt6.QtWidgets import QTextBrowser
            self.report_view = QTextBrowser()
            self.report_view.setOpenExternalLinks(True)
            pal = self.report_view.palette()
            pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#222222"))
            pal.setColor(QPalette.ColorRole.Window, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#222222"))
            self.report_view.setPalette(pal)
            self.report_view.setStyleSheet(
                "QTextBrowser { background:#ffffff; color:#222222; }"
            )

        # --- левая колонка вкладки: переключение темы + список отчётов + кнопки ---
        # отдельная кнопка темы на этой вкладке — синхронно с кнопкой на вкладке "Демо"
        self.btn_theme_report = QPushButton("Тёмная тема")
        self.btn_theme_report.setToolTip(_tip(
            "Переключить светлую / тёмную тему\nинтерфейса и отчётов"
        ))
        self.btn_theme_report.clicked.connect(self._toggle_theme)

        self.report_list = QListWidget()
        self.report_list.setToolTip(_tip("Список всех HTML-отчётов\nиз папки reports/"))
        self.report_list.itemSelectionChanged.connect(self._on_report_selected)

        self.btn_refresh_reports = QPushButton("Очистить список")
        self.btn_refresh_reports.setToolTip(_tip(
            "Удалить все HTML-отчёты из папки reports/\nи очистить список в приложении"
        ))
        self.btn_refresh_reports.clicked.connect(self._clear_all_reports)

        self.btn_compare = QPushButton("Сравнить все методы")
        self.btn_compare.setToolTip(
            "Прогнать все методы на текущем\n"
            "датасете (с тем же N, что в Демо)\n"
            "и создать сводный HTML-отчёт."
        )
        self.btn_compare.clicked.connect(self.on_compare_all)

        self.btn_open_report = QPushButton("Открыть в браузере")
        self.btn_open_report.setToolTip(_tip(
            "Открыть выбранный отчёт\nво внешнем браузере"
        ))
        self.btn_open_report.setEnabled(False)
        self.btn_open_report.clicked.connect(self.on_open_report)

        self.btn_delete_report = QPushButton("Удалить отчёт")
        self.btn_delete_report.setToolTip(_tip("Удалить выбранный HTML-файл\nотчёта с диска"))
        self.btn_delete_report.clicked.connect(self._on_delete_report)

        left_lay = QVBoxLayout()
        left_lay.addWidget(self.btn_theme_report)
        left_lay.addWidget(QLabel("<b>Сохранённые отчёты</b>"))
        left_lay.addWidget(self.report_list, 1)
        for b in (self.btn_refresh_reports, self.btn_compare,
                  self.btn_open_report, self.btn_delete_report):
            left_lay.addWidget(b)
        left_w = QWidget(); left_w.setLayout(left_lay)
        left_w.setMinimumWidth(220); left_w.setMaximumWidth(420)

        self.report_table = QTableWidget()
        self.report_table.setToolTip(_tip(
            "Табличное представление выбранного HTML-отчёта.\n"
            "Показывает первую таблицу из отчёта прямо в приложении."
        ))
        self.report_table.setAlternatingRowColors(True)
        self.report_table.setSortingEnabled(True)
        self.report_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.report_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.report_table.setWordWrap(False)
        self.report_table.verticalHeader().setVisible(False)
        self.report_table.horizontalHeader().setStretchLastSection(True)
        self.report_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

        self.report_table_hint = QLabel("Выберите отчёт слева, чтобы увидеть таблицу.")
        self.report_table_hint.setWordWrap(True)
        table_lay = QVBoxLayout()
        table_lay.addWidget(self.report_table_hint)
        table_lay.addWidget(self.report_table, 1)
        table_w = QWidget()
        table_w.setLayout(table_lay)

        self.report_pages = QTabWidget()
        self.report_pages.addTab(self.report_view, "HTML")
        self.report_pages.addTab(table_w, "Таблица")

        # --- сплиттер вкладки ---
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_w)
        splitter.addWidget(self.report_pages)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 840])
        splitter.setHandleWidth(6)
        splitter.setChildrenCollapsible(False)

        self._refresh_reports()
        return splitter

    # ---------- работа со списком отчётов ----------
    def _refresh_reports(self) -> None:
        self.report_list.clear()
        rdir = Path("reports")
        if not rdir.exists():
            self._clear_report_table("Отчётов пока нет.")
            return
        files = sorted(rdir.glob("*.html"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        for f in files:
            self.report_list.addItem(f.name)
        if not files:
            self._clear_report_table("Отчётов пока нет.")

    def _on_report_selected(self) -> None:
        it = self.report_list.currentItem()
        if not it:
            self.btn_open_report.setEnabled(False)
            self._clear_report_table("Выберите отчёт слева, чтобы увидеть таблицу.")
            return
        path = Path("reports") / it.text()
        self._report_path = path
        self._show_report(path)
        self.btn_open_report.setEnabled(True)

    def _on_delete_report(self) -> None:
        it = self.report_list.currentItem()
        if not it:
            return
        path = Path("reports") / it.text()
        if QMessageBox.question(self, "Удалить?", f"Удалить {it.text()}?") \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return
        self._refresh_reports()

    def _clear_all_reports(self) -> None:
        rdir = Path("reports")
        errors: list[str] = []
        if rdir.exists():
            for path in rdir.glob("*.html"):
                try:
                    path.unlink()
                except Exception as e:
                    errors.append(f"{path.name}: {e}")

        self.report_list.clear()
        self._report_path = None
        self.btn_open_report.setEnabled(False)
        self._clear_report_table("Все сохранённые отчёты удалены.")
        self.report_view.setHtml("")
        if errors:
            QMessageBox.warning(
                self,
                "Не все отчёты удалены",
                "Не удалось удалить:\n" + "\n".join(errors),
            )

    def _clear_report_table(self, hint: str = "В выбранном отчёте нет таблицы.") -> None:
        if not hasattr(self, "report_table"):
            return
        self.report_table.setSortingEnabled(False)
        self.report_table.clear()
        self.report_table.setRowCount(0)
        self.report_table.setColumnCount(0)
        self.report_table.setSortingEnabled(True)
        self.report_table_hint.setText(hint)

    def _populate_report_table(self, content: str, source_name: str) -> None:
        headers, rows = _extract_first_table(content)
        if not headers:
            self._clear_report_table(f"В отчёте {source_name} нет таблицы.")
            return

        width = max([len(headers), *(len(row) for row in rows)] or [0])
        headers = headers + [""] * (width - len(headers))

        self.report_table.setSortingEnabled(False)
        self.report_table.clear()
        self.report_table.setColumnCount(width)
        self.report_table.setHorizontalHeaderLabels(headers)
        self.report_table.setRowCount(len(rows))

        pass_color = QColor("#16794c" if self._theme == "light" else "#4ade80")
        fail_color = QColor("#b42318" if self._theme == "light" else "#f87171")
        for r, row in enumerate(rows):
            values = row + [""] * (width - len(row))
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                if value == "PASS":
                    item.setForeground(pass_color)
                elif value == "FAIL":
                    item.setForeground(fail_color)
                self.report_table.setItem(r, c, item)

        self.report_table.resizeRowsToContents()
        self.report_table.resizeColumnsToContents()
        self.report_table.horizontalHeader().setStretchLastSection(True)
        self.report_table.setSortingEnabled(True)
        self.report_table_hint.setText(
            f"Таблица из {source_name}: {len(rows)} строк, {width} столбцов."
        )

    @staticmethod
    def _row(*widgets) -> QWidget:
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
        for x in widgets:
            h.addWidget(x)
        return w

    # ------------------------------------------------------------ helpers
    def _log(self, msg: str) -> None:
        self.log.appendPlainText(msg)

    def _on_method_changed(self, index: int) -> None:
        """Обновляет tooltip самого комбобокса под описание выбранного метода."""
        name = self.cb_method.itemText(index)
        desc = METHOD_DESCRIPTIONS.get(name, name)
        self.cb_method.setToolTip(desc)

    # ---------- тема / лог ----------
    def _apply_image_label_style(self) -> None:
        """Стиль рамки картинки под текущую тему."""
        if self._theme == "dark":
            self.image_label.setStyleSheet(
                "background:#262626; border:1px solid #3a3a3a; color:#888;"
            )
        else:
            self.image_label.setStyleSheet(
                "background:#fafafa; border:1px solid #e3e3e6; color:#666;"
            )

    def _toggle_log(self) -> None:
        self._log_visible = not self._log_visible
        if self._log_visible:
            self._log_panel.show()
            self.btn_toggle_log.setText("Скрыть лог")
        else:
            self._log_panel.hide()
            self.btn_toggle_log.setText("Показать лог")

    def _toggle_theme(self) -> None:
        self._theme = "dark" if self._theme == "light" else "light"
        self._apply_theme()

    def _apply_theme(self) -> None:
        """Применяет выбранную тему: палитра + глобальный QSS + перерисовка отчёта.

        Палитра задаётся явно для обеих тем — иначе на Windows с включённой
        системной тёмной темой светлый режим оказывается некорректным
        (надписи на кнопках сливаются с фоном). Также форсируем Fusion-стиль —
        он единственный встроенный стиль, который последовательно уважает
        QPalette при рендеринге нативных QCheckBox/QRadioButton/QSpinBox
        индикаторов (без него Windows-стиль игнорирует тёмные цвета).
        """
        app = QApplication.instance()
        if app is None:
            return
        if app.style().objectName().lower() != "fusion":
            app.setStyle("Fusion")
        if self._theme == "dark":
            pal = QPalette()
            pal.setColor(QPalette.ColorRole.Window, QColor("#1e1e1e"))
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#e6e6e6"))
            pal.setColor(QPalette.ColorRole.Base, QColor("#262626"))
            pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#2a2a2a"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#e6e6e6"))
            pal.setColor(QPalette.ColorRole.Button, QColor("#2a2a2a"))
            pal.setColor(QPalette.ColorRole.ButtonText, QColor("#e6e6e6"))
            pal.setColor(QPalette.ColorRole.Highlight, QColor("#3b82f6"))
            pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#2a2a2a"))
            pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#e6e6e6"))
            app.setPalette(pal)
            app.setStyleSheet(_dark_qss())
            self.btn_theme.setText("Светлая тема")
            if hasattr(self, "btn_theme_report"):
                self.btn_theme_report.setText("Светлая тема")
        else:
            pal = QPalette()
            pal.setColor(QPalette.ColorRole.Window, QColor("#f7f7f8"))
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#222222"))
            pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f0f0f2"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#222222"))
            pal.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.ButtonText, QColor("#222222"))
            pal.setColor(QPalette.ColorRole.Highlight, QColor("#3b82f6"))
            pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
            pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#222222"))
            app.setPalette(pal)
            app.setStyleSheet(_light_qss())
            self.btn_theme.setText("Тёмная тема")
            if hasattr(self, "btn_theme_report"):
                self.btn_theme_report.setText("Тёмная тема")
        self._apply_image_label_style()
        self._apply_report_view_theme()
        if self._report_path and self._report_path.exists():
            self._show_report(self._report_path)

    def _apply_report_view_theme(self) -> None:
        """Синхронизирует встроенный просмотрщик отчёта с текущей темой.

        Для QWebEngineView достаточно задать ``setBackgroundColor`` на странице —
        тогда между загрузками не мелькает белый. Для fallback QTextBrowser
        нужна полноценная QPalette + StyleSheet, потому что Qt-RichText сам
        не подстраивается под цвета вне виджета.
        """
        bg = "#1e1e1e" if self._theme == "dark" else "#ffffff"
        fg = "#e6e6e6" if self._theme == "dark" else "#222222"
        if self._has_webengine:
            try:
                self.report_view.page().setBackgroundColor(QColor(bg))
            except Exception:
                pass
            return
        pal = self.report_view.palette()
        pal.setColor(QPalette.ColorRole.Base, QColor(bg))
        pal.setColor(QPalette.ColorRole.Text, QColor(fg))
        pal.setColor(QPalette.ColorRole.Window, QColor(bg))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(fg))
        self.report_view.setPalette(pal)
        border = "#3a3a3a" if self._theme == "dark" else "#d0d0d4"
        self.report_view.setStyleSheet(
            f"QTextBrowser {{ background:{bg}; color:{fg}; border:1px solid {border}; }}"
        )

    def _set_dataset(self, folder: Path) -> None:
        include_unlabeled = self.cb_unlabeled.isChecked()
        self.dataset = CellDataset(folder, include_unlabeled=include_unlabeled)
        n = len(self.dataset)
        n_lab = self.dataset.n_labeled
        warn = ""
        # папка data/generated/ используется для обучения — предупреждаем
        if folder.resolve() == Path("data/generated").resolve():
            warn = "  ⚠ это train-набор"
        if include_unlabeled and n > 0:
            tag = f"{n} изобр., с разметкой: {n_lab}"
        else:
            tag = f"{n} изобр."
        self.lbl_ds.setText(f"Датасет: {folder.name} ({tag}){warn}")
        self._log(f"Загружен датасет: {folder} — {tag}{warn}")
        if include_unlabeled and n > 0 and n_lab == 0:
            self._log(
                "В выбранной папке нет файлов с разметкой (_C{N} в имени). "
                "Доступен только прогноз; кнопка «Запустить тест» не сработает."
            )

    def _show_image(self, arr: np.ndarray, caption: str = "") -> None:
        qimg = _qimage_from_gray(arr)
        pix = QPixmap.fromImage(qimg).scaled(
            self.image_label.width(), self.image_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(pix)
        if caption:
            self.lbl_result.setText(caption)

    def _load_counter(self, name: str):
        cls = REGISTRY[name]
        counter = cls()
        # пробуем подгрузить веса
        suffix = {"KNNExpert": ".joblib", "RandomForestCounter": ".joblib",
                  "ResNet18Counter": ".pt"}.get(cls.__name__, "")
        if suffix:
            path = self.models_dir / f"{cls.__name__}{suffix}"
            if path.exists():
                try:
                    counter.load(path)
                    self._log(f"Загружены веса: {path.name}")
                except Exception as e:
                    self._log(f"Не удалось загрузить {path.name}: {e}")
        return counter

    # ------------------------------------------------------------- slots
    def on_choose_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Выберите каталог с изображениями")
        if d:
            self._set_dataset(Path(d))

    def on_generate(self) -> None:
        n = self.spin_gen.value()
        img_size = self.spin_img_size.value()
        cmin = self.spin_cells_min.value()
        cmax = max(self.spin_cells_max.value(), cmin)
        # радиус клетки масштабируется относительно базового 256x256 (радиус 7-12)
        scale = img_size / 256.0
        rmin = max(3, int(round(7 * scale)))
        rmax = max(rmin + 1, int(round(12 * scale)))
        # размытие тоже подстраиваем под размер, иначе на больших картинках клетки выглядят рваными
        blur = 3 if img_size <= 320 else 5 if img_size <= 640 else 7
        cfg = GenConfig(
            image_size=img_size,
            min_cells=cmin,
            max_cells=cmax,
            cell_radius_range=(rmin, rmax),
            blur_ksize=blur,
        )
        out = Path("data") / "ui_generated"
        self._log(
            f"Генерирую {n} изображений {img_size}x{img_size}, "
            f"клеток {cmin}-{cmax}, радиус {rmin}-{rmax} → {out}"
        )
        QApplication.processEvents()
        import time
        generate_dataset(out, n_images=n, cfg=cfg,
                         seed=int(time.time()) & 0xFFFF, clean=True)
        self._set_dataset(out)
        if self.dataset and len(self.dataset) > 0:
            self.current_sample = self.dataset.samples[0]
            img = self.current_sample.load()
            self._show_image(img, self._caption_for(self.current_sample))

    @staticmethod
    def _caption_for(s: Sample) -> str:
        """Подпись под картинкой: с истиной, если она есть, иначе только имя."""
        truth = "—" if s.count is None else str(s.count)
        return f"Файл: {s.path.name} · истинно: {truth}"

    def on_random(self) -> None:
        if not self.dataset or len(self.dataset) == 0:
            QMessageBox.information(self, "Cell Counter", "Сначала загрузите или сгенерируйте датасет.")
            return
        s = random.choice(self.dataset.samples)
        self.current_sample = s
        img = s.load()
        self._show_image(img, self._caption_for(s))

    def on_predict(self) -> None:
        if self.current_sample is None:
            QMessageBox.information(self, "Cell Counter", "Выберите изображение (кнопка «Случайное»).")
            return
        name = self.cb_method.currentText()
        try:
            counter = self._load_counter(name)
            pred = int(counter.predict(self.current_sample.load()))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        s = self.current_sample
        if s.count is None:
            # Inference-режим: истины нет, ошибку считать не от чего
            self.lbl_result.setText(
                f"Файл: {s.path.name} · прогноз: {pred}"
            )
            self._log(f"[{name}] {s.path.name}: pred={pred} (без разметки)")
        else:
            rerr = 0.0 if s.count == 0 else abs(pred - s.count) / s.count * 100
            self.lbl_result.setText(
                f"Файл: {s.path.name} · истинно: {s.count} · прогноз: {pred} · отн. ошибка: {rerr:.1f}%"
            )
            self._log(f"[{name}] {s.path.name}: true={s.count}, pred={pred}, err={rerr:.1f}%")

    def on_predict_all(self) -> None:
        """Прогон выбранного метода по всему датасету без сверки с истиной."""
        if not self.dataset or len(self.dataset) == 0:
            QMessageBox.information(self, "Cell Counter",
                                    "Сначала загрузите или сгенерируйте датасет.")
            return
        name = self.cb_method.currentText()
        samples = self.dataset.samples
        self._log(f"Прогноз [{name}] по {len(samples)} изображениям (без проверки)…")
        QApplication.processEvents()
        try:
            counter = self._load_counter(name)
            result = predict_all(counter, samples,
                                 progress_cb=lambda i, t: QApplication.processEvents())
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        self._log(
            f"Готово. Всего предсказано клеток: {result.total_predicted}, "
            f"среднее на фото: {result.mean_pred:.1f}"
        )
        import datetime as dt
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = name.replace(" ", "_").replace("/", "_")
        out = Path("reports") / f"predictions_{safe}_{ts}.html"
        save_predictions_report(result, out, theme=self._theme)
        self._report_path = out
        self._refresh_reports()
        for i in range(self.report_list.count()):
            if self.report_list.item(i).text() == out.name:
                self.report_list.setCurrentRow(i)
                break
        self.btn_open_report.setEnabled(True)
        self.tabs.setCurrentIndex(1)

    def on_run_test(self) -> None:
        if not self.dataset or len(self.dataset) == 0:
            QMessageBox.information(self, "Cell Counter", "Сначала загрузите или сгенерируйте датасет.")
            return
        # Тестирование точности невозможно без разметки.
        labeled = self.dataset.labeled_samples()
        if not labeled:
            QMessageBox.information(
                self, "Cell Counter",
                "В датасете нет файлов с разметкой (_C{N} в имени).\n"
                "Тестирование точности невозможно.\n"
                "Для подсчёта используйте «Прогноз по всем (без проверки)»."
            )
            return
        name = self.cb_method.currentText()
        n = min(self.spin_n_test.value(), len(labeled))
        if self.rb_rand.isChecked():
            samples = random.sample(labeled, n)
        else:
            samples = labeled[:n]
        self._log(f"Тестирую [{name}] на {n} изображениях…")
        QApplication.processEvents()
        try:
            counter = self._load_counter(name)
            result = evaluate(counter, samples,
                              progress_cb=lambda i, t: QApplication.processEvents())
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        self._log(
            f"Готово. PASS {result.n_passed}/{result.n} "
            f"({result.pass_rate * 100:.1f}%), MAE={result.mae:.2f}"
        )
        # имя с таймстампом — чтобы каждый прогон оставался в истории и не перезаписывался
        import datetime as dt
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = name.replace(" ", "_").replace("/", "_")
        out = Path("reports") / f"report_{safe}_{ts}.html"
        save_html_report(result, out, theme=self._theme)
        self._report_path = out
        self._refresh_reports()
        # выделяем только что созданный отчёт в списке
        for i in range(self.report_list.count()):
            if self.report_list.item(i).text() == out.name:
                self.report_list.setCurrentRow(i)
                break
        self.btn_open_report.setEnabled(True)
        self.tabs.setCurrentIndex(1)

    def on_compare_all(self) -> None:
        if not self.dataset or len(self.dataset) == 0:
            QMessageBox.information(self, "Cell Counter",
                                    "Сначала загрузите или сгенерируйте датасет.")
            return
        labeled = self.dataset.labeled_samples()
        if not labeled:
            QMessageBox.information(
                self, "Cell Counter",
                "В датасете нет файлов с разметкой (_C{N} в имени).\n"
                "Сравнение методов невозможно — для него нужна истинная разметка."
            )
            return
        n = min(self.spin_n_test.value(), len(labeled))
        if self.rb_rand.isChecked():
            samples = random.sample(labeled, n)
        else:
            samples = labeled[:n]
        self._log(f"Сравнение всех методов на {n} изображениях…")
        QApplication.processEvents()
        results = []
        for name in REGISTRY:
            try:
                counter = self._load_counter(name)
                r = evaluate(counter, samples,
                             progress_cb=lambda i, t: QApplication.processEvents())
                results.append(r)
                self._log(f"  [{name}] PASS {r.n_passed}/{r.n} "
                          f"({r.pass_rate * 100:.1f}%), MAE={r.mae:.2f}")
            except Exception as e:
                self._log(f"  [{name}] ошибка: {e}")
        if not results:
            QMessageBox.warning(self, "Cell Counter", "Не удалось получить ни одного результата.")
            return
        import datetime as dt
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        out = Path("reports") / f"compare_{ts}.html"
        save_comparison_report(results, out, theme=self._theme)
        self._report_path = out
        self._refresh_reports()
        for i in range(self.report_list.count()):
            if self.report_list.item(i).text() == out.name:
                self.report_list.setCurrentRow(i)
                break
        self.btn_open_report.setEnabled(True)

    def _show_report(self, path: Path) -> None:
        """Показывает HTML-отчёт во встроенном просмотрщике.

        Логика:
            * Если HTML — наш (содержит ``var(--bg)``), применяем выбранную тему:
              подменяем ``data-theme`` на ``<html>`` и резолвим CSS-переменные.
            * Иначе (например, pytest_report от pytest-html) — оставляем HTML
              как есть и принудительно ставим белый фон страницы. Это нужно,
              чтобы сторонний отчёт со светлой собственной CSS оставался
              читаемым и в тёмной теме приложения.
        """
        try:
            content = path.read_text(encoding="utf-8")
        except Exception:
            self._clear_report_table(f"Не удалось прочитать таблицу из {path.name}.")
            url = QUrl.fromLocalFile(str(path.resolve()))
            if self._has_webengine:
                self.report_view.load(url)
            else:
                self.report_view.setSource(url)
            return

        self._populate_report_table(content, path.name)

        is_our_report = "var(--bg)" in content
        if is_our_report:
            content = _inject_theme_attr(content, self._theme)
            if not self._has_webengine:
                content = _resolve_css_vars(content, self._theme)
            bg = "#1e1e1e" if self._theme == "dark" else "#ffffff"
        else:
            # сторонний отчёт (pytest-html, любой произвольный HTML):
            # в тёмной теме инжектируем CSS-оверрайд через !important,
            # в светлой — оставляем как есть.
            if self._theme == "dark":
                content = _inject_dark_override(content)
                bg = "#1e1e1e"
            else:
                bg = "#ffffff"

        if self._has_webengine:
            try:
                self.report_view.page().setBackgroundColor(QColor(bg))
            except Exception:
                pass
            base_url = QUrl.fromLocalFile(str(path.parent.resolve()) + "/")
            self.report_view.setHtml(content, base_url)
        else:
            self.report_view.setHtml(content)

    def on_open_report(self) -> None:
        if not self._report_path:
            return
        path = str(self._report_path.resolve())
        # на Windows webbrowser.open(file://...) иногда уходит в Edge-поиск/новости;
        # os.startfile открывает .html ассоциированным приложением напрямую
        import os, sys
        try:
            if sys.platform == "win32":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                import webbrowser
                webbrowser.open(self._report_path.resolve().as_uri())
        except Exception as e:
            self._log(f"Не удалось открыть отчёт: {e}")
            QMessageBox.information(self, "Cell Counter",
                                    f"Отчёт сохранён:\n{path}")


def main() -> int:
    import sys
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    return app.exec()
