from pathlib import Path

import pandas as pd

from core.log_loader import load_log
from core.pm4py_adapter import prepare_pm4py_log, subset_log_by_cases

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"


def test_adapter_preserves_original_dataframe_and_identical_timestamp_order():
    log = load_log(str(GENERAL_LOG))
    original_cols = list(log.df.columns)
    original_snapshot = log.df.copy()

    prep1 = prepare_pm4py_log(log)
    prep2 = prepare_pm4py_log(log)

    # LogData.df tidak berubah in-place
    assert list(log.df.columns) == original_cols
    pd.testing.assert_frame_equal(log.df, original_snapshot)

    # Deterministik dan mempertahankan posisi asli pada timestamp identik
    assert prep1.fingerprint == prep2.fingerprint
    pat1 = prep1.df[prep1.df["case:concept:name"] == "PAT_01"]
    assert list(pat1["concept:name"]) == [
        "Register_Patient",
        "Triage",
        "Lab_Test",
        "Doctor_Consult",
        "Discharge",
    ]
    assert prep1.n_cases == 4
    assert prep1.n_events == 16
    assert prep1.n_activities == 5
    assert prep1.scope_label == "Full Log"


def test_subset_log_by_cases_keeps_whole_traces():
    log = load_log(str(GENERAL_LOG))
    sub = subset_log_by_cases(log, ["PAT_01", "PAT_04"], label="subset_2_cases")
    assert sub.n_cases == 2
    assert sub.n_events == 6
    prep = prepare_pm4py_log(sub, scope_label="Subset (2 cases)")
    assert prep.n_cases == 2
    assert prep.n_events == 6
    assert prep.fingerprint != prepare_pm4py_log(log).fingerprint
