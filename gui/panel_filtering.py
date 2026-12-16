"""Panel GUI Bagian A — Event Log Filtering & Analysis (A.1 sampai A.7)."""
from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.event_log_filtering import FilterResult
from core.log_loader import LogData
from core.log_repository import DatasetRepository
from core.uas_bpic2012 import (
    run_a1_activity_filter,
    run_a2_lifecycle_filter,
    run_a3_amount_req_filter,
    run_a4_approved_without_o_accepted,
    run_a5_start_end_filter,
    run_a6_time_filter_november_2011,
    run_a7_top_variants_filter,
)
from core.xes_export import export_log_to_xes, validate_xes_roundtrip
from gui.panel_base import AnalysisPanelBase
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import (
    MetricCard,
    SearchableTable,
    SectionCard,
    StatusBadge,
    build_page_header,
    fmt_int,
)
from gui.workers import run_task


def _filter_task(fn: Callable[..., FilterResult], *args: Any, generation_id: int) -> tuple[int, FilterResult]:
    res = fn(*args)
    return generation_id, res


def _save_bpic2012_a_task(a_log: LogData, path: str, generation_id: int) -> tuple[int, str, Any]:
    saved_path = export_log_to_xes(a_log, path)
    report = validate_xes_roundtrip(a_log, saved_path)
    return generation_id, saved_path, report


