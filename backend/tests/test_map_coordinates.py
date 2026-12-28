from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership
from cafes.models import Cafe
from core.models import Location, PlatformAdministrator, User


class MapCoordinateAndDiscoveryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(
            city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal'
        )
        self.owner = User.objects.create_user(
            username='map_owner', email='mapowner@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.other = User.objects.create_user(
            username='map_other', email='mapother@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.admin = User.objects.create_superuser(
            username='map_admin', email='mapadmin@cafekhoj.np', password='AdminPassword123!', role='admin', is_email_verified=True
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.mapped_cafe = Cafe.objects.create(
            name='Mapped Bean',
            slug='mapped-bean',
            description='Has coords',
            address='Muktichowk',
            location=self.location,
            latitude=26.6343000,
            longitude=87.9863000,
            publication_status='published',
        )
        self.unmapped_cafe = Cafe.objects.create(
            name='Unmapped Bean',
            slug='unmapped-bean',
            description='No coords yet',
            address='Birtamode',
            location=self.location,
            latitude=None,
            longitude=None,
            publication_status='published',
        )
        BusinessMembership.objects.create(user=self.owner, cafe=self.mapped_cafe, role='owner')

    def test_has_coordinates_filter_excludes_unmapped_cafes(self):
        res = self.client.get(reverse('cafe-list'), {'has_coordinates': 'true', 'lat': '26.6343', 'lng': '87.9863'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [c['name'] for c in res.data['results']]
        self.assertIn('Mapped Bean', names)
        self.assertNotIn('Unmapped Bean', names)

    def test_nearby_skips_unmapped_cafes_without_error(self):
        res = self.client.get(reverse('cafe-nearby'), {'lat': '26.6343', 'lng': '87.9863', 'radius': '10'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [c['name'] for c in res.data]
        self.assertIn('Mapped Bean', names)
        self.assertNotIn('Unmapped Bean', names)

    def test_coordinate_validation_rejects_out_of_bounds_and_partial_coords(self):
        self.client.force_authenticate(user=self.owner)
        bad_lat = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.mapped_cafe.id}),
            {'latitude': 95.0, 'longitude': 87.98},
        )
        self.assertEqual(bad_lat.status_code, status.HTTP_400_BAD_REQUEST)

        partial = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.mapped_cafe.id}),
            {'latitude': 26.64},
        )
        self.assertEqual(partial.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_and_admin_can_update_coords_but_other_owner_cannot(self):
        self.client.force_authenticate(user=self.other)
        forbidden = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.mapped_cafe.id}),
            {'latitude': 26.6401, 'longitude': 87.9901},
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.owner)
        ok_owner = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.mapped_cafe.id}),
            {'latitude': 26.6401234, 'longitude': 87.9901234},
        )
        self.assertEqual(ok_owner.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.admin)
        ok_admin = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.unmapped_cafe.id}),
            {'latitude': 26.6500000, 'longitude': 87.9700000},
        )
        self.assertEqual(ok_admin.status_code, status.HTTP_200_OK)
