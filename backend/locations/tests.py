"""Tests for nationwide Polish location autocomplete, fuzzy matching, suggestions, and importers."""
import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Area, City


class LocationAutocompleteAPITests(APITestCase):
    cities_url = reverse('location-city-autocomplete')
    areas_url = reverse('location-area-autocomplete')
    suggest_url = reverse('location-area-suggest')

    def setUp(self):
        # Cities from different regions of Poland.
        self.warszawa = City.objects.create(
            name='Warszawa', teryt_id='0918123', voivodeship='Mazowieckie',
        )
        self.gdansk = City.objects.create(
            name='Gdańsk', teryt_id='0933016', voivodeship='Pomorskie',
        )
        self.krakow = City.objects.create(
            name='Kraków', teryt_id='0950463', voivodeship='Małopolskie',
        )
        self.lodz = City.objects.create(
            name='Łódź', teryt_id='0957650', voivodeship='Łódzkie',
        )
        self.lublin = City.objects.create(
            name='Lublin', teryt_id='0954700', voivodeship='Lubelskie',
        )
        self.sopot = City.objects.create(
            name='Sopot', teryt_id='0934783', voivodeship='Pomorskie',
        )

        # Areas from multiple sources across Poland.
        self.mokotow = Area.objects.create(
            city=self.warszawa, name='Mokotów', source=Area.Source.TERYT, source_id='0918130',
        )
        self.wrzeszcz = Area.objects.create(
            city=self.gdansk, name='Wrzeszcz', source=Area.Source.OSM, source_id='relation/101',
        )
        self.oliwa = Area.objects.create(
            city=self.gdansk, name='Oliwa', source=Area.Source.OSM, source_id='relation/102',
        )
        self.czuby = Area.objects.create(
            city=self.lublin, name='Czuby', source=Area.Source.PRNG, source_id='PRNG-1',
        )
        self.unverified_area = Area.objects.create(
            city=self.gdansk,
            name='Nowe Osiedle Test',
            source=Area.Source.USER,
            source_id='',
            is_verified=False,
        )

    def test_city_autocomplete_nationwide_and_accent_insensitive(self):
        for query, expected in (
            ('Gdan', 'Gdańsk'),
            ('Wars', 'Warszawa'),
            ('Warsaw', 'Warszawa'),
            ('Lodz', 'Łódź'),
            ('Lubl', 'Lublin'),
        ):
            response = self.client.get(self.cities_url, {'search': query})
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            names = [item['name'] for item in response.data]
            self.assertIn(expected, names)

    def test_area_autocomplete_filters_by_city_and_hides_unverified(self):
        response = self.client.get(self.areas_url, {'city_id': self.gdansk.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = {item['name'] for item in response.data}
        self.assertEqual(names, {'Wrzeszcz', 'Oliwa'})
        self.assertNotIn('Mokotów', names)
        self.assertNotIn('Czuby', names)
        self.assertNotIn('Nowe Osiedle Test', names)

    def test_area_autocomplete_accent_insensitive_and_partial(self):
        res_moko = self.client.get(
            self.areas_url, {'city_id': self.warszawa.id, 'search': 'Mokotow'}
        )
        self.assertEqual(res_moko.status_code, status.HTTP_200_OK)
        self.assertEqual([a['name'] for a in res_moko.data], ['Mokotów'])

        res_wrze = self.client.get(
            self.areas_url, {'city_id': self.gdansk.id, 'search': 'Wrze'}
        )
        self.assertEqual(res_wrze.status_code, status.HTTP_200_OK)
        self.assertEqual([a['name'] for a in res_wrze.data], ['Wrzeszcz'])

    def test_area_autocomplete_fuzzy_matching(self):
        # Typo / transposition should still suggest the right area.
        for city, typo, expected in (
            (self.gdansk, 'Wrzeszc', 'Wrzeszcz'),
            (self.gdansk, 'Wrzescz', 'Wrzeszcz'),
            (self.warszawa, 'Mokoow', 'Mokotów'),
        ):
            response = self.client.get(
                self.areas_url, {'city_id': city.id, 'search': typo}
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn(expected, [a['name'] for a in response.data])

    def test_suggest_missing_area_creates_unverified_suggestion(self):
        response = self.client.post(
            self.suggest_url,
            {'city_id': self.sopot.id, 'name': 'Kamienny Potok'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'Kamienny Potok')
        self.assertEqual(response.data['source'], Area.Source.USER)
        self.assertFalse(response.data['is_verified'])

    def test_suggest_similar_or_duplicate_area_rejected(self):
        # Exact accent-insensitive duplicate and close typo must be rejected with 409.
        for bad_name in ('Mokotow', 'Mokotoow'):
            response = self.client.post(
                self.suggest_url,
                {'city_id': self.warszawa.id, 'name': bad_name},
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
            self.assertIn('similar_areas', response.data)
            self.assertEqual(response.data['similar_areas'][0]['name'], 'Mokotów')


class LocationImportersTests(APITestCase):
    def test_import_teryt_osm_and_prng_with_deduplication(self):
        wmrodz_csv = (
            'RM;NAZWA_RM;STAN_NA\n'
            '01;wieś;2025-01-01\n'
            '95;dzielnica;2025-01-01\n'
            '96;miasto;2025-01-01\n'
            '98;delegatura;2025-01-01\n'
            '99;część miasta;2025-01-01\n'
        )
        terc_csv = (
            'WOJ;POW;GMI;RODZ;NAZWA;NAZWA_DOD;STAN_NA\n'
            '14;;;;MAZOWIECKIE;województwo;2025-01-01\n'
            '22;;;;POMORSKIE;województwo;2025-01-01\n'
            '06;;;;LUBELSKIE;województwo;2025-01-01\n'
        )
        simc_csv = (
            'WOJ;POW;GMI;RODZ_GMI;RM;MZ;NAZWA;SYM;SYMPOD;STAN_NA\n'
            '14;65;01;1;96;1;Warszawa;0918123;0918123;2025-01-01\n'
            '14;65;05;8;95;1;Mokotów;0918130;0918123;2025-01-01\n'
            '22;61;01;1;96;1;Gdańsk;0933016;0933016;2025-01-01\n'
            '06;63;01;1;96;1;Lublin;0954700;0954700;2025-01-01\n'
            '14;01;01;2;01;1;Białobrzegi Wieś;0000001;0000001;2025-01-01\n'
        )
        osm_json = {
            'elements': [
                # Same area represented as both a node and a relation -> deduplicated to relation.
                {
                    'type': 'node',
                    'id': 111,
                    'tags': {'name': 'Wrzeszcz', 'place': 'suburb', 'addr:city': 'Gdańsk'},
                },
                {
                    'type': 'relation',
                    'id': 222,
                    'tags': {'name': 'Wrzeszcz', 'place': 'suburb', 'addr:city': 'Gdańsk'},
                },
                # Already exists in TERYT -> must not duplicate or overwrite TERYT.
                {
                    'type': 'node',
                    'id': 333,
                    'tags': {'name': 'Mokotów', 'place': 'suburb', 'addr:city': 'Warszawa'},
                },
            ]
        }
        prng_csv = (
            'IDENTYFIKATOR PRNG;NAZWA GŁÓWNA;RODZAJ OBIEKTU;OBIEKT NADRZĘDNY;WOJEWÓDZTWO\n'
            'PRNG-10;Czuby;osiedle;Lublin;Lubelskie\n'
            'PRNG-11;Wrzeszcz;dzielnica;Gdańsk;Pomorskie\n'
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            wmrodz_path = base / 'WMRODZ.csv'
            terc_path = base / 'TERC.csv'
            simc_path = base / 'SIMC.csv'
            osm_path = base / 'osm.json'
            prng_path = base / 'prng.csv'

            wmrodz_path.write_text(wmrodz_csv, encoding='utf-8-sig')
            terc_path.write_text(terc_csv, encoding='utf-8-sig')
            simc_path.write_text(simc_csv, encoding='utf-8-sig')
            osm_path.write_text(json.dumps(osm_json), encoding='utf-8')
            prng_path.write_text(prng_csv, encoding='utf-8-sig')

            call_command(
                'import_teryt',
                simc=str(simc_path),
                terc=str(terc_path),
                wmrodz=str(wmrodz_path),
                stdout=StringIO(),
            )
            call_command('import_osm_areas', file=str(osm_path), stdout=StringIO())
            call_command('import_prng_areas', file=str(prng_path), stdout=StringIO())

            self.assertEqual(City.objects.count(), 3)
            self.assertEqual(Area.objects.count(), 3)

            mokotow = Area.objects.get(name='Mokotów')
            self.assertEqual(mokotow.source, Area.Source.TERYT)

            wrzeszcz = Area.objects.get(name='Wrzeszcz')
            self.assertEqual(wrzeszcz.source, Area.Source.OSM)
            self.assertEqual(wrzeszcz.source_id, 'relation/222')

            czuby = Area.objects.get(name='Czuby')
            self.assertEqual(czuby.source, Area.Source.PRNG)
            self.assertEqual(czuby.source_id, 'PRNG-10')

            # Re-running all importers produces zero duplicates.
            call_command(
                'import_teryt',
                simc=str(simc_path),
                terc=str(terc_path),
                wmrodz=str(wmrodz_path),
                stdout=StringIO(),
            )
            call_command('import_osm_areas', file=str(osm_path), stdout=StringIO())
            call_command('import_prng_areas', file=str(prng_path), stdout=StringIO())
            self.assertEqual(City.objects.count(), 3)
            self.assertEqual(Area.objects.count(), 3)
