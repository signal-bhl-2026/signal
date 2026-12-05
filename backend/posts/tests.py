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
