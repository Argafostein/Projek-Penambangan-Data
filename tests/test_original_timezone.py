import gzip
from pathlib import Path

from core.log_loader import load_log
from core.uas_bpic2012 import run_a6_time_filter_november_2011


def _build_tz_xes() -> str:
    return """<?xml version="1.0" encoding="UTF-8" ?>
<log xes.version="1.0" xmlns="http://www.xes-standard.org/">
  <trace>
    <string key="concept:name" value="CASE_NOV_TZ_SHIFT"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-01T00:30:00.000+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_DECLINED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-12-01T00:00:00.000+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_NOV_EXACT_START_CROSS_YEAR"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-01T00:00:00.000+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_ACCEPTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2012-01-05T10:00:00.000+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_NOV_ONLY"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-15T12:00:00.000+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_CANCELLED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-30T23:59:59.000+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_DEC_BOUNDARY_EXCLUDED"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-12-01T00:00:00.000+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_OCT_EXCLUDED"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-31T23:59:59.000+01:00"/>
    </event>
  </trace>
</log>
"""


def test_original_timezone_preserved_and_a6_boundaries(tmp_path: Path):
    xes_gz = tmp_path / "tz_test.xes.gz"
    with gzip.open(xes_gz, "wt", encoding="utf-8") as fh:
        fh.write(_build_tz_xes())

    log = load_log(str(xes_gz))
    assert log.has_original_timezone is True

    # Pastikan 2011-11-01T00:30:00.000+01:00 menjadi 2011-10-31 23:30 UTC namun lokal tetap 2011-11-01 00:30
    row0 = log.df[log.df["case_id"] == "CASE_NOV_TZ_SHIFT"].iloc[0]
    assert row0["timestamp"].month == 10
    assert row0["original_local_timestamp"].month == 11
    assert row0["original_tz_offset"] == "+01:00"

    res = run_a6_time_filter_november_2011(log)
    assert set(res.case_ids) == {"CASE_NOV_TZ_SHIFT", "CASE_NOV_EXACT_START_CROSS_YEAR", "CASE_NOV_ONLY"}
    assert res.after_stats["cases"] == 3
    # Seluruh event termasuk Desember 2011 dan Januari 2012 tetap dipertahankan (2 + 2 + 2 = 6)
    assert res.after_stats["events"] == 6
    assert set(res.extra["cases_after_november_ids"]) == {
        "CASE_NOV_TZ_SHIFT",
        "CASE_NOV_EXACT_START_CROSS_YEAR",
    }
    assert res.numerator == 2
    assert res.denominator == 3
