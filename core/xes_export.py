"""Utilitas ekspor event log ke format XES resmi PM4Py dan validasi round-trip."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pm4py

from core.log_loader import (
    COLUMN_MAP,
    INTERNAL_META_COLUMNS,
    LogData,
    LogLoadError,
    extract_case_amount_req,
    load_log,
)

REVERSE_COLUMN_MAP = {v: k for k, v in COLUMN_MAP.items()}


@dataclass(frozen=True)
class XesRoundTripReport:
    """Hasil validasi round-trip ekspor -> impor ulang XES."""

    exported_path: str
    valid: bool
    cases_match: bool
    events_match: bool
    sequences_match: bool
    attributes_match: bool
    semantic_fingerprint_match: bool
    details: str


def log_to_pm4py_dataframe(log: LogData) -> pd.DataFrame:
    """Konversi ``LogData`` menjadi DataFrame PM4Py dengan seluruh atribut case & event."""
    if log is None or log.df is None or log.df.empty:
        raise LogLoadError("Tidak dapat mengekspor log kosong ke XES.")

    ordered = log.df.sort_values(["case_id", "timestamp", "position"], kind="mergesort").copy()

    # Gunakan timestamp asli jika tersedia dalam format ISO agar zona waktu tetap terjaga bila didukung
    export_df = pd.DataFrame(index=ordered.index)
    export_df["case:concept:name"] = ordered["case_id"].astype(str)
    export_df["concept:name"] = ordered["activity"].astype(str)
    export_df["time:timestamp"] = ordered["timestamp"]

    if "lifecycle" in ordered.columns and ordered["lifecycle"].notna().any():
        export_df["lifecycle:transition"] = ordered["lifecycle"]
    if "resource" in ordered.columns and ordered["resource"].notna().any():
        export_df["org:resource"] = ordered["resource"]

    # Pertahankan atribut tambahan (case:AMOUNT_REQ, event attributes, dll.)
    skip_cols = set(REVERSE_COLUMN_MAP.keys()) | INTERNAL_META_COLUMNS
    for col in ordered.columns:
        if col in skip_cols:
            continue
        if col == "AMOUNT_REQ" and "case:AMOUNT_REQ" not in export_df.columns:
            export_df["case:AMOUNT_REQ"] = ordered[col]
        elif col not in export_df.columns:
            export_df[str(col)] = ordered[col]

    return pm4py.format_dataframe(
        export_df,
        case_id="case:concept:name",
        activity_key="concept:name",
        timestamp_key="time:timestamp",
    )


def export_log_to_xes(log: LogData, path: str) -> str:
    """Ekspor ``LogData`` ke file ``.xes`` atau ``.xes.gz`` via ``pm4py.write_xes``."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pm_df = log_to_pm4py_dataframe(log)
    pm4py.write_xes(pm_df, str(out))
    return str(out)


def validate_xes_roundtrip(original_log: LogData, exported_path: str) -> XesRoundTripReport:
    """Impor ulang file XES hasil ekspor lalu verifikasi konsistensi semantik dan atribut."""
    reimported = load_log(exported_path, source_label=f"Reimported ({Path(exported_path).name})")

    orig_cases = set(original_log.df["case_id"].astype(str).unique())
    re_cases = set(reimported.df["case_id"].astype(str).unique())
    cases_match = orig_cases == re_cases
    events_match = original_log.n_events == reimported.n_events

    def _seq_map(ld: LogData) -> dict[str, list[str]]:
        ordered = ld.df.sort_values(["case_id", "timestamp", "position"], kind="mergesort")
        return {
            str(cid): grp["activity"].astype(str).tolist()
            for cid, grp in ordered.groupby("case_id", sort=False)
        }

    sequences_match = _seq_map(original_log) == _seq_map(reimported)

    attrs_match = True
    if original_log.has_amount_req:
        orig_amt, _ = extract_case_amount_req(original_log.df)
        re_amt, _ = extract_case_amount_req(reimported.df)
        attrs_match = orig_amt == re_amt
    if original_log.has_lifecycle:
        attrs_match = attrs_match and reimported.has_lifecycle

    # Semantic fingerprint berdasarkan (case_id, activity, timestamp UTC, sequence order)
    def _sem_fp(ld: LogData) -> list[tuple[str, str, str]]:
        ordered = ld.df.sort_values(["case_id", "timestamp", "position"], kind="mergesort")
        return list(
            zip(
                ordered["case_id"].astype(str),
                ordered["activity"].astype(str),
                ordered["timestamp"].dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            )
        )

    sem_match = _sem_fp(original_log) == _sem_fp(reimported)
    valid = cases_match and events_match and sequences_match and attrs_match and sem_match

    details = (
        f"Cases: {len(orig_cases)} vs {len(re_cases)} ({'OK' if cases_match else 'MISMATCH'}) | "
        f"Events: {original_log.n_events} vs {reimported.n_events} ({'OK' if events_match else 'MISMATCH'}) | "
        f"Sequences: {'OK' if sequences_match else 'MISMATCH'} | "
        f"Attributes: {'OK' if attrs_match else 'MISMATCH'} | "
        f"Semantic FP: {'OK' if sem_match else 'MISMATCH'}"
    )
    return XesRoundTripReport(
        exported_path=str(exported_path),
        valid=valid,
        cases_match=cases_match,
        events_match=events_match,
        sequences_match=sequences_match,
        attributes_match=attrs_match,
        semantic_fingerprint_match=sem_match,
        details=details,
    )
