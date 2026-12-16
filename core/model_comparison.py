"""Tabel perbandingan struktur & evaluasi kualitas tiga algoritma discovery + interpretasi dinamis."""
from __future__ import annotations

from typing import Optional

import pandas as pd

from core.model_evaluation import EvaluationResult
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_HEURISTICS,
    ALGORITHM_INDUCTIVE,
    ALGORITHM_LABELS,
    DiscoveryResult,
)

ALGO_ORDER = (ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE)


def build_structure_comparison_table(models: dict[str, DiscoveryResult]) -> pd.DataFrame:
    """Bangun tabel perbandingan struktur Petri Net: Parameter | Alpha Miner | Heuristics Miner | Inductive Miner."""
    rows = [
        ("Place", lambda d: str(d.summary.n_places)),
        ("Visible Transition", lambda d: str(d.summary.n_visible_transitions)),
        ("Silent Transition", lambda d: str(d.summary.n_silent_transitions)),
        ("Total Transition", lambda d: str(d.summary.n_transitions)),
        ("Arc", lambda d: str(d.summary.n_arcs)),
        ("Discovery Time (s)", lambda d: f"{d.discovery_time_s:.4f}"),
        ("Initial Marking", lambda d: d.summary.initial_marking_text),
        ("Final Marking", lambda d: d.summary.final_marking_text),
    ]
    data: list[dict[str, str]] = []
    for label, extractor in rows:
        row = {"Parameter": label}
        for key in ALGO_ORDER:
            col = ALGORITHM_LABELS[key]
            d = models.get(key)
            row[col] = extractor(d) if d is not None else "-"
        data.append(row)
    return pd.DataFrame(data)


def _fmt_metric(ev: Optional[EvaluationResult], attr: str, decimals: int = 4) -> str:
    if ev is None:
        return "-"
    m = getattr(ev, attr)
    if m.status != "OK" or m.value is None:
        return f"N/A ({m.error_message})" if m.error_message else "N/A"
    return f"{m.value:.{decimals}f}"


def _fmt_soundness(ev: Optional[EvaluationResult]) -> str:
    if ev is None:
        return "-"
    s = ev.soundness
    if s.status == "N/A" and s.error_message:
        return f"N/A ({s.error_message})"
    return s.status


def build_evaluation_comparison_table(
    evaluations: dict[str, EvaluationResult],
    decimals: int = 4,
) -> pd.DataFrame:
    """Bangun tabel perbandingan evaluasi sesuai format PDF UAS."""
    rows = [
        ("Soundness", _fmt_soundness),
        ("Fitness", lambda ev: _fmt_metric(ev, "fitness", decimals)),
        ("Precision", lambda ev: _fmt_metric(ev, "precision", decimals)),
        ("Generalization", lambda ev: _fmt_metric(ev, "generalization", decimals)),
        ("Simplicity", lambda ev: _fmt_metric(ev, "simplicity", decimals)),
    ]
    data: list[dict[str, str]] = []
    for label, fn in rows:
        row = {"Parameter": label}
        for key in ALGO_ORDER:
            row[ALGORITHM_LABELS[key]] = fn(evaluations.get(key))
        data.append(row)
    return pd.DataFrame(data)


def build_evaluation_raw_records(evaluations: dict[str, EvaluationResult]) -> list[dict]:
    """Kembalikan nilai numerik presisi penuh untuk ekspor CSV/JSON."""
    records: list[dict] = []
    for key in ALGO_ORDER:
        ev = evaluations.get(key)
        if ev is None:
            continue
        records.append(
            {
                "algorithm_key": key,
                "algorithm_name": ev.algorithm_name,
                "dataset_name": ev.dataset_name,
                "log_fingerprint": ev.log_fingerprint,
                "run_id": ev.run_id,
                "pm4py_version": ev.pm4py_version,
                "soundness_status": ev.soundness.status,
                "soundness_is_sound": ev.soundness.is_sound,
                "soundness_error": ev.soundness.error_message,
                "fitness": ev.fitness.value,
                "fitness_status": ev.fitness.status,
                "fitness_error": ev.fitness.error_message,
                "precision": ev.precision.value,
                "precision_status": ev.precision.status,
                "precision_error": ev.precision.error_message,
                "generalization": ev.generalization.value,
                "generalization_status": ev.generalization.status,
                "generalization_error": ev.generalization.error_message,
                "simplicity": ev.simplicity.value,
                "simplicity_status": ev.simplicity.status,
                "simplicity_error": ev.simplicity.error_message,
            }
        )
    return records


