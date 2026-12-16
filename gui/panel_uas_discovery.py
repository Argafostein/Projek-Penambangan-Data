"""Panel GUI Bagian B — Process Model Discovery (Alpha, Heuristics, Inductive) & Analisis Hubungan Aktivitas Target."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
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

from core.log_loader import LogData, load_log
from core.log_repository import DatasetRepository
from core.model_comparison import ALGO_ORDER, build_structure_comparison_table
from core.model_relationship_analysis import (
    RelationshipReport,
    analyze_target_relationships,
    render_highlighted_petri_net,
)
from core.petri_visualizer import RenderedPetriNet, render_petri_net
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_HEURISTICS,
    ALGORITHM_INDUCTIVE,
    ALGORITHM_LABELS,
    DiscoveryResult,
    discover_petri_net,
)
from gui.panel_base import AnalysisPanelBase
from gui.petri_net_viewer import PetriNetViewer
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
from utils.experiment_export import export_model_png, export_model_pnml, export_model_svg


def _discover_single_task(
    log: LogData,
    algo_key: str,
    generation_id: int,
    scope_label: str,
) -> tuple[int, DiscoveryResult, RenderedPetriNet, RenderedPetriNet, RelationshipReport]:
    disc = discover_petri_net(log, algo_key, log_generation_id=generation_id, scope_label=scope_label)
    orig_render = render_petri_net(disc.net, disc.initial_marking, disc.final_marking, include_png=False)
    hl_render = render_highlighted_petri_net(disc.net, disc.initial_marking, disc.final_marking)
    rel = analyze_target_relationships(disc.net, disc.initial_marking, disc.final_marking, disc.algorithm_name)
    return generation_id, disc, orig_render, hl_render, rel


def _discover_all_task(
    log: LogData,
    generation_id: int,
    scope_label: str,
    progress=None,
) -> tuple[int, list[tuple[DiscoveryResult, RenderedPetriNet, RenderedPetriNet, RelationshipReport]]]:
    say = progress or (lambda _m: None)
    results = []
    for algo_key in ALGO_ORDER:
        say(f"Menjalankan {ALGORITHM_LABELS[algo_key]}...")
        _, disc, orig_r, hl_r, rel = _discover_single_task(log, algo_key, generation_id, scope_label)
        results.append((disc, orig_r, hl_r, rel))
    return generation_id, results


class UasDiscoveryPanel(AnalysisPanelBase):
    """Panel Bagian B UAS: 3 Algoritma, Perbandingan Struktur, dan Hubungan A_APPROVED / A_REGISTERED / A_ACTIVATED."""

    models_updated = Signal()
    busy_changed = Signal(bool)

    def __init__(self, repository: Optional[DatasetRepository] = None, parent=None):
        super().__init__(parent)
        self.repository = repository or DatasetRepository()
        self._generation_id = 0
        self._busy = False
        self._input_log: Optional[LogData] = None
        self._renders_orig: dict[tuple[str, str], RenderedPetriNet] = {}
        self._renders_hl: dict[tuple[str, str], RenderedPetriNet] = {}
        self._rel_reports: dict[tuple[str, str], RelationshipReport] = {}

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
                "B. Process Model Discovery (BPIC2012_A.xes)",
                "Jalankan Alpha Miner, Heuristics Miner, dan Inductive Miner pada BPIC2012_A.xes yang sama, bandingkan struktur Petri Net, dan analisis hubungan A_APPROVED, A_REGISTERED, dan A_ACTIVATED.",
            )
        )

        # ---- Input & Controls ----
        ctrl_card = SectionCard("Input Sublog & Eksekusi Discovery")
        self.input_label = QLabel(
            "Input Discovery: Belum ada BPIC2012_A.xes. Simpan dari A.1 atau muat file BPIC2012_A.xes secara langsung."
        )
        self.input_label.setWordWrap(True)
        ctrl_card.body.addWidget(self.input_label)

        row_in = QHBoxLayout()
        row_in.setSpacing(8)
        self.use_a1_btn = QPushButton("Gunakan Hasil A.1 (BPIC2012_A.xes)")
        self.use_a1_btn.clicked.connect(self._use_repo_a_only)
        self.load_xes_btn = QPushButton("Muat File BPIC2012_A.xes...")
        self.load_xes_btn.clicked.connect(self._load_xes_file)
        row_in.addWidget(self.use_a1_btn)
        row_in.addWidget(self.load_xes_btn)
        row_in.addStretch(1)
        self.status_badge = StatusBadge("Menunggu BPIC2012_A.xes", "neutral")
        row_in.addWidget(self.status_badge)
        ctrl_card.body.addLayout(row_in)

        row_algo = QHBoxLayout()
        row_algo.setSpacing(8)
        row_algo.addWidget(QLabel("<b>Model Aktif:</b>"))
        self.algo_combo = QComboBox()
        self.algo_combo.addItem("Alpha Miner (default)", ALGORITHM_ALPHA)
        self.algo_combo.addItem("Heuristics Miner (default)", ALGORITHM_HEURISTICS)
        self.algo_combo.addItem("Inductive Miner (noise_threshold=0.0)", ALGORITHM_INDUCTIVE)
        self.algo_combo.currentIndexChanged.connect(self._refresh_view)

        self.run_one_btn = QPushButton("Run Discovery")
        self.run_one_btn.setProperty("variant", "primary")
        self.run_one_btn.setIcon(make_icon("play", "#FFFFFF", 14))
        self.run_one_btn.clicked.connect(self._run_selected)

        self.run_all_btn = QPushButton("Run All Three")
        self.run_all_btn.setProperty("variant", "primary")
        self.run_all_btn.setIcon(make_icon("play", "#FFFFFF", 14))
        self.run_all_btn.clicked.connect(self._run_all_three)

        self.toggle_hl_btn = QPushButton("Tampilkan Highlight Target")
        self.toggle_hl_btn.setCheckable(True)
        self.toggle_hl_btn.setChecked(True)
        self.toggle_hl_btn.toggled.connect(self._refresh_view)

        row_algo.addWidget(self.algo_combo)
        row_algo.addWidget(self.run_one_btn)
        row_algo.addWidget(self.run_all_btn)
        row_algo.addWidget(self.toggle_hl_btn)
        row_algo.addStretch(1)
        ctrl_card.body.addLayout(row_algo)
        root.addWidget(ctrl_card)

        # ---- Metric Cards ----
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_places = MetricCard("Place")
        self.card_vis = MetricCard("Visible Transition")
        self.card_sil = MetricCard("Silent Transition")
        self.card_arcs = MetricCard("Arc")
        self.card_time = MetricCard("Discovery Time")
        for c in (self.card_places, self.card_vis, self.card_sil, self.card_arcs, self.card_time):
            cards.addWidget(c)
        root.addLayout(cards)

        self.meta_label = QLabel("Metadata model akan tampil setelah discovery dijalankan.")
        self.meta_label.setWordWrap(True)
        self.meta_label.setObjectName("mutedText")
        root.addWidget(self.meta_label)

        # ---- Tabs: Petri Net Viewer | Structure Comparison | Target Relationship ----
        tabs = QTabWidget()

        viewer_wrap = QWidget()
        vw_l = QVBoxLayout(viewer_wrap)
        exp_row = QHBoxLayout()
        self.btn_png = QPushButton("Export PNG")
        self.btn_svg = QPushButton("Export SVG")
        self.btn_pnml = QPushButton("Export PNML")
        for b in (self.btn_png, self.btn_svg, self.btn_pnml):
            b.setIcon(make_icon("export", TEXT_PRIMARY, 14))
            b.setEnabled(False)
            exp_row.addWidget(b)
        self.btn_png.clicked.connect(self._export_png)
        self.btn_svg.clicked.connect(self._export_svg)
        self.btn_pnml.clicked.connect(self._export_pnml)
        exp_row.addStretch(1)
        vw_l.addLayout(exp_row)

        self.viewer = PetriNetViewer()
        self.viewer.setMinimumHeight(420)
        vw_l.addWidget(self.viewer, 1)

        struct_wrap = QWidget()
        sw_l = QVBoxLayout(struct_wrap)
        self.struct_table = SearchableTable("Filter parameter...")
        sw_l.addWidget(self.struct_table, 1)

        rel_wrap = QWidget()
        rw_l = QVBoxLayout(rel_wrap)
        self.rel_text = QPlainTextEdit()
        self.rel_text.setReadOnly(True)
        self.rel_text.setMinimumHeight(320)
        rw_l.addWidget(self.rel_text, 1)

        tabs.addTab(viewer_wrap, "Visualisasi Petri Net")
        tabs.addTab(struct_wrap, "Perbandingan Struktur (3 Algoritma)")
        tabs.addTab(rel_wrap, "Analisis Hubungan (A_APPROVED, A_REGISTERED, A_ACTIVATED)")
        tabs.setMinimumHeight(480)
        root.addWidget(tabs, 1)

    def set_log(self, log: Optional[LogData], generation_id: int = 0) -> None:
        self._generation_id = generation_id or (self._generation_id + 1)
        super().set_log(log)
        self._input_log = None
        self._renders_orig.clear()
        self._renders_hl.clear()
        self._rel_reports.clear()
        self.reset()

    def set_a_only_log(self, a_log: LogData, saved_path: str = "") -> None:
        self._input_log = a_log
        lbl = saved_path or a_log.path
        self.input_label.setText(
            f"<b>Input Discovery:</b> <code>{lbl}</code> — {fmt_int(a_log.n_cases)} case, "
            f"{fmt_int(a_log.n_events)} event, {fmt_int(a_log.n_activities)} aktivitas "
            f"(FP: <code>{a_log.fingerprint[:12]}...</code>)"
        )
        self.status_badge.set_status("BPIC2012_A.xes Siap", "info")
        self._refresh_view()

    def reset(self) -> None:
        for c in (self.card_places, self.card_vis, self.card_sil, self.card_arcs, self.card_time):
            c.set_value("-")
        self.meta_label.setText("Metadata model akan tampil setelah discovery dijalankan.")
        self.viewer.clear_view()
        self.struct_table.clear()
        self.rel_text.clear()
        for b in (self.btn_png, self.btn_svg, self.btn_pnml):
            b.setEnabled(False)
        if self._input_log is None:
            self.input_label.setText(
                "Input Discovery: Belum ada BPIC2012_A.xes. Simpan dari A.1 atau muat file BPIC2012_A.xes secara langsung."
            )
            self.status_badge.set_status("Menunggu BPIC2012_A.xes", "neutral")

    def _use_repo_a_only(self) -> None:
        if self.repository.a_only_log is None:
            QMessageBox.warning(
                self,
                "BPIC2012_A.xes Belum Ada",
                "Jalankan A.1 dan klik 'Save BPIC2012_A.xes' terlebih dahulu, atau muat file BPIC2012_A.xes.",
            )
            return
        self.set_a_only_log(self.repository.a_only_log, self.repository.a_only_path or "")

    def _load_xes_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih BPIC2012_A.xes", "results/uas_bpic2012", "XES (*.xes *.xes.gz)"
        )
        if not path:
            return
        try:
            a_log = load_log(path, source_label="BPIC2012_A.xes (Loaded)")
            self.repository.set_a_only_log(a_log, saved_path=path)
            self.set_a_only_log(a_log, path)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Memuat XES", str(exc))

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.busy_changed.emit(busy)
        for w in (self.run_one_btn, self.run_all_btn, self.use_a1_btn, self.load_xes_btn):
            w.setEnabled(not busy)
        if busy:
            self.status_badge.set_status(text or "Discovering...", "info")

    def _run_selected(self) -> None:
        if self._busy:
            return
        if self._input_log is None:
            QMessageBox.warning(self, "Input Belum Siap", "Muat atau simpan BPIC2012_A.xes terlebih dahulu.")
            return
        algo_key = self.algo_combo.currentData()
        self._set_busy(True, f"Running {ALGORITHM_LABELS[algo_key]}...")
        run_task(
            _discover_single_task,
            self._input_log,
            algo_key,
            self._generation_id,
            "BPIC2012_A.xes",
            on_success=self._on_single_done,
            on_error=self._on_error,
        )

    def _run_all_three(self) -> None:
        if self._busy:
            return
        if self._input_log is None:
            QMessageBox.warning(self, "Input Belum Siap", "Muat atau simpan BPIC2012_A.xes terlebih dahulu.")
            return
        self._set_busy(True, "Running All Three...")
        run_task(
            _discover_all_task,
            self._input_log,
            self._generation_id,
            "BPIC2012_A.xes",
            with_progress=True,
            on_success=self._on_all_done,
            on_error=self._on_error,
            on_status=self.status_message.emit,
        )

    def _on_single_done(self, payload) -> None:
        gen, disc, orig_r, hl_r, rel = payload
        self._set_busy(False)
        if gen != self._generation_id:
            return
        key = (disc.algorithm_key, disc.log_fingerprint)
        self.repository.set_discovery_model(disc)
        self._renders_orig[key] = orig_r
        self._renders_hl[key] = hl_r
        self._rel_reports[key] = rel
        self.status_badge.set_status("Discovery Selesai", "success")
        self._refresh_view()
        self.models_updated.emit()

    def _on_all_done(self, payload) -> None:
        gen, items = payload
        self._set_busy(False)
        if gen != self._generation_id:
            return
        for disc, orig_r, hl_r, rel in items:
            key = (disc.algorithm_key, disc.log_fingerprint)
            self.repository.set_discovery_model(disc)
            self._renders_orig[key] = orig_r
            self._renders_hl[key] = hl_r
            self._rel_reports[key] = rel
        self.status_badge.set_status("3 Model Selesai", "success")
        self._refresh_view()
        self.models_updated.emit()

    def _on_error(self, message: str) -> None:
        self._set_busy(False)
        self.status_badge.set_status("Discovery Gagal", "error")
        QMessageBox.critical(self, "Discovery Gagal", message)

    def _current_models_for_input(self) -> dict[str, DiscoveryResult]:
        if self._input_log is None:
            return {}
        from core.pm4py_adapter import prepare_pm4py_log
        # Gunakan fingerprint yang tersimpan pada model untuk input_log saat ini
        models: dict[str, DiscoveryResult] = {}
        for (algo, _fp), disc in self.repository.discovery_models.items():
            if disc.prepared_log.source is self._input_log or disc.dataset_name == self._input_log.file_name:
                models[algo] = disc
        return models

    def _refresh_view(self, *_args) -> None:
        models = self._current_models_for_input()
        self.struct_table.set_dataframe(build_structure_comparison_table(models))

        algo_key = self.algo_combo.currentData()
        disc = models.get(algo_key)
        if disc is None:
            for c in (self.card_places, self.card_vis, self.card_sil, self.card_arcs, self.card_time):
                c.set_value("-")
            self.meta_label.setText(f"Model {ALGORITHM_LABELS.get(algo_key, algo_key)} belum dijalankan untuk input ini.")
            self.viewer.clear_view()
            self.rel_text.clear()
            for b in (self.btn_png, self.btn_svg, self.btn_pnml):
                b.setEnabled(False)
            return

        self.card_places.set_value(fmt_int(disc.summary.n_places))
        self.card_vis.set_value(fmt_int(disc.summary.n_visible_transitions))
        self.card_sil.set_value(fmt_int(disc.summary.n_silent_transitions))
        self.card_arcs.set_value(fmt_int(disc.summary.n_arcs))
        self.card_time.set_value(f"{disc.discovery_time_s:.4f} s")
        self.meta_label.setText(
            f"<b>{disc.algorithm_name}</b> | Parameter: <code>{disc.parameters}</code> | "
            f"PM4Py: {disc.pm4py_version} | Run ID: <code>{disc.run_id}</code> | "
            f"Initial Marking: <code>{disc.summary.initial_marking_text}</code> | "
            f"Final Marking: <code>{disc.summary.final_marking_text}</code>"
        )

        key = (disc.algorithm_key, disc.log_fingerprint)
        render = self._renders_hl.get(key) if self.toggle_hl_btn.isChecked() else self._renders_orig.get(key)
        if render is not None and render.success and render.svg_bytes:
            self.viewer.load_svg_bytes(render.svg_bytes, render.png_bytes)
        else:
            self.viewer.show_error(render.error_message if render else "Visualisasi tidak tersedia.")

        rel = self._rel_reports.get(key)
        self.rel_text.setPlainText(rel.summary_text if rel else "")
        for b in (self.btn_png, self.btn_svg, self.btn_pnml):
            b.setEnabled(True)

    def _active_discovery(self) -> Optional[DiscoveryResult]:
        models = self._current_models_for_input()
        return models.get(self.algo_combo.currentData())

    def _export_png(self) -> None:
        disc = self._active_discovery()
        if disc is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Petri Net (PNG)", f"bpic2012_a_{disc.algorithm_key}.png", "PNG (*.png)")
        if path:
            export_model_png(disc.net, disc.initial_marking, disc.final_marking, path)

    def _export_svg(self) -> None:
        disc = self._active_discovery()
        if disc is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Petri Net (SVG)", f"bpic2012_a_{disc.algorithm_key}.svg", "SVG (*.svg)")
        if path:
            export_model_svg(disc.net, disc.initial_marking, disc.final_marking, path)

    def _export_pnml(self) -> None:
        disc = self._active_discovery()
        if disc is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Model (PNML)", f"bpic2012_a_{disc.algorithm_key}.pnml", "PNML (*.pnml)")
        if path:
            export_model_pnml(disc.net, disc.initial_marking, disc.final_marking, path)
