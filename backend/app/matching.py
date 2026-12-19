"""Conservative medicine identity matching; deliberately no fuzzy name matching."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text.casefold() if text else None


def preview_exact_matches(records: list[dict[str, Any]], medicines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Match only on unique Pharm ID or registration number.

    Synthetic fixtures are excluded from the candidate catalogue. A supplied Pharm ID
    is authoritative for this preview: if it does not resolve uniquely, the record is
    not silently rematched using a weaker identifier or product name.
    """
    by_pharm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_registration: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for medicine in medicines:
        if medicine.get("data_class") == "synthetic":
            continue
        pharm_id = _clean(medicine.get("pharm_id"))
        registration = _clean(medicine.get("registration_number"))
        if pharm_id:
            by_pharm[pharm_id].append(medicine)
        if registration:
            by_registration[registration].append(medicine)

    output = []
    for record in records:
        pharm_id = _clean(record.get("pharm_id"))
        registration = _clean(record.get("registration_number"))
        if pharm_id:
            candidates = by_pharm.get(pharm_id, [])
            key_type = "pharm_id"
        elif registration:
            candidates = by_registration.get(registration, [])
            key_type = "registration_number"
        else:
            candidates = []
            key_type = None

        if len(candidates) == 1:
            status, medicine_id = "exact_identifier", candidates[0].get("id")
        elif len(candidates) > 1:
            status, medicine_id = "ambiguous", None
        else:
            status, medicine_id = "unmatched", None
        output.append({
            "source_row": record.get("source_row"),
            "trade_name": record.get("trade_name"),
            "pharm_id": record.get("pharm_id"),
            "registration_number": record.get("registration_number"),
            "match_status": status,
            "matched_medicine_id": medicine_id,
            "matched_by": key_type if status == "exact_identifier" else None,
            "candidate_count": len(candidates),
            "requires_human_review": status != "exact_identifier",
        })
    return output