def build_quality_interpretation(evaluations: dict[str, EvaluationResult]) -> str:
    """Bangun interpretasi dinamis kualitas model & trade-off berdasarkan hasil aktual."""
    if not evaluations:
        return "Belum ada hasil evaluasi. Jalankan evaluasi pada minimal satu model (atau Evaluate All Three)."

    lines: list[str] = [
        "=== PANDUAN INTERPRETASI KUALITAS MODEL (BERDASARKAN HASIL AKTUAL) ===",
        "",
        "1. Definisi Dimensi:",
        "   - Soundness: Kebenaran formal Workflow Net (bebas deadlock, livelock, dan dead task). "
        "Soundness tidak otomatis berarti model cocok dengan log.",
        "   - Fitness (log_fitness TBR): Kemampuan model mereproduksi perilaku event log. "
        "Fitness = 1.0000 tidak berarti seluruh kualitas model sempurna (bisa saja underfitting/precision rendah).",
        "   - Precision: Sejauh mana model membatasi perilaku tambahan yang tidak ada di event log.",
        "   - Generalization: Estimasi kemampuan model menghadapi trace baru di luar log yang diamati.",
        "   - Simplicity: Kesederhanaan struktural model (berdasarkan metode PM4Py; jumlah node lebih sedikit tidak selalu otomatis lebih simple).",
        "",
        "2. Ringkasan Perbandingan Aktual:",
    ]

    sound_algos: list[str] = []
    na_notes: list[str] = []
    for key in ALGO_ORDER:
        ev = evaluations.get(key)
        if ev is None:
            lines.append(f"   - {ALGORITHM_LABELS[key]}: belum dievaluasi.")
            continue
        if ev.soundness.is_sound is True:
            sound_algos.append(ev.algorithm_name)
        for dim_name, m in (
            ("Fitness", ev.fitness),
            ("Precision", ev.precision),
            ("Generalization", ev.generalization),
            ("Simplicity", ev.simplicity),
        ):
            if m.status != "OK":
                na_notes.append(f"{ev.algorithm_name} ({dim_name}: {m.error_message or 'N/A'})")
        lines.append(
            f"   - {ev.algorithm_name}: Soundness={ev.soundness.status}, "
            f"Fitness={_fmt_metric(ev, 'fitness')}, "
            f"Precision={_fmt_metric(ev, 'precision')}, "
            f"Generalization={_fmt_metric(ev, 'generalization')}, "
            f"Simplicity={_fmt_metric(ev, 'simplicity')}"
        )

    lines.append("")
    lines.append("3. Kandidat Model Terbaik & Trade-off:")
    if len(evaluations) < 3:
        lines.append(
            "   - Baru sebagian algoritma yang dievaluasi; jalankan 'Evaluate All Three' untuk perbandingan penuh."
        )
    if sound_algos:
        lines.append(
            f"   - Model yang terverifikasi Sound: {', '.join(sound_algos)}. "
            "Dalam analisis formal/kepatuhan proses, soundness dan kemampuan replay (fitness) menjadi prioritas utama."
        )
    else:
        lines.append(
            "   - Tidak ada model yang berstatus Sound (atau soundness bernilai Not Sound/N/A). "
            "Pemilihan kandidat terbaik harus mempertimbangkan trade-off fitness, precision, generalization, dan simplicity secara hati-hati."
        )

    if na_notes:
        lines.append(
            "   - Keterbatasan perbandingan: terdapat metrik berstatus N/A (" + "; ".join(na_notes) + ")."
        )

    lines.append(
        "   - Pilihan bersyarat: jika prioritas adalah jaminan bebas deadlock + replay penuh, utamakan model yang Sound dengan fitness tertinggi; "
        "jika prioritas adalah membatasi perilaku berlebih (precision tinggi) atau struktur ringkas (simplicity tinggi), "
        "pertimbangkan model dengan precision/simplicity lebih baik sambil mencatat risiko soundness atau fitness."
    )
    return "\n".join(lines)
