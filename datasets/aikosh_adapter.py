"""AIKosh integration boundary.

This adapter intentionally handles metadata and manifest rows only. Raw faces,
voices, PII, and dataset payloads should stay in the approved data environment.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
from typing import Iterator


@dataclass(frozen=True)
class AikoshRecord:
    record_id: str
    modality: str
    label: str
    split: str
    language: str = "und"
    region: str = "unknown"
    device: str = "unknown"
    consented: bool = False


def iter_manifest(path: str | Path) -> Iterator[AikoshRecord]:
    """Yield validated metadata rows from a CSV manifest, never raw payloads."""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            record = AikoshRecord(
                record_id=row["record_id"],
                modality=row["modality"],
                label=row["label"],
                split=row.get("split", "test"),
                language=row.get("language", "und"),
                region=row.get("region", "unknown"),
                device=row.get("device", "unknown"),
                consented=row.get("consented", "false").lower() == "true",
            )
            if not record.consented:
                raise ValueError(f"Manifest record {record.record_id} is not marked consented")
            yield record


def stratification_keys(record: AikoshRecord) -> tuple[str, ...]:
    """Return the recommended subgroup axes for benchmark aggregation."""
    return (record.modality, record.label, record.language, record.region, record.device)
