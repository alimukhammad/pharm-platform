"""Create the synthetic SQLite template without opening the configured database."""
import json
from functools import lru_cache
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .demo_samples import extra_prices, extra_scenarios
from .guard_store import GuardStore
from .reconciliation_store import ReconciliationStore
from .watch_store import WatchStore

PRICES = """Pharm ID,Торговая марка,МНН,Производитель,Упаковка ЛП,Номер регистрации,Валюта,Предельная цена (*для отечественных производителей НДС включен в предельную цену),Оптовая цена (с НДС),Розничная цена UZS (с НДС),ИД упаковки,valid from,valid to
DEMO-PHARM-A,Demo medicine A,Demo INN A,Demo maker,10 tablets,DEMO-REG-A,Доллар США,0.75,10000,12000,DEMO-PACK-A,2026-01-01,2026-12-31
DEMO-PHARM-B,Demo medicine B,Demo INN B,Demo maker,16 tablets,DEMO-REG-B,Доллар США,1.25,16000,20000,DEMO-PACK-B,2026-01-01,2026-12-31
DEMO-PHARM-C,Demo medicine C,Demo INN C,Demo labs,20 tablets,DEMO-REG-C,EUR,1.50,19000,22000,DEMO-PACK-C,2026-03-01,2026-12-31
DEMO-PHARM-D,Demo medicine D,Demo INN D,Demo labs,5 vials,DEMO-REG-D,USD,3.50,44000,51000,DEMO-PACK-D,,
DEMO-PHARM-E,Demo medicine E,Demo INN E,Demo maker,100 ml,DEMO-REG-E,UZS,16500,18000,21500,DEMO-PACK-E,2026-02-01,2026-09-30
DEMO-PHARM-F,Demo medicine F,Demo INN F,Demo labs,12 capsules,DEMO-REG-F,EUR,1.15,17000,20400,DEMO-PACK-F,2026-01-01,2026-12-31
DEMO-PHARM-G,Demo medicine G,Demo INN G,Demo maker,30 tablets,DEMO-REG-G,UZS,23500,26000,31000,DEMO-PACK-G,,
DEMO-PHARM-H,Demo medicine H,Demo INN H,Demo maker,15 ml,DEMO-REG-H,USD,0.95,13200,15900,DEMO-PACK-H,2026-06-01,2026-12-31
DEMO-PHARM-I,Demo medicine I,Demo INN I,Demo labs,10 sachets,DEMO-REG-I,EUR,2.40,32000,38400,DEMO-PACK-I,2026-05-01,2026-12-31
DEMO-PHARM-J,Demo medicine J,Demo INN J,Demo maker,6 ampoules,DEMO-REG-J,UZS,15500,17000,20400,DEMO-PACK-J,2026-04-01,2026-12-31
"""
REGISTER = """Pharm ID,Package ID,Product,INN,Manufacturer,Pack description,Registration number
DEMO-PHARM-A,DEMO-PACK-A,Demo medicine A,Demo INN A,Demo maker,10 tablets,DEMO-REG-A
DEMO-PHARM-B,DEMO-PACK-B,Demo medicine B,Demo INN B,Demo maker,20 tablets,DEMO-REG-B
DEMO-PHARM-C,DEMO-PACK-C,Demo medicine C,Demo INN C,Demo labs,20 tablets,DEMO-REG-C
DEMO-PHARM-D,DEMO-PACK-D,Demo medicine D,Demo INN D,Demo labs,5 vials,DEMO-REG-D
DEMO-PHARM-E,DEMO-PACK-E,Demo medicine E,Demo INN E,Demo maker,100 ml,DEMO-REG-E
DEMO-PHARM-G,DEMO-PACK-G,Demo medicine G,Demo INN G,Demo maker,10 tablets,DEMO-REG-G
DEMO-PHARM-H,DEMO-PACK-H,Demo medicine H,Demo INN H,Demo maker,15 ml,DEMO-REG-H
DEMO-PHARM-J,DEMO-PACK-J,Demo medicine J,Demo INN J,Demo maker,6 ampoules,DEMO-REG-J
"""


