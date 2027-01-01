export type UserRole = 'customer' | 'operator' | 'business' | 'admin';

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  operator_relationship?: 'owner' | 'manager' | 'staff' | null;
  phone?: string;
  avatar_url?: string;
  avatar_public_id?: string;
  bio?: string;
  is_email_verified: boolean;
  created_at: string;
}

export interface Location {
  id: number;
  country: string;
  province: string;
  district: string;
  city: string;
  neighbourhood?: string;
  latitude?: number;
  longitude?: number;
  cafe_count?: number;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  description?: string;
  icon_name: string;
  image_url?: string;
  cafe_count?: number;
}

export interface Facility {
  id: number;
  name: string;
  slug: string;
  icon_name: string;
}

export interface OpeningHour {
  id: number;
  day_of_week: number;
  day_name: string;
  opens_at?: string;
  closes_at?: string;
  is_closed: boolean;
  special_note?: string;
}

export interface CafePhoto {
  id: number;
  image_url: string;
  cloudinary_public_id?: string;
  image_type?: 'gallery' | 'interior' | 'exterior' | 'menu' | 'food' | 'cover';
  caption?: string;
  alt_text?: string;
  attribution?: string;
  display_order: number;
  is_cover: boolean;
  created_at: string;
}

export interface MenuItem {
  id: number;
  cafe: number;
  menu_category: number;
  name: string;
  description?: string;
  price: string | number;
  currency: string;
  image_url?: string;
  image_public_id?: string;
  availability_status: 'available' | 'out_of_stock' | 'seasonal';
  dietary_labels?: string;
  is_signature: boolean;
}

export interface MenuCategory {
  id: number;
  cafe: number;
  name: string;
  display_order: number;
  items: MenuItem[];
}

export type ListingStatus = 'UNVERIFIED' | 'CLAIMED' | 'VERIFIED';
export type OperationalStatus = 'ACTIVE' | 'TEMPORARILY_CLOSED' | 'PERMANENTLY_CLOSED' | 'ARCHIVED';

export interface Cafe {
  id: number;
  directory_uuid?: string;
  cafe_code?: string;
  name: string;
  slug: string;
  business_type?: string;
  subcategory?: string;
  tagline?: string;
  description: string;
  address: string;
  municipality?: string;
  ward_number?: number | null;
  location: Location;
  latitude: number | string;
  longitude: number | string;
  phone?: string;
  email?: string;
  website?: string;
  social_instagram?: string;
  social_facebook?: string;
  price_range: 'budget' | 'moderate' | 'premium';
  listing_status?: ListingStatus;
  operational_status?: OperationalStatus;
  verification_status: 'unverified' | 'pending' | 'pending_verification' | 'verified' | 'verification_rejected' | 'temp_closed' | 'permanently_closed' | 'archived';
  publication_status: 'draft' | 'pending_review' | 'approved' | 'published' | 'rejected' | 'suspended' | 'archived';
  data_source?: string;
  verified_by_username?: string | null;
  last_confirmed_at?: string | null;
  cover_image_url?: string;
  cover_image_public_id?: string;
  average_rating: number | string;
  review_count: number;
  google_place_id?: string | null;
  google_rating?: number | string | null;
  google_user_ratings_total?: number | null;
  google_maps_url?: string;
  google_sync_status?: string;
  google_last_synced_at?: string | null;
  admin_notes?: string;
  rejection_reason?: string;
  is_sample_data: boolean;
  source?: string;
  last_verified_at?: string;
  categories: Category[];
  facilities: Facility[];
  photos?: CafePhoto[];
  opening_hours?: OpeningHour[];
  menu_categories?: MenuCategory[];
  is_favourited?: boolean;
  claimed_by_current_user?: boolean;
  distance_km?: number;
  related_cafes?: Cafe[];
  created_at: string;
}

export interface ReviewResponse {
  id: number;
  business_user: number;
  business_username: string;
  response_text: string;
  created_at: string;
}

export interface Review {
  id: number;
  cafe: number;
  cafe_name?: string;
  cafe_slug?: string;
  user: User;
  rating: number;
  review_text: string;
  visit_date?: string;
  moderation_status: 'pending' | 'published' | 'rejected' | 'flagged';
  helpful_count: number;
  business_response?: ReviewResponse;
  photos?: { id: number; image_url: string }[];
  created_at: string;
}

export interface BusinessClaim {
  id: number;
  cafe: number;
  cafe_name?: string;
  claimant: number;
  claimant_username?: string;
  business_role: string;
  contact_phone: string;
  contact_email: string;
  evidence_reference: string;
  status: 'pending' | 'approved' | 'rejected';
  reviewed_at?: string;
  admin_notes?: string;
  rejection_reason?: string;
  created_at: string;
}

export interface DeviceSession {
  id: number;
  device_id: string;
  device_name: string;
  ip_address?: string;
  is_active: boolean;
  is_current_device?: boolean;
  authorized_at: string;
  last_active_at: string;
}

