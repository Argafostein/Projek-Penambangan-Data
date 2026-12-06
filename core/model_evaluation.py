"""F11 & F12 - Pemeriksaan Correctness (Soundness) dan 4 Dimensi Kualitas Model via PM4Py."""
from __future__ import annotations

import json
import math
import pickle
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import pm4py

from core.process_discovery import DiscoveryResult

DIMENSION_DEFINITIONS = {
    "Fitness": "Kemampuan model mereproduksi perilaku yang tercatat dalam event log (menggunakan log_fitness dari token-based replay).",
    "Precision": "Sejauh mana model membatasi perilaku tambahan yang tidak didukung oleh event log.",
    "Generalization": "Kemampuan model untuk tidak terlalu menyesuaikan diri hanya terhadap perilaku yang diamati, berdasarkan estimasi metrik PM4Py.",
    "Simplicity": "Tingkat kesederhanaan struktur model berdasarkan metode evaluasi bawaan PM4Py.",
}

SOUNDNESS_EXPLANATION = (
    "Soundness memeriksa kebenaran struktural dan perilaku Workflow Net (tidak ada deadlock, livelock, "
    "dead task, atau token tersisa saat mencapai final marking). "
    "Correctness (soundness) bersifat struktural/formal pada model, berbeda dari empat metrik kualitas "
    "yang mengukur kesesuaian model terhadap event log (fitness, precision, generalization) atau kompleksitas grafik (simplicity)."
)


@dataclass
class SoundnessResult:
    """Hasil pemeriksaan correctness (soundness) via ``pm4py.check_soundness``."""

    status: str  # "Sound", "Not Sound", atau "N/A"
    is_sound: Optional[bool]
    raw_return_type: str
    diagnostic_messages: list[str] = field(default_factory=list)
    diagnostics: dict[str, Any] = field(default_factory=dict)
    error_message: str = ""
    duration_s: float = 0.0
    interpretation: str = ""


@dataclass
class MetricResult:
    """Hasil evaluasi satu dimensi kualitas model PM4Py."""

    name: str
    pm4py_function: str
    parameters: str
    value: Optional[float]
    status: str  # "OK" atau "N/A"
    error_message: str = ""
    diagnostics: dict[str, Any] = field(default_factory=dict)
    duration_s: float = 0.0
    definition: str = ""


@dataclass(eq=False)
class EvaluationResult:
    """Hasil gabungan soundness dan empat dimensi kualitas untuk satu DiscoveryResult."""

    run_id: str
    log_generation_id: int
    dataset_name: str
    log_fingerprint: str
    algorithm_key: str
    algorithm_name: str
    pm4py_version: str
    evaluated_at: str
    soundness: SoundnessResult
    fitness: MetricResult
    precision: MetricResult
    generalization: MetricResult
    simplicity: MetricResult
    overall_status: str  # "Evaluation Completed", "Partial Failure", atau "Failed"
    interpretation: str


def _validate_finite_float(raw: Any, label: str) -> float:
    """Pastikan nilai numerik valid (bukan None, bool, NaN, atau Infinity)."""
    if raw is None or isinstance(raw, bool):
        raise ValueError(f"Nilai {label} tidak valid ({raw!r}).")
    val = float(raw)
    if not math.isfinite(val):
        raise ValueError(f"Nilai {label} bukan angka berhingga ({val!r}).")
    return val


