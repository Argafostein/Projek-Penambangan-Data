from pathlib import Path

from core.log_loader import load_log
from core.uas_bpic2012 import run_a1_activity_filter
from core.xes_export import export_log_to_xes, validate_xes_roundtrip


def test_xes_export_and_roundtrip_validation(tmp_path: Path):
    xes_content = """<?xml version="1.0" encoding="UTF-8" ?>
<log xes.version="1.0" xmlns="http://www.xes-standard.org/">
  <trace>
    <string key="concept:name" value="C1"/>
    <int key="AMOUNT_REQ" value="15000"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-01T10:00:00.000+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="O_SELECTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-01T10:05:00.000+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_CANCELLED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-01T10:10:00.000+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C2"/>
    <int key="AMOUNT_REQ" value="25000"/>
    <event>
      <string key="concept:name" value="O_CREATED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-11-02T09:00:00.000+01:00"/>
    </event>
  </trace>
</log>
"""
    src = tmp_path / "orig.xes"
    src.write_text(xes_content, encoding="utf-8")
    orig_log = load_log(str(src))

    a1 = run_a1_activity_filter(orig_log, prefix="A_")
    assert a1.filtered_log is not None
    out_path = tmp_path / "BPIC2012_A.xes"
    export_log_to_xes(a1.filtered_log, str(out_path))
    assert out_path.is_file()

    report = validate_xes_roundtrip(a1.filtered_log, str(out_path))
    assert report.valid is True
    assert report.cases_match is True
    assert report.events_match is True
    assert report.sequences_match is True
    assert report.attributes_match is True
    assert report.semantic_fingerprint_match is True