class FilterSubPanel(QWidget):
    """Subpanel lengkap untuk satu butir filtering (A.1–A.7)."""

    run_requested = Signal(str)
    reset_requested = Signal(str)
    open_explorer_requested = Signal(object, str)
    save_a_only_requested = Signal()

    def __init__(
        self,
        filter_id: str,
        title: str,
        description: str,
        source_text: str,
        is_a1: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.filter_id = filter_id
        self.result: Optional[FilterResult] = None
        self._param_widgets: dict[str, QWidget] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        body = QWidget()
        scroll.setWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(14, 12, 14, 16)
        root.setSpacing(10)

        # ---- Header & Controls ----
        ctrl_card = SectionCard(f"{filter_id} — {title}")
        desc_lbl = QLabel(description)
        desc_lbl.setWordWrap(True)
        ctrl_card.body.addWidget(desc_lbl)

        self.source_label = QLabel(f"<b>Sumber dataset:</b> {source_text}")
        self.source_label.setWordWrap(True)
        ctrl_card.body.addWidget(self.source_label)

        self.param_row = QHBoxLayout()
        self.param_row.setSpacing(8)
        ctrl_card.body.addLayout(self.param_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.run_btn = QPushButton("Run Filter")
        self.run_btn.setProperty("variant", "primary")
        self.run_btn.setIcon(make_icon("play", "#FFFFFF", 14))
        self.run_btn.clicked.connect(lambda: self.run_requested.emit(self.filter_id))

        self.reset_btn = QPushButton("Reset Result")
        self.reset_btn.setIcon(make_icon("reset", TEXT_PRIMARY, 14))
        self.reset_btn.clicked.connect(lambda: self.reset_requested.emit(self.filter_id))

        self.explorer_btn = QPushButton("Open in Case Explorer")
        self.explorer_btn.setIcon(make_icon("explorer", TEXT_PRIMARY, 14))
        self.explorer_btn.setEnabled(False)
        self.explorer_btn.clicked.connect(self._open_explorer)

        self.export_csv_btn = QPushButton("Export CSV")
        self.export_csv_btn.setIcon(make_icon("export", TEXT_PRIMARY, 14))
        self.export_csv_btn.setEnabled(False)
        self.export_csv_btn.clicked.connect(self._export_csv)

        self.export_xes_btn = QPushButton("Export XES")
        self.export_xes_btn.setIcon(make_icon("export", TEXT_PRIMARY, 14))
        self.export_xes_btn.setEnabled(False)
        self.export_xes_btn.clicked.connect(self._export_xes)

        self.status_badge = StatusBadge("Belum Dijalankan", "neutral")

        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.reset_btn)
        btn_row.addWidget(self.explorer_btn)
        btn_row.addWidget(self.export_csv_btn)
        btn_row.addWidget(self.export_xes_btn)
        if is_a1:
            self.save_a_btn = QPushButton("Save BPIC2012_A.xes")
            self.save_a_btn.setProperty("variant", "primary")
            self.save_a_btn.setIcon(make_icon("export", "#FFFFFF", 14))
            self.save_a_btn.setEnabled(False)
            self.save_a_btn.clicked.connect(self.save_a_only_requested.emit)
            btn_row.addWidget(self.save_a_btn)
        else:
            self.save_a_btn = None
        btn_row.addStretch(1)
        btn_row.addWidget(self.status_badge)
        ctrl_card.body.addLayout(btn_row)
        root.addWidget(ctrl_card)

        # ---- Metric Cards ----
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_cases = MetricCard("Cases (hasil)")
        self.card_events = MetricCard("Events (hasil)")
        self.card_activities = MetricCard("Aktivitas unik")
        self.card_variants = MetricCard("Process variant")
        for c in (self.card_cases, self.card_events, self.card_activities, self.card_variants):
            cards.addWidget(c)
        root.addLayout(cards)

        # ---- Answer Banner ----
        self.answer_box = QFrame()
        self.answer_box.setObjectName("infoBanner")
        ab_layout = QVBoxLayout(self.answer_box)
        ab_layout.setContentsMargins(12, 10, 12, 10)
        ab_layout.setSpacing(4)
        self.question_lbl = QLabel("<b>Pertanyaan Analisis:</b> -")
        self.question_lbl.setWordWrap(True)
        self.answer_lbl = QLabel("Jalankan filter untuk melihat jawaban analisis dan bukti.")
        self.answer_lbl.setWordWrap(True)
        ab_layout.addWidget(self.question_lbl)
        ab_layout.addWidget(self.answer_lbl)
        root.addWidget(self.answer_box)

        # ---- Detail Tabs ----
        self.detail_tabs = QTabWidget()
        self.summary_label = QLabel("Belum ada hasil.")
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        summary_wrap = QWidget()
        sw_l = QVBoxLayout(summary_wrap)
        sw_l.addWidget(self.summary_label)
        sw_l.addStretch(1)

        self.event_table = SearchableTable("Cari di event log hasil...")
        self.case_table = SearchableTable("Cari case ID...")
        self.case_table.row_activated.connect(self._open_case)
        self.activity_table = SearchableTable("Cari aktivitas...")
        self.variant_table = SearchableTable("Cari variant ID atau urutan...")

        evidence_wrap = QWidget()
        ew_l = QVBoxLayout(evidence_wrap)
        ev_top = QHBoxLayout()
        self.copy_evidence_btn = QPushButton("Copy Case IDs Bukti")
        self.copy_evidence_btn.setEnabled(False)
        self.copy_evidence_btn.clicked.connect(self._copy_evidence_ids)
        ev_top.addStretch(1)
        ev_top.addWidget(self.copy_evidence_btn)
        ew_l.addLayout(ev_top)
        self.evidence_table = SearchableTable("Cari case ID / bukti...")
        self.evidence_table.row_activated.connect(self._open_case)
        ew_l.addWidget(self.evidence_table, 1)

        self.detail_tabs.addTab(summary_wrap, "Summary")
        self.detail_tabs.addTab(self.event_table, "Event Log")
        self.detail_tabs.addTab(self.case_table, "Cases")
        self.detail_tabs.addTab(self.activity_table, "Activities")
        self.detail_tabs.addTab(self.variant_table, "Variants")
        self.detail_tabs.addTab(evidence_wrap, "Analysis Evidence")
        self.detail_tabs.setMinimumHeight(340)
        root.addWidget(self.detail_tabs, 1)

    def add_line_param(self, key: str, label: str, default: str) -> QLineEdit:
        self.param_row.addWidget(QLabel(f"<b>{label}:</b>"))
        edit = QLineEdit(default)
        edit.setMaximumWidth(200)
        self.param_row.addWidget(edit)
        self._param_widgets[key] = edit
        return edit

    def add_float_param(self, key: str, label: str, default: float) -> QDoubleSpinBox:
        self.param_row.addWidget(QLabel(f"<b>{label}:</b>"))
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 1e9)
        spin.setDecimals(2)
        spin.setValue(default)
        spin.setMaximumWidth(150)
        self.param_row.addWidget(spin)
        self._param_widgets[key] = spin
        return spin

    def add_int_param(self, key: str, label: str, default: int) -> QSpinBox:
        self.param_row.addWidget(QLabel(f"<b>{label}:</b>"))
        spin = QSpinBox()
        spin.setRange(1, 1000)
        spin.setValue(default)
        spin.setMaximumWidth(100)
        self.param_row.addWidget(spin)
        self._param_widgets[key] = spin
        return spin

    def set_busy(self, busy: bool) -> None:
        self.run_btn.setEnabled(not busy)
        if busy:
            self.status_badge.set_status("Menjalankan...", "info")

    def show_result(self, res: FilterResult) -> None:
        self.result = res
        has_rows = res.after_stats["events"] > 0
        self.status_badge.set_status("Selesai" if has_rows else "Hasil Kosong (0)", "success" if has_rows else "warning")
        self.explorer_btn.setEnabled(has_rows)
        self.export_csv_btn.setEnabled(True)
        self.export_xes_btn.setEnabled(res.filtered_log is not None)
        if self.save_a_btn is not None:
            self.save_a_btn.setEnabled(res.filtered_log is not None)

        self.source_label.setText(f"<b>Sumber dataset:</b> {res.source_label} (FP: <code>{res.source_fingerprint[:12]}...</code>)")
        self.card_cases.set_value(f"{fmt_int(res.after_stats['cases'])} / {fmt_int(res.before_stats['cases'])}")
        self.card_events.set_value(f"{fmt_int(res.after_stats['events'])} / {fmt_int(res.before_stats['events'])}")
        self.card_activities.set_value(f"{fmt_int(res.after_stats['activities'])} / {fmt_int(res.before_stats['activities'])}")
        self.card_variants.set_value(f"{fmt_int(res.after_stats['variants'])} / {fmt_int(res.before_stats['variants'])}")

        self.question_lbl.setText(f"<b>Pertanyaan Analisis ({res.filter_id}):</b> {res.analysis_question}")
        pct_line = ""
        if res.numerator is not None and res.denominator is not None:
            pct_str = f" ({res.percentage:.4f}%)" if res.percentage is not None else ""
            pct_line = f"<br><b>Rasio:</b> {fmt_int(res.numerator)} / {fmt_int(res.denominator)}{pct_str}"
        self.answer_lbl.setText(f"{res.analysis_answer}{pct_line}")

        summary_html = (
            f"<b>Filter:</b> {res.filter_id} — {res.filter_name}<br>"
            f"<b>Sumber:</b> {res.source_label}<br>"
            f"<b>Aturan:</b> {res.filter_rule}<br>"
            f"<b>Parameter:</b> <code>{res.parameters}</code><br>"
            f"<b>Scope:</b> {res.scope_type}-level filtering<br><br>"
            f"<b>Sebelum Filter:</b> {fmt_int(res.before_stats['cases'])} case, "
            f"{fmt_int(res.before_stats['events'])} event, "
            f"{fmt_int(res.before_stats['activities'])} aktivitas, "
            f"{fmt_int(res.before_stats['variants'])} variant<br>"
            f"<b>Sesudah Filter:</b> {fmt_int(res.after_stats['cases'])} case, "
            f"{fmt_int(res.after_stats['events'])} event, "
            f"{fmt_int(res.after_stats['activities'])} aktivitas, "
            f"{fmt_int(res.after_stats['variants'])} variant"
        )
        self.summary_label.setText(summary_html)

        # Tampilkan kolom event log yang bersih
        if res.filtered_df is not None and not res.filtered_df.empty:
            show_cols = [
                c
                for c in [
                    "case_id",
                    "activity",
                    "timestamp",
                    "original_timestamp_str",
                    "lifecycle",
                    "resource",
                    "position",
                ]
                if c in res.filtered_df.columns
            ]
            for extra_c in res.filtered_df.columns:
                if str(extra_c).startswith("case:") and extra_c not in show_cols:
                    show_cols.append(extra_c)
            self.event_table.set_dataframe(res.filtered_df[show_cols])
        else:
            self.event_table.set_dataframe(pd.DataFrame())

        cases_df = pd.DataFrame({"case_id": res.case_ids})
        self.case_table.set_dataframe(cases_df)
        self.activity_table.set_dataframe(res.activity_table)
        self.variant_table.set_dataframe(res.variant_analysis.table)
        self.evidence_table.set_dataframe(res.evidence_df)
        self.copy_evidence_btn.setEnabled(not res.evidence_df.empty and "case_id" in res.evidence_df.columns)

    def reset(self) -> None:
        self.result = None
        self.status_badge.set_status("Belum Dijalankan", "neutral")
        self.explorer_btn.setEnabled(False)
        self.export_csv_btn.setEnabled(False)
        self.export_xes_btn.setEnabled(False)
        if self.save_a_btn is not None:
            self.save_a_btn.setEnabled(False)
        for c in (self.card_cases, self.card_events, self.card_activities, self.card_variants):
            c.set_value("-")
        self.answer_lbl.setText("Jalankan filter untuk melihat jawaban analisis dan bukti.")
        self.summary_label.setText("Belum ada hasil.")
        for tbl in (self.event_table, self.case_table, self.activity_table, self.variant_table, self.evidence_table):
            tbl.clear()
        self.copy_evidence_btn.setEnabled(False)

    def _open_explorer(self) -> None:
        if self.result is None:
            return
        first_cid = ""
        if not self.result.evidence_df.empty and "case_id" in self.result.evidence_df.columns:
            first_cid = str(self.result.evidence_df["case_id"].iloc[0])
        elif self.result.case_ids:
            first_cid = self.result.case_ids[0]
        self.open_explorer_requested.emit(self.result.to_explorer_result(), first_cid)

    def _open_case(self, case_id: str) -> None:
        if self.result is None:
            return
        self.open_explorer_requested.emit(self.result.to_explorer_result(), str(case_id))

    def _copy_evidence_ids(self) -> None:
        if self.result is None or self.result.evidence_df.empty or "case_id" not in self.result.evidence_df.columns:
            return
        ids_text = "\n".join(self.result.evidence_df["case_id"].astype(str).tolist())
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(ids_text)
        QMessageBox.information(self, "Disalin", f"{len(self.result.evidence_df)} Case ID disalin ke clipboard.")

    def _export_csv(self) -> None:
        if self.result is None:
            return
        default_name = f"uas_{self.result.filter_id.lower().replace('.', '')}_cases.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Hasil Filter (CSV)", default_name, "CSV (*.csv)")
        if not path:
            return
        try:
            df_out = self.result.evidence_df if not self.result.evidence_df.empty else pd.DataFrame({"case_id": self.result.case_ids})
            df_out.to_csv(path, index=False, encoding="utf-8-sig")
            QMessageBox.information(self, "Ekspor Berhasil", f"Hasil {self.result.filter_id} disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor Gagal", str(exc))

    def _export_xes(self) -> None:
        if self.result is None or self.result.filtered_log is None:
            return
        default_name = f"BPIC2012_{self.result.filter_id.replace('.', '_')}.xes"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Sublog XES", default_name, "XES (*.xes *.xes.gz)")
        if not path:
            return
        try:
            saved = export_log_to_xes(self.result.filtered_log, path)
            QMessageBox.information(self, "Ekspor XES Berhasil", f"Sublog disimpan ke:\n{saved}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor XES Gagal", str(exc))


