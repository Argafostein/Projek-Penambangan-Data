"""F09–F12 (sisi GUI) - Halaman utama Process Discovery, Visualisasi Petri Net, Soundness & Evaluasi Kualitas."""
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

from core.model_evaluation import DIMENSION_DEFINITIONS, EvaluationResult, evaluate_model
from core.petri_visualizer import RenderedPetriNet, render_petri_net
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_HEURISTICS,
    ALGORITHM_INDUCTIVE,
    DiscoveryResult,
    discover_petri_net,
)
from gui.panel_base import AnalysisPanelBase
from gui.petri_net_viewer import PetriNetViewer
from gui.theme import TEXT_PRIMARY, make_icon
from gui.widgets import (
    MetricCard,
    QualityMetricCard,
    SectionCard,
    StatusBadge,
    build_page_header,
    fmt_int,
)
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


def _discovery_task(log, algorithm_key: str, generation_id: int, progress=None):
    say = progress or (lambda _msg: None)
    say("Running discovery...")
    discovery = discover_petri_net(log, algorithm_key, log_generation_id=generation_id)
    say("Rendering Petri net...")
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
    """Panel utama Tahap 2 dengan urutan hierarkis A–K sesuai design system."""

    experiment_updated = Signal(object, object)  # (DiscoveryResult | None, EvaluationResult | None)
    busy_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._log_generation_id = 0
        self._busy = False
        self._state = STATE_NO_LOG
        self.discovery: Optional[DiscoveryResult] = None
        self.rendered: Optional[RenderedPetriNet] = None
        self.evaluation: Optional[EvaluationResult] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        outer.addWidget(self.scroll)

        container = QWidget()
        self.scroll.setWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(20, 16, 20, 20)
        root.setSpacing(12)

        # ---- A. Page Header ----
        root.addWidget(
            build_page_header(
                "Process Discovery & Model Evaluation",
                "Temukan model Petri net dengan Alpha Miner atau Inductive Miner, lalu verifikasi soundness dan empat dimensi kualitas model via PM4Py.",
            )
        )

        # ---- B. Active Dataset Summary + C. Algorithm Config + D. Action Controls + E. Status ----
        top_card = SectionCard("Konfigurasi Eksperimen & Eksekusi")
        self.log_info_label = QLabel("Log aktif: Belum ada event log dimuat. Impor file XES/XES.GZ terlebih dahulu.")
        self.log_info_label.setWordWrap(True)
        top_card.body.addWidget(self.log_info_label)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        algo_lbl = QLabel("Algoritma:")
        algo_lbl.setObjectName("sectionHeading")
        self.algo_combo = QComboBox()
        self.algo_combo.setMinimumWidth(280)
        self.algo_combo.addItem("Alpha Miner (default)", ALGORITHM_ALPHA)
        self.algo_combo.addItem("Heuristics Miner (default)", ALGORITHM_HEURISTICS)
        self.algo_combo.addItem("Inductive Miner (noise_threshold=0.0)", ALGORITHM_INDUCTIVE)
        self.algo_combo.currentIndexChanged.connect(self._on_algorithm_changed)

        self.run_discovery_btn = QPushButton("Run Discovery")
        self.run_discovery_btn.setProperty("variant", "primary")
        self.run_discovery_btn.setIcon(make_icon("play", "#FFFFFF", 14))
        self.run_discovery_btn.setToolTip("Jalankan discovery Petri net pada log aktif menggunakan PM4Py")

        self.eval_btn = QPushButton("Check Soundness && Evaluate Model")
        self.eval_btn.setProperty("variant", "primary")
        self.eval_btn.setIcon(make_icon("check", "#FFFFFF", 15))
        self.eval_btn.setToolTip("Periksa soundness (Woflan) dan hitung fitness, precision, generalization, simplicity")

        self.reset_btn = QPushButton("Reset Model")
        self.reset_btn.setIcon(make_icon("reset", TEXT_PRIMARY, 14))
        self.reset_btn.setToolTip("Bersihkan model discovery dan evaluasi saat ini tanpa menghapus log aktif")

        self.run_discovery_btn.clicked.connect(self.run_discovery)
        self.eval_btn.clicked.connect(self.run_evaluation)
        self.reset_btn.clicked.connect(self.reset)

        controls.addWidget(algo_lbl)
        controls.addWidget(self.algo_combo)
        controls.addWidget(self.run_discovery_btn)
        controls.addWidget(self.eval_btn)
        controls.addWidget(self.reset_btn)
        controls.addStretch(1)
        top_card.body.addLayout(controls)

        status_row = QHBoxLayout()
        status_row.setSpacing(10)
        self.state_badge = StatusBadge(STATE_NO_LOG, "neutral")
        self.state_label = QLabel(f"Status: {STATE_NO_LOG}")
        self.config_label = QLabel("")
        self.config_label.setObjectName("mutedText")
        self.config_label.setWordWrap(True)
        self.time_label = QLabel("Discovery time: -")
        self.time_label.setObjectName("headerPill")

        status_row.addWidget(self.state_badge)
        status_row.addWidget(self.state_label)
        status_row.addWidget(self.config_label, 1)
        status_row.addWidget(self.time_label)
        top_card.body.addLayout(status_row)
        root.addWidget(top_card)

        # ---- F. Interactive Petri Net Viewer + G. Structure & Markings ----
        viewer_card = SectionCard("Visualisasi Petri Net & Struktur Model")
        struct_row = QHBoxLayout()
        struct_row.setSpacing(8)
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
        viewer_card.body.addLayout(struct_row)

        self.marking_label = QLabel("Initial marking: -  |  Final marking: -")
        self.marking_label.setObjectName("mutedText")
        self.marking_label.setWordWrap(True)
        viewer_card.body.addWidget(self.marking_label)

        self.viewer = PetriNetViewer()
        self.viewer.export_png_requested.connect(self._export_png)
        self.viewer.export_svg_requested.connect(self._export_svg)
        viewer_card.body.addWidget(self.viewer)
        root.addWidget(viewer_card)

        # ---- H. Soundness Status + I. Four Model Quality Cards ----
        eval_card = SectionCard("Correctness (Soundness) & Empat Dimensi Kualitas Model")

        # Soundness banner/card
        sound_row = QHBoxLayout()
        sound_row.setSpacing(10)
        self.card_soundness = MetricCard("Correctness · Soundness (pm4py.check_soundness)")
        self.card_soundness.setMinimumWidth(260)
        self.soundness_badge = StatusBadge("Not Evaluated", "neutral")
        self.soundness_detail_label = QLabel(
            "Menunggu evaluasi. Klik 'Check Soundness & Evaluate Model' setelah model discovery tersedia."
        )
        self.soundness_detail_label.setWordWrap(True)
        self.soundness_detail_label.setObjectName("mutedText")

        sound_info_col = QVBoxLayout()
        sound_info_col.setSpacing(4)
        badge_line = QHBoxLayout()
        badge_line.addWidget(QLabel("<b>Status Formal Workflow Net:</b>"))
        badge_line.addWidget(self.soundness_badge)
        badge_line.addStretch(1)
        sound_info_col.addLayout(badge_line)
        sound_info_col.addWidget(self.soundness_detail_label)

        sound_row.addWidget(self.card_soundness, 1)
        sound_row.addLayout(sound_info_col, 2)
        eval_card.body.addLayout(sound_row)

        # 4 Kartu Kualitas Model
        q_cards = QHBoxLayout()
        q_cards.setSpacing(10)
        self.card_fitness = QualityMetricCard("Fitness (log_fitness)", DIMENSION_DEFINITIONS["Fitness"])
        self.card_precision = QualityMetricCard("Precision", DIMENSION_DEFINITIONS["Precision"])
        self.card_generalization = QualityMetricCard("Generalization", DIMENSION_DEFINITIONS["Generalization"])
        self.card_simplicity = QualityMetricCard("Simplicity", DIMENSION_DEFINITIONS["Simplicity"])
        for c in (
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            q_cards.addWidget(c)
        eval_card.body.addLayout(q_cards)
        root.addWidget(eval_card)

        # ---- J. Diagnostics & Interpretation ----
        detail_card = SectionCard("Diagnostik PM4Py & Interpretasi Aktual Model")
        self.tabs = QTabWidget()

        interp_tab = QWidget()
        il = QVBoxLayout(interp_tab)
        il.setContentsMargins(6, 6, 6, 6)
        self.interp_text = QPlainTextEdit()
        self.interp_text.setReadOnly(True)
        self.interp_text.setMinimumHeight(150)
        il.addWidget(self.interp_text)

        diag_tab = QWidget()
        dl = QVBoxLayout(diag_tab)
        dl.setContentsMargins(6, 6, 6, 6)
        self.diag_text = QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        self.diag_text.setMinimumHeight(150)
        dl.addWidget(self.diag_text)

        self.tabs.addTab(interp_tab, "Interpretasi Aktual Model")
        self.tabs.addTab(diag_tab, "Rincian Diagnostik && Parameter PM4Py")
        detail_card.body.addWidget(self.tabs)
        root.addWidget(detail_card)

        # ---- K. Export Actions ----
        export_card = SectionCard("Ekspor Model & Hasil Evaluasi Eksperimen")
        exp_row = QHBoxLayout()
        exp_row.setSpacing(8)
        self.export_csv_btn = QPushButton("Export Evaluation CSV...")
        self.export_json_btn = QPushButton("Export Experiment JSON...")
        self.export_pnml_btn = QPushButton("Export Model PNML...")
        for btn, tip in (
            (self.export_csv_btn, "Ekspor ringkasan soundness dan 4 metrik kualitas ke CSV"),
            (self.export_json_btn, "Ekspor konfigurasi, metadata discovery, dan hasil evaluasi ke JSON"),
            (self.export_pnml_btn, "Ekspor model Petri net ke format standar PNML via PM4Py"),
        ):
            btn.setIcon(make_icon("export", TEXT_PRIMARY, 15))
            btn.setToolTip(tip)
            exp_row.addWidget(btn)
        exp_row.addStretch(1)
        self.export_csv_btn.clicked.connect(self._export_csv)
        self.export_json_btn.clicked.connect(self._export_json)
        self.export_pnml_btn.clicked.connect(self._export_pnml)
        export_card.body.addLayout(exp_row)
        root.addWidget(export_card)

        self._sync_ui_state()

    def is_busy(self) -> bool:
        return self._busy

    def current_state(self) -> str:
        return self._state

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busy_changed.emit(busy)

    def set_log(self, log, generation_id: Optional[int] = None) -> None:
        self._log_generation_id = (
            generation_id if generation_id is not None else self._log_generation_id + 1
        )
        self.log = log
        self._set_busy(False)
        self._clear_model_and_eval()
        if log is None:
            self._state = STATE_NO_LOG
            self.log_info_label.setText("Log aktif: Belum ada event log dimuat.")
        else:
            self._state = STATE_LOG_READY
            fp_short = log.fingerprint[:12]
            self.log_info_label.setText(
                f"Log aktif: <b>{log.file_name}</b> &nbsp;|&nbsp; "
                f"Cases: <b>{fmt_int(log.n_cases)}</b> &nbsp;|&nbsp; "
                f"Events: <b>{fmt_int(log.n_events)}</b> &nbsp;|&nbsp; "
                f"Activities: <b>{fmt_int(log.n_activities)}</b> &nbsp;|&nbsp; "
                f"Fingerprint: <code>{fp_short}</code> &nbsp;|&nbsp; Gen ID: {self._log_generation_id}"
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
        self.marking_label.setText("Initial marking: -  |  Final marking: -")
        for c in (
            self.card_places,
            self.card_transitions,
            self.card_visible,
            self.card_silent,
            self.card_arcs,
        ):
            c.set_value("-")
        self.card_soundness.set_value("-")
        self.soundness_badge.set_status("Not Evaluated", "neutral")
        self.soundness_detail_label.setText(
            "Menunggu evaluasi. Klik 'Check Soundness & Evaluate Model' setelah model discovery tersedia."
        )
        for qc in (
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            qc.set_value("-")
        self.viewer.clear_view(
            "Belum ada model Petri net. Pilih algoritma lalu klik 'Run Discovery'."
        )
        self.diag_text.setPlainText(
            "Jalankan 'Run Discovery' lalu 'Check Soundness & Evaluate Model' untuk melihat rincian diagnostik PM4Py."
        )
        self.interp_text.setPlainText("Belum ada evaluasi model.")
        self.experiment_updated.emit(None, None)

    def _on_algorithm_changed(self) -> None:
        if self._busy:
            return
        if self.discovery is not None or self.evaluation is not None:
            self._clear_model_and_eval()
            self._state = STATE_LOG_READY if self.log is not None else STATE_NO_LOG
            self._sync_ui_state()
            self.status_message.emit("Algoritma diubah; model sebelumnya dibersihkan.")

    def _state_badge_variant(self, state: str) -> str:
        if state in (STATE_DISCOVERY_COMPLETED, STATE_EVALUATION_COMPLETED):
            return "success"
        if state in (STATE_DISCOVERING, STATE_EVALUATING, STATE_LOG_READY):
            return "info"
        if state == STATE_PARTIAL_FAILURE:
            return "warning"
        if state == STATE_FAILED:
            return "error"
        return "neutral"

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

        self.state_badge.set_status(self._state, self._state_badge_variant(self._state))
        self.state_label.setText(f"Status: <b>{self._state}</b>")

        algo_key = self.algo_combo.currentData()
        if algo_key == ALGORITHM_ALPHA:
            param_text = "Alpha Miner: pengaturan default PM4Py"
        else:
            param_text = "Inductive Miner: noise_threshold = 0.0 (baseline)"
        self.config_label.setText(f"{param_text} · Evaluasi PM4Py default · Preprocessing full log")

    def run_discovery(self) -> None:
        if self._busy:
            return
        if self.log is None:
            QMessageBox.information(self, "Belum ada data", "Impor file XES terlebih dahulu.")
            return

        algo_key = self.algo_combo.currentData()
        gen_id = self._log_generation_id
        self._set_busy(True)
        self._clear_model_and_eval()
        self._state = STATE_DISCOVERING
        self._sync_ui_state()
        self.viewer.clear_view("Running discovery...")
        self.status_message.emit(f"Running discovery ({self.algo_combo.currentText()})...")

        run_task(
            _discovery_task,
            self.log,
            algo_key,
            gen_id,
            with_progress=True,
            on_success=self._on_discovery_done,
            on_error=self._on_discovery_error,
            on_status=self.status_message.emit,
        )

    def _on_discovery_error(self, message: str) -> None:
        self._set_busy(False)
        self._clear_model_and_eval()
        self._state = STATE_FAILED
        self._sync_ui_state()
        self.viewer.show_error(message)
        self.status_message.emit("Failed: Process Discovery gagal.")
        QMessageBox.critical(self, "Discovery Gagal", message)

    def _on_discovery_done(self, payload) -> None:
        gen_id, discovery, rendered = payload
        self._set_busy(False)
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
            f"<b>Run ID:</b> <code>{discovery.run_id}</code>"
        )

        if rendered.success:
            self.viewer.load_svg_bytes(rendered.svg_bytes, rendered.png_bytes)
        else:
            self.viewer.show_error(rendered.error_message)

        self.diag_text.setPlainText(
            f"Discovery Completed.\n"
            f"- Algoritma: {discovery.algorithm_name} ({discovery.parameters})\n"
            f"- Dataset: {discovery.dataset_name} ({discovery.scope_label})\n"
            f"- Log Fingerprint: {discovery.log_fingerprint}\n"
            f"- Cases: {discovery.n_cases}, Events: {discovery.n_events}, Activities: {discovery.n_activities}\n"
            f"- PM4Py: {discovery.pm4py_version}\n"
            f"- Waktu discovery: {discovery.discovery_time_s:.6f} detik\n\n"
            "Klik 'Check Soundness & Evaluate Model' untuk mengevaluasi soundness dan 4 dimensi kualitas."
        )
        self.interp_text.setPlainText("Model ditemukan. Klik 'Check Soundness & Evaluate Model' untuk melihat interpretasi.")
        self._sync_ui_state()
        self.experiment_updated.emit(self.discovery, None)
        self.status_message.emit(
            f"Completed: Discovery {discovery.algorithm_name} selesai dalam {discovery.discovery_time_s:.4f}s."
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

        self._set_busy(True)
        self._state = STATE_EVALUATING
        self.evaluation = None
        self.card_soundness.set_value("...")
        self.soundness_badge.set_status("Checking soundness...", "info")
        self.soundness_detail_label.setText("Memeriksa soundness dan menghitung metrik kualitas via PM4Py...")
        for qc in (
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            qc.set_value("...")
        self._sync_ui_state()
        self.status_message.emit(f"Checking soundness & evaluating {self.discovery.algorithm_name}...")

        run_task(
            _evaluation_task,
            self.discovery,
            with_progress=True,
            on_success=self._on_evaluation_done,
            on_error=self._on_evaluation_error,
            on_status=self._on_eval_progress,
        )

    def _on_eval_progress(self, msg: str) -> None:
        # Konversi pesan internal ke status langkah yang konsisten dan jujur
        if "soundness" in msg.lower():
            label = "Checking soundness..."
        elif "fitness" in msg.lower():
            label = "Calculating fitness..."
        elif "precision" in msg.lower():
            label = "Calculating precision..."
        elif "generalization" in msg.lower():
            label = "Calculating generalization..."
        elif "simplicity" in msg.lower():
            label = "Calculating simplicity..."
        else:
            label = msg
        self.state_badge.set_status(label, "info")
        self.status_message.emit(label)

    def _on_evaluation_error(self, message: str) -> None:
        self._set_busy(False)
        self.evaluation = None
        self._state = STATE_FAILED
        self.card_soundness.set_value("N/A", "#D97706")
        self.soundness_badge.set_status("Failed", "error")
        self.soundness_detail_label.setText(message)
        for qc in (
            self.card_fitness,
            self.card_precision,
            self.card_generalization,
            self.card_simplicity,
        ):
            qc.set_metric_result(None, "N/A", message)
        self.diag_text.setPlainText(f"Evaluasi gagal: {message}")
        self._sync_ui_state()
        self.status_message.emit("Failed: Evaluasi model gagal.")
        QMessageBox.critical(self, "Evaluasi Gagal", message)

    def _on_evaluation_done(self, payload) -> None:
        gen_id, run_id, evaluation = payload
        self._set_busy(False)
        if (
            gen_id != self._log_generation_id
            or self.discovery is None
            or self.discovery.run_id != run_id
        ):
            return

        self.evaluation = evaluation
        self._state = evaluation.overall_status

        s = evaluation.soundness
        if s.status == "Sound":
            self.card_soundness.set_value("Sound", "#15803D")
            self.soundness_badge.set_status("Sound", "success")
        elif s.status == "Not Sound":
            self.card_soundness.set_value("Not Sound", "#DC2626")
            self.soundness_badge.set_status("Not Sound", "error")
        else:
            self.card_soundness.set_value("N/A", "#D97706")
            self.soundness_badge.set_status("N/A", "warning")
        self.soundness_detail_label.setText(s.interpretation)

        self.card_fitness.set_metric_result(
            evaluation.fitness.value, evaluation.fitness.status, evaluation.fitness.error_message
        )
        self.card_precision.set_metric_result(
            evaluation.precision.value, evaluation.precision.status, evaluation.precision.error_message
        )
        self.card_generalization.set_metric_result(
            evaluation.generalization.value, evaluation.generalization.status, evaluation.generalization.error_message
        )
        self.card_simplicity.set_metric_result(
            evaluation.simplicity.value, evaluation.simplicity.status, evaluation.simplicity.error_message
        )

        # Rincian Diagnostik
        lines = [
            f"Run ID: {evaluation.run_id} | Algoritma: {evaluation.algorithm_name} | PM4Py: {evaluation.pm4py_version}",
            f"Status Evaluasi: {evaluation.overall_status}",
            "",
            f"[Soundness] Status: {s.status} (return_type={s.raw_return_type}, {s.duration_s:.3f}s)",
        ]
        if s.error_message:
            lines.append(f"  Alasan N/A: {s.error_message}")
        if s.diagnostic_messages:
            lines.append("  Diagnostik Woflan:")
            for msg in s.diagnostic_messages:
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
            f"Completed: Evaluasi {evaluation.algorithm_name} selesai ({evaluation.overall_status})."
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
