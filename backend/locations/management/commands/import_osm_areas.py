"""Import Polish neighbourhoods, quarters, and suburbs from OpenStreetMap (Overpass JSON).

Usage:
    # From a previously downloaded Overpass JSON file:
    python manage.py import_osm_areas --file /path/to/poland_osm_areas.json

    # Directly fetch from Overpass API for all of Poland (or a specific city):
    python manage.py import_osm_areas --fetch
    python manage.py import_osm_areas --fetch --city Gdańsk

Handles:
  - place=neighbourhood, place=quarter, place=suburb
  - Deduplicates when the same place appears as both a node and a way/relation
    (preferring relation > way > node)
  - Deduplicates against existing Area records by (city, normalized_name)
  - Preserves Polish characters and stores source='osm' and source_id='relation/123'
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from locations.models import Area, City
from locations.utils import normalize_text

ALLOWED_PLACES = {'neighbourhood', 'quarter', 'suburb'}
OSM_TYPE_PRIORITY = {'relation': 0, 'way': 1, 'node': 2}
OVERPASS_URL = 'https://overpass-api.de/api/interpreter'


def _build_overpass_query(city_name: str | None = None) -> str:
    if city_name:
        safe_city = city_name.replace('"', '\\"')
        return (
            '[out:json][timeout:180];'
            f'area["ISO3166-1"="PL"][admin_level=2]->.pl;'
            f'area["name"="{safe_city}"]["boundary"="administrative"](area.pl)->.c;'
            '('
            '  nwr["place"~"^(neighbourhood|quarter|suburb)$"]["name"](area.c);'
            ');'
            'out tags;'
        )
    return (
        '[out:json][timeout:300];'
        'area["ISO3166-1"="PL"][admin_level=2]->.pl;'
        '('
        '  nwr["place"~"^(neighbourhood|quarter|suburb)$"]["name"](area.pl);'
        ');'
        'out tags;'
    )


def _fetch_overpass_json(query: str) -> dict:
    data = urllib.parse.urlencode({'data': query}).encode('utf-8')
    req = urllib.request.Request(
        OVERPASS_URL,
        data=data,
        headers={'User-Agent': 'SIGNAL-Location-Importer/1.0'},
    )
    with urllib.request.urlopen(req, timeout=320) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _extract_city_candidates(tags: dict) -> list[str]:
    """Extract possible parent city names from OSM element tags."""
    candidates = []
    for key in ('addr:city', 'is_in:city', 'is_in:municipality'):
        val = (tags.get(key) or '').strip()
        if val:
            candidates.append(val)

    is_in = (tags.get('is_in') or '').strip()
    if is_in:
        for part in is_in.split(','):
            part = part.strip()
            if part:
                candidates.append(part)
    return candidates


class Command(BaseCommand):
    help = 'Import Polish neighbourhoods, quarters, and suburbs from OpenStreetMap (Overpass JSON).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            help='Path to a local Overpass JSON file containing OSM elements.',
        )
        parser.add_argument(
            '--fetch',
            action='store_true',
            help='Fetch data directly from the public Overpass API.',
        )
        parser.add_argument(
            '--city',
            help='Optional city name to scope --fetch or assign elements missing addr:city.',
        )

    def handle(self, *args, **options):
        file_path = options.get('file')
        do_fetch = options.get('fetch')
        default_city_name = (options.get('city') or '').strip() or None

        if not file_path and not do_fetch:
            raise CommandError('Provide either --file PATH or --fetch.')

        if file_path:
            path = Path(file_path)
            if not path.is_file():
                raise CommandError(f'File not found: {path}')
            payload = json.loads(path.read_text(encoding='utf-8'))
        else:
            query = _build_overpass_query(default_city_name)
            self.stdout.write('Querying Overpass API...')
            payload = _fetch_overpass_json(query)

        elements = payload.get('elements') or []

        # Build lookup of cities by normalized_name (and teryt_id).
        cities_by_norm = {}
        cities_by_teryt = {}
        for city in City.objects.all().only('id', 'normalized_name', 'teryt_id'):
            cities_by_norm.setdefault(city.normalized_name, []).append(city.id)
            cities_by_teryt[city.teryt_id] = city.id

        default_city_id = None
        if default_city_name:
            matches = cities_by_norm.get(normalize_text(default_city_name), [])
            if len(matches) == 1:
                default_city_id = matches[0]
            elif not matches:
                raise CommandError(f'City not found in database: {default_city_name}')

        # Deduplicate OSM elements by (city_id, normalized_name), preferring relation > way > node.
        deduped = {}
        skipped_no_city = 0
        skipped_place = 0

        for el in elements:
            tags = el.get('tags') or {}
            place = (tags.get('place') or '').strip().lower()
            if place not in ALLOWED_PLACES:
                skipped_place += 1
                continue

            name = (tags.get('name') or '').strip()
            if not name:
                continue

            norm_name = normalize_text(name)
            if not norm_name:
                continue

            # Resolve parent city.
            city_id = None
            teryt_ref = (tags.get('teryt:simc') or el.get('city_teryt_id') or '').strip()
            if teryt_ref and teryt_ref in cities_by_teryt:
                city_id = cities_by_teryt[teryt_ref]

            if city_id is None:
                for cand in _extract_city_candidates(tags):
                    matches = cities_by_norm.get(normalize_text(cand), [])
                    if len(matches) == 1:
                        city_id = matches[0]
                        break

            if city_id is None and default_city_id is not None:
                city_id = default_city_id

            if city_id is None:
                skipped_no_city += 1
                continue

            osm_type = (el.get('type') or 'node').lower()
            osm_id = el.get('id')
            source_id = f'{osm_type}/{osm_id}' if osm_id is not None else ''
            priority = OSM_TYPE_PRIORITY.get(osm_type, 99)

            key = (city_id, norm_name)
            existing = deduped.get(key)
            if existing is None or priority < existing[0]:
                deduped[key] = (priority, name, source_id)

        # Avoid overwriting already-verified TERYT areas; insert new OSM areas or upgrade unverified ones.
        existing_areas = {
            (a.city_id, a.normalized_name): a
            for a in Area.objects.filter(
                city_id__in={k[0] for k in deduped.keys()}
            ).only('id', 'city_id', 'normalized_name', 'source', 'is_verified')
        }

        to_create = []
        to_update = []
        skipped_existing = 0

        for (city_id, norm_name), (_, name, source_id) in deduped.items():
            current = existing_areas.get((city_id, norm_name))
            if current is None:
                to_create.append(
                    Area(
                        city_id=city_id,
                        name=name,
                        normalized_name=norm_name,
                        source=Area.Source.OSM,
                        source_id=source_id,
                        is_verified=True,
                    )
                )
            elif current.source == Area.Source.OSM or not current.is_verified:
                current.name = name
                current.source = Area.Source.OSM
                current.source_id = source_id
                current.is_verified = True
                to_update.append(current)
            else:
                skipped_existing += 1

        with transaction.atomic():
            if to_create:
                Area.objects.bulk_create(to_create, ignore_conflicts=True)
            if to_update:
                Area.objects.bulk_update(
                    to_update, ['name', 'source', 'source_id', 'is_verified']
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'OSM import complete: {len(to_create)} created, {len(to_update)} updated, '
                f'{skipped_existing} kept from higher-priority source, '
                f'{skipped_no_city} skipped (no matching city), {skipped_place} skipped (non-area place).'
            )
        )
