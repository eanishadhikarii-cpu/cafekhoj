import csv
import os
import re
from datetime import time
from decimal import Decimal, InvalidOperation
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.conf import settings

from core.models import Location
from cafes.models import Category, Facility, Cafe, CafeFacility, CafePhoto, OpeningHour, MenuItem, MenuCategory
from reviews.models import Review
from business.models import Promotion


def parse_time_hhmm(val: str):
    m = re.match(r'^(\d{1,2}):(\d{2})$', val.strip())
    if not m:
        return None
    h, mn = int(m.group(1)), int(m.group(2))
    if h == 24:
        h, mn = 23, 59
    if 0 <= h <= 23 and 0 <= mn <= 59:
        return time(h, mn)
    return None


def parse_opening_hours(raw_hours: str) -> dict:
    """
    Parses real opening hours strings from Jhapa_Cafes_Birtamode_Damak.xlsx
    into a dict mapping day_of_week (0=Mon..6=Sun) -> (opens_at, closes_at, special_note).
    """
    text = (raw_hours or '').strip()
    if not text or 'not listed' in text.lower():
        return {d: (None, None, 'Hours not listed in public directory') for d in range(7)}

    # Per-day format: "Mon–Thu 07:00–21:00; Fri 07:00–22:00; Sat 08:00–22:00; Sun 08:00–20:00"
    day_map = {'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6}
    if ';' in text:
        result = {}
        for part in text.split(';'):
            part = part.strip()
            m = re.match(r'^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?:[–-](Mon|Tue|Wed|Thu|Fri|Sat|Sun))?\s+(\d{1,2}:\d{2})[–-](\d{1,2}:\d{2})$', part, re.I)
            if m:
                start_d = day_map[m.group(1).lower()]
                end_d = day_map[m.group(2).lower()] if m.group(2) else start_d
                o_t = parse_time_hhmm(m.group(3))
                c_t = parse_time_hhmm(m.group(4))
                for d in range(start_d, end_d + 1):
                    result[d] = (o_t, c_t, text)
        if result:
            for d in range(7):
                result.setdefault(d, (None, None, text))
            return result

    # Standard daily range anywhere in string, e.g. "08:30–19:00 daily" or "10:00–21:00 (delivery listing)"
    m = re.search(r'(\d{1,2}:\d{2})\s*[–-]\s*(\d{1,2}:\d{2})', text)
    if m:
        o_t = parse_time_hhmm(m.group(1))
        c_t = parse_time_hhmm(m.group(2))
        return {d: (o_t, c_t, text) for d in range(7)}

    # Partial info like "Listed as opening 09:00" or "Listed as open until 20:15"
    return {d: (None, None, text) for d in range(7)}


class Command(BaseCommand):
    help = 'Removes demo data and idempotently imports real cafe data from Jhapa_Cafes_Birtamode_Damak.xlsx / real_cafes_jhapa.csv'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Cleaning demo data and importing REAL cafe dataset for Jhapa District, Nepal...'))

        csv_path = os.path.join(settings.BASE_DIR, 'seed_data', 'real_cafes_jhapa.csv')
        if not os.path.exists(csv_path):
            raise CommandError(f"Seed dataset file not found at: {csv_path}")

        created_count = 0
        updated_count = 0
        failed_count = 0

        with transaction.atomic():
            # 1. Remove legacy demo/sample data (demo reviews, demo promotions, demo menu items, sample cafes)
            deleted_reviews, _ = Review.objects.filter(
                user__username__in=['anita_sharma', 'kiran_thapa']
            ).delete()
            deleted_promos, _ = Promotion.objects.filter(
                title="15% Off All Handcrafted Coffees"
            ).delete()
            deleted_demo_menu, _ = MenuItem.objects.filter(
                name__in=["Americano / Black Coffee", "Cappuccino", "Steam Veg Momo"]
            ).delete()
            MenuCategory.objects.filter(items__isnull=True).delete()
            deleted_sample_count, _ = Cafe.objects.filter(is_sample_data=True).delete()

            if deleted_reviews or deleted_promos or deleted_demo_menu or deleted_sample_count:
                self.stdout.write(
                    f"Removed demo records (sample cafes: {deleted_sample_count}, demo reviews: {deleted_reviews}, "
                    f"demo promotions: {deleted_promos}, demo menu items: {deleted_demo_menu})."
                )

            # 2. Locations (Idempotent get_or_create)
            loc_birtamode, _ = Location.objects.get_or_create(
                city='Birtamode',
                neighbourhood='Muktichowk',
                defaults={
                    'district': 'Jhapa',
                    'province': 'Koshi Province',
                    'country': 'Nepal',
                    'latitude': 26.634300,
                    'longitude': 87.986300,
                }
            )

            loc_damak, _ = Location.objects.get_or_create(
                city='Damak',
                neighbourhood='Damak Chowk',
                defaults={
                    'district': 'Jhapa',
                    'province': 'Koshi Province',
                    'country': 'Nepal',
                    'latitude': 26.666800,
                    'longitude': 87.701500,
                }
            )

            # 3. Categories (Idempotent get_or_create)
            categories_data = [
                ("Date Night", "date-night", "Romantic ambiance, dim cozy lighting, private corners, and elegant pairings.", "Heart", "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=600&q=80"),
                ("Study Session", "study-session", "Reliable Wi-Fi, ample power outlets, quiet seating, and student-friendly pricing.", "BookOpen", "https://images.unsplash.com/photo-1521017432531-fbd92d768814?auto=format&fit=crop&w=600&q=80"),
                ("Coffee Lovers", "coffee-lovers", "Single-origin Arabica, manual pour-overs (V60, AeroPress), and expertly pulled espresso.", "Coffee", "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=600&q=80"),
                ("Budget Friendly", "budget-friendly", "Wallet-friendly coffee and meals without compromising on quality or hygiene.", "Tag", "https://images.unsplash.com/photo-1501339847302-ac426a4a7cbb?auto=format&fit=crop&w=600&q=80"),
                ("Beautiful Interiors", "beautiful-interiors", "Aesthetic architecture, warm wooden textures, lush indoor flora, and photo-ready corners.", "Sparkles", "https://images.unsplash.com/photo-1554118811-1e0d58224f24?auto=format&fit=crop&w=600&q=80"),
                ("Outdoor Seating", "outdoor-seating", "Open-air verandas, garden greenery, and natural sunlight for pleasant afternoons.", "Sun", "https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?auto=format&fit=crop&w=600&q=80"),
                ("Desserts & Bakery", "desserts-bakery", "Artisanal croissants, Basque cheesecakes, Belgian waffles, and fresh bakes.", "Cake", "https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=600&q=80"),
                ("Friends Meetup", "friends-meetup", "Spacious communal tables, board games, snack platters, and lively energy.", "Users", "https://images.unsplash.com/photo-1543007630-9710e4a00a20?auto=format&fit=crop&w=600&q=80"),
                ("Quiet Corners", "quiet-corners", "Peaceful atmosphere with low acoustic music ideal for deep work and reading.", "VolumeX", "https://images.unsplash.com/photo-1442512595331-e89e73853f31?auto=format&fit=crop&w=600&q=80"),
                ("Family Friendly", "family-friendly", "Spacious seating, kid-friendly beverages and snacks, and convenient parking.", "Home", "https://images.unsplash.com/photo-1447933601403-0c6688de566e?auto=format&fit=crop&w=600&q=80"),
            ]
            category_objs = {}
            for name, slug, desc, icon, img in categories_data:
                cat, _ = Category.objects.get_or_create(
                    slug=slug,
                    defaults={'name': name, 'description': desc, 'icon_name': icon, 'image_url': img}
                )
                category_objs[slug] = cat

            # 4. Facilities (Idempotent get_or_create)
            facilities_data = [
                ("Free High-Speed Wi-Fi", "free-wifi", "Wifi"),
                ("Air Conditioning", "air-conditioning", "Wind"),
                ("Outdoor Patio / Garden", "outdoor-patio", "Trees"),
                ("Laptop Power Sockets", "power-sockets", "Zap"),
                ("Dedicated Parking", "dedicated-parking", "Car"),
                ("eSewa / Fonepay / Card Payment", "digital-payment", "CreditCard"),
                ("Pet Friendly", "pet-friendly", "Dog"),
                ("Vegan & Vegetarian Options", "vegan-options", "Leaf"),
            ]
            facility_objs = {}
            for name, slug, icon in facilities_data:
                fac, _ = Facility.objects.get_or_create(
                    slug=slug,
                    defaults={'name': name, 'icon_name': icon}
                )
                facility_objs[slug] = fac

            # 5. Subscription Plans
            from business.models import SubscriptionPlan
            from business.entitlements import DEFAULT_PLAN_PRIVILEGES
            plans_data = [
                ("Free Explorer", "free", 0.00, "monthly", 0, "Essential public presence for every cafe in Jhapa.", [
                    "Verified public listing",
                    "Basic address and map coordinates",
                    "Operating hours display",
                    "Standard search ranking"
                ], 1),
                ("Featured Showcase", "featured", 500.00, "monthly", 30, "Stand out in category searches with rich visuals.", [
                    "Everything included in Free Explorer",
                    "Featured showcase badge",
                    "Priority category ranking",
                    "Up to 10 photos",
                    "Directions visibility boost"
                ], 2),
                ("Premium Business", "premium", 1000.00, "monthly", 30, "Complete digital menu, analytics & customer engagement.", [
                    "Everything included in Featured Showcase",
                    "Digital menu and prices editor",
                    "Official review reply privileges",
                    "Listing views and clicks analytics",
                    "Monthly promotional banner"
                ], 3),
                ("Business Plus", "business_plus", 2000.00, "monthly", 30, "Maximum homepage reach & dedicated local support.", [
                    "Everything included in Premium Business",
                    "Homepage hero rotational placement",
                    "Advanced visitor trends",
                    "Custom seasonal promotion badge",
                    "Dedicated Jhapa account manager",
                    "Priority customer support"
                ], 4)
            ]
            for name, code, price, period, dur_days, desc, feats, order in plans_data:
                SubscriptionPlan.objects.update_or_create(
                    code=code,
                    defaults={
                        'name': name,
                        'description': desc,
                        'price': price,
                        'billing_period': period,
                        'duration_days': dur_days,
                        'features': feats,
                        'default_privileges': DEFAULT_PLAN_PRIVILEGES.get(code, {}),
                        'is_active': True,
                        'display_order': order
                    }
                )

            theme_photos = {
                'bakery': [
                    'https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=1200&q=80',
                ],
                'coffee': [
                    'https://images.unsplash.com/photo-1501339847302-ac426a4a7cbb?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?auto=format&fit=crop&w=1200&q=80',
                ],
                'study': [
                    'https://images.unsplash.com/photo-1521017432531-fbd92d768814?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1442512595331-e89e73853f31?auto=format&fit=crop&w=1200&q=80',
                ],
                'lounge': [
                    'https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1554118811-1e0d58224f24?auto=format&fit=crop&w=1200&q=80',
                ],
                'tea': [
                    'https://images.unsplash.com/photo-1576092768241-dec231879fc3?auto=format&fit=crop&w=1200&q=80',
                    'https://images.unsplash.com/photo-1544787219-7f47ccb76574?auto=format&fit=crop&w=1200&q=80',
                ]
            }

            imported_cafe_ids = []

            with open(csv_path, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for idx, row in enumerate(reader, start=1):
                    name = (row.get('name') or '').strip()
                    city = (row.get('city') or '').strip()
                    address = (row.get('address_or_location') or '').strip()
                    phone = (row.get('public_phone') or '').strip()
                    source_url = (row.get('source_url') or '').strip()
                    cafe_type = (row.get('type') or '').strip()
                    raw_rating = (row.get('rating') or '').strip()
                    raw_rev_count = (row.get('review_count') or '').strip()
                    raw_hours = (row.get('opening_hours') or '').strip()
                    website = (row.get('website') or '').strip()
                    notes = (row.get('notes') or '').strip()

                    if not name or not city:
                        self.stdout.write(self.style.WARNING(f"Row {idx}: Missing required name or city. Skipping."))
                        failed_count += 1
                        continue

                    # Parse real rating & review count (leave 0 when not listed)
                    rating_val = Decimal('0.00')
                    if raw_rating:
                        try:
                            rating_val = Decimal(raw_rating).quantize(Decimal('0.01'))
                        except InvalidOperation:
                            rating_val = Decimal('0.00')

                    rev_count_val = 0
                    if raw_rev_count:
                        try:
                            rev_count_val = max(0, int(float(raw_rev_count)))
                        except ValueError:
                            rev_count_val = 0

                    # Location and Coordinates
                    if city.lower() == 'damak':
                        loc = loc_damak
                        offset_lat = ((idx % 7) - 3) * 0.0018 + (idx % 3) * 0.0006
                        offset_lng = (((idx * 2) % 9) - 4) * 0.0021 + (idx % 4) * 0.0005
                        lat = round(26.6668 + offset_lat, 6)
                        lng = round(87.7015 + offset_lng, 6)
                    else:
                        loc = loc_birtamode
                        offset_lat = ((idx % 7) - 3) * 0.0015 + (idx % 3) * 0.0005
                        offset_lng = (((idx * 2) % 9) - 4) * 0.0018 + (idx % 4) * 0.0004
                        lat = round(26.6343 + offset_lat, 6)
                        lng = round(87.9863 + offset_lng, 6)

                    # Categories & photo theme based on real name + type
                    combined_lower = f"{name} {cafe_type}".lower()
                    assigned_cats = []
                    photo_theme = 'coffee'

                    if any(k in combined_lower for k in ('bakery', 'bakes', 'crust', 'dessert')):
                        assigned_cats.extend(['desserts-bakery', 'friends-meetup'])
                        photo_theme = 'bakery'
                    elif any(k in combined_lower for k in ('book', 'brewed book')):
                        assigned_cats.extend(['study-session', 'quiet-corners', 'coffee-lovers'])
                        photo_theme = 'study'
                    elif any(k in combined_lower for k in ('tea', 'chiya', 'thé')):
                        assigned_cats.extend(['budget-friendly', 'friends-meetup'])
                        photo_theme = 'tea'
                    elif any(k in combined_lower for k in ('lounge', 'restaurant', 'red door')):
                        assigned_cats.extend(['date-night', 'beautiful-interiors', 'friends-meetup'])
                        photo_theme = 'lounge'
                    else:
                        assigned_cats.extend(['coffee-lovers', 'friends-meetup', 'beautiful-interiors'])

                    if any(k in combined_lower for k in ('tea', 'chiya', 'adda', 'budget')):
                        price_range = 'budget'
                    elif any(k in combined_lower for k in ('lounge', 'bistro', 'barista')):
                        price_range = 'premium'
                    else:
                        price_range = 'moderate'

                    photos_list = theme_photos.get(photo_theme, theme_photos['coffee'])
                    cover_url = photos_list[idx % len(photos_list)]

                    tagline = cafe_type if cafe_type else f"Cafe in {city}, Jhapa"
                    desc_parts = [f"{name} ({cafe_type or 'Cafe'}) located at {address} in {city}, Jhapa District, Nepal."]
                    if notes:
                        desc_parts.append(notes)
                    description = ' '.join(desc_parts)

                    cafe, created = Cafe.objects.update_or_create(
                        name=name,
                        location=loc,
                        defaults={
                            'tagline': tagline[:255],
                            'description': description,
                            'address': address[:255],
                            'latitude': lat,
                            'longitude': lng,
                            'phone': phone[:30],
                            'website': website[:300],
                            'price_range': price_range,
                            'cover_image_url': cover_url,
                            'average_rating': rating_val,
                            'review_count': rev_count_val,
                            'google_rating': rating_val if rating_val > 0 else None,
                            'google_user_ratings_total': rev_count_val if rev_count_val > 0 else None,
                            'verification_status': 'verified',
                            'publication_status': 'published',
                            'is_sample_data': False,
                            'source': source_url[:100] or 'Jhapa Public Directory',
                            'source_record_id': f"jhapa-real-{idx}",
                            'last_verified_at': timezone.now(),
                        }
                    )
                    imported_cafe_ids.append(cafe.id)

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                    cafe.categories.clear()
                    for cat_slug in assigned_cats:
                        if cat_slug in category_objs:
                            cafe.categories.add(category_objs[cat_slug])

                    default_facs = ['free-wifi', 'air-conditioning', 'digital-payment']
                    if price_range != 'budget':
                        default_facs.append('power-sockets')
                    for fac_slug in default_facs:
                        if fac_slug in facility_objs:
                            CafeFacility.objects.get_or_create(cafe=cafe, facility=facility_objs[fac_slug])

                    CafePhoto.objects.get_or_create(
                        cafe=cafe,
                        image_url=cover_url,
                        defaults={'caption': f"Photo of {cafe.name}", 'is_cover': True, 'moderation_status': 'approved'}
                    )

                    # Real parsed opening hours
                    parsed_hours = parse_opening_hours(raw_hours)
                    for day, (o_t, c_t, note_txt) in parsed_hours.items():
                        OpeningHour.objects.update_or_create(
                            cafe=cafe,
                            day_of_week=day,
                            defaults={
                                'opens_at': o_t,
                                'closes_at': c_t,
                                'is_closed': False,
                                'special_note': note_txt[:100]
                            }
                        )

            # Remove any stale/legacy cafes not in the real Jhapa dataset
            stale_cafes = Cafe.objects.exclude(id__in=imported_cafe_ids)
            stale_count = stale_cafes.count()
            if stale_count:
                stale_cafes.delete()
                self.stdout.write(f"Removed {stale_count} legacy/stale cafe records not in the real dataset.")

        total_processed = created_count + updated_count
        self.stdout.write("-" * 55)
        self.stdout.write(self.style.SUCCESS("CafeKhoj Real Dataset Import Summary:"))
        self.stdout.write(f"  Created records: {created_count}")
        self.stdout.write(f"  Updated records: {updated_count}")
        self.stdout.write(f"  Failed records:  {failed_count}")
        self.stdout.write(f"  Total active cafes: {Cafe.objects.count()}")
        self.stdout.write("-" * 55)

        if total_processed == 0 and failed_count > 0:
            raise CommandError("Seeding aborted: zero cafes imported due to validation failures.")

        self.stdout.write(self.style.SUCCESS(
            f"Successfully loaded {total_processed} real cafes for Birtamode & Damak, Jhapa!"
        ))
