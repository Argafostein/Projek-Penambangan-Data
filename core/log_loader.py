"""F01 - Impor dan validasi event log XES menggunakan PM4Py.

Hasil impor disimpan dalam objek ``LogData`` (disebut "log aktif"). Seluruh modul
analisis membaca DataFrame ``LogData.df`` dengan kolom standar:

    case_id                   str                 <- case:concept:name
    activity                  str                 <- concept:name
    timestamp                 datetime64 (UTC)    <- time:timestamp
    lifecycle                 object (NaN/str)    <- lifecycle:transition
    resource                  object (NaN/str)    <- org:resource
    position                  int, mulai dari 1   <- urutan event di dalam case (urutan file XES)
    event_uid                 int                 <- identitas event stabil lintas filtering
    original_timestamp_str    str                 <- string timestamp asli dari XES
    original_tz_offset        str                 <- offset zona waktu asli (mis. +01:00)
    original_local_timestamp  datetime64 (naive)  <- waktu lokal asli tanpa konversi UTC

Atribut tambahan level case maupun event (termasuk ``case:AMOUNT_REQ`` / ``AMOUNT_REQ``)
tetap dipertahankan di dalam ``LogData.df`` agar tersedia untuk filtering dan ekspor XES.
"""
from __future__ import annotations

import gzip
import hashlib
import math
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import cached_property
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd

COLUMN_MAP = {
    "case:concept:name": "case_id",
    "concept:name": "activity",
    "time:timestamp": "timestamp",
    "lifecycle:transition": "lifecycle",
    "org:resource": "resource",
}
XES_NAME = {v: k for k, v in COLUMN_MAP.items()}
REQUIRED = ("case_id", "activity", "timestamp")
OPTIONAL = ("lifecycle", "resource")
STANDARD_COLUMNS = ["case_id", "activity", "timestamp", "lifecycle", "resource"]
TRACE_COLUMNS = ["position", "timestamp", "activity", "lifecycle", "resource"]
INTERNAL_META_COLUMNS = {
    "position",
    "event_uid",
    "original_timestamp_str",
    "original_tz_offset",
    "original_local_timestamp",
}

Progress = Optional[Callable[[str], None]]

_ISO_OFFSET_RE = re.compile(r"(Z|[+-]\d{2}:?\d{2})$")


class LogLoadError(Exception):
    """Kesalahan impor/validasi; pesannya aman ditampilkan langsung ke pengguna."""


def _parse_iso_preserving_local(raw_val: Any) -> tuple[str, str, Optional[pd.Timestamp]]:
    """Ekstrak string asli, offset zona waktu, dan waktu lokal (naive) dari nilai timestamp."""
    if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
        return "", "", None

    if isinstance(raw_val, (pd.Timestamp, datetime)):
        ts_str = raw_val.isoformat()
        tzinfo = raw_val.tzinfo
        offset = ""
        if tzinfo is not None:
            td = raw_val.utcoffset()
            if td is not None:
                total_sec = int(td.total_seconds())
                sign = "+" if total_sec >= 0 else "-"
                total_sec = abs(total_sec)
                hh, rem = divmod(total_sec, 3600)
                mm = rem // 60
                offset = f"{sign}{hh:02d}:{mm:02d}"
        local_dt = raw_val.replace(tzinfo=None)
        return ts_str, offset, pd.Timestamp(local_dt)

    s = str(raw_val).strip()
    if not s:
        return "", "", None

    m = _ISO_OFFSET_RE.search(s)
    offset = m.group(1) if m else ""
    if offset == "Z":
        offset = "+00:00"
    elif offset and ":" not in offset:
        offset = f"{offset[:3]}:{offset[3:]}"

    try:
        dt = datetime.fromisoformat(s)
        local_dt = dt.replace(tzinfo=None)
        return s, offset, pd.Timestamp(local_dt)
    except ValueError:
        parsed = pd.to_datetime(s, errors="coerce")
        if pd.isna(parsed):
            return s, offset, None
        if getattr(parsed, "tzinfo", None) is not None:
            parsed = parsed.tz_localize(None)
        return s, offset, parsed


