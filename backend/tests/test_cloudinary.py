from io import BytesIO
from unittest.mock import patch
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from core.cloudinary_service import ImageValidationError, validate_image_file
from core.models import User, Location
from cafes.models import Cafe, CafePhoto
from business.models import BusinessMembership


def _make_test_image_bytes(fmt='PNG', size=(20, 20)):
    buf = BytesIO()
    img = Image.new('RGB', size, color=(199, 131, 75))
    img.save(buf, format=fmt)
    buf.seek(0)
    return buf.getvalue()


class CloudinaryImageValidationUnitTests(SimpleTestCase):
    def test_supported_image_formats_are_accepted(self):
        formats = (
            ('JPEG', 'image.jpg', 'image/jpeg'),
            ('PNG', 'image.png', 'image/png'),
            ('WEBP', 'image.webp', 'image/webp'),
        )
        for image_format, filename, content_type in formats:
            with self.subTest(image_format=image_format):
                upload = SimpleUploadedFile(
                    filename,
                    _make_test_image_bytes(image_format),
                    content_type=content_type,
                )
                self.assertTrue(validate_image_file(upload))

    def test_tiff_is_rejected_even_with_matching_extension_and_mime(self):
        upload = SimpleUploadedFile(
            'crafted.tiff',
            _make_test_image_bytes('TIFF'),
            content_type='image/tiff',
        )
        with self.assertRaises(ImageValidationError):
            validate_image_file(upload)

    def test_image_with_mismatched_extension_is_rejected(self):
        upload = SimpleUploadedFile(
            'image.png',
            _make_test_image_bytes('JPEG'),
            content_type='image/png',
        )
        # The content format is independently checked after opening the payload.
        # PNG extension and MIME do not make JPEG bytes acceptable.
        with self.assertRaises(ImageValidationError):
            validate_image_file(upload)

    def test_decompression_bomb_warning_is_rejected(self):
        upload = SimpleUploadedFile(
            'large.png',
            _make_test_image_bytes('PNG', size=(11, 11)),
            content_type='image/png',
        )
        with patch('core.cloudinary_service.Image.MAX_IMAGE_PIXELS', 100):
            with self.assertRaises(ImageValidationError):
                validate_image_file(upload)

    @override_settings(CLOUDINARY_MAX_UPLOAD_BYTES=32)
    def test_byte_limit_is_enforced(self):
        upload = SimpleUploadedFile(
            'large.png',
            _make_test_image_bytes('PNG'),
            content_type='image/png',
        )
        with self.assertRaises(ImageValidationError):
            validate_image_file(upload)


