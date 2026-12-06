"""F06 (sisi GUI) - Exercise 11.22: O_Cancelled kemudian O_Accepted."""
from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from core.exercise_1122 import FILTER_RULE, exercise_1122
from gui.panel_base import AnalysisPanelBase
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import MetricCard, SearchableTable, SectionCard, build_page_header, fmt_int
from gui.workers import run_task

COLS = ["case_id", "O_Cancelled (urutan)", "O_Cancelled (waktu)", "O_Accepted (urutan)", "O_Accepted (waktu)"]


def _compute(log):
    return log, exercise_1122(log.df)


class Panel1122(AnalysisPanelBase):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = None
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(10)

        root.addWidget(
            build_page_header(
                "Exercise 11.22 — O_Cancelled kemudian O_Accepted",
                "Deteksi pola urutan eventually-follows di mana O_Cancelled terjadi sebelum O_Accepted beserta persentasenya.",
                badge_text="Preset BPIC17",
            )
        )

        banner = QFrame()
        banner.setObjectName("infoBanner")
        bl = QVBoxLayout(banner)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(4)
        self.scope_banner = QLabel(
            "<b>Catatan Preset BPIC17:</b> Latihan ini dirancang khusus untuk aktivitas BPIC17 "
            "<code>O_Cancelled</code> dan <code>O_Accepted</code>."
        )
        self.scope_banner.setWordWrap(True)
        rule = QLabel(f"<b>Aturan:</b> {FILTER_RULE}")
        rule.setWordWrap(True)
        bl.addWidget(self.scope_banner)
        bl.addWidget(rule)
        root.addWidget(banner)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.run_btn = QPushButton("Jalankan analisis")
        self.run_btn.setProperty("variant", "primary")
        self.run_btn.setIcon(make_icon("play", "#FFFFFF", 14))

        self.reset_btn = QPushButton("Reset hasil")
        self.reset_btn.setIcon(make_icon("reset", TEXT_PRIMARY, 14))

        self.explorer_btn = QPushButton("Buka di Case Explorer")
        self.explorer_btn.setIcon(make_icon("explorer", TEXT_PRIMARY, 14))

        self.run_btn.clicked.connect(self.run)
        self.reset_btn.clicked.connect(self.reset)
        self.explorer_btn.clicked.connect(self._open_explorer)
        for b in (self.run_btn, self.reset_btn, self.explorer_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        root.addLayout(buttons)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_n = MetricCard("Case lolos (pembilang)")
        self.card_d = MetricCard("Seluruh case (denominator)")
        self.card_p = MetricCard("Persentase")
        self.card_both = MetricCard("Case memuat keduanya (info)")
        for c in (self.card_n, self.card_d, self.card_p, self.card_both):
            cards.addWidget(c)
        root.addLayout(cards)

        formula_card = SectionCard()
        self.formula = QLabel("")
        self.formula.setWordWrap(True)
        formula_card.body.addWidget(self.formula)
        root.addWidget(formula_card)

        self.table = SearchableTable("Cari case ID...")
        self.table.row_activated.connect(self._open_case)
        root.addWidget(self.table, 1)
        self._clear_view()

    def _clear_view(self) -> None:
        for c in (self.card_n, self.card_d, self.card_p, self.card_both):
            c.set_value("-")
        self.formula.setText("Tekan 'Jalankan analisis' setelah mengimpor event log.")
        self.table.clear()
        self.explorer_btn.setEnabled(False)

    def reset(self) -> None:
        self.result = None
        self._clear_view()
        self.run_btn.setEnabled(self.log is not None)
        if self.log is not None:
            acts = set(self.log.activities)
            missing = [a for a in ("O_Cancelled", "O_Accepted") if a not in acts]
            if missing:
                self.scope_banner.setText(
                    f"<b>Catatan General-Purpose:</b> Log aktif (<code>{self.log.file_name}</code>) "
                    f"tidak memuat aktivitas preset BPIC17 ({', '.join(missing)}); "
                    "hasil 0 case mencerminkan kondisi aktual log."
                )
            else:
                self.scope_banner.setText(
                    "<b>Catatan Preset BPIC17:</b> Latihan ini dirancang khusus untuk aktivitas BPIC17 "
                    "<code>O_Cancelled</code> dan <code>O_Accepted</code>."
                )

    def run(self) -> None:
        if self.log is None:
            QMessageBox.information(self, "Belum ada data", "Impor file XES terlebih dahulu.")
            return
        self.run_btn.setEnabled(False)
        self.formula.setText("Menghitung...")
        self.status_message.emit("Menjalankan analisis Exercise 11.22...")
        run_task(_compute, self.log, on_success=self._on_done, on_error=self._on_error)

    def _on_error(self, message: str) -> None:
        self.run_btn.setEnabled(self.log is not None)
        self.formula.setText("Analisis gagal: " + message)

    def _on_done(self, payload) -> None:
        log, result = payload
        self.run_btn.setEnabled(self.log is not None)
        if log is not self.log:
            return
        self.result = result
        m = result["metrics"]
        self.card_n.set_value(fmt_int(m["numerator"]))
        self.card_d.set_value(fmt_int(m["denominator"]))
        self.card_p.set_value("-" if m["percentage"] is None else f"{m['percentage']:.2f}%")
        self.card_both.set_value(fmt_int(m["cases_with_both_activities"]))
        pct = "-" if m["percentage"] is None else f"{m['percentage']:.4f}%"
        self.formula.setText(
            f"<b>Perhitungan:</b> {fmt_int(m['numerator'])} / {fmt_int(m['denominator'])} x 100% = <b>{pct}</b>. "
            "Dihitung per case (satu case dihitung sekali)."
        )
        rows = [
            {
                COLS[0]: cid,
                COLS[1]: ev["cancelled_position"],
                COLS[2]: ev["cancelled_timestamp"],
                COLS[3]: ev["accepted_position"],
                COLS[4]: ev["accepted_timestamp"],
            }
            for cid, ev in ((c, result["evidence"][c]) for c in result["case_ids"])
        ]
        self.table.set_dataframe(pd.DataFrame(rows, columns=COLS))
        self.explorer_btn.setEnabled(True)
        self.result_ready.emit(result)
        self.status_message.emit(f"Exercise 11.22 selesai: {m['numerator']} case.")

    def _open_explorer(self) -> None:
        if self.result is not None:
            self.show_in_explorer.emit(self.result, self.table.current_value())

    def _open_case(self, case_id: str) -> None:
        if self.result is not None:
            self.show_in_explorer.emit(self.result, case_id)
