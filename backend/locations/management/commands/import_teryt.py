"""Import Polish cities and TERYT areas from GUS TERYT CSV files.

Usage:
    python manage.py import_teryt --simc PATH --terc PATH --wmrodz PATH
    python manage.py import_teryt --simc PATH --terc PATH --wmrodz PATH --include-city-parts

Official datasets can be downloaded from https://eteryt.stat.gov.pl/
(Urzedowy Rejestr TERYT -> Pliki pelne -> CSV):
  - SIMC_Urzedowy_YYYY-MM-DD.csv
  - TERC_Urzedowy_YYYY-MM-DD.csv
  - WMRODZ_YYYY-MM-DD.csv
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from locations.models import Area, City
from locations.utils import normalize_text

DEFAULT_CITY_RM_CODES = {'96'}
DEFAULT_OFFICIAL_AREA_RM_CODES = {'95', '98'}
DEFAULT_CITY_PART_RM_CODES = {'99'}


def _open_teryt_csv(path: Path):
    """Open a TERYT CSV file (UTF-8 with optional BOM) and return (fh, DictReader)."""
    if not path.is_file():
        raise CommandError(f'File not found: {path}')

    fh = path.open('r', encoding='utf-8-sig', newline='')
    sample = fh.readline()
    fh.seek(0)
    delimiter = ';' if ';' in sample else ','
    reader = csv.DictReader(fh, delimiter=delimiter)
    if reader.fieldnames:
        reader.fieldnames = [name.strip().upper() for name in reader.fieldnames]
    return fh, reader


def _load_wmrodz(path: Path):
    """Return (city_rm_codes, official_area_rm_codes, city_part_rm_codes) from WMRODZ."""
    city_codes = set()
    official_area_codes = set()
    city_part_codes = set()

    fh, reader = _open_teryt_csv(path)
    with fh:
        required = {'RM', 'NAZWA_RM'}
        if not required.issubset(set(reader.fieldnames or [])):
            raise CommandError(f'WMRODZ file {path} is missing required columns: {required}')

        for row in reader:
            rm = (row.get('RM') or '').strip()
            nazwa = (row.get('NAZWA_RM') or '').strip().lower()
            if not rm:
                continue
            if nazwa == 'miasto':
                city_codes.add(rm)
            elif nazwa in ('dzielnica', 'delegatura') or 'dzielnica' in nazwa or 'delegatura' in nazwa:
                official_area_codes.add(rm)
            elif 'część miasta' in nazwa or 'czesc miasta' in nazwa:
                city_part_codes.add(rm)

    return (
        city_codes or DEFAULT_CITY_RM_CODES,
        official_area_codes or DEFAULT_OFFICIAL_AREA_RM_CODES,
        city_part_codes or DEFAULT_CITY_PART_RM_CODES,
    )


def _load_voivodeships(path: Path):
    """Return a dict mapping 2-digit WOJ code -> formatted voivodeship name from TERC."""
    voivodeships = {}

    fh, reader = _open_teryt_csv(path)
    with fh:
        required = {'WOJ', 'POW', 'GMI', 'RODZ', 'NAZWA'}
        if not required.issubset(set(reader.fieldnames or [])):
            raise CommandError(f'TERC file {path} is missing required columns: {required}')

        for row in reader:
            woj = (row.get('WOJ') or '').strip()
            pow_code = (row.get('POW') or '').strip()
            gmi = (row.get('GMI') or '').strip()
            rodz = (row.get('RODZ') or '').strip()
            nazwa = (row.get('NAZWA') or '').strip()

            if woj and not pow_code and not gmi and not rodz and nazwa:
                voivodeships[woj] = nazwa.title()

    return voivodeships


class Command(BaseCommand):
    help = 'Import Polish cities and TERYT areas (dzielnica/delegatura) from GUS TERYT CSV files.'

    def add_arguments(self, parser):
        parser.add_argument('--simc', required=True, help='Path to SIMC CSV file.')
        parser.add_argument('--terc', required=True, help='Path to TERC CSV file.')
        parser.add_argument('--wmrodz', required=True, help='Path to WMRODZ CSV file.')
        parser.add_argument(
            '--include-city-parts',
            action='store_true',
            help='Also import RM=99 (część miasta) entries as verified TERYT areas.',
        )

    def handle(self, *args, **options):
        simc_path = Path(options['simc'])
        terc_path = Path(options['terc'])
        wmrodz_path = Path(options['wmrodz'])
        include_city_parts = options['include_city_parts']

        city_rm_codes, official_area_rm_codes, city_part_rm_codes = _load_wmrodz(wmrodz_path)
        area_rm_codes = set(official_area_rm_codes)
        if include_city_parts:
            area_rm_codes |= city_part_rm_codes

        voivodeships = _load_voivodeships(terc_path)

        city_rows = []
        area_rows = []

        fh, reader = _open_teryt_csv(simc_path)
        with fh:
            required = {'WOJ', 'POW', 'RM', 'NAZWA', 'SYM', 'SYMPOD'}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f'SIMC file {simc_path} is missing required columns: {required}')

            for row in reader:
                rm = (row.get('RM') or '').strip()
                sym = (row.get('SYM') or '').strip()
                nazwa = (row.get('NAZWA') or '').strip()
                if not sym or not nazwa:
                    continue

                if rm in city_rm_codes:
                    city_rows.append(row)
                elif rm in area_rm_codes:
                    area_rows.append(row)

        with transaction.atomic():
            city_objs = []
            powiat_cities = {}
            for row in city_rows:
                sym = row['SYM'].strip()
                nazwa = row['NAZWA'].strip()
                woj = (row.get('WOJ') or '').strip()
                pow_code = (row.get('POW') or '').strip()
                voivodeship = voivodeships.get(woj, '')

                city_objs.append(
                    City(
                        teryt_id=sym,
                        name=nazwa,
                        voivodeship=voivodeship,
                        normalized_name=normalize_text(nazwa),
                    )
                )
                if woj and pow_code:
                    powiat_cities.setdefault((woj, pow_code), []).append(sym)

            if city_objs:
                City.objects.bulk_create(
                    city_objs,
                    update_conflicts=True,
                    unique_fields=['teryt_id'],
                    update_fields=['name', 'voivodeship', 'normalized_name'],
                )

            sym_to_city_id = dict(City.objects.values_list('teryt_id', 'id'))
            unique_powiat_city_id = {
                key: sym_to_city_id[syms[0]]
                for key, syms in powiat_cities.items()
                if len(syms) == 1 and syms[0] in sym_to_city_id
            }

            # Deduplicate by (city_id, normalized_name), preferring official dzielnica/delegatura over RM=99.
            deduped_areas = {}
            skipped_areas = 0
            for row in area_rows:
                sym = row['SYM'].strip()
                sympod = (row.get('SYMPOD') or '').strip()
                rm = (row.get('RM') or '').strip()
                nazwa = row['NAZWA'].strip()
                woj = (row.get('WOJ') or '').strip()
                pow_code = (row.get('POW') or '').strip()

                parent_city_id = sym_to_city_id.get(sympod)
                if parent_city_id is None:
                    parent_city_id = unique_powiat_city_id.get((woj, pow_code))

                if parent_city_id is None:
                    skipped_areas += 1
                    continue

                norm_name = normalize_text(nazwa)
                if not norm_name:
                    continue

                key = (parent_city_id, norm_name)
                priority = 0 if rm in official_area_rm_codes else 1
                existing = deduped_areas.get(key)
                if existing is None or priority < existing[0]:
                    deduped_areas[key] = (
                        priority,
                        Area(
                            city_id=parent_city_id,
                            name=nazwa,
                            normalized_name=norm_name,
                            source=Area.Source.TERYT,
                            source_id=sym,
                            is_verified=True,
                        ),
                    )

            area_objs = [item[1] for item in deduped_areas.values()]
            if area_objs:
                Area.objects.bulk_create(
                    area_objs,
                    update_conflicts=True,
                    unique_fields=['city', 'normalized_name'],
                    update_fields=['name', 'source', 'source_id', 'is_verified'],
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Imported {len(city_objs)} cities and {len(area_objs)} TERYT areas '
                f'(skipped {skipped_areas} unlinked areas).'
            )
        )