class CloudinaryIntegrationTests(APITestCase):
    def setUp(self):
        self.location = Location.objects.create(
            city='Birtamode', neighbourhood='Muktichowk', district='Jhapa'
        )
        self.customer = User.objects.create_user(
            username='cust_img', email='cust_img@example.com', password='UserPass123!',
            role='customer', is_email_verified=True
        )
        self.owner = User.objects.create_user(
            username='owner_img', email='owner_img@example.com', password='OwnerPass123!',
            role='operator', is_email_verified=True
        )
        self.other_owner = User.objects.create_user(
            username='other_owner_img', email='other@example.com', password='OwnerPass123!',
            role='operator', is_email_verified=True
        )
        self.cafe = Cafe.objects.create(
            name='Cloudinary Roast Cafe',
            description='Real specialty coffee',
            address='Mukti Chowk, Birtamode',
            location=self.location,
            latitude=26.6343,
            longitude=87.9863,
            cover_image_url='https://legacy.example.com/old-cover.jpg',
            publication_status='published',
            verification_status='verified',
        )
        BusinessMembership.objects.create(cafe=self.cafe, user=self.owner, role='owner')

    def test_unauthenticated_upload_rejected(self):
        img_file = SimpleUploadedFile('test.png', _make_test_image_bytes('PNG'), content_type='image/png')
        res = self.client.post('/api/v1/uploads/image/', {'image': img_file, 'image_type': 'profile'})
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(CLOUDINARY_CLOUD_NAME='', CLOUDINARY_API_KEY='', CLOUDINARY_API_SECRET='')
    def test_missing_cloudinary_config_returns_503_safely(self):
        self.client.force_authenticate(user=self.owner)
        img_file = SimpleUploadedFile('test.png', _make_test_image_bytes('PNG'), content_type='image/png')
        res = self.client.post(
            '/api/v1/uploads/image/',
            {'image': img_file, 'image_type': 'cafe_cover', 'cafe_id': self.cafe.id},
            format='multipart',
        )
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('not configured', res.data['error'].lower())

    @override_settings(
        CLOUDINARY_CLOUD_NAME='demo-cloud',
        CLOUDINARY_API_KEY='demo-key',
        CLOUDINARY_API_SECRET='super-secret-do-not-leak',
    )
    @patch('core.cloudinary_service.cloudinary.uploader.upload')
    def test_successful_image_upload_and_no_secret_exposure(self, mock_upload):
        mock_upload.return_value = {
            'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/cafekhoj/cafes/covers/abc.png',
            'public_id': 'cafekhoj/cafes/covers/abc',
            'width': 800,
            'height': 600,
            'format': 'png',
            'bytes': 12345,
        }
        self.client.force_authenticate(user=self.owner)
        img_file = SimpleUploadedFile('cover.png', _make_test_image_bytes('PNG'), content_type='image/png')
        res = self.client.post(
            '/api/v1/uploads/image/',
            {'image': img_file, 'image_type': 'cafe_cover', 'cafe_id': self.cafe.id},
            format='multipart',
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['secure_url'], mock_upload.return_value['secure_url'])
        self.assertEqual(res.data['public_id'], 'cafekhoj/cafes/covers/abc')
        self.assertNotIn('super-secret-do-not-leak', str(res.data))

    @override_settings(CLOUDINARY_CLOUD_NAME='demo', CLOUDINARY_API_KEY='key', CLOUDINARY_API_SECRET='sec')
    def test_invalid_file_and_spoofed_image_rejected(self):
        self.client.force_authenticate(user=self.customer)
        bad_ext = SimpleUploadedFile('malicious.exe', b'MZ\\x90\\x00', content_type='application/octet-stream')
        res = self.client.post('/api/v1/uploads/image/', {'image': bad_ext, 'image_type': 'profile'}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        spoofed = SimpleUploadedFile('fake.png', b'not-actually-an-image', content_type='image/png')
        res2 = self.client.post('/api/v1/uploads/image/', {'image': spoofed, 'image_type': 'profile'}, format='multipart')
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(
        CLOUDINARY_CLOUD_NAME='demo',
        CLOUDINARY_API_KEY='key',
        CLOUDINARY_API_SECRET='sec',
        CLOUDINARY_MAX_UPLOAD_BYTES=100,
    )
    def test_oversized_image_rejected(self):
        self.client.force_authenticate(user=self.customer)
        big_img = SimpleUploadedFile('big.jpg', _make_test_image_bytes('JPEG', size=(200, 200)), content_type='image/jpeg')
        res = self.client.post('/api/v1/uploads/image/', {'image': big_img, 'image_type': 'profile'}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(CLOUDINARY_CLOUD_NAME='demo', CLOUDINARY_API_KEY='key', CLOUDINARY_API_SECRET='sec')
    def test_unauthorized_cafe_upload_rejected(self):
        self.client.force_authenticate(user=self.other_owner)
        img_file = SimpleUploadedFile('cover.jpg', _make_test_image_bytes('JPEG'), content_type='image/jpeg')
        res = self.client.post(
            '/api/v1/uploads/image/',
            {'image': img_file, 'image_type': 'cafe_cover', 'cafe_id': self.cafe.id},
            format='multipart',
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(CLOUDINARY_CLOUD_NAME='demo', CLOUDINARY_API_KEY='key', CLOUDINARY_API_SECRET='sec')
    @patch('core.cloudinary_service.cloudinary.uploader.upload')
    def test_cloudinary_failure_returns_502(self, mock_upload):
        mock_upload.side_effect = RuntimeError('Cloudinary network error')
        self.client.force_authenticate(user=self.owner)
        img_file = SimpleUploadedFile('cover.webp', _make_test_image_bytes('WEBP'), content_type='image/webp')
        res = self.client.post(
            '/api/v1/uploads/image/',
            {'image': img_file, 'image_type': 'cafe_cover', 'cafe_id': self.cafe.id},
            format='multipart',
        )
        self.assertEqual(res.status_code, status.HTTP_502_BAD_GATEWAY)

    @override_settings(CLOUDINARY_CLOUD_NAME='demo', CLOUDINARY_API_KEY='key', CLOUDINARY_API_SECRET='sec')
    @patch('core.cloudinary_service.cloudinary.uploader.destroy')
    def test_cafe_photo_create_and_authorized_delete(self, mock_destroy):
        mock_destroy.return_value = {'result': 'ok'}
        self.client.force_authenticate(user=self.owner)

        create_res = self.client.post(
            f'/api/v1/cafes/{self.cafe.id}/photos/',
            {
                'image_url': 'https://res.cloudinary.com/demo/image/upload/v1/cafekhoj/cafes/galleries/g1.webp',
                'cloudinary_public_id': 'cafekhoj/cafes/galleries/g1',
                'image_type': 'gallery',
                'caption': 'Patio seating',
                'is_cover': True,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        photo_id = create_res.data['id']
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.cover_image_public_id, 'cafekhoj/cafes/galleries/g1')

        # Non-owner cannot delete
        self.client.force_authenticate(user=self.other_owner)
        forbidden_res = self.client.delete(f'/api/v1/cafes/photos/{photo_id}/')
        self.assertEqual(forbidden_res.status_code, status.HTTP_403_FORBIDDEN)

        # Owner can delete and Cloudinary destroy is called
        self.client.force_authenticate(user=self.owner)
        del_res = self.client.delete(f'/api/v1/cafes/photos/{photo_id}/')
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CafePhoto.objects.filter(id=photo_id).exists())
        mock_destroy.assert_called_once_with('cafekhoj/cafes/galleries/g1', resource_type='image', invalidate=True)

    def test_legacy_non_cloudinary_image_compatibility(self):
        res = self.client.get(f'/api/v1/cafes/{self.cafe.slug}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['cover_image_url'], 'https://legacy.example.com/old-cover.jpg')
