import gzip
from pathlib import Path

import pandas as pd
import pytest

from core.log_loader import LogLoadError, build_log_data, load_log
from helpers import make_log, xes_text

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_load_valid_xes(tmp_path):
    cases = {
        "C1": [("A_Create", "complete", "User_1"), ("O_Accepted", "complete", "")],
        "C2": [("A_Create", "complete", None)],
    }
    log = load_log(write(tmp_path, "ok.xes", xes_text(cases)))
    assert (log.n_cases, log.n_events) == (2, 3)
    assert log.has_lifecycle and log.has_resource
    assert list(log.df["position"]) == [1, 2, 1]
    assert log.df["resource"].isna().tolist() == [False, True, True]  # resource kosong -> NaN
    assert "concept:name" in log.attributes
    assert log.n_activities == 2
    assert log.activities == ["A_Create", "O_Accepted"]
    assert len(log.fingerprint) == 64


def test_load_valid_xes_gz(tmp_path):
    cases = {
        "G1": [("Start", None, None), ("End", None, None)],
        "G2": [("Start", None, None)],
    }
    gz_path = tmp_path / "compressed.xes.gz"
    with gzip.open(gz_path, "wt", encoding="utf-8") as fh:
        fh.write(xes_text(cases))
    log = load_log(str(gz_path))
    assert (log.n_cases, log.n_events, log.n_activities) == (2, 3, 2)
    assert not log.has_lifecycle and not log.has_resource


def test_file_not_found():
    with pytest.raises(LogLoadError, match="tidak ditemukan"):
        load_log("/tidak/ada.xes")


def test_wrong_extension(tmp_path):
    with pytest.raises(LogLoadError, match=".xes"):
        load_log(write(tmp_path, "x.txt", "halo"))


def test_missing_timestamp(tmp_path):
    text = xes_text({"C1": [("A", "complete", None)]}, with_timestamp=False)
    with pytest.raises(LogLoadError, match="time:timestamp"):
        load_log(write(tmp_path, "nots.xes", text))


def test_corrupted_file(tmp_path):
    with pytest.raises(LogLoadError):
        load_log(write(tmp_path, "rusak.xes", "<log><trace><event>"))


def test_empty_log_rejected():
    with pytest.raises(LogLoadError, match="kosong"):
        build_log_data(pd.DataFrame())


def test_blank_case_id_and_activity_rejected():
    df_bad_case = pd.DataFrame([
        {
            "case:concept:name": "   ",
            "concept:name": "Act_A",
            "time:timestamp": "2025-01-01T08:00:00Z",
        }
    ])
    with pytest.raises(LogLoadError, match="case ID"):
        build_log_data(df_bad_case)

    df_bad_act = pd.DataFrame([
        {
            "case:concept:name": "C1",
            "concept:name": "  ",
            "time:timestamp": "2025-01-01T08:00:00Z",
        }
    ])
    with pytest.raises(LogLoadError, match="aktivitas"):
        build_log_data(df_bad_act)


def test_optional_columns_absent():
    log = make_log({"A": [("X", None, None)]})
    assert not log.has_lifecycle and not log.has_resource


def test_case_trace_order():
    log = make_log({"A": ["X", "Y", "Z"], "B": ["Q"]})
    t = log.case_trace("A")
    assert list(t["activity"]) == ["X", "Y", "Z"] and list(t["position"]) == [1, 2, 3]


def test_general_non_bpic17_log_with_identical_timestamps_and_single_event():
    log = load_log(str(GENERAL_LOG))
    assert log.n_cases == 4
    assert log.n_events == 16
    assert log.n_activities == 5
    assert not log.has_lifecycle and not log.has_resource
    t1 = log.case_trace("PAT_01")
    assert list(t1["activity"])[:2] == ["Register_Patient", "Triage"]
    assert t1["timestamp"].iloc[0] == t1["timestamp"].iloc[1]
    assert len(log.case_trace("PAT_04")) == 1
