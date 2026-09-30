import csv
import io
import urllib.request
from decimal import Decimal, InvalidOperation
from procurement.models import Airport, Currency, ExchangeRate

OPENFLIGHTS_URL = 'https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat'

# Baseline list of 48 major world & African aviation currencies with approximate baseline rates to USD
MAJOR_CURRENCIES = [
    ('USD', 'US Dollar', '1.0', '$'),
    ('EUR', 'Euro', '0.92', 'EUR'),
    ('GBP', 'British Pound', '0.78', 'GBP'),
    ('KES', 'Kenya Shilling', '130.0', 'KSh'),
    ('ZAR', 'South African Rand', '18.2', 'R'),
    ('EGP', 'Egyptian Pound', '48.5', 'EGP'),
    ('NGN', 'Nigerian Naira', '1600.0', 'NGN'),
    ('GHS', 'Ghanaian Cedi', '15.5', 'GHS'),
    ('TZS', 'Tanzanian Shilling', '2700.0', 'TSh'),
    ('UGX', 'Ugandan Shilling', '3700.0', 'USh'),
    ('RWF', 'Rwandan Franc', '1350.0', 'FRw'),
    ('ETB', 'Ethiopian Birr', '115.0', 'Br'),
    ('MAD', 'Moroccan Dirham', '9.8', 'MAD'),
    ('DZD', 'Algerian Dinar', '134.0', 'DA'),
    ('TND', 'Tunisian Dinar', '3.1', 'DT'),
    ('XOF', 'West African CFA Franc', '605.0', 'CFA'),
    ('XAF', 'Central African CFA Franc', '605.0', 'FCFA'),
    ('MUR', 'Mauritian Rupee', '46.0', 'MUR'),
    ('SCR', 'Seychellois Rupee', '13.8', 'SCR'),
    ('BWP', 'Botswana Pula', '13.5', 'P'),
    ('NAD', 'Namibian Dollar', '18.2', 'N$'),
    ('ZMW', 'Zambian Kwacha', '26.5', 'ZK'),
    ('MZN', 'Mozambican Metical', '63.8', 'MT'),
    ('AOA', 'Angolan Kwanza', '910.0', 'Kz'),
    ('CDF', 'Congolese Franc', '2850.0', 'FC'),
    ('DJF', 'Djiboutian Franc', '178.0', 'DJF'),
    ('SOS', 'Somali Shilling', '570.0', 'SOS'),
    ('SDG', 'Sudanese Pound', '600.0', 'SDG'),
    ('SSP', 'South Sudanese Pound', '1550.0', 'SSP'),
    ('GNF', 'Guinean Franc', '8600.0', 'FG'),
    ('SLL', 'Sierra Leonean Leone', '22500.0', 'Le'),
    ('LRD', 'Liberian Dollar', '194.0', 'L$'),
    ('GMD', 'Gambian Dalasi', '71.0', 'D'),
    ('CVE', 'Cape Verdean Escudo', '101.5', 'Esc'),
    ('AED', 'UAE Dirham', '3.6725', 'AED'),
    ('SAR', 'Saudi Riyal', '3.75', 'SAR'),
    ('QAR', 'Qatari Riyal', '3.64', 'QR'),
    ('CAD', 'Canadian Dollar', '1.36', 'CAD'),
    ('AUD', 'Australian Dollar', '1.50', 'AUD'),
    ('JPY', 'Japanese Yen', '155.0', 'JPY'),
    ('CNY', 'Chinese Yuan', '7.24', 'CNY'),
    ('INR', 'Indian Rupee', '83.5', 'INR'),
    ('CHF', 'Swiss Franc', '0.90', 'CHF'),
    ('TRY', 'Turkish Lira', '34.0', 'TRY'),
    ('BRL', 'Brazilian Real', '5.45', 'BRL'),
    ('SGD', 'Singapore Dollar', '1.34', 'SGD'),
    ('HKD', 'Hong Kong Dollar', '7.81', 'HKD'),
]

def fetch_and_import_global_airports(source_url=OPENFLIGHTS_URL):
    """Downloads OpenFlights world airport dataset and upserts them."""
    req = urllib.request.Request(source_url, headers={'User-Agent': 'AFRAA-Fuel-Procurement/1.0'})
    with urllib.request.urlopen(req, timeout=45) as response:
        content = response.read().decode('utf-8', errors='replace')
    return import_airports_from_csv_stream(io.StringIO(content), is_openflights=True)

