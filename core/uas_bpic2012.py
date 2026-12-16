"""Implementasi spesifik Bagian A (A.1–A.7) UAS Penambangan Data BPIC2012."""
from __future__ import annotations

from typing import Optional

import pandas as pd

from core.event_log_filtering import (
    FilterResult,
    build_activity_table,
    build_filtered_log_data,
    compute_log_stats,
    filter_by_activity_prefix,
    filter_by_case_amount_req,
    filter_by_case_contains_activity,
    filter_by_lifecycle_complete,
    filter_by_start_and_end_activity,
    filter_by_start_time_local_range,
    filter_by_top_variants,
    ordered_trace_df,
)
from core.log_loader import LogData
from core.variants import compute_variants, compute_variants_from_df


def _empty_result(
    filter_id: str,
    filter_name: str,
    source_log: LogData,
    filter_rule: str,
    parameters: dict,
    scope_type: str,
    before_stats: dict[str, int],
    question: str,
    answer: str,
    extra: Optional[dict] = None,
) -> FilterResult:
    empty_df = pd.DataFrame()
    return FilterResult(
        filter_id=filter_id,
        filter_name=filter_name,
        source_label=f"{source_log.source_label} ({source_log.file_name})",
        source_fingerprint=source_log.fingerprint,
        filter_rule=filter_rule,
        parameters=parameters,
        scope_type=scope_type,
        before_stats=before_stats,
        after_stats={"cases": 0, "events": 0, "activities": 0, "variants": 0},
        filtered_log=None,
        filtered_df=empty_df,
        case_ids=[],
        activity_table=build_activity_table(empty_df),
        variant_analysis=compute_variants_from_df(empty_df, dataset_name=source_log.file_name),
        analysis_question=question,
        analysis_answer=answer,
        numerator=0,
        denominator=0,
        percentage=None,
        evidence_df=pd.DataFrame(),
        evidence_map={},
        extra=extra or {},
    )


