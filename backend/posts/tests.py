"""API tests for /api/posts/.

Run with: python manage.py test posts
"""
import uuid
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Post


class PostAPITests(APITestCase):
    """Tests for listing, filtering and creating posts.

    setUp creates three posts (oldest to newest):
      p1 Warsaw / Mokotow / heating
      p2 Warsaw / Wola    / water
      p3 Krakow / Mokotow / electricity
    """

    url = reverse('post-list-create')

    def setUp(self):
        """Create three posts with distinct, known timestamps."""
        self.p1 = Post.objects.create(
            city='Warsaw', district='Mokotow', category='heating',
            description='My radiators are cold.',
        )
        self.p2 = Post.objects.create(
            city='Warsaw', district='Wola', category='water',
            description='No hot water since morning.',
        )
        self.p3 = Post.objects.create(
            city='Krakow', district='Mokotow', category='electricity',
            description='Power outage on our street.',
        )
        # Force distinct timestamps so ordering is deterministic.
        now = timezone.now()
        for offset, post in enumerate((self.p1, self.p2, self.p3)):
            Post.objects.filter(pk=post.pk).update(
                created_at=now - timedelta(minutes=10 - offset)
            )

    # --- Create ---------------------------------------------------------

    def test_create_post(self):
        """A valid POST returns 201 and the full post, including a server-generated UUID."""
        payload = {
            'city': 'Gdansk', 'district': 'Oliwa',
            'category': 'transport', 'description': 'Tram 6 is not running.',
        }
        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), 4)
        for key, value in payload.items():
            self.assertEqual(response.data[key], value)
        self.assertIn('id', response.data)
        self.assertIn('created_at', response.data)
        uuid.UUID(response.data['id'])  # valid UUID

    def test_create_post_with_client_uuid(self):
        """A client-supplied UUID (offline sync) is stored and returned unchanged."""
        client_id = uuid.uuid4()
        payload = {
            'id': str(client_id), 'city': 'Gdansk', 'district': 'Oliwa',
            'category': 'other', 'description': 'Offline-created post.',
        }
        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['id'], str(client_id))
        self.assertTrue(Post.objects.filter(id=client_id).exists())

    def test_create_post_duplicate_uuid_rejected(self):
        """Reusing an existing UUID returns 400 with an error on "id"."""
        payload = {
            'id': str(self.p1.id), 'city': 'Gdansk', 'district': 'Oliwa',
            'category': 'other', 'description': 'Duplicate id.',
        }
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('id', response.data)

    def test_create_post_missing_fields(self):
        """An empty body returns 400 listing every required field."""
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ('city', 'district', 'category', 'description'):
            self.assertIn(field, response.data)

    def test_create_post_invalid_category(self):
        """A category outside the allowed choices returns 400."""
        payload = {
            'city': 'Warsaw', 'district': 'Mokotow',
            'category': 'aliens', 'description': 'UFO spotted.',
        }
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('category', response.data)

    def test_create_post_description_too_long(self):
        """A description longer than 300 characters returns 400."""
        payload = {
            'city': 'Warsaw', 'district': 'Mokotow',
            'category': 'other', 'description': 'x' * 301,
        }
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('description', response.data)

    # --- Validation of empty descriptions ------------------------------

    def test_empty_description_rejected(self):
        """Empty and whitespace-only descriptions return 400 and nothing is saved."""
        for bad in ('', '   '):
            payload = {
                'city': 'Warsaw', 'district': 'Mokotow',
                'category': 'heating', 'description': bad,
            }
            response = self.client.post(self.url, payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('description', response.data)
        self.assertEqual(Post.objects.count(), 3)

    # --- List / filter --------------------------------------------------

    def test_get_all_posts_newest_first(self):
        """GET returns all posts, newest first, with exactly the documented fields."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        ids = [item['id'] for item in response.data]
        self.assertEqual(ids, [str(self.p3.id), str(self.p2.id), str(self.p1.id)])
        self.assertEqual(
            set(response.data[0].keys()),
            {'id', 'city', 'district', 'category', 'description', 'created_at'},
        )

    def test_filter_by_city(self):
        """?city= returns only posts from that city."""
        response = self.client.get(self.url, {'city': 'Warsaw'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertTrue(all(p['city'] == 'Warsaw' for p in response.data))

    def test_filter_by_district(self):
        """?district= returns only posts from that district."""
        response = self.client.get(self.url, {'district': 'Mokotow'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertTrue(all(p['district'] == 'Mokotow' for p in response.data))

    def test_filter_by_category(self):
        """?category= returns only posts in that category."""
        response = self.client.get(self.url, {'category': 'water'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], str(self.p2.id))

    def test_combined_filters(self):
        """Several filters together are combined with AND."""
        response = self.client.get(self.url, {'city': 'Warsaw', 'district': 'Mokotow'})
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], str(self.p1.id))
