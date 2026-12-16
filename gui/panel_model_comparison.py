"""Panel GUI Bagian C — Process Model Quality Comparison (Soundness, Fitness, Precision, Generalization, Simplicity)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.log_repository import DatasetRepository
from core.model_comparison import (
    ALGO_ORDER,
    build_evaluation_comparison_table,
    build_quality_interpretation,
)
from core.model_evaluation import EvaluationResult, evaluate_model
from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE, ALGORITHM_LABELS, DiscoveryResult
from gui.panel_base import AnalysisPanelBase
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import SearchableTable, SectionCard, StatusBadge, build_page_header
from gui.workers import run_task
from utils.uas_export import export_model_comparison_csv, export_uas_experiment_json


def _eval_one_task(disc: DiscoveryResult, generation_id: int) -> tuple[int, EvaluationResult]:
    ev = evaluate_model(disc)
    return generation_id, ev


def _eval_all_task(
    models: list[DiscoveryResult],
    generation_id: int,
    progress=None,
) -> tuple[int, list[EvaluationResult]]:
    say = progress or (lambda _m: None)
    out: list[EvaluationResult] = []
    for d in models:
        say(f"Mengevaluasi {d.algorithm_name}...")
        out.append(evaluate_model(d, progress=progress))
    return generation_id, out


class ModelComparisonPanel(AnalysisPanelBase):
    """Panel Bagian C UAS: Evaluasi 3 model pada BPIC2012_A.xes yang sama & tabel perbandingan."""

    busy_changed = Signal(bool)

    def __init__(self, repository: Optional[DatasetRepository] = None, parent=None):
        super().__init__(parent)
        self.repository = repository or DatasetRepository()
        self._generation_id = 0
        self._busy = False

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
                "C. Process Model Quality Comparison",
                "Evaluasi Soundness, Fitness, Precision, Generalization, dan Simplicity pada BPIC2012_A.xes untuk Alpha, Heuristics, dan Inductive Miner.",
            )
        )

        ctrl_card = SectionCard("Kontrol Evaluasi & Provenance")
        self.source_label = QLabel(
            "Input Evaluasi: Menunggu model discovery pada BPIC2012_A.xes (Bagian B)."
        )
        self.source_label.setWordWrap(True)
        ctrl_card.body.addWidget(self.source_label)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("<b>Model:</b>"))
        self.algo_combo = QComboBox()
        self.algo_combo.addItem("Alpha Miner", ALGORITHM_ALPHA)
        self.algo_combo.addItem("Heuristics Miner", ALGORITHM_HEURISTICS)
        self.algo_combo.addItem("Inductive Miner", ALGORITHM_INDUCTIVE)
        self.algo_combo.currentIndexChanged.connect(self.refresh)

        self.eval_one_btn = QPushButton("Evaluate Selected Model")
        self.eval_one_btn.setProperty("variant", "primary")
        self.eval_one_btn.setIcon(make_icon("check", "#FFFFFF", 14))
        self.eval_one_btn.clicked.connect(self._eval_selected)

        self.eval_all_btn = QPushButton("Evaluate All Three")
        self.eval_all_btn.setProperty("variant", "primary")
        self.eval_all_btn.setIcon(make_icon("check", "#FFFFFF", 14))
        self.eval_all_btn.clicked.connect(self._eval_all)

        self.export_csv_btn = QPushButton("Export Comparison CSV")
        self.export_csv_btn.setIcon(make_icon("export", TEXT_PRIMARY, 14))
        self.export_csv_btn.clicked.connect(self._export_csv)

        self.export_json_btn = QPushButton("Export UAS Metadata JSON")
        self.export_json_btn.setIcon(make_icon("export", TEXT_PRIMARY, 14))
        self.export_json_btn.clicked.connect(self._export_json)

        self.status_badge = StatusBadge("Menunggu Model", "neutral")

        row.addWidget(self.algo_combo)
        row.addWidget(self.eval_one_btn)
        row.addWidget(self.eval_all_btn)
        row.addWidget(self.export_csv_btn)
        row.addWidget(self.export_json_btn)
        row.addStretch(1)
        row.addWidget(self.status_badge)
        ctrl_card.body.addLayout(row)
        root.addWidget(ctrl_card)

        tabs = QTabWidget()

        cmp_wrap = QWidget()
        cw_l = QVBoxLayout(cmp_wrap)
        self.comparison_table = SearchableTable("Filter parameter...")
        cw_l.addWidget(self.comparison_table, 1)

        diag_wrap = QWidget()
        dw_l = QVBoxLayout(diag_wrap)
        self.diag_text = QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        dw_l.addWidget(self.diag_text, 1)

        interp_wrap = QWidget()
        iw_l = QVBoxLayout(interp_wrap)
        self.interp_text = QPlainTextEdit()
        self.interp_text.setReadOnly(True)
        iw_l.addWidget(self.interp_text, 1)

        tabs.addTab(cmp_wrap, "Tabel Perbandingan Evaluasi")
        tabs.addTab(diag_wrap, "Diagnostik & Durasi Evaluasi")
        tabs.addTab(interp_wrap, "Interpretasi Kualitas & Trade-off")
        tabs.setMinimumHeight(460)
        root.addWidget(tabs, 1)

        self.refresh()

    def set_log(self, log, generation_id: int = 0) -> None:
        self._generation_id = generation_id or (self._generation_id + 1)
        super().set_log(log)
        self.refresh()

    def reset(self) -> None:
        self.comparison_table.clear()
        self.diag_text.clear()
        self.interp_text.clear()
        self.status_badge.set_status("Menunggu Model", "neutral")

    def _active_models_and_evals(self) -> tuple[dict[str, DiscoveryResult], dict[str, EvaluationResult]]:
        models: dict[str, DiscoveryResult] = {}
        evals: dict[str, EvaluationResult] = {}
        a_log = self.repository.a_only_log
        for algo in ALGO_ORDER:
            # Cari model terbaru untuk algoritma ini yang cocok dengan a_only_log jika ada
            matched_disc = None
            for (k_algo, _fp), disc in self.repository.discovery_models.items():
                if k_algo != algo:
                    continue
                if a_log is None or disc.prepared_log.source is a_log or disc.dataset_name == a_log.file_name:
                    matched_disc = disc
            if matched_disc is not None:
                models[algo] = matched_disc
                ev = self.repository.get_evaluation(algo, matched_disc.log_fingerprint)
                if ev is not None:
                    evals[algo] = ev
        return models, evals

    def refresh(self, *_args) -> None:
        models, evals = self._active_models_and_evals()
        if not models:
            self.source_label.setText(
                "Input Evaluasi: Belum ada model discovery pada BPIC2012_A.xes. Jalankan discovery di menu B terlebih dahulu."
            )
            self.status_badge.set_status("Menunggu Model", "neutral")
        else:
            sample = next(iter(models.values()))
            self.source_label.setText(
                f"<b>Input Evaluasi:</b> {sample.dataset_name} (FP: <code>{sample.log_fingerprint[:12]}...</code>) | "
                f"Model tersedia: {', '.join(d.algorithm_name for d in models.values())}"
            )
            self.status_badge.set_status(
                f"Evaluasi: {len(evals)}/{len(models)} model",
                "success" if len(evals) == len(models) else "info",
            )

        self.comparison_table.set_dataframe(build_evaluation_comparison_table(evals))
        self.interp_text.setPlainText(build_quality_interpretation(evals))

        algo = self.algo_combo.currentData()
        ev = evals.get(algo)
        if ev is None:
            self.diag_text.setPlainText(f"Belum ada diagnostik evaluasi untuk {ALGORITHM_LABELS.get(algo, algo)}.")
        else:
            lines = [
                f"Algoritma: {ev.algorithm_name} | Run ID: {ev.run_id} | Status: {ev.overall_status}",
                f"Dataset: {ev.dataset_name} | Fingerprint: {ev.log_fingerprint} | PM4Py: {ev.pm4py_version}",
                f"- Soundness: {ev.soundness.status} ({ev.soundness.duration_s:.3f}s) | Return: {ev.soundness.raw_return_type}",
            ]
            if ev.soundness.error_message:
                lines.append(f"  Alasan N/A: {ev.soundness.error_message}")
            if ev.soundness.diagnostic_messages:
                lines.append(f"  Diagnostik: {'; '.join(ev.soundness.diagnostic_messages)}")
            for m in (ev.fitness, ev.precision, ev.generalization, ev.simplicity):
                val_s = f"{m.value:.6f}" if m.value is not None else "N/A"
                lines.append(f"- {m.name}: {val_s} [{m.status}] ({m.duration_s:.3f}s) | {m.pm4py_function}")
                if m.error_message:
                    lines.append(f"  Alasan N/A: {m.error_message}")
            self.diag_text.setPlainText("\n".join(lines))

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.busy_changed.emit(busy)
        for b in (self.eval_one_btn, self.eval_all_btn):
            b.setEnabled(not busy)
        if busy:
            self.status_badge.set_status(text or "Evaluating...", "info")

    def _eval_selected(self) -> None:
        if self._busy:
            return
        models, _ = self._active_models_and_evals()
        algo = self.algo_combo.currentData()
        disc = models.get(algo)
        if disc is None:
            QMessageBox.warning(self, "Model Belum Ada", f"Jalankan discovery {ALGORITHM_LABELS[algo]} di menu B terlebih dahulu.")
            return
        self._set_busy(True, f"Evaluating {disc.algorithm_name}...")
        run_task(_eval_one_task, disc, self._generation_id, on_success=self._on_one_done, on_error=self._on_error)

    def _eval_all(self) -> None:
        if self._busy:
            return
        models, _ = self._active_models_and_evals()
        if not models:
            QMessageBox.warning(self, "Belum Ada Model", "Jalankan discovery di menu B terlebih dahulu.")
            return
        ordered_models = [models[k] for k in ALGO_ORDER if k in models]
        self._set_busy(True, "Evaluating All Three...")
        run_task(
            _eval_all_task,
            ordered_models,
            self._generation_id,
            with_progress=True,
            on_success=self._on_all_done,
            on_error=self._on_error,
            on_status=self.status_message.emit,
        )

    def _on_one_done(self, payload: tuple[int, EvaluationResult]) -> None:
        gen, ev = payload
        self._set_busy(False)
        if gen != self._generation_id:
            return
        self.repository.set_evaluation(ev)
        self.refresh()

    def _on_all_done(self, payload: tuple[int, list[EvaluationResult]]) -> None:
        gen, evs = payload
        self._set_busy(False)
        if gen != self._generation_id:
            return
        for ev in evs:
            self.repository.set_evaluation(ev)
        self.refresh()

    def _on_error(self, msg: str) -> None:
        self._set_busy(False)
        self.status_badge.set_status("Evaluasi Gagal", "error")
        QMessageBox.critical(self, "Evaluasi Gagal", msg)

    def _export_csv(self) -> None:
        _, evals = self._active_models_and_evals()
        if not evals:
            QMessageBox.information(self, "Belum Ada Evaluasi", "Jalankan evaluasi terlebih dahulu.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Tabel Perbandingan Evaluasi (CSV)", "results/uas_bpic2012/evaluation_comparison.csv", "CSV (*.csv)"
        )
        if path:
            export_model_comparison_csv(evals, path)
            QMessageBox.information(self, "Ekspor Berhasil", f"Tabel evaluasi disimpan ke:\n{path}")

    def _export_json(self) -> None:
        models, evals = self._active_models_and_evals()
        orig = self.repository.original_log
        a_only = self.repository.a_only_log
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Metadata Eksperimen UAS (JSON)", "results/uas_bpic2012/uas_experiment_metadata.json", "JSON (*.json)"
        )
        if path:
            export_uas_experiment_json(
                original_name=orig.file_name if orig else "",
                original_fingerprint=orig.fingerprint if orig else "",
                a_only_name=a_only.file_name if a_only else "",
                a_only_fingerprint=a_only.fingerprint if a_only else "",
                filter_results=self.repository.filter_results,
                models=models,
                evaluations=evals,
                path=path,
            )
            QMessageBox.information(self, "Ekspor Berhasil", f"Metadata UAS disimpan ke:\n{path}")
