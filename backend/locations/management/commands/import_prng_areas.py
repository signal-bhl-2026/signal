"""Import Polish local geographical names (część miasta, dzielnica, osiedle) from PRNG CSV.

Usage:
    python manage.py import_prng_areas --file /path/to/PRNG_MIEJSCOWOSCI.csv

PRNG (Państwowy Rejestr Nazw Geograficznych) is published by GUGiK (geoportal.gov.pl).
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from locations.models import Area, City
from locations.utils import normalize_text

ALLOWED_PRNG_TYPES = {'część miasta', 'czesc miasta', 'dzielnica', 'osiedle'}


class Command(BaseCommand):
    help = 'Import Polish local area names (część miasta, dzielnica, osiedle) from a PRNG CSV file.'

    def add_arguments(self, parser):
        parser.add_argument('--file', required=True, help='Path to PRNG CSV file.')

    def handle(self, *args, **options):
        path = Path(options['file'])
        if not path.is_file():
            raise CommandError(f'File not found: {path}')

        cities_by_norm = {}
        cities_by_norm_and_voiv = {}
        for city in City.objects.all().only('id', 'normalized_name', 'voivodeship'):
            cities_by_norm.setdefault(city.normalized_name, []).append(city.id)
            if city.voivodeship:
                cities_by_norm_and_voiv[
                    (city.normalized_name, normalize_text(city.voivodeship))
                ] = city.id

        deduped = {}
        skipped = 0

        with path.open('r', encoding='utf-8-sig', newline='') as fh:
            sample = fh.readline()
            fh.seek(0)
            delimiter = ';' if ';' in sample else ','
            reader = csv.DictReader(fh, delimiter=delimiter)

            for row in reader:
                norm_row = {(k or '').strip().lower(): (v or '').strip() for k, v in row.items()}
                obj_type = (
                    norm_row.get('rodzaj obiektu')
                    or norm_row.get('rodzaj')
                    or norm_row.get('type')
                    or ''
                ).lower()
                if obj_type not in ALLOWED_PRNG_TYPES:
                    continue

                name = (
                    norm_row.get('nazwa główna')
                    or norm_row.get('nazwa glowna')
                    or norm_row.get('nazwa')
                    or norm_row.get('name')
                    or ''
                )
                parent_city = (
                    norm_row.get('obiekt nadrzędny')
                    or norm_row.get('obiekt nadrzedny')
                    or norm_row.get('miasto')
                    or norm_row.get('city')
                    or ''
                )
                voivodeship = (
                    norm_row.get('województwo')
                    or norm_row.get('wojewodztwo')
                    or norm_row.get('voivodeship')
                    or ''
                )
                prng_id = (
                    norm_row.get('identyfikator prng')
                    or norm_row.get('id prng')
                    or norm_row.get('id')
                    or ''
                )

                if not name or not parent_city:
                    skipped += 1
                    continue

                norm_city = normalize_text(parent_city)
                city_id = None
                if voivodeship:
                    city_id = cities_by_norm_and_voiv.get(
                        (norm_city, normalize_text(voivodeship))
                    )
                if city_id is None:
                    matches = cities_by_norm.get(norm_city, [])
                    if len(matches) == 1:
                        city_id = matches[0]

                if city_id is None:
                    skipped += 1
                    continue

                norm_name = normalize_text(name)
                if not norm_name:
                    continue

                deduped.setdefault((city_id, norm_name), (name, prng_id))

        existing_keys = set(
            Area.objects.filter(
                city_id__in={k[0] for k in deduped.keys()}
            ).values_list('city_id', 'normalized_name')
        )

        to_create = [
            Area(
                city_id=city_id,
                name=name,
                normalized_name=norm_name,
                source=Area.Source.PRNG,
                source_id=prng_id,
                is_verified=True,
            )
            for (city_id, norm_name), (name, prng_id) in deduped.items()
            if (city_id, norm_name) not in existing_keys
        ]

        with transaction.atomic():
            if to_create:
                Area.objects.bulk_create(to_create, ignore_conflicts=True)

        self.stdout.write(
            self.style.SUCCESS(
                f'PRNG import complete: {len(to_create)} created, '
                f'{len(deduped) - len(to_create)} already existed, {skipped} skipped.'
            )
        )
