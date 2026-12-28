import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Eye, Navigation, Phone, Star, MessageSquare, Plus,
  CreditCard, Sparkles, CheckCircle2, ChevronRight, Edit3, Trash2,
  Loader2, Smartphone, Shield, AlertCircle, Clock, CheckCircle, Coffee,
  Crown, Calendar, RefreshCw, XCircle, TrendingUp, Hash
} from 'lucide-react';
import { api } from '../../services/api';
import { NotificationBell } from '../../components/common/NotificationBell';
import { LocationPickerMap } from '../../components/map/LocationPickerMap';
import { useAuth } from '../../context/AuthContext';
import { StarRating } from '../../components/common/StarRating';
import { ImageUploadField } from '../../components/common/ImageUploadField';
import { getOptimizedImageUrl } from '../../utils/cloudinary';
import { Cafe, Review, MenuItem, DeviceSession, BusinessClaim, CafePhoto, CafeEntitlements, SubscriptionRecord, SubscriptionRequestRecord } from '../../types';

export const BusinessDashboardPage: React.FC = () => {
  const { user, isBusiness } = useAuth();
  const navigate = useNavigate();

  const [dashboardData, setDashboardData] = useState<any>(null);
  const [selectedCafe, setSelectedCafe] = useState<Cafe | null>(null);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [cafePhotos, setCafePhotos] = useState<CafePhoto[]>([]);
  const [devices, setDevices] = useState<DeviceSession[]>([]);
  const [claims, setClaims] = useState<BusinessClaim[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'analytics' | 'menu' | 'photos' | 'reviews' | 'promotions' | 'devices' | 'claims' | 'subscription'>('analytics');

  // Subscription state
  const [subStatus, setSubStatus] = useState<any>(null);
  const [subLoading, setSubLoading] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [isCancelling, setIsCancelling] = useState(false);

  // New menu item modal
  const [showAddItem, setShowAddItem] = useState(false);
  const [newItemName, setNewItemName] = useState('');
  const [newItemPrice, setNewItemPrice] = useState('');
  const [newItemDesc, setNewItemDesc] = useState('');
  const [newItemDiet, setNewItemDiet] = useState('');
  const [newItemImageUrl, setNewItemImageUrl] = useState('');
  const [newItemImagePublicId, setNewItemImagePublicId] = useState('');
  const [isSubmittingItem, setIsSubmittingItem] = useState(false);

  // Gallery photo upload state
  const [photoUrl, setPhotoUrl] = useState('');
  const [photoPublicId, setPhotoPublicId] = useState('');
  const [photoType, setPhotoType] = useState<'gallery' | 'interior' | 'exterior' | 'menu' | 'food' | 'cover'>('gallery');
  const [photoCaption, setPhotoCaption] = useState('');
  const [photoIsCover, setPhotoIsCover] = useState(false);
  const [isSavingPhoto, setIsSavingPhoto] = useState(false);

  useEffect(() => {
    if (!user) {
      navigate('/login?redirect=/business/dashboard');
      return;
    }
    if (!isBusiness) {
      navigate('/');
      return;
    }

    const loadDashboard = async () => {
      try {
        setIsLoading(true);
        const [dashData, devData, claimsData] = await Promise.all([
          api.getBusinessDashboard().catch(() => null),
          api.getOperatorDevices().catch(() => []),
          api.getUserClaims().catch(() => []),
        ]);

        setDashboardData(dashData);
        setDevices(Array.isArray(devData) ? devData : (devData as any)?.results || []);
        setClaims(Array.isArray(claimsData) ? claimsData : (claimsData as any)?.results || []);

        if (dashData?.managed_cafes && dashData.managed_cafes.length > 0) {
          const firstCafe = dashData.managed_cafes[0];
          setSelectedCafe(firstCafe);
          const [items, photos] = await Promise.all([
            api.getMenuItems(firstCafe.id).catch(() => []),
            api.getCafePhotos(firstCafe.id).catch(() => []),
          ]);
          setMenuItems(items);
          setCafePhotos(Array.isArray(photos) ? photos : []);
          // Load subscription status for first cafe
          api.getCafeSubscriptionStatus(firstCafe.id).then(setSubStatus).catch(() => {});
        }
      } catch (err) {
        console.error('Error fetching dashboard:', err);
      } finally {
        setIsLoading(false);
      }
    };

    loadDashboard();
  }, [user]);

  const handleCafeSelect = async (cafe: Cafe) => {
    setSelectedCafe(cafe);
    try {
      const [items, photos] = await Promise.all([
        api.getMenuItems(cafe.id).catch(() => []),
        api.getCafePhotos(cafe.id).catch(() => []),
      ]);
      setMenuItems(items);
      setCafePhotos(Array.isArray(photos) ? photos : []);
      api.getCafeSubscriptionStatus(cafe.id).then(setSubStatus).catch(() => {});
    } catch (err) {
      console.error(err);
    }
  };

  const loadSubStatus = async () => {
    if (!selectedCafe) return;
    setSubLoading(true);
    try {
      const s = await api.getCafeSubscriptionStatus(selectedCafe.id);
      setSubStatus(s);
    } catch { /* silent */ } finally {
      setSubLoading(false);
    }
  };

  const handleCancelSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCafe) return;
    if (!window.confirm('Schedule cancellation at end of current billing period?')) return;
    try {
      setIsCancelling(true);
      await api.requestSubscriptionCancellation({ cafe_id: selectedCafe.id, reason: cancelReason.trim() });
      setCancelReason('');
      await loadSubStatus();
      alert('Cancellation scheduled. Your privileges remain active until expiry.');
    } catch (err: any) {
      alert(err.message || 'Failed to schedule cancellation.');
    } finally {
      setIsCancelling(false);
    }
  };

  const handleCreateMenuItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCafe) return;
    try {
      setIsSubmittingItem(true);
      const created = await api.createMenuItem({
        cafe: selectedCafe.id,
        name: newItemName.trim(),
        price: parseFloat(newItemPrice) || 0,
        currency: 'NPR',
        description: newItemDesc.trim(),
        dietary_labels: newItemDiet.trim(),
        image_url: newItemImageUrl.trim(),
        image_public_id: newItemImagePublicId.trim(),
        availability_status: 'available',
        is_signature: false,
      });
      setMenuItems((prev) => [created, ...prev]);
      setShowAddItem(false);
      setNewItemName('');
      setNewItemPrice('');
      setNewItemDesc('');
      setNewItemDiet('');
      setNewItemImageUrl('');
      setNewItemImagePublicId('');
    } catch (err: any) {
      alert(err.message || 'Failed to create menu item.');
    } finally {
      setIsSubmittingItem(false);
    }
  };

  const handleDeleteMenuItem = async (itemId: number) => {
    if (!window.confirm('Are you sure you want to delete this menu item?')) return;
    try {
      await api.deleteMenuItem(itemId);
      setMenuItems((prev) => prev.filter((i) => i.id !== itemId));
    } catch (err: any) {
      alert(err.message || 'Failed to delete item.');
    }
  };

  const handleAddCafePhoto = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCafe || !photoUrl.trim()) return;
    try {
      setIsSavingPhoto(true);
      const created = await api.addCafePhoto(selectedCafe.id, {
        image_url: photoUrl.trim(),
        cloudinary_public_id: photoPublicId.trim(),
        image_type: photoType,
        caption: photoCaption.trim(),
        is_cover: photoIsCover,
        display_order: cafePhotos.length,
      });
      setCafePhotos((prev) => [...prev, created]);
      setPhotoUrl('');
      setPhotoPublicId('');
      setPhotoCaption('');
      setPhotoIsCover(false);
    } catch (err: any) {
      alert(err.message || 'Failed to save cafe photo.');
    } finally {
      setIsSavingPhoto(false);
    }
  };

  const handleDeleteCafePhoto = async (photoId: number) => {
    if (!window.confirm('Delete this photo from your cafe gallery and cloud storage?')) return;
    try {
      await api.deleteCafePhoto(photoId);
      setCafePhotos((prev) => prev.filter((p) => p.id !== photoId));
    } catch (err: any) {
      alert(err.message || 'Failed to delete photo.');
    }
  };

  const handleDeauthorizeDevice = async (deviceId: number) => {
    if (!window.confirm('Deauthorize this device? You will need to sign in again from an approved device.')) return;
    try {
      await api.deauthorizeDevice(deviceId);
      const updated = await api.getOperatorDevices();
      setDevices(Array.isArray(updated) ? updated : (updated as any)?.results || []);
      alert('Device deauthorized successfully.');
    } catch (err: any) {
      alert(err.message || 'Failed to deauthorize device.');
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-caramel" />
      </div>
    );
  }

  const managedCafes = dashboardData?.managed_cafes || [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-caramel/10 text-caramel border border-caramel/20">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Cafe Operator Portal</span>
          </div>
          <h1 className="font-serif text-3xl font-bold text-espresso mt-1">Merchant Dashboard</h1>
          <p className="text-xs text-subtext">Manage your verified listing in Jhapa, menus, reviews, and security sessions.</p>
        </div>

        {/* Cafe Switcher & Action */}
        <div className="flex items-center gap-3">
          <NotificationBell scope="owner" onNavigate={(url) => url && navigate(url)} />
          {managedCafes.length > 1 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-subtext font-medium">Select Cafe:</span>
              <select
                value={selectedCafe?.id}
                onChange={(e) => {
                  const c = managedCafes.find((m: Cafe) => m.id === Number(e.target.value));
                  if (c) handleCafeSelect(c);
                }}
                className="px-3 py-1.5 rounded-xl border border-latte bg-white text-xs font-bold text-espresso focus:outline-none focus:border-caramel"
              >
                {managedCafes.map((c: Cafe) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          )}

          <Link
            to="/business/claim"
            className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Register / Claim Cafe</span>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 sm:gap-6">
        <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-1">
          <div className="flex items-center justify-between text-subtext">
            <span className="text-xs font-bold uppercase tracking-wider">Listing Views</span>
            <Eye className="w-4 h-4 text-caramel" />
          </div>
          <p className="font-serif text-3xl font-bold text-espresso">{dashboardData?.total_views || 0}</p>
          <p className="text-[10px] text-subtext">Measured unique visits</p>
        </div>

        <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-1">
          <div className="flex items-center justify-between text-subtext">
            <span className="text-xs font-bold uppercase tracking-wider">Direction Clicks</span>
            <Navigation className="w-4 h-4 text-sage-600" />
          </div>
          <p className="font-serif text-3xl font-bold text-espresso">{dashboardData?.total_direction_clicks || 0}</p>
          <p className="text-[10px] text-subtext">Navigations to venue</p>
        </div>

        <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-1">
          <div className="flex items-center justify-between text-subtext">
            <span className="text-xs font-bold uppercase tracking-wider">Contact Clicks</span>
            <Phone className="w-4 h-4 text-amber-600" />
          </div>
          <p className="font-serif text-3xl font-bold text-espresso">{dashboardData?.total_contact_clicks || 0}</p>
          <p className="text-[10px] text-subtext">Phone calls & inquiries</p>
        </div>

        <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-1">
          <div className="flex items-center justify-between text-subtext">
            <span className="text-xs font-bold uppercase tracking-wider">Average Rating</span>
            <Star className="w-4 h-4 text-caramel fill-caramel" />
          </div>
          <p className="font-serif text-3xl font-bold text-espresso">
            {dashboardData?.average_rating ? Number(dashboardData.average_rating).toFixed(1) : '5.0'}
          </p>
          <p className="text-[10px] text-subtext">{dashboardData?.total_reviews || 0} customer reviews</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-latte/60 pb-1 overflow-x-auto">
        {[
          { id: 'analytics', label: 'Listing Profile & Hours' },
          { id: 'menu', label: `Digital Menu (${menuItems.length})` },
          { id: 'photos', label: `Photos & Gallery (${cafePhotos.length})` },
          { id: 'reviews', label: `Reviews (${dashboardData?.recent_reviews?.length || 0})` },
          { id: 'promotions', label: 'Promotions & Deals' },
          { id: 'devices', label: `Authorized Devices (${devices.filter(d => d.is_active).length})` },
          { id: 'claims', label: `My Submissions (${claims.length})` },
          { id: 'subscription', label: 'My Subscription' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-bold whitespace-nowrap transition-colors ${
              activeTab === tab.id
                ? 'bg-espresso text-cream shadow-warm'
                : 'text-subtext hover:text-espresso hover:bg-cream-100'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Profile & Hours */}
      {activeTab === 'analytics' && (
        selectedCafe ? (
          <div className="bg-white rounded-3xl p-6 sm:p-8 border border-latte shadow-warm space-y-6">
            <div className="flex items-center justify-between flex-wrap gap-4">
              <div>
                <h2 className="font-serif text-xl font-bold text-espresso">{selectedCafe.name}</h2>
                <p className="text-xs text-subtext">{selectedCafe.address}, {selectedCafe.location?.city}</p>
              </div>
              <Link
                to={`/cafes/${selectedCafe.slug}`}
                className="px-4 py-2 rounded-full text-xs font-bold bg-cream-100 text-espresso hover:bg-latte-200 border border-latte"
              >
                Preview Public Page →
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs pt-4 border-t border-latte/40">
              <div>
                <span className="font-bold text-subtext uppercase">Price Tier</span>
                <p className="font-semibold text-espresso capitalize mt-0.5">{selectedCafe.price_range}</p>
              </div>
              <div>
                <span className="font-bold text-subtext uppercase">Verification Status</span>
                <p className="font-semibold text-sage-600 capitalize mt-0.5">
                  {selectedCafe.verification_status || 'Verified Merchant'}
                </p>
              </div>
              <div>
                <span className="font-bold text-subtext uppercase">Contact Phone</span>
                <p className="font-semibold text-espresso mt-0.5">{selectedCafe.phone || 'Not set'}</p>
              </div>
              <div>
                <span className="font-bold text-subtext uppercase">Operating Coordinates</span>
                <p className="font-semibold text-espresso mt-0.5">{selectedCafe.latitude}, {selectedCafe.longitude}</p>
              </div>
            </div>
            <LocationPickerMap
              title={`Update Map Coordinates — ${selectedCafe.name}`}
              initialLat={selectedCafe.latitude}
              initialLng={selectedCafe.longitude}
              onSave={async (lat, lng) => {
                const updated = await api.updateCafe(selectedCafe.id, { latitude: lat, longitude: lng });
                setSelectedCafe({ ...selectedCafe, latitude: updated.latitude, longitude: updated.longitude });
              }}
            />
          </div>
        ) : (
          <div className="p-8 bg-white rounded-3xl border border-latte text-center space-y-3">
            <Coffee className="w-10 h-10 text-caramel mx-auto" />
            <h3 className="font-serif text-lg font-bold text-espresso">No Cafe Assigned Yet</h3>
            <p className="text-xs text-subtext max-w-sm mx-auto">
              You haven't claimed or registered a cafe listing yet. Claim your cafe or submit a new listing to start managing your digital presence.
            </p>
            <Link
              to="/business/claim"
              className="inline-block mt-2 px-5 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm"
            >
              Claim or Register a Cafe
            </Link>
          </div>
        )
      )}

      {/* Tab 2: Menu Editor */}
      {activeTab === 'menu' && (
        <div className="space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="font-serif text-xl font-bold text-espresso">Manage Menu Items</h3>
              <p className="text-xs text-subtext">Prices are presented in Nepali Rupees (NPR) to customers</p>
            </div>
            {selectedCafe && (
              <button
                type="button"
                onClick={() => setShowAddItem(true)}
                className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm flex items-center gap-1.5"
              >
                <Plus className="w-4 h-4" />
                <span>Add New Item</span>
              </button>
            )}
          </div>

          {showAddItem && (
            <form onSubmit={handleCreateMenuItem} className="bg-cream-100/80 p-5 rounded-3xl border border-latte space-y-4">
              <h4 className="font-serif text-sm font-bold text-espresso">New Menu Item</h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold uppercase text-espresso mb-1">Item Name</label>
                  <input required type="text" value={newItemName} onChange={(e) => setNewItemName(e.target.value)} placeholder="e.g. Spanish Iced Latte" className="w-full text-xs p-2.5 rounded-xl border border-latte bg-white text-espresso" />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-espresso mb-1">Price (NPR)</label>
                  <input required type="number" step="10" value={newItemPrice} onChange={(e) => setNewItemPrice(e.target.value)} placeholder="e.g. 220" className="w-full text-xs p-2.5 rounded-xl border border-latte bg-white text-espresso" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase text-espresso mb-1">Description</label>
                <input type="text" value={newItemDesc} onChange={(e) => setNewItemDesc(e.target.value)} placeholder="e.g. Double shot espresso with sweetened milk over ice" className="w-full text-xs p-2.5 rounded-xl border border-latte bg-white text-espresso" />
              </div>
              <ImageUploadField
                label="Food / Drink Photo (Optional)"
                imageType="food"
                cafeId={selectedCafe?.id}
                value={newItemImageUrl}
                onChange={(url, pubId) => {
                  setNewItemImageUrl(url);
                  setNewItemImagePublicId(pubId || '');
                }}
                helperText="Upload a dish or beverage photo (JPG, PNG, WEBP up to 5 MB)."
              />
              <div className="flex justify-end gap-2 pt-1">
                <button type="button" onClick={() => setShowAddItem(false)} className="px-4 py-1.5 text-xs text-subtext">Cancel</button>
                <button type="submit" disabled={isSubmittingItem} className="px-5 py-1.5 rounded-full text-xs font-bold bg-caramel text-white">Save Item</button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {menuItems.map((item) => (
              <div key={item.id} className="bg-white rounded-2xl p-4 border border-latte shadow-warm flex justify-between items-center gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  {item.image_url && (
                    <img
                      src={getOptimizedImageUrl(item.image_url, { width: 140, height: 140, crop: 'fill' })}
                      alt={item.name}
                      loading="lazy"
                      className="w-12 h-12 rounded-xl object-cover border border-latte flex-shrink-0"
                    />
                  )}
                  <div className="min-w-0">
                    <h4 className="font-serif text-sm font-bold text-espresso truncate">{item.name}</h4>
                    <p className="text-xs text-subtext line-clamp-1">{item.description}</p>
                    <span className="text-xs font-bold text-caramel mt-1 inline-block">NPR {item.price}</span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleDeleteMenuItem(item.id)}
                  className="p-2 text-subtext hover:text-rose-600 rounded-lg hover:bg-rose-50 flex-shrink-0"
                  title="Delete item"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab: Photos & Gallery */}
      {activeTab === 'photos' && (
        <div className="space-y-6">
          <div>
            <h3 className="font-serif text-xl font-bold text-espresso">Cafe Photos & Gallery</h3>
            <p className="text-xs text-subtext">Upload cover, interior, exterior, menu, or food photos hosted on Cloudinary.</p>
          </div>

          {selectedCafe && (
            <form onSubmit={handleAddCafePhoto} className="bg-white rounded-3xl p-5 sm:p-6 border border-latte shadow-warm space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold uppercase text-espresso mb-1">Photo Category</label>
                  <select
                    value={photoType}
                    onChange={(e) => setPhotoType(e.target.value as any)}
                    className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50/50 text-espresso"
                  >
                    <option value="gallery">General Gallery</option>
                    <option value="cover">Cover Image</option>
                    <option value="interior">Interior</option>
                    <option value="exterior">Exterior</option>
                    <option value="menu">Menu Page</option>
                    <option value="food">Food & Drinks</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-espresso mb-1">Caption (Optional)</label>
                  <input
                    type="text"
                    value={photoCaption}
                    onChange={(e) => setPhotoCaption(e.target.value)}
                    placeholder="e.g. Cozy window seating corner"
                    className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50/50 text-espresso"
                  />
                </div>
              </div>

              <ImageUploadField
                label="Upload Photo"
                imageType={
                  photoType === 'cover' ? 'cafe_cover' :
                  photoType === 'interior' ? 'cafe_interior' :
                  photoType === 'exterior' ? 'cafe_exterior' :
                  photoType === 'menu' ? 'menu' :
                  photoType === 'food' ? 'food' : 'cafe_gallery'
                }
                cafeId={selectedCafe.id}
                value={photoUrl}
                onChange={(url, pubId) => {
                  setPhotoUrl(url);
                  setPhotoPublicId(pubId || '');
                }}
              />

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <label className="inline-flex items-center gap-2 text-xs font-semibold text-espresso cursor-pointer">
                  <input
                    type="checkbox"
                    checked={photoIsCover}
                    onChange={(e) => setPhotoIsCover(e.target.checked)}
                    className="rounded border-latte text-caramel accent-caramel"
                  />
                  <span>Also set as main Cafe Cover Image</span>
                </label>

                <button
                  type="submit"
                  disabled={!photoUrl || isSavingPhoto}
                  className="px-5 py-2.5 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 disabled:opacity-50 shadow-warm"
                >
                  {isSavingPhoto ? 'Saving...' : 'Add Photo to Cafe'}
                </button>
              </div>
            </form>
          )}

          {cafePhotos.length === 0 ? (
            <div className="p-8 bg-white rounded-2xl border border-latte text-center text-xs text-subtext">
              No gallery photos uploaded yet.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
              {cafePhotos.map((photo) => (
                <div key={photo.id} className="bg-white rounded-2xl overflow-hidden border border-latte shadow-warm flex flex-col">
                  <div className="relative h-44 bg-cream-100">
                    <img
                      src={getOptimizedImageUrl(photo.image_url, { width: 500, crop: 'fill' })}
                      alt={photo.caption || 'Cafe photo'}
                      loading="lazy"
                      className="w-full h-full object-cover"
                    />
                    <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-espresso/80 text-cream">
                      {photo.image_type || 'gallery'}
                    </span>
                    {photo.is_cover && (
                      <span className="absolute top-2 right-2 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-caramel text-white">
                        Cover
                      </span>
                    )}
                  </div>
                  <div className="p-3 flex items-center justify-between gap-2 text-xs">
                    <span className="text-subtext truncate">{photo.caption || 'No caption'}</span>
                    <button
                      type="button"
                      onClick={() => handleDeleteCafePhoto(photo.id)}
                      className="p-1.5 text-subtext hover:text-rose-600 rounded-lg hover:bg-rose-50 flex-shrink-0"
                      title="Delete photo"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Reviews Stream */}
      {activeTab === 'reviews' && (
        <div className="space-y-4">
          <h3 className="font-serif text-xl font-bold text-espresso">Customer Reviews & Feedback</h3>
          {dashboardData?.recent_reviews?.length > 0 ? (
            <div className="space-y-3">
              {dashboardData.recent_reviews.map((rev: Review) => (
                <div key={rev.id} className="bg-white rounded-2xl p-5 border border-latte shadow-warm space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-espresso">{rev.user.username}</span>
                    <StarRating rating={rev.rating} size="sm" showScore={false} />
                  </div>
                  <p className="text-xs text-subtext italic">"{rev.review_text}"</p>
                  {rev.business_response && (
                    <div className="p-2.5 rounded-xl bg-cream-100 text-xs italic text-espresso">
                      Your Reply: "{rev.business_response.response_text}"
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="p-8 bg-white rounded-2xl border border-latte text-center text-xs text-subtext">
              No customer reviews submitted yet.
            </div>
          )}
        </div>
      )}

      {/* Tab 4: Promotions */}
      {activeTab === 'promotions' && (
        <div className="space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="font-serif text-xl font-bold text-espresso">Special Offers & Promotions</h3>
              <p className="text-xs text-subtext">Promotions are transparently badged to maintain platform honesty</p>
            </div>
            <Link
              to="/business/promotions"
              className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm"
            >
              Create Campaign
            </Link>
          </div>
          <p className="text-xs text-subtext">Manage live campaigns or configure sponsored slots from the promotions page.</p>
        </div>
      )}

      {/* Tab 5: Authorized Devices */}
      {activeTab === 'devices' && (
        <div className="bg-white rounded-3xl p-6 sm:p-8 border border-latte shadow-warm space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-serif text-xl font-bold text-espresso">Authorized Devices</h3>
              <p className="text-xs text-subtext">CafeKhoj operator security allows strictly <strong>1 active device session</strong> at a time.</p>
            </div>
            <div className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 flex items-center gap-1.5">
              <Shield className="w-3.5 h-3.5" />
              <span>1-Device Policy Active</span>
            </div>
          </div>

          <div className="divide-y divide-latte/50">
            {devices.map((dev) => (
              <div key={dev.id} className="py-4 flex items-center justify-between gap-4">
                <div className="space-y-1 text-xs">
                  <div className="flex items-center gap-2">
                    <Smartphone className="w-4 h-4 text-caramel" />
                    <strong className="text-espresso font-serif text-sm">{dev.device_name}</strong>
                    {dev.is_current_device && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-caramel text-white">Current Browser</span>
                    )}
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${dev.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-gray-100 text-gray-600'}`}>
                      {dev.is_active ? 'Active' : 'Deauthorized'}
                    </span>
                  </div>
                  <p className="text-subtext">IP: <code className="font-mono">{dev.ip_address || 'unknown'}</code> &bull; Last Active: {new Date(dev.last_active_at).toLocaleString()}</p>
                </div>

                {dev.is_active && (
                  <button
                    type="button"
                    onClick={() => handleDeauthorizeDevice(dev.id)}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold text-rose-700 bg-rose-50 hover:bg-rose-100 border border-rose-200"
                  >
                    Deauthorize
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab: My Subscription */}
      {activeTab === 'subscription' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div>
              <h3 className="font-serif text-xl font-bold text-espresso">My Subscription</h3>
              <p className="text-xs text-subtext">Manage your cafe's subscription plan and privileges.</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={loadSubStatus}
                disabled={subLoading}
                className="p-2 rounded-xl border border-latte text-subtext hover:text-espresso hover:bg-cream-100"
                title="Refresh"
              >
                <RefreshCw className={`w-4 h-4 ${subLoading ? 'animate-spin' : ''}`} />
              </button>
              <Link
                to="/business/billing"
                className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm flex items-center gap-1.5"
              >
                <Crown className="w-3.5 h-3.5" />
                <span>Upgrade Plan</span>
              </Link>
            </div>
          </div>

          {!selectedCafe ? (
            <div className="p-8 bg-white rounded-3xl border border-latte text-center text-xs text-subtext">
              Select a cafe to view subscription details.
            </div>
          ) : subLoading ? (
            <div className="flex justify-center py-12"><Loader2 className="w-6 h-6 animate-spin text-caramel" /></div>
          ) : (
            <>
              {/* Cafe ID + Current Plan Card */}
              <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Hash className="w-4 h-4 text-caramel" />
                      <span className="font-mono text-sm font-bold text-espresso">
                        {subStatus?.cafe_code || selectedCafe.cafe_code || 'Generating...'}
                      </span>
                      <span className="text-[10px] text-subtext uppercase font-bold">Unique Cafe ID</span>
                    </div>
                    <p className="text-xs text-subtext">{selectedCafe.name}</p>
                  </div>
                  <div className={`px-3 py-1.5 rounded-full text-xs font-bold uppercase ${
                    subStatus?.entitlements?.is_active
                      ? 'bg-emerald-100 text-emerald-800'
                      : subStatus?.entitlements?.status === 'expired'
                      ? 'bg-rose-100 text-rose-800'
                      : 'bg-amber-100 text-amber-800'
                  }`}>
                    {subStatus?.entitlements?.plan_name || 'Free Explorer'}
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-3 border-t border-latte/40">
                  <div className="text-xs">
                    <span className="font-bold text-subtext uppercase block">Status</span>
                    <span className="font-semibold text-espresso capitalize mt-0.5 block">
                      {subStatus?.entitlements?.status || 'Free'}
                    </span>
                  </div>
                  <div className="text-xs">
                    <span className="font-bold text-subtext uppercase block">Started</span>
                    <span className="font-semibold text-espresso mt-0.5 block">
                      {subStatus?.entitlements?.started_at
                        ? new Date(subStatus.entitlements.started_at).toLocaleDateString()
                        : '—'}
                    </span>
                  </div>
                  <div className="text-xs">
                    <span className="font-bold text-subtext uppercase block">Expires</span>
                    <span className="font-semibold text-espresso mt-0.5 block">
                      {subStatus?.entitlements?.ends_at
                        ? new Date(subStatus.entitlements.ends_at).toLocaleDateString()
                        : 'Never (Always Free)'}
                    </span>
                  </div>
                  <div className="text-xs">
                    <span className="font-bold text-subtext uppercase block">Days Left</span>
                    <span className={`font-bold mt-0.5 block ${
                      (subStatus?.entitlements?.remaining_days ?? 999) <= 3
                        ? 'text-rose-600'
                        : (subStatus?.entitlements?.remaining_days ?? 999) <= 7
                        ? 'text-amber-600'
                        : 'text-espresso'
                    }`}>
                      {subStatus?.entitlements?.ends_at
                        ? `${subStatus.entitlements.remaining_days ?? 0} days`
                        : '∞'}
                    </span>
                  </div>
                </div>

                {subStatus?.entitlements?.cancel_at_period_end && (
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-600" />
                    <span>Cancellation scheduled. Privileges remain active until expiry.</span>
                  </div>
                )}
              </div>

              {/* Active Privileges */}
              {subStatus?.entitlements?.privileges && (
                <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
                  <h4 className="font-serif text-base font-bold text-espresso">Active Privileges</h4>
                  <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                    {Object.entries(subStatus.entitlements.privileges as Record<string, boolean | number>).map(([key, val]) => (
                      <div key={key} className={`flex items-center gap-2 p-2.5 rounded-xl border text-xs ${
                        val === true || (typeof val === 'number' && val > 3)
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                          : 'border-latte bg-cream-50 text-subtext'
                      }`}>
                        {val === true ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                        ) : val === false ? (
                          <XCircle className="w-3.5 h-3.5 text-subtext flex-shrink-0" />
                        ) : (
                          <span className="w-3.5 h-3.5 flex-shrink-0 text-center font-bold text-caramel">{val}</span>
                        )}
                        <span className="capitalize">{key.replace(/_/g, ' ')}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Pending Request */}
              {subStatus?.pending_request && (
                <div className="bg-white rounded-3xl p-5 border border-amber-200 shadow-warm space-y-2">
                  <div className="flex items-center gap-2">
                    <Clock className="w-4 h-4 text-amber-600" />
                    <span className="text-sm font-bold text-espresso">Pending Request</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 uppercase">
                      {subStatus.pending_request.status}
                    </span>
                  </div>
                  <div className="text-xs text-subtext space-y-0.5">
                    <p>Plan: <strong className="text-espresso">{subStatus.pending_request.plan_name}</strong></p>
                    <p>Type: <strong className="text-espresso capitalize">{subStatus.pending_request.request_type}</strong></p>
                    <p>Ref: <code className="font-mono text-[11px]">{subStatus.pending_request.request_reference}</code></p>
                    <p>Submitted: {new Date(subStatus.pending_request.created_at).toLocaleDateString()}</p>
                  </div>
                </div>
              )}

              {/* Cancellation Form */}
              {subStatus?.active_subscription && subStatus.active_subscription.plan?.code !== 'free' && !subStatus.active_subscription.cancel_at_period_end && (
                <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
                  <h4 className="font-serif text-base font-bold text-espresso">Schedule Cancellation</h4>
                  <p className="text-xs text-subtext">Your privileges remain active until the end of the current billing period.</p>
                  <form onSubmit={handleCancelSubscription} className="flex gap-2">
                    <input
                      type="text"
                      value={cancelReason}
                      onChange={(e) => setCancelReason(e.target.value)}
                      placeholder="Reason (optional)"
                      className="flex-1 text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                    />
                    <button
                      type="submit"
                      disabled={isCancelling}
                      className="px-4 py-2 rounded-full text-xs font-bold bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 flex items-center gap-1.5"
                    >
                      {isCancelling && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                      <span>Cancel at Period End</span>
                    </button>
                  </form>
                </div>
              )}

              {/* Subscription History */}
              {subStatus?.subscription_history?.length > 0 && (
                <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
                  <h4 className="font-serif text-base font-bold text-espresso">Subscription History</h4>
                  <div className="divide-y divide-latte/50">
                    {subStatus.subscription_history.slice(0, 10).map((h: any) => (
                      <div key={h.id} className="py-2.5 flex items-center justify-between text-xs">
                        <div className="space-y-0.5">
                          <span className="font-bold text-espresso capitalize">{h.action.replace(/_/g, ' ')}</span>
                          {(h.from_plan_code || h.to_plan_code) && (
                            <p className="text-subtext">
                              {h.from_plan_code && <span>{h.from_plan_code}</span>}
                              {h.from_plan_code && h.to_plan_code && <span> → </span>}
                              {h.to_plan_code && <span className="font-semibold text-caramel">{h.to_plan_code}</span>}
                            </p>
                          )}
                        </div>
                        <span className="text-subtext">{new Date(h.created_at).toLocaleDateString()}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Tab 6: My Submissions & Claims */}
      {activeTab === 'claims' && (
        <div className="bg-white rounded-3xl p-6 sm:p-8 border border-latte shadow-warm space-y-6">
          <div>
            <h3 className="font-serif text-xl font-bold text-espresso">My Ownership Claims & Submissions</h3>
            <p className="text-xs text-subtext">Track the approval and verification progress of your submitted cafes.</p>
          </div>

          {claims.length === 0 ? (
            <div className="text-center py-8 text-xs text-subtext">
              No claims submitted yet. Use the <Link to="/business/claim" className="text-caramel font-bold hover:underline">Claim Cafe</Link> page to request access.
            </div>
          ) : (
            <div className="divide-y divide-latte/50">
              {claims.map((claim) => (
                <div key={claim.id} className="py-4 flex items-center justify-between gap-4 text-xs">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <strong className="text-espresso font-serif text-sm">{claim.cafe_name}</strong>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        claim.status === 'approved' ? 'bg-emerald-100 text-emerald-800' :
                        claim.status === 'rejected' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'
                      }`}>
                        {claim.status}
                      </span>
                    </div>
                    <p className="text-subtext">Role: {claim.business_role} &bull; Submitted: {new Date(claim.created_at).toLocaleDateString()}</p>
                    {claim.admin_notes && (
                      <p className="text-espresso font-mono text-[11px] bg-cream-50 p-2 rounded-lg border border-latte">
                        Admin Note: {claim.admin_notes}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
