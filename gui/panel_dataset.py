"""F01 & F08 (sisi GUI) - Dataset & Status: impor XES, validasi atribut, dan ringkasan log aktif."""
from __future__ import annotations

from datetime import datetime

import pm4py
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.log_loader import REQUIRED, XES_NAME, LogData
from gui.theme import make_icon
from gui.widgets import MetricCard, SectionCard, StatusBadge, build_page_header, fmt_int


class DatasetPanel(QWidget):
    file_chosen = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        body = QWidget()
        scroll.setWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(12)

        root.addWidget(
            build_page_header(
                "Dataset & Status Event Log",
                "Impor event log XES atau XES.GZ, validasi atribut wajib/opsional, dan tinjau ringkasan dataset aktif.",
            )
        )

        # ---- Card Import File ----
        import_card = SectionCard("Sumber Event Log")
        row = QHBoxLayout()
        row.setSpacing(10)
        self.open_btn = QPushButton("Pilih file .xes / .xes.gz...")
        self.open_btn.setProperty("variant", "primary")
        self.open_btn.setIcon(make_icon("upload", "#FFFFFF", 16))
        self.open_btn.setToolTip("Pilih berkas event log standar .xes atau .xes.gz untuk dianalisis")
        self.open_btn.clicked.connect(self.choose_file)

        self.file_label = QLabel("Belum ada file yang diimpor.")
        self.file_label.setWordWrap(True)
        self.status_badge = StatusBadge("Menunggu File", "neutral")

        row.addWidget(self.open_btn)
        row.addWidget(self.file_label, 1)
        row.addWidget(self.status_badge)
        import_card.body.addLayout(row)

        self.status_label = QLabel("Status: menunggu file")
        self.status_label.setObjectName("mutedText")
        import_card.body.addWidget(self.status_label)
        root.addWidget(import_card)

        # ---- Empty State Card ----
        self.empty_card = QFrame()
        self.empty_card.setObjectName("infoBanner")
        ec_layout = QVBoxLayout(self.empty_card)
        ec_layout.setContentsMargins(14, 12, 14, 12)
        ec_layout.setSpacing(4)
        ec_title = QLabel("<b>Mulai dengan mengimpor Event Log (.xes / .xes.gz)</b>")
        ec_desc = QLabel(
            "Aplikasi memvalidasi atribut wajib (<code>case:concept:name</code>, <code>concept:name</code>, "
            "<code>time:timestamp</code>) dan mendeteksi atribut opsional (<code>lifecycle:transition</code>, "
            "<code>org:resource</code>) secara otomatis. Dataset BPIC17, Sepsis Cases, maupun event log XES umum "
            "didukung tanpa konfigurasi tambahan."
        )
        ec_desc.setWordWrap(True)
        ec_layout.addWidget(ec_title)
        ec_layout.addWidget(ec_desc)
        root.addWidget(self.empty_card)

        # ---- Kartu Statistik Utama ----
        cards_top = QHBoxLayout()
        cards_top.setSpacing(10)
        self.card_cases = MetricCard("Jumlah case")
        self.card_events = MetricCard("Jumlah event")
        self.card_activities = MetricCard("Jumlah aktivitas unik")
        self.card_variants = MetricCard("Process variant")
        self.card_lifecycle = MetricCard("lifecycle:transition")
        self.card_resource = MetricCard("org:resource")
        for c in (
            self.card_cases,
            self.card_events,
            self.card_activities,
            self.card_variants,
            self.card_lifecycle,
            self.card_resource,
        ):
            cards_top.addWidget(c)
        root.addLayout(cards_top)

        cards_meta = QHBoxLayout()
        cards_meta.setSpacing(10)
        self.card_timerange = MetricCard("Rentang timestamp (UTC)")
        self.card_pm4py = MetricCard("Versi PM4Py")
        self.card_pm4py.set_value(str(pm4py.__version__))
        cards_meta.addWidget(self.card_timerange, 2)
        cards_meta.addWidget(self.card_pm4py, 1)
        root.addLayout(cards_meta)

        # ---- Pemetaan Atribut & Fingerprint ----
        map_card = SectionCard("Pemetaan Atribut & Integritas Log")
        self.mapping_label = QLabel(
            "<code>case:concept:name</code> → Case ID (wajib) &nbsp;|&nbsp; "
            "<code>concept:name</code> → Activity (wajib) &nbsp;|&nbsp; "
            "<code>time:timestamp</code> → Timestamp (wajib) &nbsp;|&nbsp; "
            "<code>lifecycle:transition</code> → Lifecycle (opsional) &nbsp;|&nbsp; "
            "<code>org:resource</code> → Resource (opsional)"
        )
        self.mapping_label.setWordWrap(True)
        map_card.body.addWidget(self.mapping_label)
        root.addWidget(map_card)

        # ---- Daftar Aktivitas & Atribut ----
        lists_row = QHBoxLayout()
        lists_row.setSpacing(10)
        act_card = SectionCard("Daftar Aktivitas Unik")
        self.activity_list = QListWidget()
        self.activity_list.setMinimumHeight(140)
        self.activity_list.setMaximumHeight(180)
        act_card.body.addWidget(self.activity_list)

        attr_card = SectionCard("Atribut Event Log Tersedia")
        self.attr_list = QListWidget()
        self.attr_list.setMinimumHeight(140)
        self.attr_list.setMaximumHeight(180)
        attr_card.body.addWidget(self.attr_list)

        lists_row.addWidget(act_card, 1)
        lists_row.addWidget(attr_card, 1)
        root.addLayout(lists_row)

        # ---- Pesan Proses ----
        msg_card = SectionCard("Log Validasi & Proses Impor")
        self.messages = QPlainTextEdit()
        self.messages.setReadOnly(True)
        self.messages.setMinimumHeight(120)
        msg_card.body.addWidget(self.messages)
        root.addWidget(msg_card)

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
            self.status_badge.set_status("Loading Dataset...", "info")
            self.status_label.setText("Status: mengimpor... " + text)

    def show_loaded(self, log: LogData) -> None:
        self.empty_card.hide()
        self.file_label.setText(f"<b>{log.file_name}</b><br><span style='color:#64748B'>{log.path}</span>")
        self.status_badge.set_status("Valid & Aktif", "success")
        self.status_label.setText("Status: impor berhasil")
        self.card_cases.set_value(fmt_int(log.n_cases))
        self.card_events.set_value(fmt_int(log.n_events))
        self.card_activities.set_value(fmt_int(log.n_activities))
        try:
            from core.variants import compute_variants
            self.card_variants.set_value(fmt_int(compute_variants(log).total_variants))
        except Exception:
            self.card_variants.set_value("-")
        self.card_lifecycle.set_value("terdeteksi" if log.has_lifecycle else "tidak ada")
        self.card_resource.set_value("terdeteksi" if log.has_resource else "tidak ada")
        self.card_timerange.set_value(
            f"{log.first_timestamp:%Y-%m-%d %H:%M} s/d {log.last_timestamp:%Y-%m-%d %H:%M}"
        )
        self.card_pm4py.set_value(str(pm4py.__version__))

        mapping_parts = [f"<code>{k}</code> → {v}" for k, v in log.attribute_mapping.items()]
        self.mapping_label.setText(
            "<b>Pemetaan atribut:</b> "
            + " &nbsp;|&nbsp; ".join(mapping_parts)
            + f"<br><b>Dataset Fingerprint (SHA-256):</b> <code>{log.fingerprint[:16]}...</code>"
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
        self.status_badge.set_status("Impor Gagal", "error")
        self.status_label.setText("Status: impor gagal (log sebelumnya tetap aktif jika ada)")
        self.append_message("GAGAL: " + message)
