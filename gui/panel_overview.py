"""F02 (sisi GUI) - Overview: metrik dasar, frekuensi aktivitas, daftar case & durasi."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QTabWidget, QVBoxLayout

from core.overview import Overview, compute_overview
from gui.panel_base import AnalysisPanelBase
from gui.widgets import MetricCard, SearchableTable, SectionCard, build_page_header, fmt_int
from gui.workers import run_task


class OverviewPanel(AnalysisPanelBase):
    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(12)

        root.addWidget(
            build_page_header(
                "Event Log Overview",
                "Statistika deskriptif proses bisnis, distribusi aktivitas, serta durasi full-trace setiap case (UTC).",
            )
        )

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_cases = MetricCard("Total case")
        self.card_events = MetricCard("Total event")
        self.card_activities = MetricCard("Unique aktivitas")
        self.card_variants = MetricCard("Process variant")
        self.card_range = MetricCard("Rentang waktu (UTC)")
        self.card_mean = MetricCard("Rata-rata cycle time")
        for c in (
            self.card_cases,
            self.card_events,
            self.card_activities,
            self.card_variants,
            self.card_range,
            self.card_mean,
        ):
            cards.addWidget(c)
        root.addLayout(cards)

        info_card = SectionCard()
        note = QLabel(
            "Cycle time = timestamp event terakhir − event pertama pada trace lengkap tiap case "
            "(1 hari = 24 jam, ditampilkan 4 desimal, disimpan penuh). Seluruh timestamp dinormalisasi ke UTC."
        )
        note.setWordWrap(True)
        note.setObjectName("mutedText")
        self.state_label = QLabel("Impor file XES / XES.GZ terlebih dahulu untuk melihat overview.")
        info_card.body.addWidget(note)
        info_card.body.addWidget(self.state_label)
        root.addWidget(info_card)

        tabs = QTabWidget()
        self.activity_table = SearchableTable("Cari aktivitas...")
        self.case_table = SearchableTable("Cari case ID...")
        self.case_table.row_activated.connect(lambda cid: self.show_in_explorer.emit({}, cid))
        tabs.addTab(self.activity_table, "Frekuensi aktivitas")
        tabs.addTab(self.case_table, "Daftar case & durasi (double-click untuk rincian)")
        root.addWidget(tabs, 1)

    def set_log(self, log) -> None:
        super().set_log(log)
        if log is not None:
            self.state_label.setText("Menghitung overview...")
            run_task(compute_overview, log, on_success=self._show, on_error=self._failed)

    def reset(self) -> None:
        for c in (
            self.card_cases,
            self.card_events,
            self.card_activities,
            self.card_variants,
            self.card_range,
            self.card_mean,
        ):
            c.set_value("-")
        self.activity_table.clear()
        self.case_table.clear()
        if self.log is None:
            self.state_label.setText("Impor file XES / XES.GZ terlebih dahulu untuk melihat overview.")

    def _failed(self, message: str) -> None:
        self.state_label.setText("Overview gagal: " + message)

    def _show(self, ov: Overview) -> None:
        if ov.source is not self.log:
            return
        self.state_label.setText("Overview aktual dari log aktif siap ditinjau.")
        self.card_cases.set_value(fmt_int(ov.total_cases))
        self.card_events.set_value(fmt_int(ov.total_events))
        self.card_activities.set_value(fmt_int(ov.total_activities))
        self.card_variants.set_value(fmt_int(ov.total_variants))
        self.card_range.set_value(
            f"{ov.first_timestamp:%Y-%m-%d %H:%M} s/d {ov.last_timestamp:%Y-%m-%d %H:%M}"
        )
        self.card_mean.set_value(
            "-" if ov.mean_cycle_days is None else f"{ov.mean_cycle_days:.4f} hari"
        )
        self.activity_table.set_dataframe(ov.activity_table)
        self.case_table.set_dataframe(ov.case_table)
        self.status_message.emit("Overview selesai dihitung.")
