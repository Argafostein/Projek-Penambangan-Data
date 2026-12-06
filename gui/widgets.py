"""Komponen GUI reusable: model tabel, tabel berfitur cari, kartu metrik, dan badge status."""
from __future__ import annotations

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QTableView,
    QVBoxLayout,
    QWidget,
)

DISPLAY = Qt.ItemDataRole.DisplayRole
SORT = Qt.ItemDataRole.UserRole


def fmt_int(n) -> str:
    """Pemisah ribuan gaya Indonesia: 1.234.567"""
    return f"{int(n):,}".replace(",", ".")


def _is_missing(v) -> bool:
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def format_value(v) -> str:
    if _is_missing(v):
        return ""
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, (bool, np.bool_)):
        return str(v)
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.4f}"
    return str(v)


def sort_value(v):
    if _is_missing(v):
        return ""
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    if isinstance(v, (bool, np.bool_)):
        return str(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v)
    return str(v)


def set_widget_variant(widget: QWidget, prop: str, value: str) -> None:
    """Perbarui properti dinamis QSS lalu paksa re-polish agar gaya langsung berubah."""
    widget.setProperty(prop, value)
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


class PandasModel(QAbstractTableModel):
    """Model read-only untuk DataFrame; mendukung penyorotan baris."""

    def __init__(self, df: pd.DataFrame | None = None, parent=None):
        super().__init__(parent)
        self._df = df if df is not None else pd.DataFrame()
        self.highlight_rows: set = set()

    def set_dataframe(self, df: pd.DataFrame) -> None:
        self.beginResetModel()
        self._df = df.reset_index(drop=True)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self._df.shape[1]

    def data(self, index, role=DISPLAY):
        if not index.isValid():
            return None
        value = self._df.iat[index.row(), index.column()]
        if role == DISPLAY:
            return format_value(value)
        if role == SORT:
            return sort_value(value)
        if role == Qt.ItemDataRole.BackgroundRole and index.row() in self.highlight_rows:
            return QBrush(QColor("#FEF3C7"))
        if role == Qt.ItemDataRole.ForegroundRole and index.row() in self.highlight_rows:
            return QBrush(QColor("#0F172A"))
        if role == Qt.ItemDataRole.TextAlignmentRole and isinstance(value, (int, float, np.number)):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None

    def headerData(self, section, orientation, role=DISPLAY):
        if role != DISPLAY:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._df.columns[section])
        return str(section + 1)


class SearchableTable(QWidget):
    """Tabel dengan kolom pencarian (pada kolom pertama) dan pengurutan."""

    row_selected = Signal(str)   # nilai kolom pertama pada baris yang dipilih
    row_activated = Signal(str)  # nilai kolom pertama pada baris yang di-double-click

    def __init__(self, placeholder: str = "Cari...", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.search = QLineEdit()
        self.search.setPlaceholderText(placeholder)
        self.search.setClearButtonEnabled(True)
        self.count_label = QLabel("0 baris")
        self.count_label.setObjectName("mutedText")

        self.model = PandasModel()
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT)
        self.proxy.setFilterKeyColumn(0)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.setAlternatingRowColors(True)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.view.verticalHeader().setDefaultSectionSize(28)
        header = self.view.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)

        layout.addWidget(self.search)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.count_label)

        self.search.textChanged.connect(self._on_search)
        self.view.doubleClicked.connect(self._on_double_click)
        self.view.selectionModel().currentRowChanged.connect(self._on_current_changed)

    def set_dataframe(self, df: pd.DataFrame) -> None:
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.proxy.setFilterFixedString("")
        self.model.set_dataframe(df)
        self._update_count()

    def clear(self) -> None:
        self.set_dataframe(pd.DataFrame())

    def current_value(self) -> str:
        idx = self.view.currentIndex()
        return self.proxy.index(idx.row(), 0).data() if idx.isValid() else ""

    def select_value(self, value: str) -> bool:
        self.search.clear()
        if self.proxy.rowCount() == 0:
            return False
        hits = self.proxy.match(self.proxy.index(0, 0), DISPLAY, str(value), 1, Qt.MatchFlag.MatchExactly)
        if not hits:
            return False
        self.view.setCurrentIndex(hits[0])
        self.view.scrollTo(hits[0])
        return True

    def _update_count(self) -> None:
        shown, total = self.proxy.rowCount(), self.model.rowCount()
        text = f"{fmt_int(total)} baris" if shown == total else f"{fmt_int(shown)} dari {fmt_int(total)} baris"
        self.count_label.setText(text)

    def _on_search(self, text: str) -> None:
        self.proxy.setFilterFixedString(text)
        self._update_count()

    def _on_double_click(self, index) -> None:
        if index.isValid():
            self.row_activated.emit(str(self.proxy.index(index.row(), 0).data()))

    def _on_current_changed(self, current, _previous) -> None:
        if current.isValid():
            self.row_selected.emit(str(self.proxy.index(current.row(), 0).data()))


