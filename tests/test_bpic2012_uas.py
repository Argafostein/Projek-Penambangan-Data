from pathlib import Path

from core.log_loader import load_log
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


def _synthetic_bpic2012_xes() -> str:
    # 7 cases untuk menguji semua boundary A.1 - A.7 secara hand-calculated
    return """<?xml version="1.0" encoding="UTF-8" ?>
<log xes.version="1.0" xmlns="http://www.xes-standard.org/">
  <trace>
    <string key="concept:name" value="C_10000_APPROVED_NO_O"/>
    <int key="AMOUNT_REQ" value="10000"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-01T00:30:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_PREACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-01T01:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_APPROVED"/><string key="lifecycle:transition" value="complete"/><date key="time:timestamp" value="2011-12-02T09:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_APPROVED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-12-02T09:05:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="C_20000_APPROVED_WITH_O"/>
    <int key="AMOUNT_REQ" value="20000"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-10T10:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="O_ACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-10T11:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_APPROVED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-11-10T12:00:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="C_15000_DECLINED_1"/>
    <int key="AMOUNT_REQ" value="15000"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-15T10:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_PREACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-15T10:05:00.000+01:00"/></event>
    <event><string key="concept:name" value="W_Handle"/><string key="lifecycle:transition" value="START"/><date key="time:timestamp" value="2011-10-15T10:06:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_DECLINED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-15T10:10:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="C_9999_DECLINED_2"/>
    <int key="AMOUNT_REQ" value="9999"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-16T10:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_PREACCEPTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-16T10:05:00.000+01:00"/></event>
    <event><string key="concept:name" value="W_Handle"/><string key="lifecycle:transition" value="SCHEDULE"/><date key="time:timestamp" value="2011-10-16T10:06:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_DECLINED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-10-16T10:10:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="C_20001_CANCELLED_DUP"/>
    <int key="AMOUNT_REQ" value="20001"/>
    <event><string key="concept:name" value="A_SUBMITTED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-12-01T00:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_CANCELLED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-12-01T01:00:00.000+01:00"/></event>
    <event><string key="concept:name" value="A_CANCELLED"/><string key="lifecycle:transition" value="COMPLETE"/><date key="time:timestamp" value="2011-12-01T02:00:00.000+01:00"/></event>
  </trace>
  <trace>
    <string key="concept:name" value="C_EMPTY_AFTER_A1"/>
    <string key="AMOUNT_REQ" value="invalid_num"/>
    <event><string key="concept:name" value="X_A_NOT_PREFIX"/><date key="time:timestamp" value="2011-11-20T09:00:00.000+01:00"/></event>
  </trace>
</log>
"""


def test_uas_a1_through_a7_and_independence(tmp_path: Path):
    src = tmp_path / "bpic2012_synth.xes"
    src.write_text(_synthetic_bpic2012_xes(), encoding="utf-8")
    orig = load_log(str(src))
    orig_fp = orig.fingerprint

    # A.1
    a1 = run_a1_activity_filter(orig, prefix="A_")
    assert a1.after_stats["cases"] == 5  # C_EMPTY_AFTER_A1 dibuang
    assert "X_A_NOT_PREFIX" not in set(a1.filtered_df["activity"])
    assert a1.numerator == 1  # C_20001_CANCELLED_DUP punya 2 A_CANCELLED -> 1 case
    assert a1.extra["cancelled_event_count"] == 2

    a_xes = tmp_path / "BPIC2012_A.xes"
    export_log_to_xes(a1.filtered_log, str(a_xes))
    a_only = load_log(str(a_xes))

    # A.2
    a2 = run_a2_lifecycle_filter(orig)
    assert set(a2.extra["missing_activities"]) == {"W_Handle", "X_A_NOT_PREFIX"}
    assert a2.extra["removed_events"] == 3  # START, SCHEDULE, empty lifecycle

    # A.3
    a3 = run_a3_amount_req_filter(orig, 10000.0, 20000.0)
    assert set(a3.case_ids) == {"C_10000_APPROVED_NO_O", "C_20000_APPROVED_WITH_O", "C_15000_DECLINED_1"}
    assert a3.numerator == 2
    assert a3.denominator == 3
    assert abs(a3.percentage - (2 / 3 * 100.0)) < 1e-6
    assert "C_EMPTY_AFTER_A1" in a3.extra["amount_req_diagnostics"]["invalid_values"]

    # A.4
    a4 = run_a4_approved_without_o_accepted(orig)
    assert a4.extra["approved_total"] == 2
    assert a4.extra["with_o_accepted_count"] == 1
    assert a4.extra["without_o_accepted_count"] == 1
    assert a4.extra["without_o_accepted_ids"] == ["C_10000_APPROVED_NO_O"]

    # A.5 (wajib dari BPIC2012_A.xes)
    a5 = run_a5_start_end_filter(a_only, "A_SUBMITTED", "A_DECLINED")
    assert set(a5.case_ids) == {"C_15000_DECLINED_1", "C_9999_DECLINED_2"}
    assert a5.numerator == 2  # keduanya punya A_PREACCEPTED

    # A.6
    a6 = run_a6_time_filter_november_2011(orig)
    assert set(a6.case_ids) == {"C_10000_APPROVED_NO_O", "C_20000_APPROVED_WITH_O", "C_EMPTY_AFTER_A1"}
    assert a6.numerator == 1  # C_10000_APPROVED_NO_O punya event di Desember

    # A.7 (dari 6 case ada 5 distinct variant karena C_15000_DECLINED_1 dan C_9999_DECLINED_2 satu variant)
    a7 = run_a7_top_variants_filter(orig, top_k=5)
    assert a7.after_stats["cases"] == 6
    assert a7.variant_analysis.total_variants == 5
    assert a7.numerator == 2  # C_15000_DECLINED_1 dan C_9999_DECLINED_2
    assert abs(a7.percentage - (2 / 6 * 100.0)) < 1e-6

    a7_top2 = run_a7_top_variants_filter(orig, top_k=2)
    assert a7_top2.variant_analysis.total_variants == 2
    assert a7_top2.after_stats["cases"] == 3  # V1 (2 cases) + V2 (1 case)

    # Independensi urutan eksekusi
    a2_again = run_a2_lifecycle_filter(orig)
    a1_again = run_a1_activity_filter(orig, prefix="A_")
    assert a1_again.after_stats == a1.after_stats
    assert a2_again.after_stats == a2.after_stats
    assert orig.fingerprint == orig_fp
