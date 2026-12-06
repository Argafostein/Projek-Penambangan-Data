"""Menjalankan eksperimen Exercise 11.10 (Sepsis Cases Event Log) melalui GUI offscreen nyata
dan mengekspor artefak hasil aktual ke folder ``results/``.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_INDUCTIVE  # noqa: E402
from gui.main_window import MainWindow  # noqa: E402
from gui.workers import shutdown_tasks  # noqa: E402
from utils.experiment_export import (  # noqa: E402
    export_evaluation_csv,
    export_experiment_json,
    export_model_png,
    export_model_pnml,
    export_model_svg,
)

SEPSIS_LOG = ROOT / "sample_data" / "Sepsis Cases - Event Log.xes.gz"
RESULTS_DIR = ROOT / "results"


def wait_until(app, cond, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


def main() -> int:
    if not SEPSIS_LOG.is_file():
        print(f"Dataset Sepsis tidak ditemukan: {SEPSIS_LOG}")
        return 1

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    win = MainWindow()
    win.show()

    # 1. Import via GUI
    win.load_file(str(SEPSIS_LOG))
    if not wait_until(app, lambda: win.log is not None, timeout=60):
        print("Gagal memuat Sepsis log.")
        return 1

    log = win.log
    print(f"Loaded: {log.file_name} | cases={log.n_cases} | events={log.n_events} | activities={log.n_activities}")
    print(f"Fingerprint: {log.fingerprint}")
    print(f"has_lifecycle={log.has_lifecycle}, has_resource={log.has_resource}")

    dp = win.discovery_panel
    win.show_page(dp)

    for algo_key, prefix in ((ALGORITHM_ALPHA, "sepsis_alpha"), (ALGORITHM_INDUCTIVE, "sepsis_inductive")):
        dp.algo_combo.setCurrentIndex(dp.algo_combo.findData(algo_key))
        dp.run_discovery()
        if not wait_until(app, lambda: dp.discovery is not None and not dp.is_busy(), timeout=60):
            print(f"Discovery timeout untuk {algo_key}")
            return 1

        dp.run_evaluation()
        if not wait_until(app, lambda: dp.evaluation is not None and not dp.is_busy(), timeout=120):
            print(f"Evaluation timeout untuk {algo_key}")
            return 1

        disc = dp.discovery
        ev = dp.evaluation
        assert disc is not None and ev is not None

        export_model_svg(disc, str(RESULTS_DIR / f"{prefix}.svg"))
        export_model_png(disc, str(RESULTS_DIR / f"{prefix}.png"))
        export_model_pnml(disc, str(RESULTS_DIR / f"{prefix}.pnml"))
        export_evaluation_csv(disc, ev, str(RESULTS_DIR / f"{prefix}_evaluation.csv"))
        export_experiment_json(disc, ev, str(RESULTS_DIR / f"{prefix}_experiment.json"))

        print(f"\n=== {disc.algorithm_name} ===")
        print(f"Run ID: {disc.run_id} | Fingerprint: {disc.log_fingerprint}")
        print(f"Discovery time: {disc.discovery_time_s:.6f}s | Summary: {disc.summary}")
        print(f"Soundness: {ev.soundness.status} ({ev.soundness.duration_s:.3f}s) | err={ev.soundness.error_message}")
        for m in (ev.fitness, ev.precision, ev.generalization, ev.simplicity):
            print(f"  {m.name}: {m.value} (status={m.status}, {m.duration_s:.3f}s, err={m.error_message})")

    # Verifikasi kedua algoritma menerima log fingerprint yang identik
    alpha_json = json.loads((RESULTS_DIR / "sepsis_alpha_experiment.json").read_text(encoding="utf-8"))
    ind_json = json.loads((RESULTS_DIR / "sepsis_inductive_experiment.json").read_text(encoding="utf-8"))
    assert alpha_json["log_fingerprint"] == ind_json["log_fingerprint"]
    print("\nVerified identical input fingerprint across Alpha Miner & Inductive Miner!")

    win.close()
    shutdown_tasks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
