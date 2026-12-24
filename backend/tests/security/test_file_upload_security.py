from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership
from cafes.models import Cafe, CafePhoto
from core.models import Location, User


class FileUploadSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal')
        self.op_a = User.objects.create_user(
            username='upload_op_a', email='uploada@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.op_b = User.objects.create_user(
            username='upload_op_b', email='uploadb@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.cafe_a = Cafe.objects.create(
            name='Upload Cafe A', slug='upload-cafe-a', description='A', address='Addr A',
            location=self.location, latitude=26.64, longitude=87.99, publication_status='published'
        )
        BusinessMembership.objects.create(user=self.op_a, cafe=self.cafe_a, role='owner')

    def test_svg_and_spoofed_binary_uploads_are_rejected(self):
        self.client.force_authenticate(user=self.op_a)

        svg = SimpleUploadedFile('evil.svg', b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', content_type='image/svg+xml')
        res_svg = self.client.post(
            reverse('upload-image'),
            {'image': svg, 'image_type': 'cafe_gallery', 'cafe_id': self.cafe_a.id},
            format='multipart',
        )
        self.assertEqual(res_svg.status_code, status.HTTP_400_BAD_REQUEST)

        spoofed = SimpleUploadedFile('fake.png', b'not-really-a-png-payload', content_type='image/png')
        res_spoof = self.client.post(
            reverse('upload-image'),
            {'image': spoofed, 'image_type': 'cafe_gallery', 'cafe_id': self.cafe_a.id},
            format='multipart',
        )
        self.assertEqual(res_spoof.status_code, status.HTTP_400_BAD_REQUEST)

    def test_operator_b_cannot_upload_to_or_delete_cafe_a_photo(self):
        photo = CafePhoto.objects.create(
            cafe=self.cafe_a,
            image_url='https://res.cloudinary.com/demo/image/upload/sample.jpg',
            uploaded_by=self.op_a,
        )
        self.client.force_authenticate(user=self.op_b)

        fake_png = SimpleUploadedFile('ok.png', b'bad', content_type='image/png')
        res_up = self.client.post(
            reverse('upload-image'),
            {'image': fake_png, 'image_type': 'cafe_gallery', 'cafe_id': self.cafe_a.id},
            format='multipart',
        )
        self.assertEqual(res_up.status_code, status.HTTP_403_FORBIDDEN)

        res_del = self.client.delete(reverse('cafe-photo-delete', kwargs={'pk': photo.id}))
        self.assertEqual(res_del.status_code, status.HTTP_403_FORBIDDEN)
