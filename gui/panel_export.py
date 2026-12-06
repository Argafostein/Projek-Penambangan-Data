"""F07 & Ekspor Tahap 2 (sisi GUI) - Ekspor hasil analisis Tahap 1 dan eksperimen Tahap 2."""
from __future__ import annotations

import re
from typing import Optional

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.model_evaluation import EvaluationResult
from core.process_discovery import DiscoveryResult
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import SectionCard, build_page_header, fmt_int
from utils.csv_export import export_cases, export_summary
from utils.experiment_export import (
    export_evaluation_csv,
    export_experiment_json,
    export_model_png,
    export_model_pnml,
    export_model_svg,
)


class ExportPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.results: dict = {}
        self.discovery: Optional[DiscoveryResult] = None
        self.evaluation: Optional[EvaluationResult] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(12)

        root.addWidget(
            build_page_header(
                "Export Hasil Analisis & Eksperimen",
                "Simpan hasil ringkasan latihan BPIC17 (CSV) serta artefak Process Discovery & Evaluasi Kualitas Model (PNG, SVG, PNML, CSV, JSON).",
            )
        )

        # --- Bagian Tahap 1 (BPIC17 CSV) ---
        box1 = SectionCard("Tahap 1 — Ekspor CSV Exercise (11.7, 11.15, 11.18, 11.22)")
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setObjectName("mutedText")
        box1.body.addWidget(self.info)

        self.summary_btn = QPushButton("Ekspor ringkasan jawaban (CSV)")
        self.summary_btn.setProperty("variant", "primary")
        self.summary_btn.setIcon(make_icon("export", "#FFFFFF", 15))
        self.summary_btn.clicked.connect(self._export_summary)
        box1.body.addWidget(self.summary_btn)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("Daftar case dari analisis:"))
        self.combo = QComboBox()
        row.addWidget(self.combo, 1)
        self.cases_btn = QPushButton("Ekspor daftar case (CSV)")
        self.cases_btn.setIcon(make_icon("export", TEXT_PRIMARY, 15))
        self.cases_btn.clicked.connect(self._export_cases)
        row.addWidget(self.cases_btn)
        box1.body.addLayout(row)
        root.addWidget(box1)

        # --- Bagian Tahap 2 (Discovery, Petri Net & Evaluasi) ---
        box2 = SectionCard("Tahap 2 — Ekspor Model Petri Net & Evaluasi Kualitas")
        self.exp_info = QLabel("Belum ada hasil Process Discovery aktif.")
        self.exp_info.setWordWrap(True)
        self.exp_info.setObjectName("mutedText")
        box2.body.addWidget(self.exp_info)

        row2a = QHBoxLayout()
        row2a.setSpacing(8)
        self.btn_png = QPushButton("Ekspor Petri Net (PNG)")
        self.btn_svg = QPushButton("Ekspor Petri Net (SVG)")
        self.btn_pnml = QPushButton("Ekspor Model (PNML)")
        self.btn_png.clicked.connect(self._export_png)
        self.btn_svg.clicked.connect(self._export_svg)
        self.btn_pnml.clicked.connect(self._export_pnml)
        for b in (self.btn_png, self.btn_svg, self.btn_pnml):
            b.setIcon(make_icon("export", TEXT_PRIMARY, 15))
            row2a.addWidget(b)
        box2.body.addLayout(row2a)

        row2b = QHBoxLayout()
        row2b.setSpacing(8)
        self.btn_eval_csv = QPushButton("Ekspor Ringkasan Evaluasi (CSV)")
        self.btn_exp_json = QPushButton("Ekspor Konfigurasi && Hasil Eksperimen (JSON)")
        self.btn_eval_csv.setProperty("variant", "primary")
        self.btn_eval_csv.setIcon(make_icon("export", "#FFFFFF", 15))
        self.btn_exp_json.setIcon(make_icon("export", TEXT_PRIMARY, 15))
        self.btn_eval_csv.clicked.connect(self._export_eval_csv)
        self.btn_exp_json.clicked.connect(self._export_exp_json)
        row2b.addWidget(self.btn_eval_csv)
        row2b.addWidget(self.btn_exp_json)
        box2.body.addLayout(row2b)
        root.addWidget(box2)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        root.addWidget(self.message)
        root.addStretch(1)

        self.set_results({})
        self.set_experiment(None, None)

    def set_results(self, results: dict) -> None:
        self.results = dict(results)
        self.combo.clear()
        for key in sorted(self.results):
            self.combo.addItem(f"{key} - {fmt_int(self.results[key]['case_count'])} case", key)
        has = bool(self.results)
        self.summary_btn.setEnabled(has)
        self.cases_btn.setEnabled(has)
        self.info.setText(
            f"Analisis yang sudah dijalankan: {', '.join(sorted(self.results))}."
            if has else "Belum ada hasil analisis latihan. Jalankan analisis pada menu BPIC17 Exercises terlebih dahulu."
        )

    def set_experiment(
        self,
        discovery: Optional[DiscoveryResult],
        evaluation: Optional[EvaluationResult],
    ) -> None:
        self.discovery = discovery
        self.evaluation = evaluation
        has_model = discovery is not None
        for b in (self.btn_png, self.btn_svg, self.btn_pnml, self.btn_eval_csv, self.btn_exp_json):
            b.setEnabled(has_model)
        if not has_model:
            self.exp_info.setText(
                "Belum ada hasil Process Discovery aktif. Jalankan discovery pada menu Process Discovery & Evaluation."
            )
        else:
            eval_status = evaluation.overall_status if evaluation is not None else "Belum dievaluasi"
            self.exp_info.setText(
                f"Model aktif: <b>{discovery.algorithm_name}</b> pada <b>{discovery.dataset_name}</b> "
                f"(Run ID: <code>{discovery.run_id}</code> | Evaluasi: <b>{eval_status}</b>)."
            )

    def _ask_path(self, title: str, default: str, ext: str, filter_str: str) -> str:
        path, _ = QFileDialog.getSaveFileName(self, title, default, filter_str)
        if path and not path.lower().endswith(ext):
            path += ext
        return path

    def _export_summary(self) -> None:
        path = self._ask_path("Simpan ringkasan jawaban", "ringkasan_jawaban.csv", ".csv", "File CSV (*.csv)")
        if path:
            self._run(lambda: export_summary(self.results, path), path, "baris data")

    def _export_cases(self) -> None:
        key = self.combo.currentData()
        if key is None:
            return
        safe = re.sub(r"[^\w.-]+", "_", key)
        path = self._ask_path("Simpan daftar case", f"daftar_case_{safe}.csv", ".csv", "File CSV (*.csv)")
        if path:
            self._run(lambda: export_cases(self.results[key], path), path, "baris data")

    def _export_png(self) -> None:
        if not self.discovery:
            return
        path = self._ask_path("Simpan Petri Net PNG", f"petri_{self.discovery.algorithm_key}.png", ".png", "PNG (*.png)")
        if path:
            self._run(lambda: export_model_png(self.discovery, path), path, "file PNG")

    def _export_svg(self) -> None:
        if not self.discovery:
            return
        path = self._ask_path("Simpan Petri Net SVG", f"petri_{self.discovery.algorithm_key}.svg", ".svg", "SVG (*.svg)")
        if path:
            self._run(lambda: export_model_svg(self.discovery, path), path, "file SVG")

    def _export_pnml(self) -> None:
        if not self.discovery:
            return
        path = self._ask_path("Simpan Model PNML", f"petri_{self.discovery.algorithm_key}.pnml", ".pnml", "PNML (*.pnml)")
        if path:
            self._run(lambda: export_model_pnml(self.discovery, path), path, "file PNML")

    def _export_eval_csv(self) -> None:
        if not self.discovery:
            return
        path = self._ask_path("Simpan Ringkasan Evaluasi CSV", f"evaluasi_{self.discovery.algorithm_key}.csv", ".csv", "CSV (*.csv)")
        if path:
            self._run(lambda: export_evaluation_csv(self.discovery, self.evaluation, path), path, "baris data")

    def _export_exp_json(self) -> None:
        if not self.discovery:
            return
        path = self._ask_path("Simpan Eksperimen JSON", f"eksperimen_{self.discovery.algorithm_key}.json", ".json", "JSON (*.json)")
        if path:
            self._run(lambda: export_experiment_json(self.discovery, self.evaluation, path), path, "file JSON")

    def _run(self, action, path: str, unit: str) -> None:
        try:
            res = action()
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan", f"Ekspor gagal:\n{exc}")
            return
        detail = f" ({fmt_int(res)} {unit})" if isinstance(res, int) else ""
        self.message.setText(f"Tersimpan: {path}{detail}")