def run_a1_activity_filter(original_log: LogData, prefix: str = "A_") -> FilterResult:
    """A.1: Filter event berawalan A_ pada Original Log; analisis jumlah case A_CANCELLED."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    filtered_df = filter_by_activity_prefix(original_log, prefix=prefix)
    rule = f"Event-level filter: activity.startswith('{prefix}'); trace kosong dibuang."
    params = {"prefix": prefix}
    question = "Berapa jumlah pengajuan yang dibatalkan (A_CANCELLED)?"

    if filtered_df.empty:
        return _empty_result(
            "A.1",
            "Activity Filtering",
            original_log,
            rule,
            params,
            "event",
            before_stats,
            question,
            f"Tidak ada event berawalan '{prefix}' sehingga hasil filtering kosong (0 case, 0 event).",
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.1]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, f"A.1 ({prefix}*)")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    cancelled_events = filtered_df[filtered_df["activity"] == "A_CANCELLED"]
    cancelled_cases = [str(c) for c in cancelled_events["case_id"].unique()]
    n_cancelled_cases = len(cancelled_cases)
    n_cancelled_events = int(len(cancelled_events))

    ev_rows = []
    ev_map: dict[str, dict] = {}
    for cid, grp in cancelled_events.groupby("case_id", sort=False):
        cid_str = str(cid)
        pos_list = [int(p) for p in grp["position"].tolist()]
        uid_list = [int(u) for u in grp["event_uid"].tolist()] if "event_uid" in grp.columns else []
        ev_rows.append(
            {
                "case_id": cid_str,
                "a_cancelled_events": len(grp),
                "positions": ", ".join(str(p) for p in pos_list),
                "first_timestamp_utc": grp["timestamp"].min(),
            }
        )
        ev_map[cid_str] = {
            "reason": f"Mengandung A_CANCELLED ({len(grp)} event)",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    answer = (
        f"Terdapat {n_cancelled_cases:,} unique case pengajuan yang dibatalkan (mengandung minimal satu "
        f"event A_CANCELLED) dari total {after_stats['cases']:,} case hasil filter A.1 "
        f"(total kemunculan event A_CANCELLED: {n_cancelled_events:,} event)."
    )

    return FilterResult(
        filter_id="A.1",
        filter_name="Activity Filtering",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="event",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=n_cancelled_cases,
        denominator=after_stats["cases"],
        percentage=(n_cancelled_cases / after_stats["cases"] * 100.0) if after_stats["cases"] else None,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={"cancelled_case_ids": cancelled_cases, "cancelled_event_count": n_cancelled_events},
    )


def run_a2_lifecycle_filter(original_log: LogData) -> FilterResult:
    """A.2: Filter event lifecycle COMPLETE pada Original Log; analisis aktivitas yang hilang."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    activities_before = set(original_log.activities)
    filtered_df = filter_by_lifecycle_complete(original_log)
    rule = "Event-level filter: lifecycle:transition == 'COMPLETE' (strip, case-insensitive)."
    params = {"lifecycle": "COMPLETE"}
    question = "Aktivitas apa yang tidak lagi muncul setelah filtering?"

    if filtered_df.empty:
        missing = sorted(activities_before)
        return _empty_result(
            "A.2",
            "Lifecycle Filtering",
            original_log,
            rule,
            params,
            "event",
            before_stats,
            question,
            f"Tidak ada event berstatus COMPLETE. Seluruh {len(missing)} aktivitas hilang: {', '.join(missing)}.",
            extra={"missing_activities": missing, "removed_events": before_stats["events"]},
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.2]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, "A.2 (COMPLETE)")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    activities_after = {str(a) for a in filtered_df["activity"].unique()}
    missing_activities = sorted(activities_before - activities_after)
    removed_events = before_stats["events"] - after_stats["events"]

    ev_rows = []
    for act in missing_activities:
        orig_act_df = original_log.df[original_log.df["activity"] == act]
        lc_vals = sorted(orig_act_df["lifecycle"].fillna("<kosong>").astype(str).unique().tolist())
        ev_rows.append(
            {
                "missing_activity": act,
                "original_events": int(len(orig_act_df)),
                "original_cases": int(orig_act_df["case_id"].nunique()),
                "original_lifecycles": ", ".join(lc_vals),
            }
        )

    ev_map = {
        cid: {"reason": "Case memiliki event COMPLETE", "highlight_positions": [1]}
        for cid in case_ids[:500]  # Hindari overhead dict raksasa jika tidak diperlukan; CaseExplorer tetap bisa buka semua
    }

    if missing_activities:
        answer = (
            f"Terdapat {len(missing_activities)} aktivitas yang tidak lagi muncul setelah filtering COMPLETE "
            f"(dari {before_stats['activities']} menjadi {after_stats['activities']} aktivitas; "
            f"{removed_events:,} event non-COMPLETE dihapus): {', '.join(missing_activities)}."
        )
    else:
        answer = (
            f"Tidak ada aktivitas yang hilang (seluruh {before_stats['activities']} aktivitas tetap muncul), "
            f"meskipun {removed_events:,} event non-COMPLETE dihapus."
        )

    return FilterResult(
        filter_id="A.2",
        filter_name="Lifecycle Filtering",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="event",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=len(missing_activities),
        denominator=before_stats["activities"],
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={
            "missing_activities": missing_activities,
            "removed_events": removed_events,
            "activities_before": sorted(activities_before),
            "activities_after": sorted(activities_after),
        },
    )