export interface DeviceAuthorizationRequest {
  id: number;
  username: string;
  user_email: string;
  device_id: string;
  device_name: string;
  ip_address?: string;
  user_agent?: string;
  status: 'pending' | 'approved' | 'rejected';
  reviewed_by_username?: string;
  reviewed_at?: string;
  admin_notes?: string;
  created_at: string;
}

export interface PlatformAdministrator {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  is_primary: boolean;
  notes?: string;
  created_at: string;
}

export interface AdminNotification {
  id: number;
  title: string;
  message: string;
  severity: 'info' | 'warning' | 'critical';
  notification_type: string;
  link?: string;
  is_read: boolean;
  created_at: string;
}

export interface PrivilegeMap {
  featured_listing: boolean;
  premium_badge: boolean;
  homepage_promotion: boolean;
  advanced_analytics: boolean;
  photo_gallery_limit: number;
  priority_support: boolean;
  promotional_banner: boolean;
  menu_editor: boolean;
  review_reply: boolean;
  directions_boost: boolean;
  [key: string]: boolean | number;
}

export interface PlanFeature {
  id: number;
  feature_key: string;
  label: string;
  value_json: any;
  is_enabled: boolean;
  display_order: number;
}

export interface SubscriptionPlan {
  id: number;
  name: string;
  code: string;
  description?: string;
  price: string | number;
  currency: string;
  billing_period: 'monthly' | 'yearly';
  duration_days?: number;
  features: string[];
  default_privileges?: Partial<PrivilegeMap>;
  effective_privileges?: PrivilegeMap;
  plan_features?: PlanFeature[];
  is_active: boolean;
  display_order: number;
}

export interface CafeEntitlements {
  cafe_id: number;
  cafe_code?: string;
  plan_code: string;
  plan_name: string;
  subscription_id?: number | null;
  status: 'active' | 'expired' | 'cancelled' | 'suspended' | 'pending' | string;
  is_active: boolean;
  started_at?: string | null;
  ends_at?: string | null;
  remaining_days?: number | null;
  cancel_at_period_end?: boolean;
  privileges: PrivilegeMap;
  overrides?: Partial<PrivilegeMap>;
}

export interface SubscriptionRecord {
  id: number;
  cafe: number;
  cafe_code?: string;
  cafe_name?: string;
  plan: SubscriptionPlan;
  status: 'pending' | 'active' | 'expired' | 'cancelled' | 'suspended';
  started_at?: string | null;
  ends_at?: string | null;
  duration_days?: number;
  remaining_days?: number | null;
  payment_reference?: string;
  is_active: boolean;
  privileges_snapshot?: Partial<PrivilegeMap>;
  privilege_overrides?: Partial<PrivilegeMap>;
  effective_privileges?: PrivilegeMap;
  cancel_at_period_end?: boolean;
  cancellation_reason?: string;
  cancelled_at?: string | null;
  suspended_at?: string | null;
  suspension_reason?: string;
  notes?: string;
  created_at: string;
  updated_at?: string;
}

export interface SubscriptionRequestRecord {
  id: number;
  cafe: number;
  cafe_code?: string;
  cafe_name?: string;
  plan: number;
  plan_name?: string;
  plan_code?: string;
  plan_price?: string | number;
  requested_by?: number;
  requested_by_username?: string;
  request_type: 'new' | 'upgrade' | 'downgrade' | 'renewal' | 'cancellation';
  status: 'pending' | 'approved' | 'rejected' | 'cancelled';
  payment_method?: string;
  payment_reference?: string;
  duration_days?: number;
  reason?: string;
  admin_notes?: string;
  rejection_reason?: string;
  reviewed_by_username?: string;
  reviewed_at?: string | null;
  created_at: string;
}

export interface SubscriptionHistoryRecord {
  id: number;
  cafe: number;
  cafe_code?: string;
  cafe_name?: string;
  subscription?: number | null;
  action: string;
  actor_username?: string;
  previous_plan_code?: string;
  new_plan_code?: string;
  details_json?: Record<string, any>;
  created_at: string;
}

export interface AppNotification {
  id: number;
  recipient_scope: 'owner' | 'admin' | 'user';
  user?: number | null;
  cafe?: number | null;
  cafe_code?: string;
  cafe_name?: string;
  notification_type: string;
  title: string;
  message: string;
  severity: 'info' | 'warning' | 'critical';
  is_read: boolean;
  read_at?: string | null;
  action_url?: string;
  metadata_json?: Record<string, any>;
  created_at: string;
}

export interface Promotion {
  id: number;
  cafe: number;
  cafe_name?: string;
  title: string;
  description: string;
  start_at: string;
  end_at: string;
  status: 'draft' | 'pending_approval' | 'active' | 'expired' | 'rejected';
  is_sponsored: boolean;
  banner_url?: string;
  banner_public_id?: string;
  discount_percentage?: number;
  terms?: string;
  click_count: number;
  created_at: string;
}