def extract_original_xes_timestamps(path: str) -> dict[tuple[str, int], str]:
    """Baca nilai ``time:timestamp`` mentah dari XML XES/XES.GZ sesuai urutan trace & event."""
    if not path or not os.path.isfile(path):
        return {}
    opener = gzip.open if path.lower().endswith(".gz") else open
    mapping: dict[tuple[str, int], str] = {}

    try:
        with opener(path, "rb") as fh:
            in_trace = False
            in_event = False
            trace_case_id: Optional[str] = None
            event_timestamps: list[Optional[str]] = []
            current_event_ts: Optional[str] = None

            for event_kind, elem in ET.iterparse(fh, events=("start", "end")):
                tag = elem.tag.rsplit("}", 1)[-1]
                if event_kind == "start":
                    if tag == "trace":
                        in_trace = True
                        trace_case_id = None
                        event_timestamps = []
                    elif tag == "event" and in_trace:
                        in_event = True
                        current_event_ts = None
                else:
                    if in_event and tag == "date" and elem.attrib.get("key") == "time:timestamp":
                        current_event_ts = elem.attrib.get("value", "")
                    elif in_trace and not in_event and tag == "string" and elem.attrib.get("key") == "concept:name":
                        trace_case_id = elem.attrib.get("value", "")
                    elif tag == "event" and in_event:
                        event_timestamps.append(current_event_ts)
                        in_event = False
                    elif tag == "trace" and in_trace:
                        if trace_case_id is not None:
                            for idx, ts_val in enumerate(event_timestamps, start=1):
                                if ts_val:
                                    mapping[(trace_case_id, idx)] = ts_val
                        in_trace = False
                        elem.clear()
    except Exception:
        return {}

    return mapping


def parse_numeric_amount(value: Any) -> tuple[Optional[float], Optional[str]]:
    """Parse nilai numerik AMOUNT_REQ secara aman tanpa salah membaca pemisah ribuan/desimal."""
    if value is None or isinstance(value, bool):
        return None, "kosong/boolean"
    if isinstance(value, (int, np.integer)):
        return float(value), None
    if isinstance(value, (float, np.floating)):
        fval = float(value)
        if not math.isfinite(fval):
            return None, "bukan angka berhingga"
        return fval, None

    try:
        if pd.isna(value):
            return None, "kosong (NaN)"
    except (TypeError, ValueError):
        pass

    s = str(value).strip()
    if not s:
        return None, "string kosong"

    # Tangani format ribuan/desimal secara hati-hati
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            # Format Eropa: 10.000,50
            cleaned = s.replace(".", "").replace(",", ".")
        else:
            # Format US: 10,000.50
            cleaned = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) == 3 and parts[0].lstrip("+-").isdigit():
            # Pemisah ribuan: 10,000
            cleaned = s.replace(",", "")
        elif len(parts) > 2 and all(len(p) == 3 for p in parts[1:]):
            cleaned = s.replace(",", "")
        else:
            cleaned = s.replace(",", ".")
    else:
        cleaned = s

    try:
        fval = float(cleaned)
    except ValueError:
        return None, f"tidak dapat diparsing sebagai angka ({s!r})"
    if not math.isfinite(fval):
        return None, f"bukan angka berhingga ({s!r})"
    return fval, None


def find_amount_req_column(df: pd.DataFrame) -> Optional[str]:
    """Temukan kolom AMOUNT_REQ pada DataFrame (mendukung case:AMOUNT_REQ maupun AMOUNT_REQ)."""
    for candidate in ("case:AMOUNT_REQ", "AMOUNT_REQ"):
        if candidate in df.columns:
            return candidate
    for col in df.columns:
        if str(col).lower() in ("case:amount_req", "amount_req"):
            return str(col)
    return None


