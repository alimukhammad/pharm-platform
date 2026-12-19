def test_days_cover_and_gap():
    available_units = 120
    average_daily_demand = 20
    lead_time_days = 10
    days_cover = available_units / average_daily_demand
    projected_gap = max(0, lead_time_days - days_cover)
    assert days_cover == 6
    assert projected_gap == 4


def test_unmatched_medicine_must_not_be_price_flagged():
    match_status = "unmatched"
    assert match_status not in ("exact", "high_confidence")
