"""Adapter reusable untuk menyiapkan event log Tahap 1 menjadi representasi resmi PM4Py.

Kebijakan preprocessing deterministik:
1. Tidak mengubah ``LogData.df`` secara in-place.
2. Tidak melakukan filtering lifecycle, sampling trace, atau penghapusan aktivitas langka.
3. Mengurutkan event secara deterministik berdasarkan ``(case_id, timestamp, position)`` dengan
   algoritma stabil (``mergesort``) sehingga urutan ``position`` asli pada file XES tetap terjaga
   ketika timestamp identik.
4. Memetakan kolom standar ke atribut XES resmi PM4Py (``case:concept:name``, ``concept:name``,
   ``time:timestamp``, serta opsional ``lifecycle:transition`` dan ``org:resource`` jika tersedia).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Optional, Sequence

import pandas as pd
import pm4py

from core.log_loader import LogData, LogLoadError

PREPROCESSING_POLICY = (
    "Full event log tanpa filtering lifecycle, tanpa sampling, dan tanpa penghapusan aktivitas langka; "
    "urutan event deterministik berdasarkan (case_id, timestamp UTC, position asli XES) menggunakan stable mergesort; "
    "diformat melalui pm4py.format_dataframe()."
)


@dataclass(eq=False)
class PreparedPM4PyLog:
    """Representasi event log siap pakai bagi discovery dan evaluasi PM4Py."""

    source: LogData
    df: pd.DataFrame
    dataset_name: str
    n_cases: int
    n_events: int
    n_activities: int
    activities: list[str]
    fingerprint: str
    preprocessing_policy: str
    scope_label: str
    pm4py_version: str


def compute_pm4py_df_fingerprint(df: pd.DataFrame) -> str:
    """Hitung SHA-256 deterministik atas DataFrame PM4Py (case, activity, timestamp)."""
    h = hashlib.sha256()
    for cid, act, ts in zip(
        df["case:concept:name"].astype(str),
        df["concept:name"].astype(str),
        df["time:timestamp"].astype(str),
    ):
        h.update(f"{cid}\t{act}\t{ts}\n".encode("utf-8"))
    return h.hexdigest()


def prepare_pm4py_log(
    log: LogData,
    scope_label: str = "Full Log",
) -> PreparedPM4PyLog:
    """Konversi ``LogData`` menjadi ``PreparedPM4PyLog`` yang konsisten bagi Alpha & Inductive Miner."""
    if log is None or log.df is None or log.df.empty:
        raise LogLoadError("Event log kosong atau belum dimuat.")

    # Salin kolom yang diperlukan tanpa menyentuh LogData.df secara in-place.
    ordered = log.df.sort_values(["case_id", "timestamp", "position"], kind="mergesort")

    data = {
        "case:concept:name": ordered["case_id"].astype(str).to_numpy(),
        "concept:name": ordered["activity"].astype(str).to_numpy(),
        "time:timestamp": ordered["timestamp"].to_numpy(),
    }
    if log.has_lifecycle and "lifecycle" in ordered.columns:
        data["lifecycle:transition"] = ordered["lifecycle"].to_numpy()
    if log.has_resource and "resource" in ordered.columns:
        data["org:resource"] = ordered["resource"].to_numpy()

    raw_pm4py_df = pd.DataFrame(data)
    formatted_df = pm4py.format_dataframe(
        raw_pm4py_df,
        case_id="case:concept:name",
        activity_key="concept:name",
        timestamp_key="time:timestamp",
    )

    activities = sorted(str(a) for a in formatted_df["concept:name"].unique())
    fingerprint = compute_pm4py_df_fingerprint(formatted_df)

    return PreparedPM4PyLog(
        source=log,
        df=formatted_df,
        dataset_name=log.file_name,
        n_cases=int(formatted_df["case:concept:name"].nunique()),
        n_events=int(len(formatted_df)),
        n_activities=len(activities),
        activities=activities,
        fingerprint=fingerprint,
        preprocessing_policy=PREPROCESSING_POLICY,
        scope_label=scope_label,
        pm4py_version=str(pm4py.__version__),
    )


def subset_log_by_cases(
    log: LogData,
    case_ids: Sequence[str],
    label: Optional[str] = None,
) -> LogData:
    """Buat subset LogData berbasis case utuh (tidak pernah memotong event di tengah trace)."""
    target_set = {str(c) for c in case_ids}
    if not target_set:
        raise LogLoadError("Daftar case_ids untuk subset tidak boleh kosong.")
    sub_df = log.df[log.df["case_id"].isin(target_set)].copy().reset_index(drop=True)
    if sub_df.empty:
        raise LogLoadError("Tidak ada case yang cocok untuk subset.")
    suffix = label or f"subset_{sub_df['case_id'].nunique()}_cases"
    return LogData(
        path=f"{log.path} [{suffix}]",
        df=sub_df,
        attributes=list(log.attributes),
        has_lifecycle=bool(sub_df["lifecycle"].notna().any()),
        has_resource=bool(sub_df["resource"].notna().any()),
        source_label=suffix,
        has_original_timezone=log.has_original_timezone,
        has_amount_req=log.has_amount_req,
        case_attributes=list(log.case_attributes),
        event_attributes=list(log.event_attributes),
    )
