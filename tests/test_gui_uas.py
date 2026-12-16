import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from core.log_loader import load_log
from core.model_evaluation import evaluate_model
from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE, discover_petri_net
from core.uas_bpic2012 import (
    run_a1_activity_filter,
    run_a2_lifecycle_filter,
    run_a3_amount_req_filter,
    run_a4_approved_without_o_accepted,
    run_a5_start_end_filter,
    run_a6_time_filter_november_2011,
    run_a7_top_variants_filter,
)
from core.xes_export import export_log_to_xes
from gui.main_window import MainWindow


def _app():
    return QApplication.instance() or QApplication([])


def test_gui_uas_workflow_end_to_end(tmp_path: Path):
    _app()
    xes_content = """<?xml version="1.0" encoding="UTF-8" ?>
<log xes.version="1.0" xmlns="http://www.xes-standard.org/">
  <trace>
    <string key="concept:name" value="U1"/>
    <int key="AMOUNT_REQ" value="12000"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-05T10:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_PREACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-05T10:05:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_APPROVED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-05T10:10:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_REGISTERED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-05T10:12:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_ACTIVATED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-05T10:15:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="U2"/>
    <int key="AMOUNT_REQ" value="18000"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-06T10:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_PREACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-06T10:05:00.000+01:00"/></event>
    <event><string key="concept:name" value="W_Call"/><string key="lifecycle:transition" value="START"/><date key="time:timestamp" value="2011-11-06T10:06:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_DECLINED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-06T10:10:00.000+01:00"/></event>
  </trace>
</log>
"""
    p = tmp_path / "bpic2012_gui.xes"
    p.write_text(xes_content, encoding="utf-8")
    log = load_log(str(p))

    win = MainWindow()
    win._on_loaded(log)

    # Navigasi ke semua menu UAS & General
    for page in (
        win.variants_panel,
        win.filtering_panel,
        win.uas_discovery_panel,
        win.model_comparison_panel,
        win.explorer,
    ):
        win.show_page(page)
        assert win.stack.currentWidget() is page

    # Jalankan A.1..A.7 dan tampilkan di GUI
    a1 = run_a1_activity_filter(log, "A_")
    win.filtering_panel._on_filter_done((win._log_generation_id, a1))
    a_xes = tmp_path / "BPIC2012_A.xes"
    export_log_to_xes(a1.filtered_log, str(a_xes))
    a_log = load_log(str(a_xes), source_label="BPIC2012_A.xes")
    win.repository.set_a_only_log(a_log, str(a_xes))
    win.uas_discovery_panel.set_a_only_log(a_log, str(a_xes))

    for fn in (
        run_a2_lifecycle_filter,
        run_a3_amount_req_filter,
        run_a4_approved_without_o_accepted,
        run_a6_time_filter_november_2011,
        run_a7_top_variants_filter,
    ):
        res = fn(log)
        win.filtering_panel._on_filter_done((win._log_generation_id, res))

    a5 = run_a5_start_end_filter(a_log)
    win.filtering_panel._on_filter_done((win._log_generation_id, a5))
    assert len(win.repository.filter_results) == 7

    # Buka Case Explorer untuk A.1 (event-level) & A.4 (case-level)
    win.open_in_explorer(a1.to_explorer_result(), "U2")
    assert win.explorer.trace_model.rowCount() == 3  # W_Call tidak ada di A.1

    # Discovery & Evaluasi 3 model
    for algo in (ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE):
        d = discover_petri_net(a_log, algo, log_generation_id=win._log_generation_id)
        win.repository.set_discovery_model(d)
        ev = evaluate_model(d)
        win.repository.set_evaluation(ev)

    win.uas_discovery_panel._refresh_view()
    win.model_comparison_panel.refresh()
    assert win.uas_discovery_panel.struct_table.model.rowCount() == 8
    assert win.model_comparison_panel.comparison_table.model.rowCount() == 5

    # Reset tidak menghapus original log
    win.reset_all()
    assert win.log is log
    assert len(win.repository.filter_results) == 0
    win.close()
