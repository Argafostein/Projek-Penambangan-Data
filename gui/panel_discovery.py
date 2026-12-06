"""F09–F12 (sisi GUI) - Panel Process Discovery, Visualisasi Petri Net, Soundness & Evaluasi Kualitas."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.model_evaluation import EvaluationResult, evaluate_model
from core.petri_visualizer import RenderedPetriNet, render_petri_net
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_INDUCTIVE,
    DiscoveryResult,
    discover_petri_net,
)
from gui.panel_base import AnalysisPanelBase
from gui.petri_net_viewer import PetriNetViewer
from gui.widgets import MetricCard, fmt_int
from gui.workers import run_task
from utils.experiment_export import (
    export_evaluation_csv,
    export_experiment_json,
    export_model_png,
    export_model_pnml,
    export_model_svg,
)

STATE_NO_LOG = "No Log"
STATE_LOG_READY = "Log Ready"
STATE_DISCOVERING = "Discovering"
STATE_DISCOVERY_COMPLETED = "Discovery Completed"
STATE_EVALUATING = "Evaluating"
STATE_EVALUATION_COMPLETED = "Evaluation Completed"
STATE_PARTIAL_FAILURE = "Partial Failure"
STATE_FAILED = "Failed"


def _discovery_task(log, algorithm_key: str, generation_id: int):
    discovery = discover_petri_net(log, algorithm_key, log_generation_id=generation_id)
    rendered = render_petri_net(
        discovery.net,
        discovery.initial_marking,
        discovery.final_marking,
        include_png=False,
    )
    return generation_id, discovery, rendered


def _evaluation_task(discovery: DiscoveryResult, progress=None):
    evaluation = evaluate_model(discovery, progress=progress)
    return discovery.log_generation_id, discovery.run_id, evaluation


class DiscoveryPanel(AnalysisPanelBase):
    """Panel terintegrasi untuk Process Discovery (F09), Petri Net Viewer (F10),
    Soundness (F11), serta Empat Dimensi Kualitas Model (F12).
    """

    experiment_updated = Signal(object, object)  # (DiscoveryResult | None, EvaluationResult | None)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._log_generation_id = 0
        self._busy = False
        self._state = STATE_NO_LOG
        self.discovery: Optional[DiscoveryResult] = None
        self.rendered: Optional[RenderedPetriNet] = None
        self.evaluation: Optional[EvaluationResult] = None

        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.addWidget(QLabel("<h2>Process Discovery &amp; Model Evaluation</h2>"))

        # Informasi Log Aktif & Konfigurasi
        info_frame = QFrame()
        info_frame.setObjectName("discoveryInfo")
        info_frame.setStyleSheet("#discoveryInfo{border:1px solid palette(mid);border-radius:6px;}")
        info_layout = QVBoxLayout(info_frame)
        info_layout.setContentsMargins(10, 8, 10, 8)
        self.log_info_label = QLabel("Log aktif: Belum ada log dimuat.")
        self.log_info_label.setWordWrap(True)
        self.config_label = QLabel(
            "Konfigurasi: Alpha Miner (default) | Inductive Miner (noise_threshold=0.0) | "
            "Preprocessing deterministik tanpa filtering tersembunyi."
        )
        self.config_label.setWordWrap(True)
        info_layout.addWidget(self.log_info_label)
        info_layout.addWidget(self.config_label)
        root.addWidget(info_frame)

        # Kontrol Algoritma & Aksi
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Algoritma:"))
        self.algo_combo = QComboBox()
        self.algo_combo.addItem("Alpha Miner (default)", ALGORITHM_ALPHA)
        self.algo_combo.addItem("Inductive Miner (noise_threshold=0.0)", ALGORITHM_INDUCTIVE)
        self.algo_combo.currentIndexChanged.connect(self._on_algorithm_changed)
        controls.addWidget(self.algo_combo)

        self.run_discovery_btn = QPushButton("Run Discovery")
        self.eval_btn = QPushButton("Check Soundness & Evaluate Model")
        self.reset_btn = QPushButton("Reset Model")
        self.run_discovery_btn.clicked.connect(self.run_discovery)
        self.eval_btn.clicked.connect(self.run_evaluation)
        self.reset_btn.clicked.connect(self.reset)

        controls.addWidget(self.run_discovery_btn)
        controls.addWidget(self.eval_btn)
        controls.addWidget(self.reset_btn)
        controls.addStretch(1)
        root.addLayout(controls)

        # Bar Status & Export Cepat
        status_bar = QHBoxLayout()
        self.state_label = QLabel(f"Status: {STATE_NO_LOG}")
        self.time_label = QLabel("Discovery time: -")
        self.export_csv_btn = QPushButton("Export Evaluation CSV...")
        self.export_json_btn = QPushButton("Export Experiment JSON...")
        self.export_pnml_btn = QPushButton("Export PNML...")
        self.export_csv_btn.clicked.connect(self._export_csv)
        self.export_json_btn.clicked.connect(self._export_json)
        self.export_pnml_btn.clicked.connect(self._export_pnml)

        status_bar.addWidget(self.state_label, 1)
        status_bar.addWidget(self.time_label)
        status_bar.addWidget(self.export_csv_btn)
        status_bar.addWidget(self.export_json_btn)
        status_bar.addWidget(self.export_pnml_btn)
        root.addLayout(status_bar)

        # Kartu Ringkasan Utama (selalu terlihat)
        cards = QHBoxLayout()
        self.card_soundness = MetricCard("Soundness")
        self.card_fitness = MetricCard("Fitness (log_fitness)")
        self.card_precision = MetricCard("Precision")
        self.card_generalization = MetricCard("Generalization")
        self.card_simplicity = MetricCard("Simplicity")
        for c in (
            self.card_soundness,
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            cards.addWidget(c)
        root.addLayout(cards)

        # Tab Konten Utama: Petri Net Viewer & Evaluasi/Diagnostik
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_viewer_tab(), "Petri Net & Struktur Model")
        self.tabs.addTab(self._build_evaluation_tab(), "Diagnostik & Interpretasi Evaluasi")
        root.addWidget(self.tabs, 1)

        self._sync_ui_state()

    def _build_viewer_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        struct_row = QHBoxLayout()
        self.card_places = MetricCard("Places")
        self.card_transitions = MetricCard("Transitions (Total)")
        self.card_visible = MetricCard("Visible Transitions")
        self.card_silent = MetricCard("Silent Transitions (τ)")
        self.card_arcs = MetricCard("Arcs")
        for c in (
            self.card_places,
            self.card_transitions,
            self.card_visible,
            self.card_silent,
            self.card_arcs,
        ):
            struct_row.addWidget(c)
        layout.addLayout(struct_row)

        self.marking_label = QLabel("Initial marking: - | Final marking: -")
        self.marking_label.setWordWrap(True)
        layout.addWidget(self.marking_label)

        self.viewer = PetriNetViewer()
        self.viewer.export_png_requested.connect(self._export_png)
        self.viewer.export_svg_requested.connect(self._export_svg)
        layout.addWidget(self.viewer, 1)
        return tab

    def _build_evaluation_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(QLabel("<b>Detail Metrik, Diagnostik PM4Py &amp; Status Evaluasi:</b>"))
        self.diag_text = QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        self.diag_text.setMinimumHeight(130)
        layout.addWidget(self.diag_text, 1)

        layout.addWidget(QLabel("<b>Interpretasi Aktual Model (Correctness &amp; Trade-off Kualitas):</b>"))
        self.interp_text = QPlainTextEdit()
        self.interp_text.setReadOnly(True)
        self.interp_text.setMinimumHeight(130)
        layout.addWidget(self.interp_text, 1)
        return tab

    def is_busy(self) -> bool:
        return self._busy

    def current_state(self) -> str:
        return self._state

    def set_log(self, log, generation_id: Optional[int] = None) -> None:
        self._log_generation_id = (
            generation_id if generation_id is not None else self._log_generation_id + 1
        )
        self.log = log
        self._busy = False
        self._clear_model_and_eval()
        if log is None:
            self._state = STATE_NO_LOG
            self.log_info_label.setText("Log aktif: Belum ada log dimuat.")
        else:
            self._state = STATE_LOG_READY
            fp_short = log.fingerprint[:12]
            self.log_info_label.setText(
                f"Log aktif: <b>{log.file_name}</b> | Cases: <b>{fmt_int(log.n_cases)}</b> | "
                f"Events: <b>{fmt_int(log.n_events)}</b> | Activities: <b>{fmt_int(log.n_activities)}</b> | "
                f"Fingerprint: <code>{fp_short}</code> | Gen ID: {self._log_generation_id}"
            )
            self.log_info_label.setToolTip(f"SHA-256 Log Fingerprint: {log.fingerprint}")
        self._sync_ui_state()

    def reset(self) -> None:
        """Reset model discovery dan evaluasi saat ini tanpa menghapus log aktif."""
        if self._busy:
            return
        self._clear_model_and_eval()
        self._state = STATE_LOG_READY if self.log is not None else STATE_NO_LOG
        self._sync_ui_state()
        self.status_message.emit("Model discovery dan evaluasi direset.")

    def _clear_model_and_eval(self) -> None:
        self.discovery = None
        self.rendered = None
        self.evaluation = None
        self.time_label.setText("Discovery time: -")
        self.marking_label.setText("Initial marking: - | Final marking: -")
        for c in (
            self.card_places,
            self.card_transitions,
            self.card_visible,
            self.card_silent,
            self.card_arcs,
            self.card_soundness,
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            c.set_value("-")
        self.viewer.clear_view(
            "Belum ada model Petri net. Pilih algoritma lalu klik 'Run Discovery'."
        )
        self.diag_text.setPlainText(
            "Jalankan 'Run Discovery' lalu 'Check Soundness & Evaluate Model' untuk melihat diagnostik."
        )
        self.interp_text.setPlainText("Belum ada evaluasi model.")
        self.experiment_updated.emit(None, None)

    def _on_algorithm_changed(self) -> None:
        if self._busy:
            return
        # Invalidasi model lama saat algoritma diganti agar hasil Alpha & Inductive tidak pernah tertukar.
        if self.discovery is not None or self.evaluation is not None:
            self._clear_model_and_eval()
            self._state = STATE_LOG_READY if self.log is not None else STATE_NO_LOG
            self._sync_ui_state()
            self.status_message.emit("Algoritma diubah; model sebelumnya dibersihkan.")

    def _sync_ui_state(self) -> None:
        has_log = self.log is not None
        has_model = self.discovery is not None and self.discovery.log_generation_id == self._log_generation_id
        can_run = has_log and not self._busy
        self.algo_combo.setEnabled(not self._busy)
        self.run_discovery_btn.setEnabled(can_run)
        self.eval_btn.setEnabled(has_model and not self._busy)
        self.reset_btn.setEnabled((has_model or self._state == STATE_FAILED) and not self._busy)
        self.export_csv_btn.setEnabled(has_model and not self._busy)
        self.export_json_btn.setEnabled(has_model and not self._busy)
        self.export_pnml_btn.setEnabled(has_model and not self._busy)
        self.state_label.setText(f"Status: <b>{self._state}</b>")

        algo_key = self.algo_combo.currentData()
        if algo_key == ALGORITHM_ALPHA:
            param_text = "Alpha Miner: pengaturan default PM4Py"
        else:
            param_text = "Inductive Miner: noise_threshold = 0.0 (baseline)"
        self.config_label.setText(
            f"Konfigurasi aktif: <b>{param_text}</b> | "
            "Evaluasi PM4Py parameter default | Preprocessing deterministik (full log)."
        )

    def run_discovery(self) -> None:
        if self._busy:
            return
        if self.log is None:
            QMessageBox.information(self, "Belum ada data", "Impor file XES terlebih dahulu.")
            return

        algo_key = self.algo_combo.currentData()
        gen_id = self._log_generation_id
        self._busy = True
        self._clear_model_and_eval()
        self._state = STATE_DISCOVERING
        self._sync_ui_state()
        self.viewer.clear_view("Menjalankan Process Discovery dengan PM4Py...")
        self.status_message.emit(f"Menjalankan Process Discovery ({self.algo_combo.currentText()})...")

        run_task(
            _discovery_task,
            self.log,
            algo_key,
            gen_id,
            on_success=self._on_discovery_done,
            on_error=self._on_discovery_error,
        )

    def _on_discovery_error(self, message: str) -> None:
        self._busy = False
        self._clear_model_and_eval()
        self._state = STATE_FAILED
        self._sync_ui_state()
        self.viewer.show_error(message)
        self.status_message.emit("Process Discovery gagal.")
        QMessageBox.critical(self, "Discovery Gagal", message)

    def _on_discovery_done(self, payload) -> None:
        gen_id, discovery, rendered = payload
        self._busy = False
        # Validasi provenance: abaikan hasil worker usang bila dataset sudah berganti.
        if gen_id != self._log_generation_id or self.log is None:
            return

        self.discovery = discovery
        self.rendered = rendered
        self.evaluation = None
        self._state = STATE_DISCOVERY_COMPLETED

        s = discovery.summary
        self.time_label.setText(f"Discovery time: {discovery.discovery_time_s:.4f} s")
        self.card_places.set_value(fmt_int(s.n_places))
        self.card_transitions.set_value(fmt_int(s.n_transitions))
        self.card_visible.set_value(fmt_int(s.n_visible_transitions))
        self.card_silent.set_value(fmt_int(s.n_silent_transitions))
        self.card_arcs.set_value(fmt_int(s.n_arcs))
        self.marking_label.setText(
            f"<b>Initial Marking:</b> {s.initial_marking_text} &nbsp;|&nbsp; "
            f"<b>Final Marking:</b> {s.final_marking_text} &nbsp;|&nbsp; "
            f"<b>Run ID:</b> {discovery.run_id}"
        )

        if rendered.success:
            self.viewer.load_svg_bytes(rendered.svg_bytes, rendered.png_bytes)
        else:
            # Kegagalan rendering tidak boleh menghilangkan hasil discovery yang valid.
            self.viewer.show_error(rendered.error_message)

        self.diag_text.setPlainText(
            f"Discovery selesai.\n"
            f"- Algoritma: {discovery.algorithm_name} ({discovery.parameters})\n"
            f"- Dataset: {discovery.dataset_name} ({discovery.scope_label})\n"
            f"- Log Fingerprint: {discovery.log_fingerprint}\n"
            f"- Cases: {discovery.n_cases}, Events: {discovery.n_events}, Activities: {discovery.n_activities}\n"
            f"- PM4Py: {discovery.pm4py_version}\n"
            f"- Waktu discovery: {discovery.discovery_time_s:.6f} detik\n\n"
            "Klik 'Check Soundness & Evaluate Model' untuk mengevaluasi soundness dan 4 dimensi kualitas."
        )
        self.interp_text.setPlainText("Model ditemukan. Jalankan evaluasi untuk menghasilkan interpretasi.")
        self._sync_ui_state()
        self.experiment_updated.emit(self.discovery, None)
        self.status_message.emit(
            f"Discovery {discovery.algorithm_name} selesai dalam {discovery.discovery_time_s:.4f}s."
        )

    def run_evaluation(self) -> None:
        if self._busy:
            return
        if self.discovery is None or self.discovery.log_generation_id != self._log_generation_id:
            QMessageBox.information(
                self,
                "Model belum tersedia",
                "Jalankan 'Run Discovery' pada log aktif terlebih dahulu.",
            )
            return

        self._busy = True
        self._state = STATE_EVALUATING
        self.evaluation = None
        for c in (
            self.card_soundness,
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            c.set_value("...")
        self._sync_ui_state()
        self.status_message.emit(f"Mengevaluasi model {self.discovery.algorithm_name}...")

        run_task(
            _evaluation_task,
            self.discovery,
            with_progress=True,
            on_success=self._on_evaluation_done,
            on_error=self._on_evaluation_error,
            on_status=self.status_message.emit,
        )

    def _on_evaluation_error(self, message: str) -> None:
        self._busy = False
        self.evaluation = None
        self._state = STATE_FAILED
        for c in (
            self.card_soundness,
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            c.set_value("N/A")
        self.diag_text.setPlainText(f"Evaluasi gagal: {message}")
        self._sync_ui_state()
        self.status_message.emit("Evaluasi model gagal.")
        QMessageBox.critical(self, "Evaluasi Gagal", message)

    def _on_evaluation_done(self, payload) -> None:
        gen_id, run_id, evaluation = payload
        self._busy = False
        if (
            gen_id != self._log_generation_id
            or self.discovery is None
            or self.discovery.run_id != run_id
        ):
            return

        self.evaluation = evaluation
        self._state = evaluation.overall_status

        self.card_soundness.set_value(evaluation.soundness.status)
        self.card_fitness.set_value(
            "N/A" if evaluation.fitness.value is None else f"{evaluation.fitness.value:.4f}"
        )
        self.card_precision.set_value(
            "N/A" if evaluation.precision.value is None else f"{evaluation.precision.value:.4f}"
        )
        self.card_generalization.set_value(
            "N/A" if evaluation.generalization.value is None else f"{evaluation.generalization.value:.4f}"
        )
        self.card_simplicity.set_value(
            "N/A" if evaluation.simplicity.value is None else f"{evaluation.simplicity.value:.4f}"
        )

        # Rincian Diagnostik
        lines = [
            f"Run ID: {evaluation.run_id} | Algoritma: {evaluation.algorithm_name} | PM4Py: {evaluation.pm4py_version}",
            f"Status Evaluasi: {evaluation.overall_status}",
            "",
            f"[Soundness] Status: {evaluation.soundness.status} (return_type={evaluation.soundness.raw_return_type}, {evaluation.soundness.duration_s:.3f}s)",
        ]
        if evaluation.soundness.error_message:
            lines.append(f"  Alasan N/A: {evaluation.soundness.error_message}")
        if evaluation.soundness.diagnostic_messages:
            lines.append("  Diagnostik Woflan:")
            for msg in evaluation.soundness.diagnostic_messages:
                lines.append(f"    - {msg}")

        for m in (
            evaluation.fitness,
            evaluation.precision,
            evaluation.generalization,
            evaluation.simplicity,
        ):
            val_str = "N/A" if m.value is None else f"{m.value:.6f}"
            lines.append(f"\n[{m.name}] {val_str} (status={m.status}, {m.duration_s:.3f}s)")
            lines.append(f"  Fungsi: {m.pm4py_function} | Parameter: {m.parameters}")
            lines.append(f"  Definisi: {m.definition}")
            if m.error_message:
                lines.append(f"  Alasan N/A: {m.error_message}")
            if m.diagnostics:
                diag_str = ", ".join(
                    f"{k}={v:.6f}" if isinstance(v, float) else f"{k}={v}"
                    for k, v in m.diagnostics.items()
                )
                lines.append(f"  Diagnostik tambahan: {diag_str}")

        self.diag_text.setPlainText("\n".join(lines))
        self.interp_text.setPlainText(evaluation.interpretation)

        self._sync_ui_state()
        self.experiment_updated.emit(self.discovery, self.evaluation)
        self.status_message.emit(
            f"Evaluasi {evaluation.algorithm_name} selesai ({evaluation.overall_status})."
        )

    # ---- Export Helpers ----
    def _ensure_model(self) -> bool:
        if self.discovery is None or self.discovery.log_generation_id != self._log_generation_id:
            QMessageBox.information(self, "Belum ada model", "Jalankan discovery terlebih dahulu.")
            return False
        return True

    def _export_png(self) -> None:
        if not self._ensure_model():
            return
        default = f"petri_{self.discovery.algorithm_key}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Petri Net (PNG)", default, "PNG Image (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        try:
            export_model_png(self.discovery, path)
            self.status_message.emit(f"Gambar PNG tersimpan: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Ekspor PNG", str(exc))

    def _export_svg(self) -> None:
        if not self._ensure_model():
            return
        default = f"petri_{self.discovery.algorithm_key}.svg"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Petri Net (SVG)", default, "SVG Image (*.svg)")
        if not path:
            return
        if not path.lower().endswith(".svg"):
            path += ".svg"
        try:
            export_model_svg(self.discovery, path)
            self.status_message.emit(f"Gambar SVG tersimpan: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Ekspor SVG", str(exc))

    def _export_pnml(self) -> None:
        if not self._ensure_model():
            return
        default = f"petri_{self.discovery.algorithm_key}.pnml"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Model Petri Net (PNML)", default, "PNML (*.pnml)")
        if not path:
            return
        if not path.lower().endswith(".pnml"):
            path += ".pnml"
        try:
            export_model_pnml(self.discovery, path)
            self.status_message.emit(f"Model PNML tersimpan: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Ekspor PNML", str(exc))

    def _export_csv(self) -> None:
        if not self._ensure_model():
            return
        default = f"evaluasi_{self.discovery.algorithm_key}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Ringkasan Evaluasi (CSV)", default, "CSV (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            n = export_evaluation_csv(self.discovery, self.evaluation, path)
            self.status_message.emit(f"Evaluasi CSV tersimpan: {path} ({n} baris)")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Ekspor CSV", str(exc))

    def _export_json(self) -> None:
        if not self._ensure_model():
            return
        default = f"eksperimen_{self.discovery.algorithm_key}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Konfigurasi & Hasil Eksperimen (JSON)", default, "JSON (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            export_experiment_json(self.discovery, self.evaluation, path)
            self.status_message.emit(f"Eksperimen JSON tersimpan: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Ekspor JSON", str(exc))
