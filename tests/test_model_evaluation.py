from pathlib import Path

import pm4py
import pytest

from core.log_loader import load_log
from core.model_evaluation import evaluate_model, evaluate_soundness, parse_soundness_return
from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_INDUCTIVE, discover_petri_net

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"
SAMPLE_XES = Path(__file__).resolve().parent.parent / "sample_data" / "sample_log.xes"


def test_parse_soundness_return_handles_bool_and_tuple_correctly():
    assert parse_soundness_return(True) == (True, [], {})
    assert parse_soundness_return(False) == (False, [], {})

    # Tuple dengan False TIDAK boleh dianggap True oleh bool(tuple)!
    is_sound, msgs, diag = parse_soundness_return(
        (False, {"diagnostic_messages": ["Petri net unsound."]})
    )
    assert is_sound is False
    assert msgs == ["Petri net unsound."]
    assert "diagnostic_messages" in diag

    is_sound_t, msgs_t, _ = parse_soundness_return(
        (True, {"diagnostic_messages": ["All tasks are live."]})
    )
    assert is_sound_t is True
    assert msgs_t == ["All tasks are live."]


def test_soundness_on_real_sound_and_not_sound_models():
    sample = load_log(str(SAMPLE_XES))
    alpha_sample = discover_petri_net(sample, ALGORITHM_ALPHA)
    s_alpha = evaluate_soundness(alpha_sample.net, alpha_sample.initial_marking, alpha_sample.final_marking)
    assert s_alpha.status == "Not Sound"
    assert s_alpha.is_sound is False

    gen = load_log(str(GENERAL_LOG))
    ind_gen = discover_petri_net(gen, ALGORITHM_INDUCTIVE)
    s_ind = evaluate_soundness(ind_gen.net, ind_gen.initial_marking, ind_gen.final_marking)
    assert s_ind.status == "Sound"
    assert s_ind.is_sound is True


def test_soundness_exception_returns_na(monkeypatch):
    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_ALPHA)

    def boom(*_args, **_kwargs):
        raise RuntimeError("Woflan failure")

    monkeypatch.setattr(pm4py, "check_soundness", boom)
    res = evaluate_soundness(disc.net, disc.initial_marking, disc.final_marking)
    assert res.status == "N/A"
    assert res.is_sound is None
    assert "Woflan failure" in res.error_message


def test_evaluate_model_matches_direct_pm4py_apis():
    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_INDUCTIVE)
    ev = evaluate_model(disc)

    direct_fit = pm4py.fitness_token_based_replay(
        disc.prepared_log.df, disc.net, disc.initial_marking, disc.final_marking
    )["log_fitness"]
    direct_prec = pm4py.precision_token_based_replay(
        disc.prepared_log.df, disc.net, disc.initial_marking, disc.final_marking
    )
    direct_gen = pm4py.generalization_tbr(
        disc.prepared_log.df, disc.net, disc.initial_marking, disc.final_marking
    )
    direct_simp = pm4py.simplicity_petri_net(disc.net, disc.initial_marking, disc.final_marking)

    assert ev.overall_status == "Evaluation Completed"
    assert ev.fitness.value == pytest.approx(direct_fit)
    assert ev.precision.value == pytest.approx(direct_prec)
    assert ev.generalization.value == pytest.approx(direct_gen)
    assert ev.simplicity.value == pytest.approx(direct_simp)


def test_independent_metric_failure_and_nan_handling_never_turn_into_zero(monkeypatch):
    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_INDUCTIVE)

    monkeypatch.setattr(
        pm4py,
        "precision_token_based_replay",
        lambda *_a, **_k: (_ for _ in ()).throw(ValueError("Precision unavailable")),
    )
    monkeypatch.setattr(pm4py, "generalization_tbr", lambda *_a, **_k: float("nan"))
    # Nilai 0.0 yang sah tetap dipertahankan sebagai 0.0 (bukan N/A)
    monkeypatch.setattr(pm4py, "simplicity_petri_net", lambda *_a, **_k: 0.0)

    ev = evaluate_model(disc)
    assert ev.overall_status == "Partial Failure"
    assert ev.fitness.status == "OK" and ev.fitness.value is not None
    assert ev.precision.status == "N/A" and ev.precision.value is None
    assert "Precision unavailable" in ev.precision.error_message
    assert ev.generalization.status == "N/A" and ev.generalization.value is None
    assert ev.simplicity.status == "OK" and ev.simplicity.value == 0.0
