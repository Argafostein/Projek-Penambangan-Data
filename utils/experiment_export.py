"""Utilitas ekspor eksperimen Tahap 2 (CSV evaluasi, JSON konfigurasi/hasil, gambar Petri net, PNML)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from core.model_evaluation import EvaluationResult, MetricResult
from core.petri_visualizer import save_petri_net_image, save_petri_net_pnml
from core.process_discovery import DiscoveryResult

ENCODING = "utf-8-sig"


def _metric_dict(metric: MetricResult) -> dict[str, Any]:
    return {
        "name": metric.name,
        "pm4py_function": metric.pm4py_function,
        "parameters": metric.parameters,
        "value": metric.value,
        "status": metric.status,
        "na_reason": metric.error_message,
        "duration_s": metric.duration_s,
        "diagnostics": metric.diagnostics,
        "definition": metric.definition,
    }


def build_experiment_payload(
    discovery: DiscoveryResult,
    evaluation: Optional[EvaluationResult] = None,
) -> dict[str, Any]:
    """Bangun dictionary terstruktur berisi seluruh metadata discovery dan evaluasi."""
    payload: dict[str, Any] = {
        "run_id": discovery.run_id,
        "log_generation_id": discovery.log_generation_id,
        "executed_at": discovery.executed_at,
        "dataset_name": discovery.dataset_name,
        "log_fingerprint": discovery.log_fingerprint,
        "scope_label": discovery.scope_label,
        "preprocessing_policy": discovery.preprocessing_policy,
        "n_cases": discovery.n_cases,
        "n_events": discovery.n_events,
        "n_activities": discovery.n_activities,
        "algorithm_key": discovery.algorithm_key,
        "algorithm_name": discovery.algorithm_name,
        "parameters": discovery.parameters,
        "pm4py_version": discovery.pm4py_version,
        "discovery_time_s": discovery.discovery_time_s,
        "discovery_success": discovery.success,
        "model_summary": {
            "n_places": discovery.summary.n_places,
            "n_transitions": discovery.summary.n_transitions,
            "n_visible_transitions": discovery.summary.n_visible_transitions,
            "n_silent_transitions": discovery.summary.n_silent_transitions,
            "n_arcs": discovery.summary.n_arcs,
            "initial_marking": discovery.summary.initial_marking_text,
            "final_marking": discovery.summary.final_marking_text,
        },
        "evaluation": None,
    }

    if evaluation is not None:
        payload["evaluation"] = {
            "evaluated_at": evaluation.evaluated_at,
            "overall_status": evaluation.overall_status,
            "soundness": {
                "pm4py_function": "pm4py.check_soundness(net, im, fm)",
                "status": evaluation.soundness.status,
                "is_sound": evaluation.soundness.is_sound,
                "raw_return_type": evaluation.soundness.raw_return_type,
                "na_reason": evaluation.soundness.error_message,
                "duration_s": evaluation.soundness.duration_s,
                "diagnostic_messages": evaluation.soundness.diagnostic_messages,
                "diagnostics": evaluation.soundness.diagnostics,
                "interpretation": evaluation.soundness.interpretation,
            },
            "metrics": {
                "fitness": _metric_dict(evaluation.fitness),
                "precision": _metric_dict(evaluation.precision),
                "generalization": _metric_dict(evaluation.generalization),
                "simplicity": _metric_dict(evaluation.simplicity),
            },
            "interpretation": evaluation.interpretation,
        }
    return payload


def export_experiment_json(
    discovery: DiscoveryResult,
    evaluation: Optional[EvaluationResult],
    path: str,
) -> str:
    """Simpan konfigurasi eksperimen, metadata discovery, dan hasil evaluasi ke JSON."""
    payload = build_experiment_payload(discovery, evaluation)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(out)


def export_evaluation_csv(
    discovery: DiscoveryResult,
    evaluation: Optional[EvaluationResult],
    path: str,
) -> int:
    """Simpan ringkasan hasil discovery & evaluasi ke CSV (mempertahankan nilai float penuh)."""
    base = {
        "run_id": discovery.run_id,
        "dataset_name": discovery.dataset_name,
        "log_fingerprint": discovery.log_fingerprint,
        "scope_label": discovery.scope_label,
        "algorithm": discovery.algorithm_name,
        "parameters": json.dumps(discovery.parameters, ensure_ascii=False),
        "pm4py_version": discovery.pm4py_version,
        "n_cases": discovery.n_cases,
        "n_events": discovery.n_events,
        "n_activities": discovery.n_activities,
        "discovery_time_s": discovery.discovery_time_s,
    }

    rows: list[dict[str, Any]] = []
    if evaluation is None:
        rows.append(
            {
                **base,
                "dimension": "Discovery Only",
                "pm4py_function": discovery.algorithm_name,
                "value": "",
                "status": "OK" if discovery.success else "Failed",
                "na_reason": discovery.error_message,
                "duration_s": discovery.discovery_time_s,
            }
        )
    else:
        rows.append(
            {
                **base,
                "dimension": "Soundness",
                "pm4py_function": "pm4py.check_soundness(net, im, fm)",
                "value": evaluation.soundness.status,
                "status": evaluation.soundness.status,
                "na_reason": evaluation.soundness.error_message,
                "duration_s": evaluation.soundness.duration_s,
            }
        )
        for metric in (
            evaluation.fitness,
            evaluation.precision,
            evaluation.generalization,
            evaluation.simplicity,
        ):
            rows.append(
                {
                    **base,
                    "dimension": metric.name,
                    "pm4py_function": metric.pm4py_function,
                    "value": "N/A" if metric.value is None else repr(metric.value),
                    "status": metric.status,
                    "na_reason": metric.error_message,
                    "duration_s": metric.duration_s,
                }
            )

    cols = [
        "run_id",
        "dataset_name",
        "log_fingerprint",
        "scope_label",
        "algorithm",
        "parameters",
        "pm4py_version",
        "n_cases",
        "n_events",
        "n_activities",
        "discovery_time_s",
        "dimension",
        "pm4py_function",
        "value",
        "status",
        "na_reason",
        "duration_s",
    ]
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=cols).to_csv(out, index=False, encoding=ENCODING)
    return len(rows)


def export_model_png(discovery: DiscoveryResult, path: str) -> str:
    return save_petri_net_image(
        discovery.net, discovery.initial_marking, discovery.final_marking, path
    )


def export_model_svg(discovery: DiscoveryResult, path: str) -> str:
    return save_petri_net_image(
        discovery.net, discovery.initial_marking, discovery.final_marking, path
    )


def export_model_pnml(discovery: DiscoveryResult, path: str) -> str:
    return save_petri_net_pnml(
        discovery.net, discovery.initial_marking, discovery.final_marking, path
    )
