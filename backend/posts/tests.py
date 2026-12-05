"""API tests for /api/posts/ with nationwide City and Area models."""
import uuid
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from locations.models import Area, City

from .models import Post


class PostAPITests(APITestCase):
    url = reverse('post-list-create')

    def setUp(self):
        self.warszawa = City.objects.create(
            name='Warszawa', teryt_id='0918123', voivodeship='Mazowieckie',
        )
        self.gdansk = City.objects.create(
            name='Gdańsk', teryt_id='0933016', voivodeship='Pomorskie',
        )
        self.sopot = City.objects.create(
            name='Sopot', teryt_id='0934783', voivodeship='Pomorskie',
        )

        self.mokotow = Area.objects.create(
            city=self.warszawa, name='Mokotów', source=Area.Source.TERYT, source_id='0918130',
        )
        self.wrzeszcz = Area.objects.create(
            city=self.gdansk, name='Wrzeszcz', source=Area.Source.OSM, source_id='relation/101',
        )

        self.p1 = Post.objects.create(
            city=self.warszawa, area=self.mokotow, category='heating',
            description='My radiators are cold.',
        )
        self.p2 = Post.objects.create(
            city=self.gdansk, area=self.wrzeszcz, category='water',
            description='No hot water since morning.',
        )
        self.p3 = Post.objects.create(
            city=self.sopot, area=None, category='weather',
            description='Strong wind near the pier.',
        )
        now = timezone.now()
        for offset, post in enumerate((self.p1, self.p2, self.p3)):
            Post.objects.filter(pk=post.pk).update(
                created_at=now - timedelta(minutes=10 - offset)
            )

    def test_create_post_with_valid_city_and_area(self):
        payload = {
            'city_id': self.gdansk.id,
            'area_id': self.wrzeszcz.id,
            'category': 'heating',
            'description': 'Heating outage in Wrzeszcz.',
        }
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['city_id'], self.gdansk.id)
        self.assertEqual(response.data['city'], 'Gdańsk')
        self.assertEqual(response.data['area_id'], self.wrzeszcz.id)
        self.assertEqual(response.data['area'], 'Wrzeszcz')
        uuid.UUID(response.data['id'])

    def test_create_city_wide_post_without_area(self):
        for payload in (
            {
                'city_id': self.sopot.id,
                'category': 'weather',
                'description': 'Storm warning in Sopot.',
            },
            {
                'city_id': self.sopot.id,
                'area_id': None,
                'category': 'weather',
                'description': 'Heavy rain in Sopot.',
            },
        ):
            response = self.client.post(self.url, payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertIsNone(response.data['area_id'])
            self.assertIsNone(response.data['area'])

    def test_create_post_invalid_city_id_rejected(self):
        response = self.client.post(
            self.url,
            {'city_id': 999999, 'category': 'heating', 'description': 'Invalid city.'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('city_id', response.data)

    def test_create_post_area_from_another_city_rejected(self):
        response = self.client.post(
            self.url,
            {
                'city_id': self.warszawa.id,
                'area_id': self.wrzeszcz.id,
                'category': 'heating',
                'description': 'Mismatched city and area.',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('area_id', response.data)

    def test_get_posts_returns_ids_and_names_and_supports_filters(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data[0].keys()),
            {'id', 'city_id', 'city', 'area_id', 'area', 'category', 'description', 'created_at'},
        )

        filtered = self.client.get(self.url, {'city_id': self.gdansk.id, 'area_id': self.wrzeszcz.id})
        self.assertEqual(len(filtered.data), 1)
        self.assertEqual(filtered.data[0]['id'], str(self.p2.id))


class PostSyncAPITests(APITestCase):
    """Tests for POST /api/posts/sync/."""

    sync_url = reverse('post-sync')

    def setUp(self):
        self.warszawa = City.objects.create(
            name='Warszawa', teryt_id='0918123', voivodeship='Mazowieckie',
        )
        self.gdansk = City.objects.create(
            name='Gdańsk', teryt_id='0933016', voivodeship='Pomorskie',
        )
        self.mokotow = Area.objects.create(
            city=self.warszawa, name='Mokotów', source=Area.Source.TERYT, source_id='0918130',
        )
        self.wrzeszcz = Area.objects.create(
            city=self.gdansk, name='Wrzeszcz', source=Area.Source.OSM, source_id='relation/101',
        )
        self.existing_post = Post.objects.create(
            city=self.warszawa,
            area=self.mokotow,
            category='heating',
            description='Already on server.',
        )

    def test_1_sync_single_valid_post(self):
        post_id = str(uuid.uuid4())
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': post_id,
                        'city_id': self.warszawa.id,
                        'area_id': self.mokotow.id,
                        'category': 'heating',
                        'description': 'Offline heating report.',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [post_id])
        self.assertEqual(response.data['failed'], [])
        self.assertTrue(Post.objects.filter(id=post_id).exists())

    def test_2_sync_multiple_valid_posts(self):
        id1, id2 = str(uuid.uuid4()), str(uuid.uuid4())
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': id1,
                        'city_id': self.warszawa.id,
                        'area_id': self.mokotow.id,
                        'category': 'water',
                        'description': 'Water outage.',
                    },
                    {
                        'id': id2,
                        'city_id': self.gdansk.id,
                        'area_id': None,
                        'category': 'weather',
                        'description': 'City-wide storm.',
                    },
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [id1, id2])
        self.assertEqual(response.data['failed'], [])
        self.assertEqual(Post.objects.count(), 3)

    def test_3_sync_already_existing_uuid_is_idempotent(self):
        existing_id = str(self.existing_post.id)
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': existing_id,
                        'city_id': self.warszawa.id,
                        'area_id': self.mokotow.id,
                        'category': 'heating',
                        'description': 'Duplicate upload.',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [existing_id])
        self.assertEqual(response.data['failed'], [])
        self.assertEqual(Post.objects.count(), 1)

    def test_4_sync_mixed_valid_and_invalid_posts(self):
        valid_id = str(uuid.uuid4())
        invalid_id = str(uuid.uuid4())
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': valid_id,
                        'city_id': self.gdansk.id,
                        'area_id': self.wrzeszcz.id,
                        'category': 'electricity',
                        'description': 'Power outage in Wrzeszcz.',
                    },
                    {
                        'id': invalid_id,
                        'city_id': self.warszawa.id,
                        'area_id': self.wrzeszcz.id,
                        'category': 'heating',
                        'description': 'Wrong area for city.',
                    },
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [valid_id])
        self.assertEqual(len(response.data['failed']), 1)
        self.assertEqual(response.data['failed'][0]['id'], invalid_id)
        self.assertIn('area', response.data['failed'][0]['error'].lower())
        self.assertTrue(Post.objects.filter(id=valid_id).exists())
        self.assertFalse(Post.objects.filter(id=invalid_id).exists())

    def test_5_sync_invalid_city_id(self):
        bad_id = str(uuid.uuid4())
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': bad_id,
                        'city_id': 999999,
                        'category': 'heating',
                        'description': 'Non-existent city.',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [])
        self.assertEqual(len(response.data['failed']), 1)
        self.assertEqual(response.data['failed'][0]['id'], bad_id)

    def test_6_sync_area_from_another_city(self):
        bad_id = str(uuid.uuid4())
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': bad_id,
                        'city_id': self.warszawa.id,
                        'area_id': self.wrzeszcz.id,
                        'category': 'water',
                        'description': 'Mismatched area.',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [])
        self.assertEqual(len(response.data['failed']), 1)
        self.assertEqual(response.data['failed'][0]['id'], bad_id)

    def test_7_sync_invalid_uuid(self):
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': 'not-a-valid-uuid',
                        'city_id': self.warszawa.id,
                        'category': 'other',
                        'description': 'Bad UUID.',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [])
        self.assertEqual(len(response.data['failed']), 1)
        self.assertEqual(response.data['failed'][0]['id'], 'not-a-valid-uuid')

    def test_8_sync_empty_batch(self):
        response = self.client.post(self.sync_url, {'posts': []}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'synced': [], 'failed': []})

    def test_9_sync_same_batch_twice(self):
        post_id = str(uuid.uuid4())
        payload = {
            'posts': [
                {
                    'id': post_id,
                    'city_id': self.warszawa.id,
                    'area_id': self.mokotow.id,
                    'category': 'transport',
                    'description': 'Tram blocked.',
                }
            ]
        }
        first = self.client.post(self.sync_url, payload, format='json')
        second = self.client.post(self.sync_url, payload, format='json')
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data['synced'], [post_id])
        self.assertEqual(second.data['synced'], [post_id])
        self.assertEqual(second.data['failed'], [])
        self.assertEqual(Post.objects.filter(id=post_id).count(), 1)

    def test_10_sync_preserves_original_created_at_timestamp(self):
        post_id = str(uuid.uuid4())
        original_ts = '2026-12-05T14:52:00Z'
        response = self.client.post(
            self.sync_url,
            {
                'posts': [
                    {
                        'id': post_id,
                        'city_id': self.warszawa.id,
                        'area_id': self.mokotow.id,
                        'category': 'heating',
                        'description': 'Created offline earlier.',
                        'created_at': original_ts,
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['synced'], [post_id])
        saved = Post.objects.get(id=post_id)
        self.assertEqual(saved.created_at.strftime('%Y-%m-%dT%H:%M:%SZ'), original_ts)

    def test_missing_posts_array_returns_400(self):
        response = self.client.post(self.sync_url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('posts', response.data)
