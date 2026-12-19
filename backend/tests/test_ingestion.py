from datetime import date
from app.ingestion import inspect_upload


def test_reference_price_csv_inspection_maps_and_validates_rows():
    csv_bytes = (
        "Pharm ID,Product,Manufacturer,INN,Maximum retail price,Valid from,Valid to\n"
        "UZ-001,Test medicine,Maker,Test INN,12000,2026-03-28,\n"
        "UZ-002,Another medicine,Maker,Other INN,-10,2026-03-28,\n"
    ).encode()
    result = inspect_upload("prices.csv", csv_bytes, "mpa-reference-prices")
    sheet = result["sheets"][0]
    assert result["structural_validation_passed"] is True
    assert result["promotion_allowed"] is False
    assert sheet["mapping"]["pharm_id"] == "Pharm ID"
    assert sheet["valid_rows"] == 1
    assert sheet["row_errors_sample"][0]["errors"] == ["invalid_max_retail_price"]


def test_missing_effective_date_blocks_price_promotion():
    csv_bytes = b"Product,Maximum retail price\nTest medicine,12000\n"
    result = inspect_upload("prices.csv", csv_bytes, "mpa-reference-prices")
    assert result["promotion_allowed"] is False
    assert "valid_from" in result["sheets"][0]["missing_required_fields"]


def test_checksum_is_stable_and_sha256_length():
    payload = b"Product,Maximum retail price,Valid from\nTest,12000,2026-03-28\n"
    first = inspect_upload("prices.csv", payload, "mpa-reference-prices")
    second = inspect_upload("prices.csv", payload, "mpa-reference-prices")
    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64


def test_inspection_returns_normalized_preview_without_promoting():
    payload = (
        "Pharm ID,Product,Maximum retail price,Valid from\n"
        "UZ-100,Example medicine,12500,28.03.2026\n"
    ).encode()
    result = inspect_upload("registry.csv", payload, "mpa-reference-prices")
    record = result["sheets"][0]["records_preview"][0]
    assert record["pharm_id"] == "UZ-100"
    assert record["max_retail_price"] == "12500"
    assert record["valid_from"] == "2026-03-28"
    assert result["structural_validation_passed"] is True
    assert result["promotion_allowed"] is False


def test_preview_is_limited_to_100_records():
    rows = ["Pharm ID,Product,Maximum retail price,Valid from"]
    rows.extend(f"UZ-{i},Medicine {i},1000,2026-03-28" for i in range(105))
    result = inspect_upload("registry.csv", "\n".join(rows).encode(), "mpa-reference-prices")
    sheet = result["sheets"][0]
    assert sheet["valid_rows"] == 105
    assert len(sheet["records_preview"]) == 100
    assert sheet["records_preview_truncated"] is True


def test_mpa_currency_labels_are_parsed_separately():
    from app.ingestion import inspect_upload
    content = (
        'Pharm ID,Product,Maximum retail price,Base price,Valid from\n'
        'P-1,Example 10 mg tablets,"118 193.50 sum","6.18 US dollar",2026-12-10\n'
    ).encode()
    result = inspect_upload('prices.csv', content, 'mpa-reference-prices')
    row = result['sheets'][0]['records_preview'][0]
    assert row['max_retail_price'] == '118193.50'
    assert row['base_price'] == '6.18'
    assert row['max_price_currency'] == 'UZS'
    assert row['base_price_currency'] == 'USD'


def test_mpa_base_price_euro_currency_is_preserved():
    from app.ingestion import inspect_upload
    content = (
        'Pharm ID,Product,Maximum retail price,Base price,Valid from\n'
        'P-2,Example 20 mg tablets,"11 996 558.06 sum","559.54 euro",2026-12-10\n'
    ).encode()
    result = inspect_upload('prices.csv', content, 'mpa-reference-prices')
    row = result['sheets'][0]['records_preview'][0]
    assert row['base_price'] == '559.54'
    assert row['base_price_currency'] == 'EUR'
    assert row['max_price_currency'] == 'UZS'