class FilteringPanel(AnalysisPanelBase):
    """Panel Bagian A UAS BPIC2012 dengan subpanel A.1 sampai A.7."""

    a_only_saved = Signal(object, str)  # (LogData, saved_path)

    def __init__(self, repository: Optional[DatasetRepository] = None, parent=None):
        super().__init__(parent)
        self.repository = repository or DatasetRepository()
        self._generation_id = 0
        self.subpanels: dict[str, FilterSubPanel] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(10)

        root.addWidget(
            build_page_header(
                "A. Event Log Filtering & Analysis (UAS BPIC2012)",
                "Setiap filter berjalan independen terhadap Original Log (kecuali A.5 yang menggunakan BPIC2012_A.xes hasil A.1).",
            )
        )

        self.tabs = QTabWidget()
        specs = [
            ("A.1", "Activity Filtering", "Pertahankan hanya event dengan aktivitas berawalan A_. Simpan hasil sebagai BPIC2012_A.xes.", "Original Log", True),
            ("A.2", "Lifecycle Filtering", "Pertahankan hanya event dengan lifecycle:transition == COMPLETE.", "Original Log", False),
            ("A.3", "Case Attribute Filtering", "Pilih case dengan AMOUNT_REQ antara 10.000 dan 20.000 (inklusif), pertahankan seluruh event case.", "Original Log", False),
            ("A.4", "Case Activity Filtering", "Pilih case yang mengandung A_APPROVED (seluruh event dipertahankan); cari case tanpa O_ACCEPTED.", "Original Log", False),
            ("A.5", "Start & End Activity", "Pilih case pada BPIC2012_A.xes dengan start == A_SUBMITTED dan end == A_DECLINED.", "BPIC2012_A.xes (hasil A.1)", False),
            ("A.6", "Time Filtering", "Pilih case yang dimulai pada November 2011 berdasarkan zona waktu asli; pertahankan seluruh event.", "Original Log", False),
            ("A.7", "Variant Filtering", "Pilih case dalam 5 process variant dengan frekuensi tertinggi.", "Original Log", False),
        ]

        for fid, title, desc, src, is_a1 in specs:
            sp = FilterSubPanel(fid, title, desc, src, is_a1=is_a1)
            sp.run_requested.connect(self._run_filter)
            sp.reset_requested.connect(self._reset_filter)
            sp.open_explorer_requested.connect(self.show_in_explorer.emit)
            if is_a1:
                sp.save_a_only_requested.connect(self._save_bpic2012_a)
            self.subpanels[fid] = sp
            self.tabs.addTab(sp, f"{fid} {title.split()[0]}")

        # Tambahkan input parameter
        self.a1_prefix = self.subpanels["A.1"].add_line_param("prefix", "Prefix aktivitas", "A_")
        self.a3_min = self.subpanels["A.3"].add_float_param("min", "Min AMOUNT_REQ", 10000.0)
        self.a3_max = self.subpanels["A.3"].add_float_param("max", "Max AMOUNT_REQ", 20000.0)
        self.a5_start = self.subpanels["A.5"].add_line_param("start", "Start activity", "A_SUBMITTED")
        self.a5_end = self.subpanels["A.5"].add_line_param("end", "End activity", "A_DECLINED")
        self.a7_topk = self.subpanels["A.7"].add_int_param("top_k", "Top K variants", 5)

        root.addWidget(self.tabs, 1)

    def set_log(self, log: Optional[LogData], generation_id: int = 0) -> None:
        self._generation_id = generation_id or (self._generation_id + 1)
        super().set_log(log)

    def reset(self) -> None:
        for sp in self.subpanels.values():
            sp.reset()

    def _reset_filter(self, fid: str) -> None:
        self.repository.clear_filter_result(fid)
        self.subpanels[fid].reset()

    def _run_filter(self, fid: str) -> None:
        if self.log is None:
            QMessageBox.warning(self, "Belum ada dataset", "Impor event log XES/XES.GZ terlebih dahulu.")
            return

        sp = self.subpanels[fid]
        gen = self._generation_id

        if fid == "A.1":
            prefix = self.a1_prefix.text().strip() or "A_"
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a1_activity_filter, self.log, prefix, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.2":
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a2_lifecycle_filter, self.log, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.3":
            lo = float(self.a3_min.value())
            hi = float(self.a3_max.value())
            if lo > hi:
                QMessageBox.warning(self, "Parameter tidak valid", "Min AMOUNT_REQ tidak boleh > Max AMOUNT_REQ.")
                return
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a3_amount_req_filter, self.log, lo, hi, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.4":
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a4_approved_without_o_accepted, self.log, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.5":
            a_log = self.repository.a_only_log
            if a_log is None:
                QMessageBox.warning(
                    self,
                    "BPIC2012_A.xes belum tersedia",
                    "Soal A.5 wajib menggunakan BPIC2012_A.xes hasil A.1.\n"
                    "Silakan jalankan A.1 dan klik 'Save BPIC2012_A.xes' terlebih dahulu.",
                )
                return
            s_act = self.a5_start.text().strip() or "A_SUBMITTED"
            e_act = self.a5_end.text().strip() or "A_DECLINED"
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a5_start_end_filter, a_log, s_act, e_act, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.6":
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a6_time_filter_november_2011, self.log, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))
        elif fid == "A.7":
            k = int(self.a7_topk.value())
            sp.set_busy(True)
            run_task(partial(_filter_task, run_a7_top_variants_filter, self.log, k, generation_id=gen),
                     on_success=self._on_filter_done, on_error=lambda m: self._on_filter_error(fid, m))

    def _on_filter_done(self, payload: tuple[int, FilterResult]) -> None:
        gen, res = payload
        if gen != self._generation_id:
            return
        self.repository.register_filter_result(res.filter_id, res)
        self.subpanels[res.filter_id].show_result(res)
        self.result_ready.emit(res.to_explorer_result())
        self.status_message.emit(f"Filter {res.filter_id} selesai: {fmt_int(res.after_stats['cases'])} case.")

    def _on_filter_error(self, fid: str, message: str) -> None:
        self.subpanels[fid].status_badge.set_status("Gagal", "error")
        self.subpanels[fid].run_btn.setEnabled(True)
        QMessageBox.critical(self, f"Filter {fid} Gagal", message)

    def _save_bpic2012_a(self) -> None:
        a1_res = self.repository.filter_results.get("A.1")
        if a1_res is None or a1_res.filtered_log is None:
            QMessageBox.warning(self, "Belum ada hasil A.1", "Jalankan filter A.1 terlebih dahulu.")
            return
        default_dir = Path("results/uas_bpic2012")
        default_dir.mkdir(parents=True, exist_ok=True)
        default_path = str(default_dir / "BPIC2012_A.xes")
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan BPIC2012_A.xes", default_path, "XES (*.xes)"
        )
        if not path:
            return
        self.subpanels["A.1"].save_a_btn.setEnabled(False)
        self.status_message.emit("Menyimpan BPIC2012_A.xes dan melakukan validasi round-trip...")
        run_task(
            _save_bpic2012_a_task,
            a1_res.filtered_log,
            path,
            self._generation_id,
            on_success=self._on_a_only_saved,
            on_error=self._on_a_only_save_failed,
        )

    def _on_a_only_saved(self, payload: tuple[int, str, Any]) -> None:
        gen, saved_path, report = payload
        if gen != self._generation_id:
            return
        self.subpanels["A.1"].save_a_btn.setEnabled(True)
        a1_res = self.repository.filter_results.get("A.1")
        if a1_res and a1_res.filtered_log:
            self.repository.set_a_only_log(a1_res.filtered_log, saved_path=saved_path)
            self.a_only_saved.emit(a1_res.filtered_log, saved_path)
        self.status_message.emit(f"BPIC2012_A.xes tersimpan: {saved_path}")
        QMessageBox.information(
            self,
            "BPIC2012_A.xes Tersimpan",
            f"File disimpan ke:\n{saved_path}\n\n"
            f"Validasi Round-Trip: {'VALID' if report.valid else 'PERHATIAN'}\n{report.details}",
        )

    def _on_a_only_save_failed(self, message: str) -> None:
        if self.subpanels["A.1"].save_a_btn:
            self.subpanels["A.1"].save_a_btn.setEnabled(True)
        QMessageBox.critical(self, "Gagal Menyimpan BPIC2012_A.xes", message)