class StatusBadge(QLabel):
    """Pill badge status semantik (neutral, info, success, warning, error)."""

    def __init__(self, text: str = "Ready", variant: str = "neutral", parent=None):
        super().__init__(text, parent)
        self.setObjectName("statusBadge")
        self.set_status(text, variant)

    def set_status(self, text: str, variant: str = "neutral") -> None:
        self.setText(text)
        set_widget_variant(self, "statusVariant", variant)


class SectionCard(QFrame):
    """Kontainer kartu putih bersih dengan border halus 1px dan padding konsisten."""

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("sectionCard")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(8)
        if title:
            lbl = QLabel(title)
            lbl.setObjectName("sectionHeading")
            self.body.addWidget(lbl)


class MetricCard(QFrame):
    """Kartu metrik ringkas yang tetap mempertahankan atribut ``.title`` dan ``.value``."""

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        self.title = QLabel(title)
        self.title.setObjectName("metricTitle")
        self.title.setWordWrap(True)

        self.value = QLabel("-")
        self.value.setObjectName("metricValue")
        self.value.setWordWrap(True)

        layout.addWidget(self.title)
        layout.addWidget(self.value)

        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("mutedText")
        self.subtitle.setWordWrap(True)
        if not subtitle:
            self.subtitle.hide()
        layout.addWidget(self.subtitle)

    def set_value(self, text: str, color: str = "") -> None:
        self.value.setText(text)
        if color:
            self.value.setStyleSheet(f"color: {color};")
        else:
            self.value.setStyleSheet("")


class QualityMetricCard(QFrame):
    """Kartu kualitas model (Fitness, Precision, Generalization, Simplicity) dengan indikator skala netral."""

    def __init__(self, title: str, description: str, parent=None):
        super().__init__(parent)
        self.setObjectName("qualityCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.title = QLabel(title)
        self.title.setObjectName("metricTitle")
        self.title.setWordWrap(True)
        self.status_badge = StatusBadge("Not Evaluated", "neutral")
        top.addWidget(self.title, 1)
        top.addWidget(self.status_badge)
        layout.addLayout(top)

        self.value = QLabel("-")
        self.value.setObjectName("metricValue")
        layout.addWidget(self.value)

        self.scale_bar = QProgressBar()
        self.scale_bar.setObjectName("qualityScaleBar")
        self.scale_bar.setRange(0, 1000)
        self.scale_bar.setValue(0)
        self.scale_bar.setTextVisible(False)
        layout.addWidget(self.scale_bar)

        self.description = QLabel(description)
        self.description.setObjectName("mutedText")
        self.description.setWordWrap(True)
        layout.addWidget(self.description)

    def set_value(self, text: str) -> None:
        """Kompatibel dengan API MetricCard; warna nilai tetap netral tanpa ambang buatan."""
        self.value.setText(text)
        if text in ("-", "..."):
            self.scale_bar.setValue(0)
            self.status_badge.set_status("Evaluating..." if text == "..." else "Not Evaluated", "info" if text == "..." else "neutral")
            self.setToolTip("")
        elif text == "N/A":
            self.scale_bar.setValue(0)
            self.status_badge.set_status("N/A", "warning")
        else:
            try:
                num = float(text)
                clamped = max(0.0, min(1.0, num))
                self.scale_bar.setValue(int(round(clamped * 1000)))
                self.status_badge.set_status("Evaluated", "success")
            except ValueError:
                self.scale_bar.setValue(0)
                self.status_badge.set_status("Info", "neutral")

    def set_metric_result(self, value: float | None, status: str, na_reason: str = "") -> None:
        if value is None or status == "N/A":
            self.value.setText("N/A")
            self.scale_bar.setValue(0)
            self.status_badge.set_status("N/A", "warning")
            self.setToolTip(na_reason or "Evaluasi metrik tidak tersedia.")
        else:
            self.value.setText(f"{value:.4f}")
            clamped = max(0.0, min(1.0, float(value)))
            self.scale_bar.setValue(int(round(clamped * 1000)))
            self.status_badge.set_status("Evaluated", "success")
            self.setToolTip(f"Nilai presisi penuh: {value!r}")


def build_page_header(title: str, subtitle: str, badge_text: str = "") -> QWidget:
    """Header halaman standar yang konsisten di seluruh modul."""
    container = QWidget()
    container.setStyleSheet("background-color: transparent;")
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 4)
    layout.setSpacing(2)

    top = QHBoxLayout()
    top.setSpacing(8)
    lbl = QLabel(title)
    lbl.setObjectName("pageTitle")
    top.addWidget(lbl)
    if badge_text:
        badge = QLabel(badge_text)
        badge.setObjectName("presetBadge")
        top.addWidget(badge)
    top.addStretch(1)
    layout.addLayout(top)

    sub = QLabel(subtitle)
    sub.setObjectName("pageSubtitle")
    sub.setWordWrap(True)
    layout.addWidget(sub)
    return container
