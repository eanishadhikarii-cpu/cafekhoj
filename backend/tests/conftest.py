import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from tests.factories import CafeFactory, LocationFactory, UserFactory


@pytest.fixture(autouse=True)
def _clear_cache_between_tests():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def customer_user(db):
    return UserFactory(role='customer')


@pytest.fixture
def operator_user(db):
    return UserFactory(role='operator')


@pytest.fixture
def admin_user(db):
    return UserFactory(role='admin', is_staff=True, is_superuser=True)


@pytest.fixture
def default_location(db):
    return LocationFactory()


@pytest.fixture
def approved_cafe(db, operator_user, default_location):
    return CafeFactory(submitted_by=operator_user, location=default_location, publication_status='published')