def _extract_diagnostics(diag_obj: Any) -> tuple[list[str], dict[str, Any]]:
    """Ekstrak pesan diagnostik Woflan secara aman (termasuk kunci Enum Outputs)."""
    if not isinstance(diag_obj, dict):
        return ([], {}) if diag_obj is None else ([str(diag_obj)], {"raw": str(diag_obj)})

    messages: list[str] = []
    clean_dict: dict[str, Any] = {}
    for key, val in diag_obj.items():
        key_str = str(getattr(key, "value", key))
        if key_str == "diagnostic_messages" and isinstance(val, (list, tuple)):
            messages.extend(str(m) for m in val)
            clean_dict[key_str] = [str(m) for m in val]
        elif key_str in (
            "uncovered_places_s_component",
            "uncovered_places_uniform",
            "uncovered_places_weighted",
            "dead_tasks",
            "locking_scenarios",
            "not_well_handled_pairs",
        ):
            clean_dict[key_str] = str(val)
        elif key_str in ("s_components",):
            clean_dict[key_str] = f"{len(val)} S-component" if hasattr(val, "__len__") else str(val)
        else:
            clean_dict[key_str] = type(val).__name__ if not isinstance(val, (str, int, float, bool)) else val
    return messages, clean_dict


def parse_soundness_return(raw_result: Any) -> tuple[bool, list[str], dict[str, Any]]:
    """Tangani return type ``pm4py.check_soundness`` (bool maupun tuple ``(bool, dict)``).

    PENTING: Jangan pernah memanggil ``bool(tuple)`` secara langsung karena tuple
    ``(False, {...})`` memiliki panjang 2 sehingga ``bool(tuple)`` bernilai ``True``.
    """
    if isinstance(raw_result, tuple):
        if len(raw_result) == 0:
            raise ValueError("pm4py.check_soundness mengembalikan tuple kosong.")
        flag = raw_result[0]
        if not isinstance(flag, (bool,)) and type(flag).__name__ not in ("bool_",):
            raise TypeError(f"Elemen pertama tuple soundness bukan boolean: {type(flag).__name__}")
        diag_obj = raw_result[1] if len(raw_result) > 1 else None
        messages, clean_diag = _extract_diagnostics(diag_obj)
        return bool(flag), messages, clean_diag

    if isinstance(raw_result, bool) or type(raw_result).__name__ == "bool_":
        return bool(raw_result), [], {}

    raise TypeError(f"Tipe hasil pm4py.check_soundness tidak dikenali: {type(raw_result).__name__}")


def _soundness_interpretation(status: str, messages: list[str], error_message: str) -> str:
    if status == "Sound":
        return (
            "Model berstatus Sound (secara struktural merupakan Workflow Net yang valid: setiap transisi "
            "dapat diaktifkan dan seluruh eksekusi dapat mencapai final marking tanpa deadlock/livelock). "
            "Namun, soundness tidak menjamin model cocok dengan seluruh log (periksa metrik fitness dan precision)."
        )
    if status == "Not Sound":
        reason_hint = f" Diagnostik utama: {messages[-1]}" if messages else ""
        return (
            "Model berstatus Not Sound (memiliki kelemahan struktural/perilaku Workflow Net seperti "
            "tempat yang tidak tertutup S-component, deadlock, atau transisi mati)."
            + reason_hint
            + " Status Not Sound adalah hasil evaluasi yang sah (terutama sering terjadi pada Alpha Miner), "
            "bukan bug aplikasi."
        )
    return (
        f"Pemeriksaan soundness menghasilkan N/A karena pemeriksaan tidak dapat diselesaikan ({error_message}). "
        "Status N/A berarti correctness formal belum terverifikasi oleh PM4Py pada eksekusi ini."
    )