def extract_case_amount_req(df: pd.DataFrame) -> tuple[dict[str, float], dict[str, Any]]:
    """Ekstrak dan validasi nilai numerik AMOUNT_REQ per case tanpa default buatan."""
    col = find_amount_req_column(df)
    if col is None or df.empty:
        return {}, {
            "column_name": None,
            "total_cases": int(df["case_id"].nunique()) if "case_id" in df.columns and not df.empty else 0,
            "valid_cases": 0,
            "missing_cases": [],
            "invalid_values": {},
            "conflicting_cases": {},
        }

    valid: dict[str, float] = {}
    missing_cases: list[str] = []
    invalid_values: dict[str, str] = {}
    conflicting_cases: dict[str, list[float]] = {}

    for cid, grp in df.groupby("case_id", sort=False):
        cid_str = str(cid)
        raw_vals = [v for v in grp[col].tolist() if not _is_scalar_missing(v)]
        if not raw_vals:
            missing_cases.append(cid_str)
            continue

        parsed_vals: list[float] = []
        bad_reasons: list[str] = []
        for rv in raw_vals:
            num, err = parse_numeric_amount(rv)
            if err is not None:
                bad_reasons.append(err)
            elif num is not None:
                parsed_vals.append(num)

        if bad_reasons and not parsed_vals:
            invalid_values[cid_str] = bad_reasons[0]
            continue

        unique_nums = sorted(set(parsed_vals))
        if len(unique_nums) > 1:
            conflicting_cases[cid_str] = unique_nums
            continue

        if unique_nums:
            valid[cid_str] = unique_nums[0]

    return valid, {
        "column_name": col,
        "total_cases": int(df["case_id"].nunique()),
        "valid_cases": len(valid),
        "missing_cases": missing_cases,
        "invalid_values": invalid_values,
        "conflicting_cases": conflicting_cases,
    }


def _is_scalar_missing(v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, str) and v.strip() == "":
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


@dataclass(eq=False)
class LogData:
    path: str
    df: pd.DataFrame
    attributes: list
    has_lifecycle: bool
    has_resource: bool
    source_label: str = "Original Log"
    has_original_timezone: bool = False
    has_amount_req: bool = False
    amount_req_diagnostics: dict[str, Any] = field(default_factory=dict)
    case_attributes: list[str] = field(default_factory=list)
    event_attributes: list[str] = field(default_factory=list)
    log_metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def file_name(self) -> str:
        return os.path.basename(self.path)

    @cached_property
    def n_cases(self) -> int:
        return int(self.df["case_id"].nunique())

    @property
    def n_events(self) -> int:
        return int(len(self.df))

    @cached_property
    def n_activities(self) -> int:
        return int(self.df["activity"].nunique())

    @cached_property
    def activities(self) -> list[str]:
        """Daftar aktivitas unik (diurutkan alfabetis)."""
        return sorted(str(a) for a in self.df["activity"].unique())

    @cached_property
    def first_timestamp(self) -> pd.Timestamp:
        return self.df["timestamp"].min()

    @cached_property
    def last_timestamp(self) -> pd.Timestamp:
        return self.df["timestamp"].max()

    @cached_property
    def fingerprint(self) -> str:
        """Fingerprint SHA-256 deterministik atas konten kanonik log (case_id, activity, timestamp, position)."""
        ordered = self.df.sort_values(["case_id", "position"], kind="mergesort")
        h = hashlib.sha256()
        for cid, act, ts, pos in zip(
            ordered["case_id"],
            ordered["activity"],
            ordered["timestamp"].astype(str),
            ordered["position"],
        ):
            h.update(f"{cid}\t{act}\t{ts}\t{pos}\n".encode("utf-8"))
        return h.hexdigest()

    @cached_property
    def provenance_fingerprint(self) -> str:
        """Fingerprint lengkap termasuk lifecycle, timestamp asli, dan atribut AMOUNT_REQ."""
        ordered = self.df.sort_values(["case_id", "position"], kind="mergesort")
        amount_col = find_amount_req_column(ordered)
        orig_ts_col = "original_timestamp_str" if "original_timestamp_str" in ordered.columns else "timestamp"
        h = hashlib.sha256()
        amt_vals = ordered[amount_col].astype(str) if amount_col else [""] * len(ordered)
        for cid, act, ts, orig_ts, lc, res, pos, amt in zip(
            ordered["case_id"],
            ordered["activity"],
            ordered["timestamp"].astype(str),
            ordered[orig_ts_col].astype(str),
            ordered["lifecycle"].astype(str),
            ordered["resource"].astype(str),
            ordered["position"],
            amt_vals,
        ):
            h.update(f"{cid}\t{act}\t{ts}\t{orig_ts}\t{lc}\t{res}\t{pos}\t{amt}\n".encode("utf-8"))
        return h.hexdigest()

    @property
    def attribute_mapping(self) -> dict[str, str]:
        mapping = {
            "case:concept:name": "Case ID (wajib)",
            "concept:name": "Activity (wajib)",
            "time:timestamp": "Timestamp (wajib)",
            "lifecycle:transition": (
                "Lifecycle (opsional - terdeteksi)"
                if self.has_lifecycle
                else "Lifecycle (opsional - tidak tersedia)"
            ),
            "org:resource": (
                "Resource (opsional - terdeteksi)"
                if self.has_resource
                else "Resource (opsional - tidak tersedia)"
            ),
        }
        if self.has_amount_req:
            col = self.amount_req_diagnostics.get("column_name", "case:AMOUNT_REQ")
            mapping[col] = "Atribut Case Numerik (terdeteksi)"
        return mapping

    @cached_property
    def case_index(self) -> pd.DataFrame:
        """Daftar seluruh case beserta jumlah event-nya (urutan kemunculan di log)."""
        return (
            self.df.groupby("case_id", sort=False).size().rename("events").reset_index()
        )

    def case_trace(self, case_id: str) -> pd.DataFrame:
        """Urutan event satu case (urut berdasarkan position)."""
        t = self.df[self.df["case_id"] == str(case_id)]
        cols = [c for c in TRACE_COLUMNS if c in t.columns]
        if "original_timestamp_str" in t.columns:
            cols = cols + ["original_timestamp_str"]
        return t.sort_values("position")[cols].reset_index(drop=True)


