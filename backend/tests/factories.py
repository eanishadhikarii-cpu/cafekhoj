import factory
from django.utils import timezone
from datetime import timedelta

from core.models import User, Location
from cafes.models import Cafe, Category, Facility, MenuItem
from reviews.models import Review
from business.models import (
    BusinessMembership,
    Notification,
    Promotion,
    Subscription,
    SubscriptionPayment,
    SubscriptionPlan,
)


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f'qa_user_{n}')
    email = factory.LazyAttribute(lambda o: f'{o.username}@cafekhoj-qa.test')
    first_name = 'QA'
    last_name = 'Tester'
    role = 'customer'
    is_email_verified = True
    is_active = True

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        password = kwargs.pop('password', 'StrongQaPass123!')
        obj = super()._create(model_class, *args, **kwargs)
        obj.set_password(password)
        obj.save(update_fields=['password'])
        return obj


class LocationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Location

    country = 'Nepal'
    province = 'Koshi Province'
    district = 'Jhapa'
    city = 'Birtamode'
    neighbourhood = factory.Sequence(lambda n: f'Ward {n}')
    is_active = True


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f'QA Category {n}')


class FacilityFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Facility

    name = factory.Sequence(lambda n: f'QA Facility {n}')


class CafeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Cafe

    name = factory.Sequence(lambda n: f'QA Cafe {n}')
    location = factory.SubFactory(LocationFactory)
    submitted_by = factory.SubFactory(UserFactory, role='operator')
    address = 'Birtamode Main Road, Jhapa'
    description = 'A verified QA test cafe in Jhapa.'
    price_range = 'moderate'
    listing_status = 'UNVERIFIED'
    verification_status = 'unverified'
    publication_status = 'published'
    latitude = '26.643800'
    longitude = '87.989600'


class MenuItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = MenuItem

    cafe = factory.SubFactory(CafeFactory)
    name = factory.Sequence(lambda n: f'Espresso Shot {n}')
    category = 'Coffee'
    price_npr = 180
    is_available = True


class ReviewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Review

    cafe = factory.SubFactory(CafeFactory)
    user = factory.SubFactory(UserFactory)
    rating = 5
    review_text = 'Smooth pour-over and reliable Wi-Fi.'
    moderation_status = 'published'


class SubscriptionPlanFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SubscriptionPlan

    code = factory.Sequence(lambda n: f'qa_plan_{n}')
    name = factory.Sequence(lambda n: f'QA Plan {n}')
    price = 500
    billing_period = 'monthly'
    is_active = True


class SubscriptionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Subscription

    cafe = factory.SubFactory(CafeFactory)
    plan = factory.SubFactory(SubscriptionPlanFactory)
    status = 'active'
    is_active = True
    started_at = factory.LazyFunction(timezone.now)
    ends_at = factory.LazyFunction(lambda: timezone.now() + timedelta(days=30))


class SubscriptionPaymentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SubscriptionPayment

    subscription = factory.SubFactory(SubscriptionFactory)
    cafe = factory.LazyAttribute(lambda o: o.subscription.cafe)
    amount_npr = 500
    payment_method = 'Fonepay / Bank Transfer'
    payment_reference = factory.Sequence(lambda n: f'QA-PAY-{n:06d}')
    verification_status = 'VERIFIED'


class NotificationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Notification

    recipient = factory.SubFactory(UserFactory)
    title = 'QA Notification'
    message = 'Automated test notification.'
    notification_type = 'system'


class PromotionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Promotion

    cafe = factory.SubFactory(CafeFactory)
    title = 'Morning Brew Offer'
    description = '20% off pour-over before 11 AM'
    is_active = True


class BusinessMembershipFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = BusinessMembership

    cafe = factory.SubFactory(CafeFactory)
    user = factory.LazyAttribute(lambda o: o.cafe.submitted_by)
    role = 'owner'
