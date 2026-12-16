"""F09 - Process Discovery (Alpha Miner & Inductive Miner) menggunakan fungsi asli PM4Py."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pm4py

from core.log_loader import LogData
from core.pm4py_adapter import PreparedPM4PyLog, prepare_pm4py_log

ALGORITHM_ALPHA = "alpha"
ALGORITHM_HEURISTICS = "heuristics"
ALGORITHM_INDUCTIVE = "inductive"

ALGORITHM_LABELS = {
    ALGORITHM_ALPHA: "Alpha Miner",
    ALGORITHM_HEURISTICS: "Heuristics Miner",
    ALGORITHM_INDUCTIVE: "Inductive Miner",
}


class DiscoveryError(Exception):
    """Kesalahan saat menjalankan process discovery."""


@dataclass(frozen=True)
class PetriNetSummary:
    """Ringkasan struktur Petri net yang dibaca langsung dari objek PM4Py."""

    n_places: int
    n_transitions: int
    n_visible_transitions: int
    n_silent_transitions: int
    n_arcs: int
    initial_marking_text: str
    final_marking_text: str


@dataclass(eq=False)
class DiscoveryResult:
    """Hasil lengkap satu eksekusi process discovery beserta metadata provenance."""

    run_id: str
    log_generation_id: int
    algorithm_key: str
    algorithm_name: str
    parameters: dict[str, Any]
    dataset_name: str
    log_fingerprint: str
    n_cases: int
    n_events: int
    n_activities: int
    preprocessing_policy: str
    scope_label: str
    pm4py_version: str
    discovery_time_s: float
    executed_at: str
    net: Any
    initial_marking: Any
    final_marking: Any
    summary: PetriNetSummary
    prepared_log: PreparedPM4PyLog
    success: bool = True
    error_message: str = ""


def format_marking(marking: Any) -> str:
    """Format objek Marking PM4Py menjadi teks yang terbaca."""
    if not marking:
        return "(kosong)"
    items = sorted(
        ((str(getattr(place, "name", place)), int(tokens)) for place, tokens in marking.items()),
        key=lambda kv: kv[0],
    )
    return "{" + ", ".join(f"{name}: {tokens}" for name, tokens in items) + "}"


def summarize_petri_net(net: Any, initial_marking: Any, final_marking: Any) -> PetriNetSummary:
    """Baca jumlah place, transition, silent transition, arc, dan marking dari model PM4Py."""
    places = getattr(net, "places", set())
    transitions = getattr(net, "transitions", set())
    arcs = getattr(net, "arcs", set())
    visible = sum(1 for t in transitions if getattr(t, "label", None) is not None)
    silent = len(transitions) - visible
    return PetriNetSummary(
        n_places=len(places),
        n_transitions=len(transitions),
        n_visible_transitions=visible,
        n_silent_transitions=silent,
        n_arcs=len(arcs),
        initial_marking_text=format_marking(initial_marking),
        final_marking_text=format_marking(final_marking),
    )


def discover_petri_net(
    log: LogData | PreparedPM4PyLog,
    algorithm_key: str,
    log_generation_id: int = 0,
    scope_label: str = "Full Log",
) -> DiscoveryResult:
    """Jalankan Alpha Miner (default) atau Inductive Miner (noise_threshold=0.0) via PM4Py.

    Waktu discovery diukur dengan ``time.perf_counter()`` secara ketat hanya pada
    pemanggilan fungsi discovery PM4Py (tidak termasuk import file, preprocessing,
    rendering Petri net, evaluasi, ataupun ekspor).
    """
    if algorithm_key not in ALGORITHM_LABELS:
        raise DiscoveryError(f"Algoritma discovery tidak dikenal: {algorithm_key!r}")

    if isinstance(log, PreparedPM4PyLog):
        prepared = log
    else:
        prepared = prepare_pm4py_log(log, scope_label=scope_label)

    run_id = f"run-{uuid.uuid4().hex[:10]}"
    executed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if algorithm_key == ALGORITHM_ALPHA:
        params: dict[str, Any] = {"preset": "default"}
        t0 = time.perf_counter()
        try:
            net, im, fm = pm4py.discover_petri_net_alpha(prepared.df)
        except Exception as exc:
            raise DiscoveryError(
                f"Alpha Miner gagal dijalankan pada log '{prepared.dataset_name}': {exc}"
            ) from exc
        discovery_time_s = time.perf_counter() - t0
    elif algorithm_key == ALGORITHM_HEURISTICS:
        params = {"preset": "default (dependency_threshold=0.5, and_threshold=0.65, loop_two_threshold=0.5)"}
        t0 = time.perf_counter()
        try:
            net, im, fm = pm4py.discover_petri_net_heuristics(prepared.df)
        except Exception as exc:
            raise DiscoveryError(
                f"Heuristics Miner gagal dijalankan pada log '{prepared.dataset_name}': {exc}"
            ) from exc
        discovery_time_s = time.perf_counter() - t0
    else:
        params = {"noise_threshold": 0.0}
        t0 = time.perf_counter()
        try:
            net, im, fm = pm4py.discover_petri_net_inductive(
                prepared.df,
                noise_threshold=0.0,
            )
        except Exception as exc:
            raise DiscoveryError(
                f"Inductive Miner gagal dijalankan pada log '{prepared.dataset_name}': {exc}"
            ) from exc
        discovery_time_s = time.perf_counter() - t0

    summary = summarize_petri_net(net, im, fm)

    return DiscoveryResult(
        run_id=run_id,
        log_generation_id=log_generation_id,
        algorithm_key=algorithm_key,
        algorithm_name=ALGORITHM_LABELS[algorithm_key],
        parameters=params,
        dataset_name=prepared.dataset_name,
        log_fingerprint=prepared.fingerprint,
        n_cases=prepared.n_cases,
        n_events=prepared.n_events,
        n_activities=prepared.n_activities,
        preprocessing_policy=prepared.preprocessing_policy,
        scope_label=prepared.scope_label,
        pm4py_version=prepared.pm4py_version,
        discovery_time_s=discovery_time_s,
        executed_at=executed_at,
        net=net,
        initial_marking=im,
        final_marking=fm,
        summary=summary,
        prepared_log=prepared,
        success=True,
        error_message="",
    )