def _is_blank_or_na(series: pd.Series) -> pd.Series:
    """True untuk nilai NaN/None atau string kosong/whitespace."""
    return series.isna() | series.map(lambda v: isinstance(v, str) and v.strip() == "")


def _blank_to_nan(series: pd.Series) -> pd.Series:
    """String kosong/spasi dianggap tidak ada nilai (NaN)."""
    s = series.astype("object")
    blank = s.map(lambda v: isinstance(v, str) and v.strip() == "")
    return s.mask(blank, np.nan)


def build_log_data(
    raw: pd.DataFrame,
    path: str = "(memori)",
    progress: Progress = None,
    original_timestamps: Optional[dict[tuple[str, int], str]] = None,
    source_label: str = "Original Log",
) -> LogData:
    """Validasi DataFrame hasil PM4Py lalu ubah menjadi LogData dengan atribut lengkap & timezone asli."""
    say = progress or (lambda _msg: None)
    if raw is None or len(raw) == 0:
        raise LogLoadError("Log kosong: tidak ada event yang dapat dianalisis.")

    attributes = [str(c) for c in raw.columns]
    df = raw.rename(columns=COLUMN_MAP).copy()

    missing = [XES_NAME[c] for c in REQUIRED if c not in df.columns]
    if missing:
        raise LogLoadError(
            "Atribut wajib tidak ditemukan pada log: " + ", ".join(missing) + "."
        )

    say("Memvalidasi atribut dan timestamp...")
    for col in OPTIONAL:
        if col not in df.columns:
            df[col] = pd.Series([None] * len(df), index=df.index, dtype="object")

    n_bad = int(_is_blank_or_na(df["case_id"]).sum())
    if n_bad:
        raise LogLoadError(f"{n_bad} event memiliki case ID kosong atau tidak valid (case:concept:name).")
    n_bad = int(_is_blank_or_na(df["activity"]).sum())
    if n_bad:
        raise LogLoadError(f"{n_bad} event memiliki nama aktivitas kosong atau tidak valid (concept:name).")

    raw_ts_col = df["timestamp"].copy()
    ts = pd.to_datetime(raw_ts_col, utc=True, errors="coerce")
    n_bad = int(ts.isna().sum())
    if n_bad:
        raise LogLoadError(f"{n_bad} event memiliki time:timestamp kosong atau tidak valid.")

    df["case_id"] = df["case_id"].astype(str)
    df["activity"] = df["activity"].astype(str)
    df["timestamp"] = ts
    df["lifecycle"] = _blank_to_nan(df["lifecycle"])
    df["resource"] = _blank_to_nan(df["resource"])

    say("Menyusun urutan event dan mempertahankan zona waktu asli...")
    df = df.reset_index(drop=True)
    # Urutan trace = urutan event pada file XES (tidak disortir ulang berdasarkan timestamp).
    df["position"] = df.groupby("case_id", sort=False).cumcount() + 1
    df["event_uid"] = np.arange(len(df), dtype=np.int64)

    orig_strs: list[str] = []
    orig_offsets: list[str] = []
    orig_locals: list[Optional[pd.Timestamp]] = []
    has_orig_tz = False

    if original_timestamps:
        for cid, pos, fallback_raw in zip(df["case_id"], df["position"], raw_ts_col):
            raw_xml_ts = original_timestamps.get((str(cid), int(pos)))
            chosen = raw_xml_ts if raw_xml_ts else fallback_raw
            ts_str, offset, local_dt = _parse_iso_preserving_local(chosen)
            if raw_xml_ts and offset:
                has_orig_tz = True
            orig_strs.append(ts_str)
            orig_offsets.append(offset)
            orig_locals.append(local_dt)
    else:
        for fallback_raw in raw_ts_col:
            ts_str, offset, local_dt = _parse_iso_preserving_local(fallback_raw)
            if offset:
                has_orig_tz = True
            orig_strs.append(ts_str)
            orig_offsets.append(offset)
            orig_locals.append(local_dt)

    df["original_timestamp_str"] = orig_strs
    df["original_tz_offset"] = orig_offsets
    df["original_local_timestamp"] = pd.to_datetime(orig_locals, errors="coerce")

    # Identifikasi atribut case dan atribut event tambahan
    case_attrs = [c for c in df.columns if str(c).startswith("case:") and c not in INTERNAL_META_COLUMNS]
    event_attrs = [
        c
        for c in df.columns
        if c not in STANDARD_COLUMNS
        and c not in INTERNAL_META_COLUMNS
        and not str(c).startswith("case:")
    ]

    _, amount_diag = extract_case_amount_req(df)
    has_amount = amount_diag.get("column_name") is not None

    return LogData(
        path=path,
        df=df,
        attributes=attributes,
        has_lifecycle=bool(df["lifecycle"].notna().any()),
        has_resource=bool(df["resource"].notna().any()),
        source_label=source_label,
        has_original_timezone=has_orig_tz,
        has_amount_req=has_amount,
        amount_req_diagnostics=amount_diag,
        case_attributes=case_attrs,
        event_attributes=event_attrs,
        log_metadata={
            "source_path": path,
            "source_label": source_label,
            "has_original_timezone": has_orig_tz,
            "has_amount_req": has_amount,
        },
    )