def run_a3_amount_req_filter(
    original_log: LogData,
    min_amount: float = 10000.0,
    max_amount: float = 20000.0,
) -> FilterResult:
    """A.3: Case attribute filtering AMOUNT_REQ [10000, 20000] inklusif pada Original Log."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    filtered_df, amount_map, diag = filter_by_case_amount_req(
        original_log, min_amount=min_amount, max_amount=max_amount
    )
    rule = f"Case-level filter: {min_amount:g} <= AMOUNT_REQ <= {max_amount:g} (inklusif), seluruh event case dipertahankan."
    params = {"min_amount": min_amount, "max_amount": max_amount}
    question = "Berapa persentase pengajuan yang disetujui (A_APPROVED) pada kelompok ini?"

    if diag.get("column_name") is None:
        return _empty_result(
            "A.3",
            "Case Attribute Filtering (AMOUNT_REQ)",
            original_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            "Atribut case AMOUNT_REQ / case:AMOUNT_REQ tidak ditemukan pada log aktif.",
            extra={"amount_req_diagnostics": diag},
        )

    if filtered_df.empty:
        return _empty_result(
            "A.3",
            "Case Attribute Filtering (AMOUNT_REQ)",
            original_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            f"Tidak ada case dengan AMOUNT_REQ antara {min_amount:g} dan {max_amount:g} (denominator = 0, persentase = N/A).",
            extra={"amount_req_diagnostics": diag},
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.3]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, f"A.3 (AMOUNT_REQ {min_amount:g}-{max_amount:g})")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    approved_df = filtered_df[filtered_df["activity"] == "A_APPROVED"]
    approved_cases = [str(c) for c in approved_df["case_id"].unique()]
    numerator = len(approved_cases)
    denominator = after_stats["cases"]
    pct = (numerator / denominator * 100.0) if denominator > 0 else None

    ev_rows = []
    ev_map: dict[str, dict] = {}
    for cid, grp in approved_df.groupby("case_id", sort=False):
        cid_str = str(cid)
        amt = amount_map.get(cid_str)
        pos_list = [int(p) for p in grp["position"].tolist()]
        uid_list = [int(u) for u in grp["event_uid"].tolist()] if "event_uid" in grp.columns else []
        ev_rows.append(
            {
                "case_id": cid_str,
                "AMOUNT_REQ": amt,
                "a_approved_events": len(grp),
                "positions": ", ".join(str(p) for p in pos_list),
            }
        )
        ev_map[cid_str] = {
            "reason": f"AMOUNT_REQ={amt:g} & mengandung A_APPROVED",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    pct_text = f"{pct:.4f}%" if pct is not None else "N/A"
    diag_note = ""
    if diag.get("missing_cases") or diag.get("invalid_values") or diag.get("conflicting_cases"):
        diag_note = (
            f" Catatan validasi AMOUNT_REQ: {len(diag['missing_cases'])} missing, "
            f"{len(diag['invalid_values'])} invalid, {len(diag['conflicting_cases'])} conflict."
        )

    answer = (
        f"Persentase pengajuan yang disetujui (A_APPROVED) pada kelompok AMOUNT_REQ [{min_amount:g}, {max_amount:g}] "
        f"adalah {pct_text} ({numerator:,} / {denominator:,} case).{diag_note}"
    )

    return FilterResult(
        filter_id="A.3",
        filter_name="Case Attribute Filtering (AMOUNT_REQ)",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="case",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=numerator,
        denominator=denominator,
        percentage=pct,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={"amount_req_diagnostics": diag, "approved_case_ids": approved_cases},
    )


def run_a4_approved_without_o_accepted(original_log: LogData) -> FilterResult:
    """A.4: Case mengandung A_APPROVED (full trace); analisis case tanpa O_ACCEPTED."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    filtered_df = filter_by_case_contains_activity(original_log, activity="A_APPROVED")
    rule = "Case-level filter: case mengandung >= 1 A_APPROVED; seluruh event (A_, O_, W_) dipertahankan."
    params = {"required_activity": "A_APPROVED", "absent_activity": "O_ACCEPTED"}
    question = "Berapa case yang tidak mengandung O_ACCEPTED? Sebutkan case ID-nya."

    if filtered_df.empty:
        return _empty_result(
            "A.4",
            "Case Activity Filtering (A_APPROVED)",
            original_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            "Tidak ada case yang mengandung A_APPROVED pada log aktif.",
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.4]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, "A.4 (A_APPROVED cases)")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    cases_with_o_accepted = set(
        filtered_df.loc[filtered_df["activity"] == "O_ACCEPTED", "case_id"].astype(str).unique()
    )
    without_ids = [c for c in case_ids if c not in cases_with_o_accepted]
    with_ids = [c for c in case_ids if c in cases_with_o_accepted]

    ordered = ordered_trace_df(filtered_df)
    ev_rows = []
    ev_map: dict[str, dict] = {}
    without_set = set(without_ids)
    for cid, grp in ordered.groupby("case_id", sort=False):
        cid_str = str(cid)
        if cid_str not in without_set:
            continue
        app_grp = grp[grp["activity"] == "A_APPROVED"]
        pos_list = [int(p) for p in app_grp["position"].tolist()]
        uid_list = [int(u) for u in app_grp["event_uid"].tolist()] if "event_uid" in app_grp.columns else []
        trace_seq = " -> ".join(grp["activity"].astype(str).tolist())
        ev_rows.append(
            {
                "case_id": cid_str,
                "total_events_in_trace": int(len(grp)),
                "a_approved_positions": ", ".join(str(p) for p in pos_list),
                "has_o_accepted": False,
                "trace_summary": trace_seq,
            }
        )
        ev_map[cid_str] = {
            "reason": "Mengandung A_APPROVED tetapi TIDAK mengandung O_ACCEPTED pada trace lengkap",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    n_total = len(case_ids)
    n_without = len(without_ids)
    n_with = len(with_ids)
    id_preview = ", ".join(without_ids) if without_ids else "(tidak ada)"
    answer = (
        f"Dari {n_total:,} approved case (mengandung A_APPROVED), terdapat {n_without:,} case yang tidak "
        f"mengandung O_ACCEPTED sama sekali (dan {n_with:,} case mengandung O_ACCEPTED; partisi {n_with} + {n_without} = {n_total}). "
        f"Case ID tanpa O_ACCEPTED: {id_preview}."
    )

    return FilterResult(
        filter_id="A.4",
        filter_name="Case Activity Filtering (A_APPROVED)",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="case",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=n_without,
        denominator=n_total,
        percentage=(n_without / n_total * 100.0) if n_total else None,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={
            "approved_total": n_total,
            "with_o_accepted_count": n_with,
            "without_o_accepted_count": n_without,
            "without_o_accepted_ids": without_ids,
        },
    )


def run_a5_start_end_filter(
    a_only_log: LogData,
    start_activity: str = "A_SUBMITTED",
    end_activity: str = "A_DECLINED",
) -> FilterResult:
    """A.5: Start & End activity filtering WAJIB pada BPIC2012_A.xes; hitung case A_PREACCEPTED."""
    before_va = compute_variants(a_only_log)
    before_stats = compute_log_stats(a_only_log.df, before_va)

    filtered_df, endpoints = filter_by_start_and_end_activity(
        a_only_log, start_activity=start_activity, end_activity=end_activity
    )
    rule = (
        f"Case-level filter pada BPIC2012_A.xes: start_activity == '{start_activity}' "
        f"AND end_activity == '{end_activity}'."
    )
    params = {"start_activity": start_activity, "end_activity": end_activity}
    question = "Berapa jumlah case yang mengandung A_PREACCEPTED?"

    if filtered_df.empty:
        return _empty_result(
            "A.5",
            "Start & End Activity Filtering",
            a_only_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            f"Tidak ada case pada BPIC2012_A.xes yang dimulai dengan {start_activity} dan diakhiri dengan {end_activity}.",
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{a_only_log.file_name} [A.5]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(a_only_log, filtered_df, f"A.5 ({start_activity}..{end_activity})")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    pre_df = filtered_df[filtered_df["activity"] == "A_PREACCEPTED"]
    pre_cases = [str(c) for c in pre_df["case_id"].unique()]
    n_pre = len(pre_cases)

    ev_rows = []
    ev_map: dict[str, dict] = {}
    for cid, grp in pre_df.groupby("case_id", sort=False):
        cid_str = str(cid)
        s_act, e_act = endpoints.get(cid_str, ("", ""))
        pos_list = [int(p) for p in grp["position"].tolist()]
        uid_list = [int(u) for u in grp["event_uid"].tolist()] if "event_uid" in grp.columns else []
        ev_rows.append(
            {
                "case_id": cid_str,
                "start_activity": s_act,
                "end_activity": e_act,
                "a_preaccepted_events": len(grp),
                "positions": ", ".join(str(p) for p in pos_list),
            }
        )
        ev_map[cid_str] = {
            "reason": f"Start={s_act}, End={e_act}, mengandung A_PREACCEPTED ({len(grp)} event)",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    answer = (
        f"Dari {after_stats['cases']:,} case pada BPIC2012_A.xes yang dimulai dengan {start_activity} dan "
        f"diakhiri dengan {end_activity}, terdapat {n_pre:,} unique case yang mengandung A_PREACCEPTED."
    )

    return FilterResult(
        filter_id="A.5",
        filter_name="Start & End Activity Filtering",
        source_label=f"BPIC2012_A.xes ({a_only_log.file_name})",
        source_fingerprint=a_only_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="case",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=n_pre,
        denominator=after_stats["cases"],
        percentage=(n_pre / after_stats["cases"] * 100.0) if after_stats["cases"] else None,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={"preaccepted_case_ids": pre_cases},
    )


def run_a6_time_filter_november_2011(original_log: LogData) -> FilterResult:
    """A.6: Case dimulai pada November 2011 (zona waktu asli); hitung case dengan event setelah Nov 2011."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    start_inc = pd.Timestamp("2011-11-01 00:00:00")
    end_exc = pd.Timestamp("2011-12-01 00:00:00")
    rule = (
        "Case-level filter: event pertama (urutan kronologis (timestamp, position)) berada pada "
        "[2011-11-01 00:00:00, 2011-12-01 00:00:00) dalam ZONA WAKTU ASLI; seluruh event case dipertahankan."
    )
    params = {"start_inclusive_local": "2011-11-01 00:00:00", "end_exclusive_local": "2011-12-01 00:00:00"}
    question = "Berapa case yang memiliki event setelah November 2011?"

    filtered_df = filter_by_start_time_local_range(original_log, start_inc, end_exc)
    if filtered_df.empty:
        return _empty_result(
            "A.6",
            "Time Filtering (November 2011)",
            original_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            "Tidak ada case yang dimulai pada November 2011 (zona waktu asli).",
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.6]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, "A.6 (Start Nov 2011 Local)")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    ordered = ordered_trace_df(filtered_df)
    ev_rows = []
    ev_map: dict[str, dict] = {}
    after_nov_case_ids: list[str] = []

    for cid, grp in ordered.groupby("case_id", sort=False):
        cid_str = str(cid)
        after_grp = grp[grp["original_local_timestamp"] >= end_exc]
        if after_grp.empty:
            continue
        after_nov_case_ids.append(cid_str)
        first_row = grp.iloc[0]
        last_row = grp.iloc[-1]
        first_after = after_grp.iloc[0]
        pos_list = [int(p) for p in after_grp["position"].tolist()]
        uid_list = [int(u) for u in after_grp["event_uid"].tolist()] if "event_uid" in after_grp.columns else []
        ev_rows.append(
            {
                "case_id": cid_str,
                "first_ts_original": first_row.get("original_timestamp_str", str(first_row["original_local_timestamp"])),
                "last_ts_original": last_row.get("original_timestamp_str", str(last_row["original_local_timestamp"])),
                "first_ts_utc": str(first_row["timestamp"]),
                "events_after_nov": int(len(after_grp)),
                "first_event_after_nov_original": first_after.get(
                    "original_timestamp_str", str(first_after["original_local_timestamp"])
                ),
            }
        )
        ev_map[cid_str] = {
            "reason": f"Mulai Nov 2011 (lokal) & memiliki {len(after_grp)} event setelah Nov 2011",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    n_after = len(after_nov_case_ids)
    answer = (
        f"Terdapat {after_stats['cases']:,} case yang dimulai pada November 2011 (zona waktu asli). "
        f"Dari jumlah tersebut, sebanyak {n_after:,} unique case memiliki minimal satu event setelah November 2011 "
        f"(>= 2011-12-01 00:00:00 waktu lokal asli)."
    )

    return FilterResult(
        filter_id="A.6",
        filter_name="Time Filtering (November 2011)",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="case",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=n_after,
        denominator=after_stats["cases"],
        percentage=(n_after / after_stats["cases"] * 100.0) if after_stats["cases"] else None,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={"cases_after_november_ids": after_nov_case_ids},
    )


def run_a7_top_variants_filter(original_log: LogData, top_k: int = 5) -> FilterResult:
    """A.7: Pilih 5 process variant dengan frekuensi tertinggi; hitung persentase A_DECLINED."""
    before_va = compute_variants(original_log)
    before_stats = compute_log_stats(original_log.df, before_va)

    filtered_df, orig_va, top_records = filter_by_top_variants(original_log, top_k=top_k)
    rule = (
        f"Case-level filter: top {top_k} process variant berdasarkan frekuensi case descending "
        "(tie-breaker leksikografis deterministik); seluruh event case terpilih dipertahankan."
    )
    params = {"top_k": top_k}
    question = "Berapa persentase case yang ditolak (A_DECLINED) pada hasil filtering?"

    if filtered_df.empty:
        return _empty_result(
            "A.7",
            "Variant Filtering (Top 5)",
            original_log,
            rule,
            params,
            "case",
            before_stats,
            question,
            "Tidak ada case pada log aktif untuk analisis variant.",
        )

    after_va = compute_variants_from_df(filtered_df, dataset_name=f"{original_log.file_name} [A.7]")
    after_stats = compute_log_stats(filtered_df, after_va)
    filtered_log = build_filtered_log_data(original_log, filtered_df, f"A.7 (Top {len(top_records)} Variants)")
    case_ids = [str(c) for c in filtered_df["case_id"].unique()]

    declined_df = filtered_df[filtered_df["activity"] == "A_DECLINED"]
    declined_cases = [str(c) for c in declined_df["case_id"].unique()]
    numerator = len(declined_cases)
    denominator = after_stats["cases"]
    pct = (numerator / denominator * 100.0) if denominator > 0 else None

    ev_rows = []
    ev_map: dict[str, dict] = {}
    for cid, grp in declined_df.groupby("case_id", sort=False):
        cid_str = str(cid)
        vid = orig_va.case_to_variant.get(cid_str, "")
        pos_list = [int(p) for p in grp["position"].tolist()]
        uid_list = [int(u) for u in grp["event_uid"].tolist()] if "event_uid" in grp.columns else []
        ev_rows.append(
            {
                "case_id": cid_str,
                "variant_id": vid,
                "a_declined_events": len(grp),
                "positions": ", ".join(str(p) for p in pos_list),
            }
        )
        ev_map[cid_str] = {
            "reason": f"Anggota {vid} & mengandung A_DECLINED",
            "highlight_positions": pos_list,
            "highlight_event_uids": uid_list,
        }

    pct_text = f"{pct:.4f}%" if pct is not None else "N/A"
    answer = (
        f"Dari {denominator:,} case pada {len(top_records)} process variant tertinggi, terdapat {numerator:,} "
        f"unique case yang ditolak (mengandung A_DECLINED), atau sebesar {pct_text}."
    )

    return FilterResult(
        filter_id="A.7",
        filter_name="Variant Filtering (Top 5)",
        source_label=f"{original_log.source_label} ({original_log.file_name})",
        source_fingerprint=original_log.fingerprint,
        filter_rule=rule,
        parameters=params,
        scope_type="case",
        before_stats=before_stats,
        after_stats=after_stats,
        filtered_log=filtered_log,
        filtered_df=filtered_df,
        case_ids=case_ids,
        activity_table=build_activity_table(filtered_df),
        variant_analysis=after_va,
        analysis_question=question,
        analysis_answer=answer,
        numerator=numerator,
        denominator=denominator,
        percentage=pct,
        evidence_df=pd.DataFrame(ev_rows),
        evidence_map=ev_map,
        extra={
            "top_variants": [
                {
                    "variant_id": v.variant_id,
                    "case_count": v.case_count,
                    "percentage": v.percentage,
                    "sequence_text": v.sequence_text,
                }
                for v in top_records
            ],
            "declined_case_ids": declined_cases,
        },
    )
