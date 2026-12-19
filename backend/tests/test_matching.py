from app.matching import preview_exact_matches


def test_matches_unique_official_identifier_only_and_excludes_synthetic():
    medicines = [
        {"id": "official-1", "pharm_id": "UZ-1", "registration_number": "REG-1", "data_class": "official"},
        {"id": "demo-1", "pharm_id": "UZ-2", "data_class": "synthetic"},
    ]
    records = [
        {"source_row": 2, "pharm_id": "uz-1", "trade_name": "Different label"},
        {"source_row": 3, "pharm_id": "UZ-2", "trade_name": "Demo collision"},
        {"source_row": 4, "trade_name": "Same medicine name"},
    ]
    result = preview_exact_matches(records, medicines)
    assert result[0]["match_status"] == "exact_identifier"
    assert result[0]["matched_medicine_id"] == "official-1"
    assert result[1]["match_status"] == "unmatched"
    assert result[2]["match_status"] == "unmatched"


def test_duplicate_identifier_is_ambiguous_and_never_auto_selected():
    medicines = [
        {"id": "one", "registration_number": "REG-X", "data_class": "official"},
        {"id": "two", "registration_number": "REG-X", "data_class": "official"},
    ]
    result = preview_exact_matches([{"registration_number": "REG-X"}], medicines)[0]
    assert result["match_status"] == "ambiguous"
    assert result["matched_medicine_id"] is None
    assert result["requires_human_review"] is True
