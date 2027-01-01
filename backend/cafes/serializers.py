from urllib.parse import urlparse
from rest_framework import serializers
from .models import (
    Category, Facility, Cafe, CafeFacility, CafePhoto, OpeningHour,
    MenuCategory, MenuItem, CafeChangeRequest, BusinessStatusHistory
)
from core.serializers import LocationSerializer, UserSerializer


class CategorySerializer(serializers.ModelSerializer):
    cafe_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'icon_name', 'image_url', 'cafe_count']


class FacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = ['id', 'name', 'slug', 'icon_name']


class OpeningHourSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = OpeningHour
        fields = ['id', 'day_of_week', 'day_name', 'opens_at', 'closes_at', 'is_closed', 'special_note']


class CafePhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafePhoto
        fields = [
            'id', 'image_url', 'cloudinary_public_id', 'image_type',
            'caption', 'alt_text', 'attribution', 'display_order', 'is_cover', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class MenuItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        extra_kwargs = {'menu_category': {'required': False}}
        fields = [
            'id', 'cafe', 'menu_category', 'name', 'description', 'price',
            'currency', 'image_url', 'image_public_id', 'availability_status', 'dietary_labels', 'is_signature'
        ]


class MenuCategorySerializer(serializers.ModelSerializer):
    items = MenuItemSerializer(many=True, read_only=True)

    class Meta:
        model = MenuCategory
        fields = ['id', 'cafe', 'name', 'display_order', 'items']


class BusinessStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_username = serializers.CharField(source='changed_by.username', read_only=True)

    class Meta:
        model = BusinessStatusHistory
        fields = ['id', 'cafe', 'previous_status', 'new_status', 'changed_by', 'changed_by_username', 'reason', 'created_at']


class CafeListSerializer(serializers.ModelSerializer):
    location = LocationSerializer(read_only=True)
    categories = CategorySerializer(many=True, read_only=True)
    facilities = FacilitySerializer(many=True, read_only=True)
    opening_hours = OpeningHourSerializer(many=True, read_only=True)
    is_favourited = serializers.BooleanField(read_only=True, default=False)
    distance_km = serializers.FloatField(read_only=True, required=False)

    class Meta:
        model = Cafe
        fields = [
            'id', 'directory_uuid', 'cafe_code', 'name', 'slug',
            'business_type', 'subcategory', 'tagline', 'description',
            'address', 'municipality', 'ward_number', 'location',
            'latitude', 'longitude', 'phone', 'price_range', 'cover_image_url',
            'average_rating', 'review_count',
            'listing_status', 'operational_status',
            'verification_status', 'publication_status', 'data_source',
            'google_place_id', 'google_rating', 'google_user_ratings_total', 'google_maps_url',
            'google_sync_status',
            'categories', 'facilities', 'opening_hours', 'is_sample_data', 'is_favourited', 'distance_km',
            'created_at'
        ]


class CafeDetailSerializer(serializers.ModelSerializer):
    location = LocationSerializer(read_only=True)
    categories = CategorySerializer(many=True, read_only=True)
    facilities = FacilitySerializer(many=True, read_only=True)
    photos = CafePhotoSerializer(many=True, read_only=True)
    opening_hours = OpeningHourSerializer(many=True, read_only=True)
    menu_categories = MenuCategorySerializer(many=True, read_only=True)
    is_favourited = serializers.BooleanField(read_only=True, default=False)
    claimed_by_current_user = serializers.BooleanField(read_only=True, default=False)
    verified_by_username = serializers.CharField(source='verified_by.username', read_only=True)

    class Meta:
        model = Cafe
        fields = [
            'id', 'directory_uuid', 'cafe_code', 'name', 'slug',
            'business_type', 'subcategory', 'tagline', 'description',
            'address', 'municipality', 'ward_number', 'location',
            'latitude', 'longitude', 'phone', 'email', 'website',
            'social_instagram', 'social_facebook', 'price_range',
            'listing_status', 'operational_status',
            'verification_status', 'publication_status', 'cover_image_url', 'cover_image_public_id',
            'google_place_id', 'google_rating', 'google_user_ratings_total',
            'google_maps_url', 'google_sync_status', 'google_last_synced_at',
            'admin_notes', 'rejection_reason',
            'average_rating', 'review_count', 'is_sample_data', 'data_source', 'source',
            'verified_by_username', 'last_verified_at', 'last_confirmed_at',
            'categories', 'facilities', 'photos',
            'opening_hours', 'menu_categories', 'is_favourited', 'claimed_by_current_user',
            'created_at', 'updated_at'
        ]


class CafeWriteSerializer(serializers.ModelSerializer):
    category_ids = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), many=True, source='categories', required=False
    )
    facility_ids = serializers.PrimaryKeyRelatedField(
        queryset=Facility.objects.all(), many=True, source='facilities', required=False
    )

    class Meta:
        model = Cafe
        fields = [
            'id', 'name', 'business_type', 'subcategory', 'tagline', 'description',
            'address', 'municipality', 'ward_number', 'location',
            'latitude', 'longitude', 'phone', 'email', 'website',
            'social_instagram', 'social_facebook', 'price_range',
            'cover_image_url', 'cover_image_public_id', 'category_ids', 'facility_ids',
            'google_place_id',
            'google_rating', 'google_user_ratings_total', 'google_maps_url', 'google_sync_status',
            'listing_status', 'operational_status', 'data_source',
            'verification_status', 'publication_status', 'is_sample_data'
        ]
        read_only_fields = [
            'google_rating', 'google_user_ratings_total', 'google_maps_url',
            'google_sync_status', 'google_last_synced_at'
        ]

    def validate(self, attrs):
        request = self.context.get('request')
        is_admin = request and request.user and request.user.is_platform_admin()

        for url_field in ('website', 'social_instagram', 'social_facebook'):
            val = attrs.get(url_field)
            if val:
                parsed = urlparse(val.strip())
                if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
                    raise serializers.ValidationError({url_field: 'Must be a valid http(s) URL.'})

        cover_url = attrs.get('cover_image_url')
        if cover_url:
            parsed_cover = urlparse(cover_url.strip())
            if parsed_cover.scheme.lower() != 'https' or not parsed_cover.netloc:
                raise serializers.ValidationError({'cover_image_url': 'Must be a valid HTTPS URL.'})

        lat = attrs.get('latitude')
        lng = attrs.get('longitude')
        if (lat is None) != (lng is None):
            raise serializers.ValidationError('Both latitude and longitude must be provided together.')
        if lat is not None and not (-90 <= float(lat) <= 90):
            raise serializers.ValidationError({'latitude': 'Latitude must be between -90 and 90.'})
        if lng is not None and not (-180 <= float(lng) <= 180):
            raise serializers.ValidationError({'longitude': 'Longitude must be between -180 and 180.'})

        # Non-admins cannot alter publication_status, verification_status, listing_status, or operational_status directly
        if not is_admin:
            for protected_field in (
                'verification_status',
                'publication_status',
                'listing_status',
                'operational_status',
                'data_source',
                'is_sample_data',
            ):
                attrs.pop(protected_field, None)
        return attrs


class CafeChangeRequestSerializer(serializers.ModelSerializer):
    requested_by = UserSerializer(read_only=True)
    reviewed_by = UserSerializer(read_only=True)
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)

    class Meta:
        model = CafeChangeRequest
        fields = [
            'id', 'cafe', 'cafe_name', 'requested_by', 'proposed_changes',
            'status', 'reviewed_by', 'reviewed_at', 'admin_notes', 'created_at'
        ]
        read_only_fields = ['status', 'reviewed_by', 'reviewed_at', 'admin_notes', 'created_at']
