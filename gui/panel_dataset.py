"""F01 & F08 (sisi GUI) - Dataset & Status: impor XES, validasi atribut, ringkasan log."""
from __future__ import annotations

from datetime import datetime

import pm4py
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.log_loader import REQUIRED, XES_NAME, LogData
from gui.widgets import MetricCard, fmt_int


class DatasetPanel(QWidget):
    file_chosen = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>Dataset &amp; Status Event Log</h2>"))

        row = QHBoxLayout()
        self.open_btn = QPushButton("Pilih file .xes / .xes.gz...")
        self.open_btn.clicked.connect(self.choose_file)
        self.file_label = QLabel("Belum ada file yang diimpor.")
        self.file_label.setWordWrap(True)
        row.addWidget(self.open_btn)
        row.addWidget(self.file_label, 1)
        root.addLayout(row)

        self.status_label = QLabel("Status: menunggu file")
        root.addWidget(self.status_label)

        cards_top = QHBoxLayout()
        self.card_cases = MetricCard("Jumlah case")
        self.card_events = MetricCard("Jumlah event")
        self.card_activities = MetricCard("Jumlah aktivitas unik")
        self.card_lifecycle = MetricCard("lifecycle:transition")
        self.card_resource = MetricCard("org:resource")
        for c in (
            self.card_cases,
            self.card_events,
            self.card_activities,
            self.card_lifecycle,
            self.card_resource,
        ):
            cards_top.addWidget(c)
        root.addLayout(cards_top)

        cards_meta = QHBoxLayout()
        self.card_timerange = MetricCard("Rentang timestamp (UTC)")
        self.card_pm4py = MetricCard("Versi PM4Py")
        self.card_pm4py.set_value(str(pm4py.__version__))
        cards_meta.addWidget(self.card_timerange, 2)
        cards_meta.addWidget(self.card_pm4py, 1)
        root.addLayout(cards_meta)

        self.mapping_label = QLabel(
            "<b>Pemetaan atribut utama:</b> "
            "<code>case:concept:name</code> → Case ID | "
            "<code>concept:name</code> → Activity | "
            "<code>time:timestamp</code> → Timestamp | "
            "<code>lifecycle:transition</code> → Lifecycle (opsional) | "
            "<code>org:resource</code> → Resource (opsional)"
        )
        self.mapping_label.setWordWrap(True)
        root.addWidget(self.mapping_label)

        lists_row = QHBoxLayout()
        left_col = QVBoxLayout()
        left_col.addWidget(QLabel("Daftar aktivitas unik:"))
        self.activity_list = QListWidget()
        self.activity_list.setMaximumHeight(150)
        left_col.addWidget(self.activity_list)

        right_col = QVBoxLayout()
        right_col.addWidget(QLabel("Atribut yang tersedia pada log:"))
        self.attr_list = QListWidget()
        self.attr_list.setMaximumHeight(150)
        right_col.addWidget(self.attr_list)

        lists_row.addLayout(left_col, 1)
        lists_row.addLayout(right_col, 1)
        root.addLayout(lists_row)

        root.addWidget(QLabel("Pesan proses:"))
        self.messages = QPlainTextEdit()
        self.messages.setReadOnly(True)
        root.addWidget(self.messages, 1)

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih file event log", "", "Event log XES (*.xes *.xes.gz);;Semua file (*)"
        )
        if path:
            self.file_chosen.emit(path)

    def append_message(self, text: str) -> None:
        self.messages.appendPlainText(f"[{datetime.now():%H:%M:%S}] {text}")

    def set_busy(self, busy: bool, text: str = "") -> None:
        self.open_btn.setEnabled(not busy)
        if busy:
            self.status_label.setText("Status: mengimpor... " + text)

    def show_loaded(self, log: LogData) -> None:
        self.file_label.setText(f"{log.file_name}\n{log.path}")
        self.status_label.setText("Status: impor berhasil")
        self.card_cases.set_value(fmt_int(log.n_cases))
        self.card_events.set_value(fmt_int(log.n_events))
        self.card_activities.set_value(fmt_int(log.n_activities))
        self.card_lifecycle.set_value("terdeteksi" if log.has_lifecycle else "tidak ada")
        self.card_resource.set_value("terdeteksi" if log.has_resource else "tidak ada")
        self.card_timerange.set_value(
            f"{log.first_timestamp:%Y-%m-%d %H:%M} s/d {log.last_timestamp:%Y-%m-%d %H:%M}"
        )
        self.card_pm4py.set_value(str(pm4py.__version__))

        mapping_parts = [f"<code>{k}</code> → {v}" for k, v in log.attribute_mapping.items()]
        self.mapping_label.setText(
            "<b>Pemetaan atribut:</b> " + " | ".join(mapping_parts)
            + f"<br><b>Fingerprint (SHA-256):</b> <code>{log.fingerprint[:16]}...</code>"
        )
        self.mapping_label.setToolTip(f"SHA-256 lengkap: {log.fingerprint}")

        self.activity_list.clear()
        self.activity_list.addItems(log.activities)
        self.attr_list.clear()
        self.attr_list.addItems(log.attributes)

        self.append_message(
            f"Impor berhasil: {fmt_int(log.n_cases)} case, {fmt_int(log.n_events)} event, "
            f"{fmt_int(log.n_activities)} aktivitas unik."
        )
        for name in REQUIRED:
            self.append_message(f"Atribut wajib {XES_NAME[name]}: OK")
        self.append_message(
            "lifecycle:transition "
            + ("terdeteksi." if log.has_lifecycle else "TIDAK ditemukan (tidak wajib untuk Process Discovery).")
        )
        self.append_message(
            "org:resource "
            + ("terdeteksi." if log.has_resource else "TIDAK ditemukan (tidak wajib untuk Process Discovery).")
        )

    def show_error(self, message: str) -> None:
        self.status_label.setText("Status: impor gagal (log sebelumnya tetap aktif jika ada)")
        self.append_message("GAGAL: " + message)