def visitor_prices():
    # Keep the CLI seed stable. Include three earlier checkpoints in the visitor database.
    for month, values in [(1, [11200, 12700, 11800, 18700, 19100, 21200]),
                          (3, [11800, 13100, 12200, 19200, 18500, 20300]),
                          (5, [12200, 13600, 11700, 18200, 17800, 22400])]:
        for row, price in zip(extra_prices(), values):
            yield dict(row, observed_on=f'2026-{month:02d}-01', observed_price=f'{price}.00')


def visitor_scenarios():
    # Compare a short restock with a demand surge for each product and region.
    for product, demand in [('A', 24), ('B', 40), ('C', 65)]:
        for region, units, lead in [('A', 72, 5), ('B', 320, 9), ('C', 185, 14)]:
            for daily in (demand, demand * 2):
                yield dict(is_synthetic=True, product='Demo product '+product,
                           region='Demo region '+region, available_units=units,
                           avg_daily_demand=f'{daily}.00', lead_time_days=f'{lead}.00')


def trade_example(years, *, include_partners=False):
    rows = [dict(typeCode='C', freqCode='A', period=str(year), reporterCode=860,
                 reporterISO='UZB', reporterDesc='Uzbekistan', flowCode='M',
                 partnerCode=0, partnerISO='W00', partnerDesc='World', partner2Code=0,
                 classificationCode='H6', cmdCode='3004', customsCode='C00', mosCode='0',
                 motCode='0', isReported=False, isAggregate=True, isLeaf=False,
                 isQtyEstimated=False, isNetWgtEstimated=False, qtyUnitAbbr='kg',
                 primaryValue=950000 + (year-2023)*120000, netWgt=9800 + (year-2023)*375)
            for year in years]
    if include_partners:
        for row in rows.copy():
            year = int(row['period'])
            rows.append(dict(row, flowCode='X', primaryValue=147000+(year-2021)*8600,
                             netWgt=1350+(year-2021)*48))
            for code, iso, name, share in [(356, 'IND', 'India', 31), (276, 'DEU', 'Germany', 18)]:
                rows.append(dict(row, partnerCode=code, partnerISO=iso, partnerDesc=name,
                                 primaryValue=row['primaryValue']*share//100, netWgt=row['netWgt']*share//100))
    return json.dumps(dict(demo_only=True, count=len(rows), data=rows, error='')).encode()


@lru_cache(maxsize=1)
def template():
    with TemporaryDirectory() as folder:
        db = Path(folder) / 'seed.db'
        url = 'sqlite:///' + str(db)
        store = ReconciliationStore(url,demo=True)
        store.migrate()
        guard = GuardStore(url)
        guard.seed('Demo')
        for row in visitor_prices():
            case = guard.create(str(uuid4()), row, 'Demo')
            if case['review_status'] == 'needs_verification':
                status = 'dismissed' if row['region'].endswith('C') else 'assigned'
                guard.review(case['id'], 'Demo', status, 'needs_verification', 'Practice review of this invented price.', True)
                if status == 'assigned' and row['observed_on'].startswith('2026-01'):
                    guard.review(case['id'], 'Demo', 'resolved', status, 'Practice review completed.', True)
        for row in extra_prices():
            guard.create(str(uuid4()), row, 'Demo')
        watch = WatchStore(url)
        watch.seed('Demo')
        for row in chain(extra_scenarios(), visitor_scenarios()):
            watch.create(str(uuid4()), row, 'Demo')

        def stage(source, name, content):
            batch = store.upload(source, 'SYNTHETIC-' + name, content, 'Demo')
            if batch['errors'] or not batch['total']:
                raise ValueError('Invalid demo fixture ' + name)
            store.transition(batch['id'], 'validate', 'Demo')
            return batch['id']

        prices = stage('mpa-reference-prices', 'prices.csv', PRICES.encode())
        state = stage('state-register', 'register.csv', REGISTER.encode())
        store.index(prices, 'Demo')
        store.create_run(prices, state, 'Demo')
        trade = stage('un-comtrade', 'trade.json', trade_example(range(2021, 2026), include_partners=True))
        store.transition(trade, 'approve', 'Demo', 'Invented trade examples only', True)
        store.transition(trade, 'promote', 'Demo')
        return db.read_bytes()
