from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken

from core.authentication import PasswordVersionJWTAuthentication
from core.models import User
from core.token_serializers import PasswordAwareTokenRefreshSerializer


class JWTAccountStatusHardeningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="jwt_hardening_user",
            email="jwt-hardening@example.test",
            password="StrongPassword123!",
            is_active=True,
        )

    def test_access_token_is_rejected_for_suspended_user(self):
        self.user.is_suspended = True
        self.user.save(update_fields=["is_suspended"])
        token = RefreshToken.for_user(self.user).access_token
        with self.assertRaises(AuthenticationFailed):
            PasswordVersionJWTAuthentication().get_user(token)

    def test_refresh_token_is_rejected_for_suspended_user(self):
        self.user.is_suspended = True
        self.user.save(update_fields=["is_suspended"])
        refresh = RefreshToken.for_user(self.user)
        serializer = PasswordAwareTokenRefreshSerializer(data={"refresh": str(refresh)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("suspended", str(serializer.errors).lower())

    def test_refresh_token_is_rejected_for_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        refresh = RefreshToken.for_user(self.user)
        serializer = PasswordAwareTokenRefreshSerializer(data={"refresh": str(refresh)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("inactive", str(serializer.errors).lower())

    def test_active_user_can_refresh_token(self):
        refresh = RefreshToken.for_user(self.user)
        serializer = PasswordAwareTokenRefreshSerializer(data={"refresh": str(refresh)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertIn("access", serializer.validated_data)
