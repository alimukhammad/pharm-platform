"""Safe, provenance-preserving parsers for authorized CSV/XLSX source exports.

This module deliberately does not scrape portals or bypass access controls. Operators
must upload a file they are authorized to use after source terms are reviewed.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

HEADER_ALIASES = {
    "package_id": {"package id", "package_id", "pack id", "ид упаковки"},
    "pack_description": {"pack description", "package description", "pack_description"},
    "pharm_id": {"pharm id", "pharm_id", "pharmid", "pharm-id"},
    "trade_name": {"product", "trade name", "medicine name", "name", "preparation"},
    "manufacturer": {"manufacturer", "manufacturer name", "producer"},
    "inn": {"inn", "international nonproprietary name", "active substance"},
    "registration_number": {"registration number", "registration no", "reg. no", "reg number"},
    "base_price": {"base price", "base_price"},
    "base_price_currency": {"base price currency", "base currency", "base_price_currency"},
    "max_price_with_vat": {"maximum price with vat", "max price with vat", "maximum price incl vat", "max_price_with_vat"},
    "max_price_currency": {"maximum price currency", "price currency", "max price currency", "max_price_currency"},
    "pack_quantity": {"quantity per pack", "pack quantity", "units per pack", "pack_quantity"},
    "dose": {"dose", "dosage"},
    "concentration": {"concentration"},
    "volume": {"volume", "fill volume"},
    "packaging": {"packaging", "package type"},
    "prescription_status": {"prescription status", "prescription/otc", "rx/otc", "prescription_status"},
    "max_wholesale_price": {"maximum wholesale price", "max wholesale price", "max_wholesale_price"},
    "max_retail_price": {"maximum retail price", "max retail price", "max_retail_price", "retail price"},
    "currency": {"currency", "currency code"},
    "valid_from": {"valid from", "effective from", "start date", "valid_from"},
    "valid_to": {"valid to", "effective to", "end date", "valid_to"},
    "strength": {"strength", "dosage strength"},
    "dosage_form": {"dosage form", "form", "pharmaceutical form"},
    "pack_size": {"pack size", "package size", "pack", "pack_size"},
}
REQUIRED_PRICE_FIELDS = {"trade_name", "max_retail_price", "valid_from"}


def norm_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower().replace("\n", " "))


def detect_mapping(headers: list[Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for raw in headers:
        normalized = norm_header(raw)
        for field, aliases in HEADER_ALIASES.items():
            if normalized in aliases and field not in mapping:
                mapping[field] = str(raw)
    return mapping


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value in (None, ""):
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            pass
    return None


def _parse_decimal(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    raw = str(value).strip().replace("\u00a0", " ")
    # Registry cells may append currency labels (for example, "6.18 US dollar"
    # or "85 647.46 sum"). Extract the numeric token without guessing units.
    token = re.sub(r"[^0-9,.-]", "", raw.replace(" ", ""))
    if not token:
        return None
    if "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            token = token.replace(".", "").replace(",", ".")
        else:
            token = token.replace(",", "")
    elif "," in token:
        token = token.replace(",", ".")
    try:
        return Decimal(token)
    except InvalidOperation:
        return None


def _currency_from_value(value: Any) -> str | None:
    raw = str(value or "").lower()
    if any(x in raw for x in ("usd", "us dollar", "dollar", "доллар", "$")):
        return "USD"
    if any(x in raw for x in ("eur", "euro", "evro", "евро", "€")):
        return "EUR"
    if any(x in raw for x in ("rub", "ruble", "руб", "₽")):
        return "RUB"
    if any(x in raw for x in ("sum", "сум", "uzs", "so'm", "сўм", "söm")):
        return "UZS"
    return None


def inspect_upload(filename: str, content: bytes, source_id: str, fetched_at: datetime | None = None) -> dict[str, Any]:
    checksum = hashlib.sha256(content).hexdigest()
    suffix = Path(filename).suffix.lower()
    sheets: list[dict[str, Any]] = []
    if suffix == ".csv":
        decoded = content.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(decoded)))
        sheets.append({"name": "CSV", "headers": rows[0] if rows else [], "rows": rows[1:] if rows else []})
    elif suffix in {".xlsx", ".xlsm"}:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        for ws in wb.worksheets:
            iterator = ws.iter_rows(values_only=True)
            first = next(iterator, ())
            sheets.append({"name": ws.title, "headers": list(first), "rows": [list(row) for row in iterator]})
        wb.close()
    else:
        raise ValueError("Unsupported file type. Upload CSV or modern Excel (.xlsx/.xlsm).")

    results = []
    for sheet in sheets:
        mapping = detect_mapping(sheet["headers"])
        missing = sorted(REQUIRED_PRICE_FIELDS - mapping.keys()) if source_id == "mpa-reference-prices" else []
        valid_rows = 0
        row_errors = []
        records_preview = []
        header_positions = {header: index for index, header in enumerate(sheet["headers"])}
        for index, row in enumerate(sheet["rows"], start=2):
            record = {field: row[header_positions[header]] if header in header_positions and header_positions[header] < len(row) else None for field, header in mapping.items()}
            errors = []
            if source_id == "mpa-reference-prices":
                if not record.get("trade_name"):
                    errors.append("missing_trade_name")
                price = _parse_decimal(record.get("max_retail_price"))
                if price is None or price < 0:
                    errors.append("invalid_max_retail_price")
                start = _parse_date(record.get("valid_from"))
                if start is None:
                    errors.append("invalid_or_missing_valid_from")
                end = _parse_date(record.get("valid_to"))
                if end and start and end < start:
                    errors.append("valid_to_before_valid_from")
            if errors:
                if len(row_errors) < 50:
                    row_errors.append({"row": index, "errors": errors})
            else:
                valid_rows += 1
                normalized = {}
                for field, value in record.items():
                    if field in {"base_price", "max_price_with_vat", "max_wholesale_price", "max_retail_price"}:
                        parsed = _parse_decimal(value)
                        normalized[field] = str(parsed) if parsed is not None else None
                        if source_id == "mpa-reference-prices":
                            detected_currency = _currency_from_value(value)
                            if field == "base_price" and detected_currency:
                                normalized["base_price_currency"] = detected_currency
                            elif field in {"max_price_with_vat", "max_wholesale_price", "max_retail_price"}:
                                normalized["max_price_currency"] = detected_currency or "UZS"
                    elif field in {"valid_from", "valid_to"}:
                        parsed_date = _parse_date(value)
                        normalized[field] = parsed_date.isoformat() if parsed_date else None
                    else:
                        normalized[field] = str(value).strip() if value not in (None, "") else None
                if len(records_preview) < 100:
                    records_preview.append({"source_row": index, **normalized})
        results.append({"sheet": sheet["name"], "row_count": len(sheet["rows"]), "headers": [str(h) for h in sheet["headers"]], "mapping": mapping, "missing_required_fields": missing, "valid_rows": valid_rows, "row_errors_sample": row_errors, "records_preview": records_preview, "records_preview_truncated": valid_rows > len(records_preview)})

    return {
        "source_id": source_id,
        "filename": Path(filename).name,
        "media_type": "text/csv" if suffix == ".csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "sha256": checksum,
        "fetched_at": (fetched_at or datetime.now().astimezone()).isoformat(),
        "sheets": results,
        "structural_validation_passed": source_id != "mpa-reference-prices" or any(not s["missing_required_fields"] and s["valid_rows"] > 0 for s in results),
        "promotion_allowed": False,
        "notice": "Inspection only: promotion is disabled in this workflow. Preview is limited to 100 valid rows per sheet. Confirm source authorization, terms, publication date, and mappings before any separately approved import.",
    }


def write_raw_artifact(directory: str, filename: str, content: bytes, checksum: str) -> str:
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)[:120]
    target = root / f"{checksum[:16]}-{safe_name}"
    target.write_bytes(content)
    return str(target)
