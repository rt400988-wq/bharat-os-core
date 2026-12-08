"""AIKosh KCC transcript ingestion and safe local evaluation hooks.

The raw dataset is downloaded only to ``./data/kcc/`` and is gitignored. The
loader returns sanitized query/answer records for local benchmarking; it never
sends transcript text to an external service.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

DATASET_ID = "533a1a9c-0e1a-4242-b8ab-92fffb50ef13"
DATASET_LICENSE = "Open Government License, India"
DATASET_NAME = "Kisan Call Centre (KCC) - Transcripts of farmers queries and answers"
DATA_ROOT = Path(__file__).resolve().parents[1] / "data" / "kcc"
MAX_KCC_WORKING_SET_BYTES = 500 * 1024 * 1024
COMPACT_SLICE_NAME = "kcc_slice.jsonl"


@dataclass(frozen=True)
class KCCRecord:
    record_id: str
    district: str
    state: str
    crop: str
    month: str
    query: str
    answer: str
    language: str = "en"
    source: str = "aikosh"

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class KCCDatasetSlice:
    records: list[KCCRecord]
    source: str
    dataset_id: str = DATASET_ID
    license: str = DATASET_LICENSE
    metadata: dict[str, Any] | None = None
    download_result: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        districts = sorted({record.district for record in self.records if record.district})
        crops = sorted({record.crop for record in self.records if record.crop})
        return {
            "dataset_id": self.dataset_id,
            "dataset_name": DATASET_NAME,
            "license": self.license,
            "source": self.source,
            "record_count": len(self.records),
            "district_count": len(districts),
            "crop_count": len(crops),
            "up_priority_hits": sum(1 for record in self.records if _is_up_record(record)),
            "districts": districts[:25],
            "crops": crops[:25],
            "metadata_available": bool(self.metadata),
        }


def _import_aikosh():
    try:
        import aikosh
        return aikosh
    except ImportError:
        return None


def _configure_sdk(aikosh: Any, api_key: str) -> None:
    """Use the documented set_access_key API, with SDK-version compatibility."""
    if hasattr(aikosh, "set_access_key"):
        aikosh.set_access_key(api_key)
    elif hasattr(aikosh, "set_api_key"):
        aikosh.set_api_key(api_key)
    else:
        raise RuntimeError("Installed aikosh SDK exposes neither set_access_key nor set_api_key")


def fetch_aikosh_metadata(api_key: str | None = None) -> dict[str, Any] | None:
    key = api_key or os.environ.get("AIKOSH_API_KEY")
    if not key:
        return None
    aikosh = _import_aikosh()
    if aikosh is None:
        return None
    _configure_sdk(aikosh, key)
    response = aikosh.get_metadata("dataset", DATASET_ID)
    return response.get("data", response) if isinstance(response, dict) else {"raw": response}


def download_aikosh_dataset(destination: str | Path = DATA_ROOT, api_key: str | None = None) -> dict[str, Any]:
    """Download the KCC dataset into a gitignored local directory."""
    key = api_key or os.environ.get("AIKOSH_API_KEY")
    if not key:
        return {"status": "synthetic_fallback", "reason": "AIKOSH_API_KEY is unset"}
    aikosh = _import_aikosh()
    if aikosh is None:
        return {"status": "synthetic_fallback", "reason": "aikosh package is not installed"}
    destination_path = Path(destination)
    destination_path.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(destination_path).free < MAX_KCC_WORKING_SET_BYTES:
        return {"status": "synthetic_fallback", "reason": "less than 500 MB of free disk space"}
    _configure_sdk(aikosh, key)
    return aikosh.download({"type": "dataset", "identifier": DATASET_ID, "destination_path": str(destination_path)})


def _clear_download_artifacts(root: Path) -> None:
    """Remove archives and extracted raw files, preserving only the directory marker."""
    root.mkdir(parents=True, exist_ok=True)
    for path in sorted(root.iterdir(), reverse=True):
        if path.name == ".gitkeep":
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                path.unlink()
            except OSError:
                pass


def _write_compact_slice(root: Path, records: list[KCCRecord]) -> None:
    """Persist only sanitized rows needed by the app, then delete raw download artifacts."""
    compact_path = root / COMPACT_SLICE_NAME
    compact_payload = "".join(json.dumps(record.to_dict(), ensure_ascii=False) + "\n" for record in records)
    for path in sorted(root.iterdir(), reverse=True):
        if path.name in {".gitkeep", COMPACT_SLICE_NAME}:
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                path.unlink()
            except OSError:
                pass
    compact_path.write_text(compact_payload, encoding="utf-8")
    if _directory_size(root) > MAX_KCC_WORKING_SET_BYTES:
        raise RuntimeError("compacted KCC slice exceeds the 500 MB disk guardrail")


def _directory_size(root: Path) -> int:
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file())


def _clean_text(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    # Keep this adapter dependency-light and conservative; the action module
    # applies the complete PII masker before any future external handoff.
    text = re.sub(r"(?<!\d)(?:\d{4}[ -]?){3}(?!\d)", "<AADHAAR_REDACTED>", text)
    text = re.sub(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)", "<PHONE_REDACTED>", text)
    return text


def _value(row: dict[str, Any], aliases: Iterable[str], default: str = "") -> str:
    lowered = {str(key).strip().lower(): value for key, value in row.items()}
    for alias in aliases:
        if alias in lowered and str(lowered[alias] or "").strip():
            return _clean_text(lowered[alias])
    return default


def _record_from_row(row: dict[str, Any], index: int, source: str = "aikosh") -> KCCRecord | None:
    query = _value(row, ("query", "farmer_query", "farmers_query", "question", "query_text"))
    answer = _value(row, ("answer", "fta_answer", "fta_response", "response", "advisor_answer", "answer_text"))
    if not query or not answer:
        return None
    return KCCRecord(
        record_id=_value(row, ("id", "record_id", "query_id"), f"kcc-{index:05d}"),
        district=_value(row, ("district", "district_name", "districtname"), "Unknown"),
        state=_value(row, ("state", "state_name", "statename"), "India"),
        crop=_value(row, ("crop", "crop_name", "cropname", "crop_type"), "general agriculture"),
        month=_value(row, ("month", "month_name"), "unknown"),
        query=query,
        answer=answer,
        language="hi" if re.search(r"[\u0900-\u097F]", query + answer) else "en",
        source=source,
    )


def _iter_rows(path: Path) -> Iterator[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as handle:
            yield from csv.DictReader(handle)
    elif path.suffix.lower() in {".json", ".jsonl"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix.lower() == ".jsonl":
            for line in text.splitlines():
                if line.strip():
                    yield json.loads(line)
        else:
            payload = json.loads(text)
            rows = payload.get("data", payload) if isinstance(payload, dict) else payload
            if isinstance(rows, dict):
                rows = rows.get("items", rows.get("records", [rows]))
            if isinstance(rows, list):
                yield from rows


def iter_downloaded_records(root: str | Path = DATA_ROOT, source: str = "aikosh") -> Iterator[KCCRecord]:
    root = Path(root)
    index = 0
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in {".csv", ".json", ".jsonl"}:
            continue
        try:
            for row in _iter_rows(path):
                record = _record_from_row(row, index, source=source)
                index += 1
                if record:
                    yield record
        except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
            continue


def _is_up_record(record: KCCRecord) -> bool:
    text = f"{record.state} {record.district}".lower()
    return "uttar pradesh" in text or any(name in text for name in ("lucknow", "barabanki", "kanpur", "agra", "varanasi"))


def select_stratified_records(records: Iterable[KCCRecord], limit: int = 64) -> list[KCCRecord]:
    """Prioritize UP districts, then balance district/crop coverage."""
    pool = list(records)
    pool.sort(key=lambda item: (0 if _is_up_record(item) else 1, item.district.lower(), item.crop.lower(), item.record_id))
    selected: list[KCCRecord] = []
    seen_pairs: set[tuple[str, str]] = set()
    for record in pool:
        pair = (record.district.lower(), record.crop.lower())
        if pair not in seen_pairs:
            selected.append(record)
            seen_pairs.add(pair)
        if len(selected) >= limit:
            return selected
    for record in pool:
        if record not in selected:
            selected.append(record)
        if len(selected) >= limit:
            break
    return selected


def synthetic_kcc_records() -> list[KCCRecord]:
    return [
        KCCRecord("synthetic-01", "Lucknow", "Uttar Pradesh", "wheat", "rabi", "गेहूं में पीला रतुआ दिख रहा है, क्या करें?", "पीले पत्तों की जाँच करें और कृषि विज्ञान केंद्र की सलाह के अनुसार समेकित कीट प्रबंधन अपनाएँ।", "hi", "synthetic"),
        KCCRecord("synthetic-02", "Barabanki", "Uttar Pradesh", "rice", "kharif", "How can I control stem borer in paddy?", "Remove affected tillers and follow local integrated pest management guidance before spraying.", "en", "synthetic"),
        KCCRecord("synthetic-03", "Lucknow", "Uttar Pradesh", "wheat", "rabi", "PM-KISAN payment is pending, where should I verify?", "Verify land and bank details on the official PM-KISAN portal or with the local agriculture office.", "en", "synthetic"),
        KCCRecord("synthetic-04", "Barabanki", "Uttar Pradesh", "mustard", "rabi", "फसल बीमा योजना में नुकसान की सूचना कैसे दें?", "फसल नुकसान की सूचना समय सीमा में आधिकारिक फसल बीमा चैनल और जिला कृषि कार्यालय को दें।", "hi", "synthetic"),
        KCCRecord("synthetic-05", "Sitapur", "Uttar Pradesh", "potato", "rabi", "Are there state subsidy options for drip irrigation?", "Check the current state horticulture subsidy notice and verify eligibility with the district office.", "en", "synthetic"),
    ]


def load_kcc_slice(limit: int = 64, api_key: str | None = None, download: bool = True) -> KCCDatasetSlice:
    """Load real KCC rows when credentials are available, else deterministic smoke rows."""
    key = api_key or os.environ.get("AIKOSH_API_KEY")
    if not key:
        records = select_stratified_records(synthetic_kcc_records(), limit)
        return KCCDatasetSlice(records, "synthetic_fallback", metadata=None, download_result={"status": "synthetic_fallback", "reason": "AIKOSH_API_KEY is unset"})
    try:
        metadata = fetch_aikosh_metadata(key)
        download_result = download_aikosh_dataset(DATA_ROOT, key) if download else {"status": "metadata_only"}
        if _directory_size(DATA_ROOT) > MAX_KCC_WORKING_SET_BYTES:
            raise RuntimeError("AIKosh download exceeded the 500 MB working-set guardrail")
        real_records = select_stratified_records(iter_downloaded_records(DATA_ROOT), limit)
        if real_records:
            _write_compact_slice(DATA_ROOT, real_records)
            return KCCDatasetSlice(real_records, "aikosh", metadata=metadata, download_result=download_result)
        return KCCDatasetSlice(select_stratified_records(synthetic_kcc_records(), limit), "synthetic_fallback", metadata=metadata, download_result=download_result)
    except Exception as exc:  # CI and offline demo must remain deterministic.
        _clear_download_artifacts(DATA_ROOT)
        records = select_stratified_records(synthetic_kcc_records(), limit)
        return KCCDatasetSlice(records, "synthetic_fallback", metadata=None, download_result={"status": "synthetic_fallback", "reason": str(exc)})


# Backwards-compatible name for callers using the original metadata-only hook.
def iter_manifest(path: str | Path) -> Iterator[KCCRecord]:
    yield from iter_downloaded_records(path)
