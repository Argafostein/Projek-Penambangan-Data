"""Engine umum Event Log Filtering (event-level dan case-level) tanpa mutasi log asli."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import pandas as pd

from core.lifecycle import is_complete_series
from core.log_loader import LogData, extract_case_amount_req
from core.variants import VariantAnalysis, compute_variants_from_df


@dataclass(eq=False)
class FilterResult:
    """Hasil terstruktur satu operasi filtering beserta statistik, variant, dan bukti analisis."""

    filter_id: str
    filter_name: str
    source_label: str
    source_fingerprint: str
    filter_rule: str
    parameters: dict[str, Any]
    scope_type: str  # "event" atau "case"
    before_stats: dict[str, int]
    after_stats: dict[str, int]
    filtered_log: Optional[LogData]
    filtered_df: pd.DataFrame
    case_ids: list[str]
    activity_table: pd.DataFrame
    variant_analysis: VariantAnalysis
    analysis_question: str
    analysis_answer: str
    numerator: Optional[int] = None
    denominator: Optional[int] = None
    percentage: Optional[float] = None
    evidence_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    evidence_map: dict[str, dict[str, Any]] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_explorer_result(self) -> dict[str, Any]:
        """Konversi ke format dict yang dipahami CaseExplorer."""
        return {
            "exercise": f"{self.filter_id} ({self.filter_name})",
            "title": f"{self.filter_id} — {self.filter_name}",
            "case_count": self.after_stats["cases"],
            "case_ids": list(self.case_ids),
            "filter_rule": self.filter_rule,
            "evidence": dict(self.evidence_map),
            "metrics": {
                "numerator": self.numerator,
                "denominator": self.denominator,
                "percentage": self.percentage,
            },
            "scope_type": self.scope_type,
            "filtered_log": self.filtered_log,
        }


def compute_log_stats(df: pd.DataFrame, variant_analysis: Optional[VariantAnalysis] = None) -> dict[str, int]:
    if df is None or df.empty:
        return {"cases": 0, "events": 0, "activities": 0, "variants": 0}
    va = variant_analysis or compute_variants_from_df(df)
    return {
        "cases": int(df["case_id"].nunique()),
        "events": int(len(df)),
        "activities": int(df["activity"].nunique()),
        "variants": int(va.total_variants),
    }


def build_filtered_log_data(
    source_log: LogData,
    filtered_df: pd.DataFrame,
    label: str,
) -> Optional[LogData]:
    """Bangun LogData baru dari hasil filtering tanpa menyentuh source_log.df."""
    if filtered_df is None or filtered_df.empty:
        return None
    sub = filtered_df.copy().reset_index(drop=True)
    return LogData(
        path=f"{source_log.path} [{label}]",
        df=sub,
        attributes=list(source_log.attributes),
        has_lifecycle=bool(sub["lifecycle"].notna().any()) if "lifecycle" in sub.columns else False,
        has_resource=bool(sub["resource"].notna().any()) if "resource" in sub.columns else False,
        source_label=label,
        has_original_timezone=source_log.has_original_timezone,
        has_amount_req=source_log.has_amount_req,
        case_attributes=list(source_log.case_attributes),
        event_attributes=list(source_log.event_attributes),
    )


def build_activity_table(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["activity", "events", "cases"])
    return (
        df.groupby("activity")
        .agg(events=("position", "size"), cases=("case_id", "nunique"))
        .sort_values(["events", "activity"], ascending=[False, True])
        .reset_index()
    )


def ordered_trace_df(df: pd.DataFrame) -> pd.DataFrame:
    """Urutkan event secara deterministik per case berdasarkan (timestamp UTC, position asli)."""
    if df is None or df.empty:
        return df
    return df.sort_values(["case_id", "timestamp", "position"], kind="mergesort")


def filter_by_activity_prefix(log: LogData, prefix: str = "A_") -> pd.DataFrame:
    """Event-level filter: pertahankan hanya event dengan aktivitas berawalan ``prefix``."""
    if log is None or log.df.empty:
        return pd.DataFrame()
    mask = log.df["activity"].astype(str).str.startswith(prefix)
    return log.df.loc[mask].copy().reset_index(drop=True)


def filter_by_lifecycle_complete(log: LogData) -> pd.DataFrame:
    """Event-level filter: pertahankan hanya event dengan lifecycle:transition == 'complete'."""
    if log is None or log.df.empty:
        return pd.DataFrame()
    mask = is_complete_series(log.df)
    return log.df.loc[mask].copy().reset_index(drop=True)


def filter_by_case_amount_req(
    log: LogData,
    min_amount: float = 10000.0,
    max_amount: float = 20000.0,
) -> tuple[pd.DataFrame, dict[str, float], dict[str, Any]]:
    """Case-level filter: pertahankan seluruh event dari case dengan min_amount <= AMOUNT_REQ <= max_amount."""
    if min_amount > max_amount:
        raise ValueError(f"Minimum ({min_amount}) tidak boleh lebih besar daripada maksimum ({max_amount}).")
    if log is None or log.df.empty:
        return pd.DataFrame(), {}, {"column_name": None, "missing_cases": [], "invalid_values": {}, "conflicting_cases": {}}

    amount_map, diag = extract_case_amount_req(log.df)
    selected_cases = {
        cid for cid, val in amount_map.items() if min_amount <= val <= max_amount
    }
    if not selected_cases:
        return log.df.iloc[0:0].copy(), amount_map, diag
    sub = log.df[log.df["case_id"].isin(selected_cases)].copy().reset_index(drop=True)
    return sub, amount_map, diag


def filter_by_case_contains_activity(log: LogData, activity: str = "A_APPROVED") -> pd.DataFrame:
    """Case-level filter: pilih case yang mengandung >= 1 ``activity`` dengan mempertahankan seluruh event."""
    if log is None or log.df.empty:
        return pd.DataFrame()
    matching = set(log.df.loc[log.df["activity"] == activity, "case_id"].astype(str).unique())
    if not matching:
        return log.df.iloc[0:0].copy()
    return log.df[log.df["case_id"].isin(matching)].copy().reset_index(drop=True)


def filter_by_start_and_end_activity(
    log: LogData,
    start_activity: str = "A_SUBMITTED",
    end_activity: str = "A_DECLINED",
) -> tuple[pd.DataFrame, dict[str, tuple[str, str]]]:
    """Case-level filter: pilih case dengan aktivitas pertama == start_activity AND terakhir == end_activity."""
    if log is None or log.df.empty:
        return pd.DataFrame(), {}
    ordered = ordered_trace_df(log.df)
    endpoints: dict[str, tuple[str, str]] = {}
    selected: set[str] = set()
    for cid, grp in ordered.groupby("case_id", sort=False):
        acts = grp["activity"].astype(str).tolist()
        if not acts:
            continue
        first_act, last_act = acts[0], acts[-1]
        cid_str = str(cid)
        endpoints[cid_str] = (first_act, last_act)
        if first_act == start_activity and last_act == end_activity:
            selected.add(cid_str)
    if not selected:
        return log.df.iloc[0:0].copy(), endpoints
    return log.df[log.df["case_id"].isin(selected)].copy().reset_index(drop=True), endpoints


def filter_by_start_time_local_range(
    log: LogData,
    start_inclusive: pd.Timestamp,
    end_exclusive: pd.Timestamp,
) -> pd.DataFrame:
    """Case-level filter: pilih case yang event pertamanya berada dalam [start_inclusive, end_exclusive) waktu lokal asli."""
    if log is None or log.df.empty:
        return pd.DataFrame()
    if "original_local_timestamp" not in log.df.columns or log.df["original_local_timestamp"].isna().any():
        raise ValueError(
            "Timestamp lokal asli (original_local_timestamp) tidak tersedia untuk seluruh event. "
            "Impor ulang file XES/XES.GZ asli untuk memastikan zona waktu asli terjaga."
        )
    ordered = ordered_trace_df(log.df)
    first_events = ordered.groupby("case_id", sort=False).first()
    mask = (
        (first_events["original_local_timestamp"] >= start_inclusive)
        & (first_events["original_local_timestamp"] < end_exclusive)
    )
    selected = set(first_events.index[mask].astype(str))
    if not selected:
        return log.df.iloc[0:0].copy()
    return log.df[log.df["case_id"].isin(selected)].copy().reset_index(drop=True)


def filter_by_top_variants(
    log: LogData,
    top_k: int = 5,
) -> tuple[pd.DataFrame, VariantAnalysis, list]:
    """Case-level filter: pilih seluruh case yang termasuk top-k process variant."""
    if log is None or log.df.empty:
        empty_va = compute_variants_from_df(pd.DataFrame())
        return pd.DataFrame(), empty_va, []
    va = compute_variants_from_df(log.df, dataset_name=log.file_name)
    top_records = va.variants[: max(0, int(top_k))]
    selected: set[str] = set()
    for rec in top_records:
        selected.update(rec.case_ids)
    if not selected:
        return log.df.iloc[0:0].copy(), va, top_records
    return log.df[log.df["case_id"].isin(selected)].copy().reset_index(drop=True), va, top_records
