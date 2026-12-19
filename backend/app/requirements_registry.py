"""Source-traceable product requirements derived from Uzbekistan public sources.

These are implementation requirements, not legal advice. Legal scope must be reviewed
by an authorized local compliance reviewer before operational use.
"""
from __future__ import annotations

REQUIREMENTS = [
    {
        "id": "UZ-REG-3735-SCOPE-001",
        "module": "PharmaGuard",
        "title": "Apply reference pricing only to in-scope registered prescription medicines",
        "requirement": "Reference-price workflows must distinguish registered prescription medicines from excluded categories. Regulation 3735 states that the procedure applies to registered prescription medicines manufactured during the registration certificate validity period; it excludes OTC medicines, pharmaceutical substances and specified orphan medicines/products.",
        "source_id": "lex-regulation-3735",
        "source_url": "https://www.lex.uz/en/docs/7952213",
        "source_locator": "Regulation No. 3735, general provisions / scope",
        "evidence_status": "public_text_reviewed",
        "implementation_status": "partially_implemented",
        "acceptance_criteria": [
            "Catalogue records can store prescription/OTC classification and registration validity dates.",
            "Out-of-scope products are blocked from regulated reference-price comparisons.",
            "Unknown classification is routed to review, not assumed in scope."
        ],
        "limitations": "The regulation's full exclusions and amendments require local legal review before production rules are enabled."
    },
    {
        "id": "UZ-REG-3735-PACK-002",
        "module": "Shared Catalogue",
        "title": "Match the complete product presentation",
        "requirement": "Reference-price identity must account for trade name, dosage form, quantity per pack, dose, concentration, volume and packaging; active-ingredient similarity alone is insufficient.",
        "source_id": "lex-regulation-3735",
        "source_url": "https://www.lex.uz/en/docs/7952213",
        "source_locator": "Regulation No. 3735, definitions of reference pricing and registry",
        "evidence_status": "public_text_reviewed",
        "implementation_status": "partially_implemented",
        "acceptance_criteria": [
            "Canonical medicine presentation stores dosage form, pack quantity, dose, concentration, volume and packaging.",
            "A comparison is blocked when a required presentation dimension is missing or conflicts.",
            "Pharm ID and registration number are retained as identifiers, not substitutes for pack validation."
        ],
        "limitations": "The public portal's exact pack-field encoding and State Register workbook columns still need file-level inspection."
    },
    {
        "id": "UZ-REG-3735-HISTORY-003",
        "module": "PharmaGuard",
        "title": "Preserve chronological reference-price history",
        "requirement": "Reference-price changes must be stored as effective-dated versions; prior values must not be overwritten. The regulation describes chronological publication and retention during certificate validity plus five years after expiry.",
        "source_id": "lex-regulation-3735",
        "source_url": "https://www.lex.uz/en/docs/7952213",
        "source_locator": "Regulation No. 3735, public disclosure and record-retention provisions",
        "evidence_status": "public_text_reviewed",
        "implementation_status": "schema_present_api_pending",
        "acceptance_criteria": [
            "Each price version has valid_from and valid_to dates.",
            "Historical versions remain queryable and are not destructively updated.",
            "Retention policy is configurable and reviewed against applicable law."
        ],
        "limitations": "The regulation's retention period is reflected as a requirement; actual legal retention implementation needs counsel/data-owner approval."
    },
    {
        "id": "UZ-MPA-REGISTRY-FIELDS-004",
        "module": "Shared Catalogue / PharmaGuard",
        "title": "Capture public reference registry identifiers and price fields",
        "requirement": "The MPA public reference-price registry displays Pharm ID, product, manufacturer, INN, registration number, base price, maximum price with VAT, maximum wholesale price with VAT and maximum retail price with VAT. Sample base-price labels include US dollars and euros, while ceiling-price labels are Uzbek sum; the page also exposes an XLS export affordance and a 20-row page-size control.",
        "source_id": "mpa-reference-prices",
        "source_url": "https://mpa.uz/en/reference-prices",
        "source_locator": "Public reference-price registry table headers",
        "evidence_status": "public_page_observed",
        "implementation_status": "partially_implemented",
        "acceptance_criteria": [
            "All displayed identifiers and price columns can be mapped independently.",
            "Base-price currency is stored separately from UZS ceiling-price currency.",
            "VAT inclusion is represented explicitly in field metadata."
        ],
        "limitations": "The XLS export affordance is visible but its download behavior has not been tested. API, pagination semantics, complete field schema, effective dates and reuse terms have not been verified."
    },
    {
        "id": "UZ-STATE-REGISTER-CATEGORIES-005",
        "module": "Shared Catalogue",
        "title": "Keep medicine records separate from devices and substances",
        "requirement": "The State Register archive lists separate workbook categories for domestic medicines, CIS medicines, foreign medicines, pharmaceutical substances, in-vivo diagnostics, medical equipment, medical products and in-vitro diagnostic devices.",
        "source_id": "state-register",
        "source_url": "https://old.uzpharm-control.uz/en/pages/state-register-of-medicines-and-medical-products",
        "source_locator": "State Register supplement No. 30, 2026 archive listing",
        "evidence_status": "public_page_observed",
        "implementation_status": "planned",
        "acceptance_criteria": [
            "Ingestion records retain workbook and sheet category.",
            "Medicines, substances, diagnostics, devices and equipment are classified separately.",
            "Non-medicine categories cannot enter PharmaGuard medicine price comparison."
        ],
        "limitations": "Actual workbook contents, column names, record counts and file hashes have not yet been inspected."
    },
]

SOURCE_NOTES = {
    "lex-regulation-3735": {
        "name": "Reference-price regulation No. 3735",
        "url": "https://www.lex.uz/en/docs/7952213",
        "evidence_status": "public_text_reviewed",
        "last_checked": "2026-12-16",
        "note": "Registered 25 Dec 2025; effective 28 Mar 2026. Requirements extracted from public legal text; local legal review remains required."
    },
    "mpa-reference-prices": {
        "name": "MPA reference-price registry",
        "url": "https://mpa.uz/en/reference-prices",
        "evidence_status": "public_page_observed",
        "last_checked": "2026-12-16",
        "note": "Search-indexed public page exposes registry columns and sample rows. Download/API behavior and reuse terms remain unverified."
    },
    "state-register": {
        "name": "State Register of Medicines and Medical Devices",
        "url": "https://old.uzpharm-control.uz/en/pages/state-register-of-medicines-and-medical-products",
        "evidence_status": "public_page_observed",
        "last_checked": "2026-12-16",
        "note": "Public page lists Supplement No. 30, 2026 and eight workbook categories. Actual Excel archives not yet acquired or inspected."
    }
}
