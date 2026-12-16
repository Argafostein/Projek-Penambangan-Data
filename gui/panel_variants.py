"""Panel GUI untuk fitur umum Process Variants (urutan lengkap aktivitas per case)."""
from __future__ import annotations

from typing import Optional

import pandas as pd
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
)
from PySide6.QtCore import Qt

from core.variants import VariantAnalysis, compute_variants
from gui.panel_base import AnalysisPanelBase
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import MetricCard, SearchableTable, SectionCard, build_page_header, fmt_int
from gui.workers import run_task


class VariantsPanel(AnalysisPanelBase):
    """Halaman Process Variants di bawah General Analysis."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._analysis: Optional[VariantAnalysis] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(12)

        root.addWidget(
            build_page_header(
                "Process Variants",
                "Identifikasi seluruh variasi urutan aktivitas lengkap per case, frekuensi, persentase kumulatif, dan drill-down ke Case Explorer.",
            )
        )

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_variants = MetricCard("Total process variant")
        self.card_cases = MetricCard("Total case")
        self.card_events = MetricCard("Total event")
        self.card_top1 = MetricCard("Top-1 variant share")
        for c in (self.card_variants, self.card_cases, self.card_events, self.card_top1):
            cards.addWidget(c)
        root.addLayout(cards)

        info_card = SectionCard()
        top_row = QHBoxLayout()
        self.state_label = QLabel("Impor file XES / XES.GZ terlebih dahulu untuk menganalisis process variant.")
        self.state_label.setWordWrap(True)
        self.export_btn = QPushButton("Export Variants (CSV)")
        self.export_btn.setIcon(make_icon("export", TEXT_PRIMARY, 14))
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._export_csv)
        top_row.addWidget(self.state_label, 1)
        top_row.addWidget(self.export_btn)
        info_card.body.addLayout(top_row)
        root.addWidget(info_card)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left_card = SectionCard("Daftar Process Variant (klik untuk melihat case anggota)")
        self.variant_table = SearchableTable("Cari variant ID atau urutan aktivitas...")
        self.variant_table.row_selected.connect(self._on_variant_selected)
        left_card.body.addWidget(self.variant_table)
        splitter.addWidget(left_card)

        right_card = SectionCard("Case Anggota Variant (double-click untuk Case Explorer)")
        self.variant_detail_label = QLabel("Pilih salah satu variant di sebelah kiri.")
        self.variant_detail_label.setWordWrap(True)
        self.member_table = SearchableTable("Cari case ID...")
        self.member_table.row_activated.connect(self._open_case_in_explorer)
        right_card.body.addWidget(self.variant_detail_label)
        right_card.body.addWidget(self.member_table)
        splitter.addWidget(right_card)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter, 1)

    def set_log(self, log) -> None:
        super().set_log(log)
        if log is not None:
            self.state_label.setText(f"Menghitung process variant untuk {log.file_name}...")
            run_task(compute_variants, log, on_success=self._show, on_error=self._failed)

    def reset(self) -> None:
        self._analysis = None
        for c in (self.card_variants, self.card_cases, self.card_events, self.card_top1):
            c.set_value("-")
        self.variant_table.clear()
        self.member_table.clear()
        self.export_btn.setEnabled(False)
        self.variant_detail_label.setText("Pilih salah satu variant di sebelah kiri.")
        if self.log is None:
            self.state_label.setText("Impor file XES / XES.GZ terlebih dahulu untuk menganalisis process variant.")

    def _failed(self, msg: str) -> None:
        self.state_label.setText(f"Gagal menghitung variant: {msg}")

    def _show(self, analysis: VariantAnalysis) -> None:
        if self.log is None or analysis.dataset_name != self.log.file_name:
            return
        self._analysis = analysis
        self.card_variants.set_value(fmt_int(analysis.total_variants))
        self.card_cases.set_value(fmt_int(analysis.total_cases))
        self.card_events.set_value(fmt_int(analysis.total_events))
        if analysis.variants:
            self.card_top1.set_value(f"{analysis.variants[0].percentage:.2f}%")
        else:
            self.card_top1.set_value("-")
        self.variant_table.set_dataframe(analysis.table)
        self.member_table.clear()
        self.export_btn.setEnabled(not analysis.table.empty)
        self.state_label.setText(
            f"Sumber: {analysis.dataset_name} | {analysis.tie_breaker_policy}"
        )
        self.status_message.emit(f"Process variants selesai: {fmt_int(analysis.total_variants)} variant.")

    def _on_variant_selected(self, variant_id: str) -> None:
        if self._analysis is None:
            return
        rec = next((v for v in self._analysis.variants if v.variant_id == variant_id), None)
        if rec is None:
            return
        self.variant_detail_label.setText(
            f"<b>{rec.variant_id}</b> — {fmt_int(rec.case_count)} case ({rec.percentage:.2f}%) | "
            f"Panjang trace: {rec.trace_length}<br><span style='color:#475569'>{rec.sequence_text}</span>"
        )
        df = pd.DataFrame(
            {
                "case_id": rec.case_ids,
                "variant_id": [rec.variant_id] * len(rec.case_ids),
                "trace_length": [rec.trace_length] * len(rec.case_ids),
            }
        )
        self.member_table.set_dataframe(df)

    def _open_case_in_explorer(self, case_id: str) -> None:
        if self._analysis is None:
            return
        vid = self._analysis.case_to_variant.get(str(case_id), "")
        rec = next((v for v in self._analysis.variants if v.variant_id == vid), None)
        case_ids = rec.case_ids if rec else [case_id]
        result = {
            "exercise": f"Variant {vid}" if vid else "Process Variant",
            "title": f"Process Variant {vid}",
            "case_count": len(case_ids),
            "case_ids": case_ids,
            "filter_rule": rec.sequence_text if rec else "Process variant member",
            "evidence": {
                cid: {"reason": f"Anggota {vid} ({rec.trace_length} aktivitas)", "highlight_positions": [1]}
                for cid in case_ids
            } if rec else {},
            "metrics": {"numerator": len(case_ids), "denominator": self._analysis.total_cases},
            "scope_type": "case",
        }
        self.show_in_explorer.emit(result, case_id)

    def _export_csv(self) -> None:
        if self._analysis is None or self._analysis.table.empty:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Process Variants (CSV)", "process_variants.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            self._analysis.table.to_csv(path, index=False, encoding="utf-8-sig")
            QMessageBox.information(self, "Ekspor Berhasil", f"Process variants disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor Gagal", str(exc))
