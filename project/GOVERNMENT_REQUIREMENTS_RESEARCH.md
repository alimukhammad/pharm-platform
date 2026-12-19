# Government-source requirements research

Research snapshot: 2026-12-16. This is product/engineering research, not legal advice.

## Evidence reviewed

| Source | What is publicly visible | Product implication | Remaining verification |
|---|---|---|---|
| MPA reference-price registry | Searchable registry page; visible columns include Pharm ID, pharmaceutical product, manufacturer, INN, registration number, base price, maximum price with VAT, maximum wholesale price with VAT, maximum retail price with VAT. The page is headed “Reference Prices Registry from 10.12.2026”, exposes previous-period links, shows an XLS export affordance and a 20-row page-size control. | Preserve the source's identifiers, distinct price columns, currency per price field, VAT semantics and historical versions. | Actual XLS click/download behavior, API behavior, complete row schema, pagination semantics, effective-date semantics, update cadence, terms and licensing. The export affordance is visible, but its download was not executed. |
| State Register, Supplement No. 30 (2026) | Public archive listing dated 22.10.2026 with eight Excel categories: domestic medicines, CIS medicines, foreign medicines, pharmaceutical substances, in-vivo diagnostics, medical equipment, medical products and in-vitro diagnostic devices. | Ingest workbook/sheet category; separate medicines from substances/devices/diagnostics; retain source workbook and sheet provenance. | Actual files, file hashes, sheet names, headers, row counts, identifier semantics, amendments and licensing. |
| Lex.uz Regulation No. 3735 | Registered 25.12.2025; effective 28.03.2026. It describes the reference-price process for registered prescription medicines and states exclusions. Product presentation includes dosage form, pack count, dose, concentration, volume and packaging. It describes chronological publication, free public access and retention during certificate validity plus five years after expiry. | Model product presentation, scope/exclusions, effective-dated price versions and historical retention. Unknown classification or missing pack dimensions must block comparison and route to review. | Local legal/compliance review of current consolidated text, amendments, exclusions, interpretation and operational retention policy. |

## Requirements captured in the application

The API endpoint `GET /api/v1/requirements` returns structured requirements with IDs, source URLs, source locators, evidence status, implementation status, acceptance criteria and limitations. The Data & Sources page displays these records.

## Data modelling changes

- Medicine catalogue now has planned fields for prescription status, registration validity, pack quantity and packaging.
- Reference-price model separates base-price currency from local ceiling-price currency and includes maximum price with VAT plus a VAT flag.
- `source_evidence` stores dated evidence observations and optional artifact checksums.
- `product_requirements` stores source-traceable requirement records and acceptance criteria.

## Important interpretation controls

- The public MPA page shows base price values with currency labels (sample rows include US dollars and euros) alongside maximum/wholesale/retail ceilings shown in Uzbek sum. Do not apply one currency to all columns.
- Regulation No. 3735 is scoped to prescription products and has stated exclusions. Do not automatically treat every State Register item as eligible for reference-price compliance.
- Trade statistics and production statistics are market indicators, not pharmacy inventory or SKU availability.
- Public discoverability is not equivalent to permission for automated scraping or unrestricted reuse.
- No source connector is enabled by this research. No government file has been acquired in the development runtime.
