"""Invented inputs shared by the seed CLI and temporary visitor workspaces."""
def extra_prices():
    # Monthly prices per pack for the two unambiguous 2026 demo references.
    series = [
        ('A', 10, 'A', [11500, 11800, 12000, 12400, 13500, 14200]),
        ('A', 10, 'B', [14400, 13800, 12800, 12000, 11900, 11600]),
        ('A', 10, 'C', [11950, 12050, 11900, 12100, 11800, 12000]),
        ('B', 16, 'A', [19000, 18700, 19300, 19800, 19000, 18600]),
        ('B', 16, 'B', [18200, 18600, 19000, 20500, 21900, 22600]),
        ('B', 16, 'C', [23000, 22000, 21100, 19600, 18800, 18200]),
    ]
    for month in range(6):
        for pack, quantity, region, prices in series:
            yield dict(is_synthetic=True, package_id='DEMO-PACK-' + pack,
                       pharm_id='DEMO-PHARM-' + pack, pack_quantity=quantity,
                       region='Demo region ' + region, observed_on=f'2026-{month+7:02d}-01',
                       observed_price=f'{prices[month]}.00', currency='UZS',
                       price_basis='retail_per_pack', vat_included=True)


def extra_scenarios():
    # Compare three delivery times with the same starting stock and demand.
    for product, demand in [('A', 15), ('B', 32), ('C', 48)]:
        for region, cover, delays in [
            ('A', 8, (-2, 3, 7)), ('B', 14, (0, 5, 10)), ('C', 21, (-4, 1, 14))
        ]:
            for delay in delays:
                yield dict(is_synthetic=True, product='Demo product ' + product,
                           region='Demo region ' + region, available_units=cover*demand,
                           avg_daily_demand=f'{demand}.00', lead_time_days=f'{cover+delay}.00')