def _run_soundness_subprocess(net: Any, im: Any, fm: Any, timeout_s: float) -> tuple[Any, float]:
    """Jalankan ``pm4py.check_soundness`` di subprocess terpisah agar timeout mencegah hang total."""
    try:
        from gui.workers import register_subprocess, unregister_subprocess
    except Exception:
        register_subprocess = lambda _p: None  # noqa: E731
        unregister_subprocess = lambda _p: None  # noqa: E731

    script = (
        "import json, pickle, sys, pm4py\n"
        "from core.model_evaluation import parse_soundness_return\n"
        "with open(sys.argv[1], 'rb') as f:\n"
        "    net, im, fm = pickle.load(f)\n"
        "raw = pm4py.check_soundness(net, im, fm)\n"
        "is_sound, msgs, diag = parse_soundness_return(raw)\n"
        "with open(sys.argv[2], 'w', encoding='utf-8') as out:\n"
        "    json.dump({'is_sound': is_sound, 'messages': msgs, 'diag': diag, 'raw_type': type(raw).__name__}, out)\n"
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        in_path = Path(tmpdir) / "model.pkl"
        out_path = Path(tmpdir) / "soundness.json"
        with open(in_path, "wb") as fh:
            pickle.dump((net, im, fm), fh)

        t0 = time.perf_counter()
        proc = subprocess.Popen(
            [sys.executable, "-c", script, str(in_path), str(out_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        register_subprocess(proc)
        try:
            _stdout, stderr = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            proc.wait(timeout=2)
            raise TimeoutError(
                f"pm4py.check_soundness (Woflan) melebihi batas waktu {timeout_s:.0f} detik "
                "(kemungkinan ledakan ruang keadaan pada graf ketercapaian Petri net berparalelisme tinggi)."
            ) from exc
        finally:
            unregister_subprocess(proc)

        dt = time.perf_counter() - t0
        if proc.returncode != 0 or not out_path.is_file():
            err_tail = (stderr or "").strip().splitlines()
            detail = err_tail[-1] if err_tail else f"exit code {proc.returncode}"
            raise RuntimeError(f"Subprocess soundness gagal: {detail}")

        payload = json.loads(out_path.read_text(encoding="utf-8"))
        return (bool(payload["is_sound"]), {"diagnostic_messages": payload["messages"], **payload["diag"]}), dt


def evaluate_soundness(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    timeout_s: Optional[float] = 25.0,
) -> SoundnessResult:
    """Periksa soundness melalui ``pm4py.check_soundness(net, im, fm)``."""
    n_places = len(getattr(net, "places", ()))
    n_trans = len(getattr(net, "transitions", ()))
    # Gunakan subprocess ber-timeout hanya untuk Petri net besar dan fungsi PM4Py asli (bukan mock unit test).
    is_native_pm4py = getattr(pm4py.check_soundness, "__module__", "").startswith("pm4py")
    use_subprocess = timeout_s is not None and is_native_pm4py and (n_places > 15 or n_trans > 25)

    t0 = time.perf_counter()
    try:
        if use_subprocess:
            raw_result, dt = _run_soundness_subprocess(net, initial_marking, final_marking, timeout_s)
        else:
            raw_result = pm4py.check_soundness(net, initial_marking, final_marking)
            dt = time.perf_counter() - t0

        is_sound, messages, diag = parse_soundness_return(raw_result)
        status = "Sound" if is_sound else "Not Sound"
        return SoundnessResult(
            status=status,
            is_sound=is_sound,
            raw_return_type=type(raw_result).__name__,
            diagnostic_messages=messages,
            diagnostics=diag,
            error_message="",
            duration_s=dt,
            interpretation=_soundness_interpretation(status, messages, ""),
        )
    except Exception as exc:
        dt = time.perf_counter() - t0
        err_msg = f"{type(exc).__name__}: {exc}"
        return SoundnessResult(
            status="N/A",
            is_sound=None,
            raw_return_type="error",
            diagnostic_messages=[],
            diagnostics={},
            error_message=err_msg,
            duration_s=dt,
            interpretation=_soundness_interpretation("N/A", [], err_msg),
        )


def _eval_fitness(log_df: Any, net: Any, im: Any, fm: Any) -> MetricResult:
    t0 = time.perf_counter()
    try:
        raw = pm4py.fitness_token_based_replay(log_df, net, im, fm)
        if not isinstance(raw, dict) or "log_fitness" not in raw:
            raise KeyError("Kunci 'log_fitness' tidak ditemukan pada hasil fitness_token_based_replay.")
        val = _validate_finite_float(raw["log_fitness"], "log_fitness")
        diag = {
            k: float(v) if isinstance(v, (int, float)) and math.isfinite(float(v)) else str(v)
            for k, v in raw.items()
            if k != "log_fitness"
        }
        return MetricResult(
            name="Fitness",
            pm4py_function="pm4py.fitness_token_based_replay(log, net, im, fm)['log_fitness']",
            parameters="default",
            value=val,
            status="OK",
            diagnostics=diag,
            duration_s=time.perf_counter() - t0,
            definition=DIMENSION_DEFINITIONS["Fitness"],
        )
    except Exception as exc:
        return MetricResult(
            name="Fitness",
            pm4py_function="pm4py.fitness_token_based_replay(log, net, im, fm)['log_fitness']",
            parameters="default",
            value=None,
            status="N/A",
            error_message=f"{type(exc).__name__}: {exc}",
            duration_s=time.perf_counter() - t0,
            definition=DIMENSION_DEFINITIONS["Fitness"],
        )


def _eval_scalar_metric(
    name: str,
    pm4py_function: str,
    fn: Callable[[], Any],
) -> MetricResult:
    t0 = time.perf_counter()
    try:
        raw = fn()
        val = _validate_finite_float(raw, name.lower())
        return MetricResult(
            name=name,
            pm4py_function=pm4py_function,
            parameters="default",
            value=val,
            status="OK",
            duration_s=time.perf_counter() - t0,
            definition=DIMENSION_DEFINITIONS[name],
        )
    except Exception as exc:
        return MetricResult(
            name=name,
            pm4py_function=pm4py_function,
            parameters="default",
            value=None,
            status="N/A",
            error_message=f"{type(exc).__name__}: {exc}",
            duration_s=time.perf_counter() - t0,
            definition=DIMENSION_DEFINITIONS[name],
        )


def build_evaluation_interpretation(
    algorithm_name: str,
    soundness: SoundnessResult,
    fitness: MetricResult,
    precision: MetricResult,
    generalization: MetricResult,
    simplicity: MetricResult,
) -> str:
    """Bangun interpretasi dinamis berdasarkan nilai metrik aktual dan trade-off antardimensi."""
    parts: list[str] = [f"Ringkasan Interpretasi ({algorithm_name}):"]

    if soundness.status == "Sound":
        parts.append("- Correctness: Model berstatus Sound (valid sebagai Workflow Net bebas deadlock/livelock).")
    elif soundness.status == "Not Sound":
        parts.append(
            "- Correctness: Model berstatus Not Sound. Hal ini menunjukkan adanya masalah struktur/aliran token "
            "(misalnya place tidak tertutup S-component atau potensi deadlock), sehingga perilaku formal model perlu dicermati."
        )
    else:
        parts.append(
            f"- Correctness: Pemeriksaan soundness menghasilkan N/A ({soundness.error_message})."
        )

    def _fmt(m: MetricResult) -> str:
        return f"{m.value:.4f}" if m.value is not None else f"N/A ({m.error_message})"

    parts.append(
        f"- Dimensi Kualitas: Fitness={_fmt(fitness)}, Precision={_fmt(precision)}, "
        f"Generalization={_fmt(generalization)}, Simplicity={_fmt(simplicity)}."
    )

    if fitness.value is not None and precision.value is not None:
        if fitness.value >= 0.90 and precision.value < 0.50:
            parts.append(
                "- Trade-off Fitness vs Precision: Fitness sangat tinggi namun precision rendah menunjukkan model "
                "dapat memutar ulang hampir seluruh log, tetapi terlalu permisif (underfitting: mengizinkan banyak jalur tambahan)."
            )
        elif fitness.value < 0.50 and precision.value >= 0.40:
            parts.append(
                "- Trade-off Fitness vs Precision: Fitness rendah sementara precision lebih tinggi menunjukkan model "
                "terlalu kaku/ketat terhadap variasi log nyata sehingga banyak trace membutuhkan perbaikan token saat replay."
            )
        elif fitness.value >= 0.85 and precision.value >= 0.70:
            parts.append(
                "- Trade-off Fitness vs Precision: Model memiliki keseimbangan baik antara kemampuan memutar ulang log "
                "dan pembatasan perilaku di luar log."
            )
        else:
            parts.append(
                "- Trade-off Fitness vs Precision: Terdapat ruang kompromi antara cakupan perilaku log (fitness) "
                "dan keketatan perilaku yang diizinkan model (precision)."
            )

    if generalization.value is not None and simplicity.value is not None:
        parts.append(
            f"- Generalization ({generalization.value:.4f}) & Simplicity ({simplicity.value:.4f}): "
            "Generalization mengukur ketahanan model terhadap varian baru berdasarkan frekuensi penggunaan elemen saat replay, "
            "sedangkan simplicity mencerminkan ringkasnya jumlah place, transition, dan arc. Model dengan banyak silent transition "
            "atau percabangan paralel umumnya memiliki simplicity lebih rendah dibanding model minimalis."
        )

    parts.append(f"- Catatan Metodologis: {SOUNDNESS_EXPLANATION}")
    return "\n".join(parts)


def evaluate_model(
    discovery: DiscoveryResult,
    soundness_timeout_s: Optional[float] = 25.0,
    progress: Optional[Callable[[str], None]] = None,
) -> EvaluationResult:
    """Evaluasi soundness dan 4 dimensi kualitas model secara independen menggunakan PM4Py."""
    say = progress or (lambda _msg: None)
    net = discovery.net
    im = discovery.initial_marking
    fm = discovery.final_marking
    log_df = discovery.prepared_log.df

    say("Memeriksa soundness (pm4py.check_soundness)...")
    soundness = evaluate_soundness(net, im, fm, timeout_s=soundness_timeout_s)

    say("Menghitung Fitness (pm4py.fitness_token_based_replay)...")
    fitness = _eval_fitness(log_df, net, im, fm)

    say("Menghitung Precision (pm4py.precision_token_based_replay)...")
    precision = _eval_scalar_metric(
        "Precision",
        "pm4py.precision_token_based_replay(log, net, im, fm)",
        lambda: pm4py.precision_token_based_replay(log_df, net, im, fm),
    )

    say("Menghitung Generalization (pm4py.generalization_tbr)...")
    generalization = _eval_scalar_metric(
        "Generalization",
        "pm4py.generalization_tbr(log, net, im, fm)",
        lambda: pm4py.generalization_tbr(log_df, net, im, fm),
    )

    say("Menghitung Simplicity (pm4py.simplicity_petri_net)...")
    simplicity = _eval_scalar_metric(
        "Simplicity",
        "pm4py.simplicity_petri_net(net, im, fm)",
        lambda: pm4py.simplicity_petri_net(net, im, fm),
    )

    metric_statuses = [fitness.status, precision.status, generalization.status, simplicity.status]
    sound_ok = soundness.status in ("Sound", "Not Sound")
    n_ok = sum(1 for s in metric_statuses if s == "OK") + (1 if sound_ok else 0)
    if n_ok == 5:
        overall_status = "Evaluation Completed"
    elif n_ok == 0:
        overall_status = "Failed"
    else:
        overall_status = "Partial Failure"

    interpretation = build_evaluation_interpretation(
        discovery.algorithm_name,
        soundness,
        fitness,
        precision,
        generalization,
        simplicity,
    )

    return EvaluationResult(
        run_id=discovery.run_id,
        log_generation_id=discovery.log_generation_id,
        dataset_name=discovery.dataset_name,
        log_fingerprint=discovery.log_fingerprint,
        algorithm_key=discovery.algorithm_key,
        algorithm_name=discovery.algorithm_name,
        pm4py_version=discovery.pm4py_version,
        evaluated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        soundness=soundness,
        fitness=fitness,
        precision=precision,
        generalization=generalization,
        simplicity=simplicity,
        overall_status=overall_status,
        interpretation=interpretation,
    )
