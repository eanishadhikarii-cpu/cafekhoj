import math
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from rest_framework import generics, views, status, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.db.models import Q, Count, Exists, OuterRef, Case, When, Value, FloatField
from django.shortcuts import get_object_or_404
from django.utils import timezone
from core.throttling import CafeKhojScopedRateThrottle

from .models import (
    Category, Facility, Cafe, CafePhoto, OpeningHour,
    MenuCategory, MenuItem, CafeChangeRequest, BusinessStatusHistory
)
from .serializers import (
    CategorySerializer, FacilitySerializer, CafeListSerializer,
    CafeDetailSerializer, CafeWriteSerializer, MenuItemSerializer,
    MenuCategorySerializer, CafeChangeRequestSerializer, CafePhotoSerializer
)
from .google_places import sync_cafe_google_places
from reviews.models import Favourite
from business.models import BusinessMembership
from core.models import Location, AdminNotification, AuditLog
from core.cloudinary_service import (
    CloudinaryConfigurationError,
    CloudinaryUploadError,
    ImageValidationError,
    delete_image_from_cloudinary,
    upload_image_to_cloudinary,
)


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculates great-circle distance between two points on Earth in km."""
    R = 6371.0  # Earth radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        return Category.objects.annotate(
            cafe_count=Count('cafes', filter=Q(cafes__publication_status='published'))
        ).order_by('name')


class FacilityListView(generics.ListAPIView):
    serializer_class = FacilitySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None
    queryset = Facility.objects.all().order_by('name')


class CafeListView(generics.ListAPIView):
    serializer_class = CafeListSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = (
            Cafe.objects.filter(publication_status='published')
            .exclude(operational_status='ARCHIVED')
            .select_related('location')
            .prefetch_related('categories', 'facilities', 'opening_hours')
        )

        # Filter by city or district
        city = self.request.query_params.get('city')
        if city:
            qs = qs.filter(Q(location__city__iexact=city) | Q(location__district__iexact=city))

        # Filter by category slug
        category_slug = self.request.query_params.get('category')
        if category_slug:
            qs = qs.filter(categories__slug=category_slug)

        # Filter by facility slug
        facility_slug = self.request.query_params.get('facility')
        if facility_slug:
            qs = qs.filter(facilities__slug=facility_slug)

        # Filter by price range
        price = self.request.query_params.get('price')
        if price:
            qs = qs.filter(price_range=price)

        # Filter by minimum rating
        min_rating = self.request.query_params.get('min_rating')
        if min_rating:
            try:
                qs = qs.filter(average_rating__gte=float(min_rating))
            except ValueError:
                pass

        # Filter by verification status or master listing status
        verified = self.request.query_params.get('verified')
        if verified is not None and verified.lower() in ('true', '1'):
            qs = qs.filter(Q(verification_status='verified') | Q(listing_status='VERIFIED'))

        listing_status = (self.request.query_params.get('listing_status') or '').strip().upper()
        if listing_status in ('UNVERIFIED', 'CLAIMED', 'VERIFIED'):
            qs = qs.filter(listing_status=listing_status)

        business_type = (self.request.query_params.get('business_type') or '').strip()
        if business_type:
            qs = qs.filter(business_type=business_type)

        # Filter to cafes with valid coordinates (used by interactive map)
        has_coords = self.request.query_params.get('has_coordinates')
        if has_coords is not None and has_coords.lower() in ('true', '1'):
            qs = qs.filter(latitude__isnull=False, longitude__isnull=False)

        # Filter to currently open cafes in Nepal time (Asia/Kathmandu)
        open_now = self.request.query_params.get('open_now')
        if open_now is not None and open_now.lower() in ('true', '1'):
            now_np = timezone.now().astimezone(ZoneInfo('Asia/Kathmandu'))
            py_day = now_np.weekday()
            now_time = now_np.time()
            qs = qs.filter(
                opening_hours__day_of_week=py_day,
                opening_hours__is_closed=False,
                opening_hours__opens_at__lte=now_time,
                opening_hours__closes_at__gte=now_time,
            ).distinct()

        # Filter by search keyword
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search) |
                Q(tagline__icontains=search) |
                Q(description__icontains=search) |
                Q(address__icontains=search) |
                Q(location__city__icontains=search) |
                Q(location__neighbourhood__icontains=search) |
                Q(categories__name__icontains=search)
            ).distinct()

        # Sorting
        sort_by = self.request.query_params.get('sort', 'relevance')
        if sort_by in ('highest_rated', 'rating'):
            qs = qs.order_by('-average_rating', '-review_count')
        elif sort_by in ('most_reviewed', 'reviews'):
            qs = qs.order_by('-review_count', '-average_rating')
        elif sort_by in ('newest', 'recently_added'):
            qs = qs.order_by('-created_at')
        elif sort_by == 'name':
            qs = qs.order_by('name')
        else:
            qs = qs.order_by('-average_rating', '-review_count', 'name')

        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        
        # User location for distance computation
        user_lat = request.query_params.get('lat')
        user_lng = request.query_params.get('lng')

        user_fav_ids = set()
        if request.user.is_authenticated:
            user_fav_ids = set(Favourite.objects.filter(user=request.user).values_list('cafe_id', flat=True))

        results = response.data['results'] if 'results' in response.data else response.data

        for item in results:
            item['is_favourited'] = item['id'] in user_fav_ids
            if user_lat and user_lng and item.get('latitude') is not None and item.get('longitude') is not None:
                try:
                    dist = haversine_distance(
                        float(user_lat), float(user_lng),
                        float(item['latitude']), float(item['longitude'])
                    )
                    item['distance_km'] = round(dist, 2)
                except (ValueError, TypeError):
                    item['distance_km'] = None
            else:
                item['distance_km'] = None

        if request.query_params.get('sort') == 'nearest' and user_lat and user_lng:
            results.sort(key=lambda x: x.get('distance_km') or 999999)

        return response


class CafeDetailView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        # Allow platform admin or cafe operators to view unpublished cafes
        base_qs = (
            Cafe.objects.select_related('location')
            .prefetch_related('categories', 'facilities', 'photos', 'opening_hours', 'menu_categories__items')
        )
        if slug.isdigit():
            cafe = base_qs.filter(Q(slug=slug) | Q(pk=int(slug))).first()
            if cafe is None:
                return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        else:
            cafe = get_object_or_404(base_qs, slug=slug)

        if cafe.publication_status != 'published':
            can_view = False
            if request.user.is_authenticated:
                if request.user.is_platform_admin() or BusinessMembership.objects.filter(user=request.user, cafe=cafe).exists() or cafe.submitted_by == request.user:
                    can_view = True
            if not can_view:
                return Response({'detail': 'Not found or not yet published.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = CafeDetailSerializer(cafe)
        data = serializer.data

        if request.user.is_authenticated:
            data['is_favourited'] = Favourite.objects.filter(user=request.user, cafe=cafe).exists()
            data['claimed_by_current_user'] = BusinessMembership.objects.filter(user=request.user, cafe=cafe).exists() or request.user.is_platform_admin()
        else:
            data['is_favourited'] = False
            data['claimed_by_current_user'] = False

        related = Cafe.objects.filter(
            publication_status='published',
            location=cafe.location
        ).exclude(operational_status='ARCHIVED').exclude(id=cafe.id)[:4]
        data['related_cafes'] = CafeListSerializer(related, many=True).data

        return Response(data)


class CafeNearbyView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        try:
            lat = float(request.query_params.get('lat', 26.6343))
            lng = float(request.query_params.get('lng', 87.9863))
            radius = float(request.query_params.get('radius', 15.0))
        except ValueError:
            return Response({'error': 'Invalid lat/lng parameters.'}, status=status.HTTP_400_BAD_REQUEST)

        if not (math.isfinite(lat) and math.isfinite(lng) and math.isfinite(radius)):
            return Response({'error': 'Invalid numeric coordinates or radius.'}, status=status.HTTP_400_BAD_REQUEST)
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0) or radius <= 0 or radius > 100.0:
            return Response({'error': 'Coordinates or radius out of allowed bounds (0 < radius <= 100 km).'}, status=status.HTTP_400_BAD_REQUEST)

        cafes = (
            Cafe.objects.filter(
                publication_status='published',
                latitude__isnull=False,
                longitude__isnull=False,
            )
            .exclude(operational_status='ARCHIVED')
            .select_related('location')
            .prefetch_related('categories', 'facilities', 'opening_hours')
        )

        results = []
        for cafe in cafes:
            dist = haversine_distance(lat, lng, float(cafe.latitude), float(cafe.longitude))
            if dist <= radius:
                serialized = CafeListSerializer(cafe).data
                serialized['distance_km'] = round(dist, 2)
                results.append(serialized)

        results.sort(key=lambda x: x['distance_km'])
        return Response(results)


class CafeCreateView(generics.CreateAPIView):
    serializer_class = CafeWriteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        user = self.request.user
        is_admin = user.is_platform_admin()

        pub_status = 'published' if is_admin else 'pending_review'
        ver_status = 'verified' if is_admin else 'pending_verification'

        cafe = serializer.save(
            submitted_by=user,
            publication_status=pub_status,
            verification_status=ver_status
        )

        if user.is_business_owner():
            BusinessMembership.objects.get_or_create(cafe=cafe, user=user, role='owner')

        # Trigger initial Google Places sync if place_id was provided
        if cafe.google_place_id:
            sync_cafe_google_places(cafe)

        # Notify platform admin if submitted by operator
        if not is_admin:
            AdminNotification.objects.create(
                notification_type='listing_pending',
                title=f"New Cafe Listing: {cafe.name}",
                message=f"Cafe '{cafe.name}' in {cafe.address} was submitted by {user.get_full_name() or user.username} ({user.email}).",
                related_object_type='Cafe',
                related_object_id=str(cafe.id)
            )


class CafeUpdateView(generics.UpdateAPIView):
    serializer_class = CafeWriteSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = Cafe.objects.all()

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if request.user.is_platform_admin():
            return
        is_member = BusinessMembership.objects.filter(cafe=obj, user=request.user).exists()
        if not is_member:
            self.permission_denied(request, message="You are not authorized to edit this cafe listing.")

    def perform_update(self, serializer):
        old_cover_pub = serializer.instance.cover_image_public_id
        cafe = serializer.save()
        if old_cover_pub and cafe.cover_image_public_id != old_cover_pub:
            delete_image_from_cloudinary(old_cover_pub)
        # If place ID changed or provided and not yet synced, sync Google Places
        if cafe.google_place_id and cafe.google_sync_status != 'synced':
            sync_cafe_google_places(cafe)


# -------------------------------------------------------------
# Admin Moderation & Google Places Endpoints
# -------------------------------------------------------------

class AdminCafeListView(generics.ListAPIView):
    serializer_class = CafeListSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        qs = Cafe.objects.all().select_related('location').prefetch_related('categories', 'facilities')
        pub_status = self.request.query_params.get('publication_status')
        if pub_status:
            qs = qs.filter(publication_status=pub_status)
        ver_status = self.request.query_params.get('verification_status')
        if ver_status:
            qs = qs.filter(verification_status=ver_status)
        q = self.request.query_params.get('q')
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(address__icontains=q) | Q(cafe_code__icontains=q))
        return qs.order_by('-created_at')


class AdminCafeReviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        action = request.data.get('action') # 'publish', 'reject', 'suspend', 'verify', 'unverify'
        admin_notes = request.data.get('admin_notes', '')
        rejection_reason = request.data.get('rejection_reason', '')

        prev_listing_status = cafe.listing_status
        if action == 'publish':
            cafe.publication_status = 'published'
        elif action == 'reject':
            cafe.publication_status = 'rejected'
            cafe.rejection_reason = rejection_reason
        elif action == 'suspend':
            cafe.publication_status = 'suspended'
        elif action == 'verify':
            cafe.verification_status = 'verified'
            cafe.listing_status = 'VERIFIED'
            cafe.verified_by = request.user
            cafe.last_verified_at = timezone.now()
            cafe.last_confirmed_at = timezone.now()
        elif action == 'unverify':
            cafe.verification_status = 'unverified'
            cafe.listing_status = 'UNVERIFIED'
        else:
            return Response({'error': f"Invalid action '{action}'."}, status=status.HTTP_400_BAD_REQUEST)

        if admin_notes:
            cafe.admin_notes = admin_notes
        cafe.save()

        if cafe.listing_status != prev_listing_status:
            BusinessStatusHistory.objects.create(
                cafe=cafe,
                previous_status=prev_listing_status,
                new_status=cafe.listing_status,
                changed_by=request.user,
                reason=admin_notes or f'Admin action: {action}',
            )
            AuditLog.objects.create(
                actor_user=request.user,
                action=f'directory_status_{action}',
                entity_type='Cafe',
                entity_id=str(cafe.id),
                details={'previous_status': prev_listing_status, 'new_status': cafe.listing_status},
            )

        return Response({
            'message': f"Cafe '{cafe.name}' updated successfully.",
            'cafe': CafeDetailSerializer(cafe).data
        })


class AdminCafeSyncGoogleView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        place_id = request.data.get('google_place_id')
        if place_id:
            cafe.google_place_id = place_id.strip()
            cafe.save(update_fields=['google_place_id'])

        synced = sync_cafe_google_places(cafe)
        return Response({
            'success': synced,
            'google_sync_status': cafe.google_sync_status,
            'google_rating': float(cafe.google_rating) if cafe.google_rating else None,
            'google_user_ratings_total': cafe.google_user_ratings_total,
            'google_maps_url': cafe.google_maps_url,
            'google_last_synced_at': cafe.google_last_synced_at,
        })


# -------------------------------------------------------------
# Cafe Change Requests Workflow
# -------------------------------------------------------------

class CafeChangeRequestListCreateView(generics.ListCreateAPIView):
    serializer_class = CafeChangeRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_platform_admin():
            return CafeChangeRequest.objects.all().select_related('cafe', 'requested_by', 'reviewed_by')
        return CafeChangeRequest.objects.filter(requested_by=user).select_related('cafe', 'requested_by', 'reviewed_by')

    def perform_create(self, serializer):
        user = self.request.user
        cafe = serializer.validated_data['cafe']
        if not user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=user).exists():
                raise PermissionDenied("You can only submit change requests for cafes you manage.")
        change_req = serializer.save(requested_by=user)
        AdminNotification.objects.create(
            notification_type='claim_submitted',
            title=f"Listing Update Request: {cafe.name}",
            message=f"Operator {user.email} submitted modifications for {cafe.name} requiring admin approval.",
            related_object_type='CafeChangeRequest',
            related_object_id=str(change_req.id)
        )


class CafeChangeRequestReviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        change_req = get_object_or_404(CafeChangeRequest, pk=pk)
        decision = request.data.get('decision') # 'approve' or 'reject'
        admin_notes = request.data.get('admin_notes', '')

        if decision not in ('approve', 'reject'):
            return Response({'error': 'Decision must be approve or reject.'}, status=status.HTTP_400_BAD_REQUEST)

        change_req.status = 'approved' if decision == 'approve' else 'rejected'
        change_req.reviewed_by = request.user
        change_req.reviewed_at = timezone.now()
        change_req.admin_notes = admin_notes
        change_req.save()

        if decision == 'approve':
            # Apply proposed changes safely with URL scheme validation
            cafe = change_req.cafe
            safe_fields = {'name', 'tagline', 'description', 'address', 'phone', 'email', 'website', 'social_instagram', 'social_facebook', 'price_range', 'cover_image_url'}
            for field, val in change_req.proposed_changes.items():
                if field in safe_fields and hasattr(cafe, field):
                    if field == 'cover_image_url' and val:
                        parsed = urlparse(str(val).strip())
                        if parsed.scheme.lower() != 'https' or not parsed.netloc:
                            return Response({'error': 'Proposed cover_image_url must be a valid HTTPS URL.'}, status=status.HTTP_400_BAD_REQUEST)
                    elif field in ('website', 'social_instagram', 'social_facebook') and val:
                        parsed = urlparse(str(val).strip())
                        if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
                            return Response({'error': f'Proposed {field} must be a valid http(s) URL.'}, status=status.HTTP_400_BAD_REQUEST)
                    setattr(cafe, field, val)
            cafe.save()

        return Response({
            'message': f"Change request {decision}d successfully.",
            'request': CafeChangeRequestSerializer(change_req).data
        })


# -------------------------------------------------------------
# Menu Items & Global Search
# -------------------------------------------------------------

class MenuItemListCreateView(generics.ListCreateAPIView):
    serializer_class = MenuItemSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        cafe_id = self.request.query_params.get('cafe_id')
        if cafe_id:
            return MenuItem.objects.filter(cafe_id=cafe_id).order_by('-is_signature', 'name')
        return MenuItem.objects.all()

    def perform_create(self, serializer):
        cafe = serializer.validated_data['cafe']
        menu_cat = serializer.validated_data.get('menu_category')
        if menu_cat and menu_cat.cafe_id != cafe.id:
            raise PermissionDenied("Menu category must belong to the selected cafe.")
        if not self.request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=self.request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")
            from business.models import Subscription
            if Subscription.objects.filter(cafe=cafe).exists():
                from business.entitlements import get_cafe_entitlements
                if not get_cafe_entitlements(cafe.id)['privileges'].get('menu_editor'):
                    raise PermissionDenied("Menu editing requires the active menu editor privilege.")
        if not menu_cat:
            menu_cat, _ = MenuCategory.objects.get_or_create(cafe=cafe, name='Main Menu', defaults={'display_order': 0})
            serializer.save(menu_category=menu_cat)
        else:
            serializer.save()


class MenuItemDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MenuItemSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = MenuItem.objects.all()

    def perform_update(self, serializer):
        item = self.get_object()
        if not self.request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=item.cafe, user=self.request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")
            # Prevent IDOR: non-admins cannot transfer a menu item to another cafe
            target_cafe = serializer.validated_data.get('cafe')
            if target_cafe is not None and target_cafe.id != item.cafe_id:
                raise PermissionDenied("Cafe ownership cannot be changed on a menu item.")
            target_cat = serializer.validated_data.get('menu_category')
            if target_cat is not None and target_cat.cafe_id != item.cafe_id:
                raise PermissionDenied("Menu category must belong to the same cafe.")
            from business.models import Subscription
            if Subscription.objects.filter(cafe=item.cafe).exists():
                from business.entitlements import get_cafe_entitlements
                if not get_cafe_entitlements(item.cafe_id)['privileges'].get('menu_editor'):
                    raise PermissionDenied("Menu editing requires the active menu editor privilege.")
        serializer.save()

    def perform_destroy(self, instance):
        if not self.request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=instance.cafe, user=self.request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")
            from business.models import Subscription
            if Subscription.objects.filter(cafe=instance.cafe).exists():
                from business.entitlements import get_cafe_entitlements
                if not get_cafe_entitlements(instance.cafe_id)['privileges'].get('menu_editor'):
                    raise PermissionDenied("Menu editing requires the active menu editor privilege.")
        if instance.image_public_id:
            delete_image_from_cloudinary(instance.image_public_id)
        instance.delete()


class CafePhotoListCreateView(views.APIView):
    """
    GET: Publicly lists approved photos for a cafe (owners/admins see all).
    POST: Authorized cafe owners or admins can add gallery, interior, exterior, menu, food, or cover photos.
    """
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    throttle_scope = 'upload'

    def get_throttles(self):
        if self.request.method == 'POST':
            return [CafeKhojScopedRateThrottle()]
        return []

    def get(self, request, cafe_id):
        cafe = get_object_or_404(Cafe, pk=cafe_id)
        photos = cafe.photos.all()
        user = request.user
        is_authorized = bool(
            user.is_authenticated
            and (user.is_platform_admin() or BusinessMembership.objects.filter(cafe=cafe, user=user).exists())
        )
        if not is_authorized:
            photos = photos.filter(moderation_status='approved')
        return Response(CafePhotoSerializer(photos, many=True).data)

    def post(self, request, cafe_id):
        cafe = get_object_or_404(Cafe, pk=cafe_id)
        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")

            from business.entitlements import get_cafe_entitlements
            ent = get_cafe_entitlements(cafe.id)
            limit = int(ent['privileges'].get('photo_gallery_limit') or 3)
            if cafe.photos.count() >= limit:
                return Response(
                    {
                        'error': (
                            f"Photo gallery limit reached ({limit} photos on {ent['plan_name']}). "
                            "Upgrade your subscription plan to upload more photos."
                        ),
                        'code': 'privilege_limit_reached',
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        image_type = (request.data.get('image_type') or 'gallery').strip()
        valid_types = {c[0] for c in CafePhoto.IMAGE_TYPE_CHOICES}
        if image_type not in valid_types:
            image_type = 'gallery'

        folder_map = {
            'cover': 'cafe_cover',
            'gallery': 'cafe_gallery',
            'interior': 'cafe_interior',
            'exterior': 'cafe_exterior',
            'menu': 'menu',
            'food': 'food',
        }

        uploaded_file = request.FILES.get('image') or request.FILES.get('file')
        image_url = (request.data.get('image_url') or '').strip()
        public_id = (request.data.get('cloudinary_public_id') or '').strip()

        if uploaded_file is not None:
            try:
                upload_res = upload_image_to_cloudinary(
                    uploaded_file,
                    image_type=folder_map.get(image_type, 'cafe_gallery'),
                    cafe_id=cafe.id,
                )
            except ImageValidationError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            except CloudinaryConfigurationError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except CloudinaryUploadError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
            image_url = upload_res['secure_url']
            public_id = upload_res['public_id']

        if not image_url:
            return Response({'error': 'An image file or image_url is required.'}, status=status.HTTP_400_BAD_REQUEST)

        parsed_url = urlparse(image_url)
        if parsed_url.scheme.lower() != 'https' or not parsed_url.netloc:
            return Response(
                {'error': 'image_url must be a valid HTTPS URL.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_cover_raw = request.data.get('is_cover', False)
        is_cover = str(is_cover_raw).lower() in ('true', '1', 'yes') if not isinstance(is_cover_raw, bool) else is_cover_raw
        try:
            display_order = int(request.data.get('display_order') or 0)
        except (TypeError, ValueError):
            display_order = 0

        photo = CafePhoto.objects.create(
            cafe=cafe,
            image_url=image_url,
            cloudinary_public_id=public_id,
            image_type=image_type,
            caption=(request.data.get('caption') or '')[:200],
            alt_text=(request.data.get('alt_text') or cafe.name)[:200],
            attribution=(request.data.get('attribution') or '')[:150],
            display_order=max(0, display_order),
            is_cover=is_cover,
            uploaded_by=request.user,
            moderation_status='approved',
        )

        if is_cover:
            old_cover_pub = cafe.cover_image_public_id
            cafe.cover_image_url = image_url
            cafe.cover_image_public_id = public_id
            cafe.save(update_fields=['cover_image_url', 'cover_image_public_id'])
            if old_cover_pub and old_cover_pub != public_id:
                delete_image_from_cloudinary(old_cover_pub)

        return Response(CafePhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


class CafePhotoDeleteView(views.APIView):
    """
    DELETE: Removes a cafe photo from both Cloudinary and PostgreSQL.
    Restricted to authorized cafe owners, the uploader, or platform admins.
    """
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        photo = get_object_or_404(CafePhoto, pk=pk)
        cafe = photo.cafe

        is_owner = BusinessMembership.objects.filter(cafe=cafe, user=request.user).exists()
        if not (request.user.is_platform_admin() or is_owner or photo.uploaded_by_id == request.user.id):
            raise PermissionDenied("You are not authorized to delete this photo.")

        if photo.cloudinary_public_id:
            delete_image_from_cloudinary(photo.cloudinary_public_id)

        if cafe.cover_image_url == photo.image_url:
            cafe.cover_image_url = ''
            cafe.cover_image_public_id = ''
            cafe.save(update_fields=['cover_image_url', 'cover_image_public_id'])

        photo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class GlobalSearchView(views.APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'search'

    def get(self, request):
        q = request.query_params.get('q', '').strip()
        if not q or len(q) < 2:
            return Response({'cafes': [], 'categories': [], 'locations': []})

        cafes = Cafe.objects.filter(
            Q(name__icontains=q) | Q(address__icontains=q) | Q(tagline__icontains=q),
            publication_status='published'
        ).exclude(operational_status='ARCHIVED')[:6]

        categories = Category.objects.filter(
            Q(name__icontains=q) | Q(description__icontains=q)
        )[:4]

        locations = Location.objects.filter(
            Q(city__icontains=q) | Q(neighbourhood__icontains=q)
        )[:4]

        return Response({
            'cafes': CafeListSerializer(cafes, many=True).data,
            'categories': CategorySerializer(categories, many=True).data,
            'locations': [{'id': loc.id, 'name': str(loc), 'city': loc.city} for loc in locations]
        })