def load_log(path: str, progress: Progress = None, source_label: str = "Original Log") -> LogData:
    """Membaca file XES dengan PM4Py sambil mempertahankan atribut dan timestamp zona waktu asli."""
    say = progress or (lambda _msg: None)
    if not path or not os.path.isfile(path):
        raise LogLoadError(f"File tidak ditemukan: {path}")
    if not path.lower().endswith((".xes", ".xes.gz")):
        raise LogLoadError("Format file tidak didukung. Pilih file berekstensi .xes atau .xes.gz.")

    try:
        import pm4py
    except ImportError as exc:
        raise LogLoadError("PM4Py belum terpasang. Jalankan: pip install pm4py") from exc

    say("Membaca file XES dengan PM4Py (mohon tunggu untuk log berukuran besar)...")
    try:
        raw = pm4py.read_xes(path)
        if not isinstance(raw, pd.DataFrame):
            raw = pm4py.convert_to_dataframe(raw)
    except Exception as exc:  # parser bisa melempar berbagai jenis error
        raise LogLoadError(
            f"File XES tidak dapat dibaca (mungkin rusak atau bukan XES yang valid): {exc}"
        ) from exc

    say("Mengekstrak timestamp lokal asli dari XML XES...")
    orig_ts_map = extract_original_xes_timestamps(path)
    say(f"File terbaca: {len(raw):,} baris event.")
    return build_log_data(
        raw,
        path=path,
        progress=progress,
        original_timestamps=orig_ts_map,
        source_label=source_label,
    )
