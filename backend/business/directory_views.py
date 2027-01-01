import csv
import io
from django.db import transaction
from django.db.models import Avg, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status, views
from rest_framework.response import Response

from cafes.models import BusinessStatusHistory, Cafe, CafePhoto
from cafes.serializers import (
    BusinessStatusHistorySerializer,
    CafeDetailSerializer,
    CafeListSerializer,
    CafeWriteSerializer,
)
from core.models import AuditLog, Location
from reviews.models import Favourite, Review

from .models import (
    BusinessClaim,
    BusinessMembership,
    Notification,
    Promotion,
    Subscription,
    SubscriptionHistory,
    SubscriptionPayment,
    SubscriptionRequest,
)


def _csv_safe(value) -> str:
    """Neutralize spreadsheet formula injection (CWE-1236) on exported text cells."""
    s = '' if value is None else str(value)
    if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + s
    return s


ALLOWED_LISTING_TRANSITIONS = {
    'UNVERIFIED': {'CLAIMED', 'VERIFIED', 'UNVERIFIED'},
    'CLAIMED': {'VERIFIED', 'UNVERIFIED', 'CLAIMED'},
    'VERIFIED': {'UNVERIFIED', 'CLAIMED', 'VERIFIED'},
}

CSV_TEMPLATE_HEADERS = [
    'name',
    'address',
    'city',
    'district',
    'municipality',
    'ward_number',
    'business_type',
    'subcategory',
    'latitude',
    'longitude',
    'price_range',
    'phone',
    'email',
    'website',
    'social_facebook',
    'social_instagram',
    'data_source',
    'tagline',
    'description',
]


class AdminDirectoryOverviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        base = Cafe.objects.exclude(operational_status='ARCHIVED')
        return Response({
            'total_businesses': base.count(),
            'verified_businesses': base.filter(listing_status='VERIFIED').count(),
            'claimed_businesses': base.filter(listing_status='CLAIMED').count(),
            'unverified_businesses': base.filter(listing_status='UNVERIFIED').count(),
            'active_businesses': base.filter(operational_status='ACTIVE').count(),
            'temporarily_closed_businesses': base.filter(operational_status='TEMPORARILY_CLOSED').count(),
            'permanently_closed_businesses': base.filter(operational_status='PERMANENTLY_CLOSED').count(),
            'birtamode_businesses': base.filter(location__city__iexact='Birtamode').count(),
            'damak_businesses': base.filter(location__city__iexact='Damak').count(),
        })


class AdminDirectoryBusinessListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAdminUser]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CafeWriteSerializer
        return CafeListSerializer

    def get_queryset(self):
        qs = (
            Cafe.objects.all()
            .select_related('location', 'verified_by')
            .prefetch_related('categories', 'facilities')
        )
        city = (self.request.query_params.get('city') or '').strip()
        if city:
            qs = qs.filter(Q(location__city__iexact=city) | Q(location__district__iexact=city))

        category = (self.request.query_params.get('category') or '').strip()
        if category:
            qs = qs.filter(categories__slug=category).distinct()

        b_type = (self.request.query_params.get('business_type') or '').strip()
        if b_type:
            qs = qs.filter(business_type=b_type)

        l_status = (self.request.query_params.get('listing_status') or '').strip().upper()
        if l_status in ('UNVERIFIED', 'CLAIMED', 'VERIFIED'):
            qs = qs.filter(listing_status=l_status)

        op_status = (self.request.query_params.get('operational_status') or '').strip().upper()
        if op_status in dict(Cafe.OPERATIONAL_STATUS_CHOICES):
            qs = qs.filter(operational_status=op_status)

        q = (self.request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(address__icontains=q)
                | Q(phone__icontains=q)
                | Q(cafe_code__icontains=q)
            )

        return qs.order_by('-created_at')

    def create(self, request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        city_name = (data.pop('city', '') or '').strip()
        district_name = (data.pop('district', 'Jhapa') or 'Jhapa').strip()
        force_create = str(data.pop('force_create', 'false')).lower() in ('true', '1')

        if not data.get('location') and city_name:
            loc, _ = Location.objects.get_or_create(
                city=city_name,
                district=district_name,
                defaults={'country': 'Nepal', 'province': 'Koshi Province'},
            )
            data['location'] = loc.id

        lat = data.get('latitude')
        lng = data.get('longitude')
        try:
            lat_f = float(lat) if lat not in (None, '') else None
            lng_f = float(lng) if lng not in (None, '') else None
        except (TypeError, ValueError):
            lat_f = lng_f = None

        if not force_create:
            loc_city = city_name
            if not loc_city and data.get('location'):
                loc_obj = Location.objects.filter(pk=data['location']).first()
                loc_city = loc_obj.city if loc_obj else ''
            dups = Cafe.find_potential_duplicates(
                name=str(data.get('name', '')),
                city=loc_city,
                address=str(data.get('address', '')),
                phone=str(data.get('phone', '')),
                latitude=lat_f,
                longitude=lng_f,
            )
            if dups.exists():
                return Response(
                    {
                        'error': 'Potential duplicate business detected.',
                        'duplicates': [
                            {'id': d.id, 'cafe_code': d.cafe_code, 'name': d.name, 'address': d.address}
                            for d in dups
                        ],
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        # Default newly created directory records to UNVERIFIED unless explicitly verified
        requested_listing_status = str(data.get('listing_status', 'UNVERIFIED')).upper()
        if requested_listing_status not in ('UNVERIFIED', 'CLAIMED', 'VERIFIED'):
            requested_listing_status = 'UNVERIFIED'
        data['listing_status'] = requested_listing_status
        data['verification_status'] = 'verified' if requested_listing_status == 'VERIFIED' else 'unverified'

        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        cafe = serializer.save(
            verified_by=request.user if requested_listing_status == 'VERIFIED' else None,
            last_verified_at=timezone.now() if requested_listing_status == 'VERIFIED' else None,
        )
        BusinessStatusHistory.objects.create(
            cafe=cafe,
            previous_status='NEW',
            new_status=cafe.listing_status,
            changed_by=request.user,
            reason='Created in Master Business Directory',
        )
        AuditLog.objects.create(
            actor_user=request.user,
            action='directory_create_business',
            entity_type='Cafe',
            entity_id=str(cafe.id),
            details={'cafe_code': cafe.cafe_code, 'listing_status': cafe.listing_status},
        )
        return Response(CafeDetailSerializer(cafe).data, status=status.HTTP_201_CREATED)


class AdminDirectoryBusinessDetailView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        return Response(CafeDetailSerializer(cafe).data)

    def patch(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        serializer = CafeWriteSerializer(cafe, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        AuditLog.objects.create(
            actor_user=request.user,
            action='directory_update_business',
            entity_type='Cafe',
            entity_id=str(updated.id),
            details={'cafe_code': updated.cafe_code},
        )
        return Response(CafeDetailSerializer(updated).data)

    def delete(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        prev = cafe.operational_status
        cafe.operational_status = 'ARCHIVED'
        cafe.publication_status = 'archived'
        cafe.save(update_fields=['operational_status', 'publication_status', 'updated_at'])
        BusinessStatusHistory.objects.create(
            cafe=cafe,
            previous_status=prev,
            new_status='ARCHIVED',
            changed_by=request.user,
            reason='Archived from Master Business Directory',
        )
        AuditLog.objects.create(
            actor_user=request.user,
            action='directory_archive_business',
            entity_type='Cafe',
            entity_id=str(cafe.id),
            details={'cafe_code': cafe.cafe_code},
        )
        return Response({'message': f"'{cafe.name}' archived.", 'operational_status': 'ARCHIVED'})


class AdminDirectoryStatusTransitionView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        new_listing_status = request.data.get('listing_status')
        new_operational_status = request.data.get('operational_status')
        reason = (request.data.get('reason') or '').strip()

        if not new_listing_status and not new_operational_status:
            return Response(
                {'error': 'Provide listing_status and/or operational_status.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            if new_listing_status:
                target = str(new_listing_status).upper()
                if target not in dict(Cafe.LISTING_STATUS_CHOICES):
                    return Response({'error': 'Invalid listing_status.'}, status=status.HTTP_400_BAD_REQUEST)
                allowed = ALLOWED_LISTING_TRANSITIONS.get(cafe.listing_status, set())
                if target not in allowed:
                    return Response(
                        {'error': f'Transition {cafe.listing_status} -> {target} is not permitted.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                prev = cafe.listing_status
                cafe.listing_status = target
                if target == 'VERIFIED':
                    cafe.verification_status = 'verified'
                    cafe.verified_by = request.user
                    cafe.last_verified_at = timezone.now()
                    cafe.last_confirmed_at = timezone.now()
                elif target == 'UNVERIFIED':
                    cafe.verification_status = 'unverified'
                elif target == 'CLAIMED' and cafe.verification_status == 'verified':
                    cafe.verification_status = 'unverified'

                BusinessStatusHistory.objects.create(
                    cafe=cafe,
                    previous_status=prev,
                    new_status=target,
                    changed_by=request.user,
                    reason=reason or f'Admin status transition to {target}',
                )

            if new_operational_status:
                op_target = str(new_operational_status).upper()
                if op_target not in dict(Cafe.OPERATIONAL_STATUS_CHOICES):
                    return Response({'error': 'Invalid operational_status.'}, status=status.HTTP_400_BAD_REQUEST)
                prev_op = cafe.operational_status
                cafe.operational_status = op_target
                if op_target == 'TEMPORARILY_CLOSED':
                    cafe.verification_status = 'temp_closed'
                elif op_target == 'PERMANENTLY_CLOSED':
                    cafe.verification_status = 'permanently_closed'
                elif op_target == 'ARCHIVED':
                    cafe.publication_status = 'archived'
                elif op_target == 'ACTIVE':
                    cafe.publication_status = 'published'
                    if cafe.listing_status == 'VERIFIED':
                        cafe.verification_status = 'verified'
                    else:
                        cafe.verification_status = 'unverified'

                BusinessStatusHistory.objects.create(
                    cafe=cafe,
                    previous_status=prev_op,
                    new_status=op_target,
                    changed_by=request.user,
                    reason=reason or f'Operational status changed to {op_target}',
                )

            cafe.save()
            AuditLog.objects.create(
                actor_user=request.user,
                action='directory_status_transition',
                entity_type='Cafe',
                entity_id=str(cafe.id),
                details={
                    'listing_status': cafe.listing_status,
                    'operational_status': cafe.operational_status,
                    'reason': reason,
                },
            )

        return Response(CafeDetailSerializer(cafe).data)


class AdminDirectoryHistoryView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request, pk):
        cafe = get_object_or_404(Cafe, pk=pk)
        history = cafe.status_history.select_related('changed_by').order_by('-created_at')
        return Response(BusinessStatusHistorySerializer(history, many=True).data)


class AdminDirectoryMergeView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        source_cafe = get_object_or_404(Cafe, pk=pk)
        raw_target_id = request.data.get('target_id')
        try:
            target_id = int(raw_target_id)
        except (TypeError, ValueError):
            return Response({'error': 'A valid numeric target_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if target_id == source_cafe.id:
            return Response({'error': 'A different valid target_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        target_cafe = get_object_or_404(Cafe, pk=target_id)
        if source_cafe.operational_status == 'ARCHIVED' or source_cafe.merged_into_id:
            return Response({'error': 'Source business is already archived or merged.'}, status=status.HTTP_400_BAD_REQUEST)
        if target_cafe.operational_status == 'ARCHIVED':
            return Response({'error': 'Cannot merge into an archived target business.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            BusinessClaim.objects.filter(cafe=source_cafe).update(cafe=target_cafe)
            for membership in BusinessMembership.objects.filter(cafe=source_cafe):
                BusinessMembership.objects.get_or_create(
                    cafe=target_cafe, user=membership.user, defaults={'role': membership.role}
                )
            Review.objects.filter(cafe=source_cafe).exclude(
                user__in=Review.objects.filter(cafe=target_cafe).values_list('user_id', flat=True)
            ).update(cafe=target_cafe)

            # Preserve photos, promotions, notifications, favourites, and subscription/payment records
            CafePhoto.objects.filter(cafe=source_cafe).update(cafe=target_cafe, is_cover=False)
            Promotion.objects.filter(cafe=source_cafe).update(cafe=target_cafe)
            Notification.objects.filter(cafe=source_cafe).update(cafe=target_cafe)
            for fav in Favourite.objects.filter(cafe=source_cafe):
                Favourite.objects.get_or_create(user=fav.user, cafe=target_cafe)

            SubscriptionPayment.objects.filter(cafe=source_cafe).update(cafe=target_cafe)
            SubscriptionHistory.objects.filter(cafe=source_cafe).update(cafe=target_cafe)
            SubscriptionRequest.objects.filter(cafe=source_cafe).exclude(
                status='pending'
            ).update(cafe=target_cafe)

            target_has_active = Subscription.objects.filter(cafe=target_cafe, is_active=True).exists()
            for sub in Subscription.objects.filter(cafe=source_cafe):
                if sub.is_active and target_has_active:
                    sub.is_active = False
                    sub.status = 'cancelled'
                sub.cafe = target_cafe
                sub.save()

            # Recalculate target_cafe review aggregates
            agg = Review.objects.filter(cafe=target_cafe, moderation_status='published').aggregate(
                avg=Avg('rating')
            )
            target_cafe.review_count = Review.objects.filter(
                cafe=target_cafe, moderation_status='published'
            ).count()
            target_cafe.average_rating = round(float(agg['avg'] or 0.0), 2)
            target_cafe.save(update_fields=['review_count', 'average_rating', 'updated_at'])

            prev = source_cafe.operational_status
            source_cafe.merged_into = target_cafe
            source_cafe.operational_status = 'ARCHIVED'
            source_cafe.publication_status = 'archived'
            source_cafe.save(update_fields=['merged_into', 'operational_status', 'publication_status', 'updated_at'])

            BusinessStatusHistory.objects.create(
                cafe=source_cafe,
                previous_status=prev,
                new_status='ARCHIVED',
                changed_by=request.user,
                reason=f'Merged duplicate into {target_cafe.cafe_code} ({target_cafe.name})',
            )
            AuditLog.objects.create(
                actor_user=request.user,
                action='directory_merge_duplicate',
                entity_type='Cafe',
                entity_id=str(source_cafe.id),
                details={'merged_into_id': target_cafe.id, 'merged_into_code': target_cafe.cafe_code},
            )

        return Response({
            'message': f"Merged '{source_cafe.name}' into '{target_cafe.name}'.",
            'target': CafeDetailSerializer(target_cafe).data,
        })


class AdminDirectoryBulkStatusView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        ids = request.data.get('cafe_ids') or []
        new_listing_status = request.data.get('listing_status')
        new_operational_status = request.data.get('operational_status')
        reason = (request.data.get('reason') or 'Bulk directory update').strip()

        if not isinstance(ids, list) or not ids:
            return Response({'error': 'Provide a non-empty list of cafe_ids.'}, status=status.HTTP_400_BAD_REQUEST)
        if not new_listing_status and not new_operational_status:
            return Response({'error': 'Provide listing_status or operational_status.'}, status=status.HTTP_400_BAD_REQUEST)

        updated_count = 0
        with transaction.atomic():
            for cafe in Cafe.objects.filter(id__in=ids):
                if new_listing_status and str(new_listing_status).upper() in dict(Cafe.LISTING_STATUS_CHOICES):
                    prev = cafe.listing_status
                    target = str(new_listing_status).upper()
                    cafe.listing_status = target
                    if target == 'VERIFIED':
                        cafe.verification_status = 'verified'
                        cafe.verified_by = request.user
                        cafe.last_verified_at = timezone.now()
                    elif target in ('UNVERIFIED', 'CLAIMED'):
                        cafe.verification_status = 'unverified'
                    BusinessStatusHistory.objects.create(
                        cafe=cafe, previous_status=prev, new_status=target, changed_by=request.user, reason=reason
                    )
                if new_operational_status and str(new_operational_status).upper() in dict(Cafe.OPERATIONAL_STATUS_CHOICES):
                    prev_op = cafe.operational_status
                    op_target = str(new_operational_status).upper()
                    cafe.operational_status = op_target
                    if op_target == 'ARCHIVED':
                        cafe.publication_status = 'archived'
                    elif op_target == 'ACTIVE':
                        cafe.publication_status = 'published'
                    BusinessStatusHistory.objects.create(
                        cafe=cafe, previous_status=prev_op, new_status=op_target, changed_by=request.user, reason=reason
                    )
                cafe.save()
                updated_count += 1

            AuditLog.objects.create(
                actor_user=request.user,
                action='directory_bulk_status',
                entity_type='Cafe',
                entity_id=f'count:{updated_count}',
                details={'listing_status': new_listing_status, 'operational_status': new_operational_status},
            )

        return Response({'updated_count': updated_count})


class AdminDirectoryCSVExportView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = Cafe.objects.select_related('location').order_by('cafe_code')
        city = (request.query_params.get('city') or '').strip()
        if city:
            qs = qs.filter(location__city__iexact=city)
        l_status = (request.query_params.get('listing_status') or '').strip().upper()
        if l_status in ('UNVERIFIED', 'CLAIMED', 'VERIFIED'):
            qs = qs.filter(listing_status=l_status)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            'cafe_code', 'directory_uuid', 'name', 'business_type', 'subcategory',
            'address', 'city', 'district', 'municipality', 'ward_number',
            'latitude', 'longitude', 'price_range', 'phone', 'email',
            'website', 'social_facebook', 'social_instagram',
            'listing_status', 'operational_status', 'data_source',
        ])
        for c in qs:
            writer.writerow([
                c.cafe_code, str(c.directory_uuid), _csv_safe(c.name), c.business_type, _csv_safe(c.subcategory),
                _csv_safe(c.address), _csv_safe(c.location.city), _csv_safe(c.location.district),
                _csv_safe(c.municipality), c.ward_number or '',
                c.latitude or '', c.longitude or '', c.price_range, _csv_safe(c.phone), _csv_safe(c.email),
                _csv_safe(c.website), _csv_safe(c.social_facebook), _csv_safe(c.social_instagram),
                c.listing_status, c.operational_status, c.data_source,
            ])

        resp = HttpResponse(output.getvalue(), content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = 'attachment; filename="cafekhoj_master_directory.csv"'
        return resp


class AdminDirectoryCSVTemplateView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(CSV_TEMPLATE_HEADERS)
        writer.writerow([
            'Sample Chiya Ghar', 'Mukti Chowk', 'Birtamode', 'Jhapa', 'Birtamode Municipality',
            '5', 'tea_shop', 'Local Chiya', '26.643800', '87.989600', 'budget',
            '+977-9800000000', '', '', '', '', 'public_directory',
            'Fresh Nepali masala chiya', 'Local tea and snacks spot in Birtamode.',
        ])
        resp = HttpResponse(output.getvalue(), content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = 'attachment; filename="cafekhoj_directory_import_template.csv"'
        return resp