def import_airports_from_csv_stream(stream, is_openflights=False):
    reader = csv.reader(stream)
    existing_airports = {a.icao_code: a for a in Airport.objects.all()}
    to_create = []
    to_update = []
    seen_in_batch = set()
    skipped_count = 0

    if not is_openflights:
        header = next(reader, None)
        if not header:
            return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0}
        header_map = {}
        for idx, col in enumerate(header):
            cleaned = col.strip().lower().replace(' ', '_').replace('-', '_')
            if cleaned in ('icao_code', 'icao'):
                header_map['icao'] = idx
            elif cleaned in ('iata_code', 'iata'):
                header_map['iata'] = idx
            elif cleaned in ('name', 'airport_name', 'airport'):
                header_map['name'] = idx
            elif cleaned in ('country', 'nation'):
                header_map['country'] = idx

        if 'icao' not in header_map:
            raise ValueError("CSV is missing mandatory 'icao_code' column header.")

        for row in reader:
            if not row or len(row) <= header_map['icao']:
                continue
            icao = row[header_map['icao']].strip().upper()
            if len(icao) != 4 or not icao.isalnum():
                skipped_count += 1
                continue
            iata = ''
            if 'iata' in header_map and len(row) > header_map['iata']:
                raw_iata = row[header_map['iata']].strip().upper()
                if len(raw_iata) == 3 and raw_iata.isalnum():
                    iata = raw_iata
            name = ''
            if 'name' in header_map and len(row) > header_map['name']:
                name = row[header_map['name']].strip()[:100]
            country = ''
            if 'country' in header_map and len(row) > header_map['country']:
                country = row[header_map['country']].strip()[:100]

            if icao in seen_in_batch:
                continue
            seen_in_batch.add(icao)

            if icao in existing_airports:
                obj = existing_airports[icao]
                changed = False
                if name and obj.name != name:
                    obj.name = name
                    changed = True
                if country and obj.country != country:
                    obj.country = country
                    changed = True
                if iata and obj.iata_code != iata:
                    obj.iata_code = iata
                    changed = True
                if changed:
                    to_update.append(obj)
            else:
                to_create.append(Airport(
                    icao_code=icao,
                    iata_code=iata,
                    name=name or f"Airport {icao}",
                    country=country or "International"
                ))
    else:
        for row in reader:
            if len(row) < 6:
                continue
            name = row[1].strip()[:100]
            country = row[3].strip()[:100]
            raw_iata = row[4].strip().upper()
            icao = row[5].strip().upper()

            if len(icao) != 4 or icao == r'\N' or not icao.isalnum():
                skipped_count += 1
                continue

            iata = raw_iata if (len(raw_iata) == 3 and raw_iata != r'\N' and raw_iata.isalnum()) else ''

            if icao in seen_in_batch:
                continue
            seen_in_batch.add(icao)

            if icao in existing_airports:
                obj = existing_airports[icao]
                changed = False
                if name and obj.name != name:
                    obj.name = name
                    changed = True
                if country and obj.country != country:
                    obj.country = country
                    changed = True
                if iata and obj.iata_code != iata:
                    obj.iata_code = iata
                    changed = True
                if changed:
                    to_update.append(obj)
            else:
                to_create.append(Airport(
                    icao_code=icao,
                    iata_code=iata,
                    name=name,
                    country=country
                ))

    batch_size = 1000
    if to_create:
        Airport.objects.bulk_create(to_create, batch_size=batch_size)
    if to_update:
        Airport.objects.bulk_update(to_update, ['name', 'iata_code', 'country'], batch_size=batch_size)

    return {
        'created': len(to_create),
        'updated': len(to_update),
        'skipped': skipped_count,
        'total': len(to_create) + len(to_update)
    }

def import_currencies_from_csv_stream(stream):
    reader = csv.reader(stream)
    header = next(reader, None)
    if not header:
        return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0}

    header_map = {}
    for idx, col in enumerate(header):
        cleaned = col.strip().lower().replace(' ', '_').replace('-', '_')
        if cleaned in ('code', 'currency_code', 'currency'):
            header_map['code'] = idx
        elif cleaned in ('name', 'currency_name'):
            header_map['name'] = idx
        elif cleaned in ('exchange_rate_to_usd', 'rate', 'exchange_rate', 'usd_rate'):
            header_map['rate'] = idx
        elif cleaned in ('symbol', 'currency_symbol'):
            header_map['symbol'] = idx

    if 'code' not in header_map:
        raise ValueError("CSV is missing mandatory 'code' column.")

    created = 0
    updated = 0
    skipped = 0

    for row in reader:
        if not row or len(row) <= header_map['code']:
            continue
        code = row[header_map['code']].strip().upper()
        if not code or len(code) > 10:
            skipped += 1
            continue

        name = row[header_map['name']].strip() if ('name' in header_map and len(row) > header_map['name']) else code
        symbol = row[header_map['symbol']].strip() if ('symbol' in header_map and len(row) > header_map['symbol']) else code
        
        rate_val = Decimal('1.0')
        if 'rate' in header_map and len(row) > header_map['rate']:
            raw_rate = row[header_map['rate']].strip()
            try:
                rate_val = Decimal(raw_rate)
            except (InvalidOperation, ValueError):
                pass

        obj, is_new = Currency.objects.get_or_create(
            code=code,
            defaults={
                'name': name[:50],
                'exchange_rate_to_usd': rate_val,
                'symbol': symbol[:5] or '$'
            }
        )

        if is_new:
            created += 1
        else:
            obj.name = name[:50]
            obj.exchange_rate_to_usd = rate_val
            if symbol:
                obj.symbol = symbol[:5]
            obj.save()
            updated += 1

        ExchangeRate.objects.create(
            currency=code,
            target_currency='USD',
            rate=rate_val,
            source='Bulk CSV Ingestion'
        )

    return {
        'created': created,
        'updated': updated,
        'skipped': skipped,
        'total': created + updated
    }

def seed_major_currencies():
    created = 0
    updated = 0
    for code, name, rate_str, sym in MAJOR_CURRENCIES:
        rate = Decimal(rate_str)
        obj, is_new = Currency.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'exchange_rate_to_usd': rate,
                'symbol': sym
            }
        )
        if is_new:
            created += 1
        else:
            obj.name = name
            obj.exchange_rate_to_usd = rate
            obj.symbol = sym
            obj.save()
            updated += 1

        ExchangeRate.objects.create(
            currency=code,
            target_currency='USD',
            rate=rate,
            source='AFRAA Baseline Currency Seeder'
        )

    return {'created': created, 'updated': updated, 'total': created + updated}
