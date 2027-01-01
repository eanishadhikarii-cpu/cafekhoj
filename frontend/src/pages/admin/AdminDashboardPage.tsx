import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ShieldCheck, Upload, FileText, CheckCircle2, XCircle, AlertCircle,
  Eye, Users, Coffee, MessageSquare, Flag, Loader2, ArrowRight,
  Smartphone, Bell, Check, MapPin, Star, UserPlus, RefreshCw,
  Crown, Hash, Calendar, TrendingUp, CreditCard, Clock, Search,
  ChevronDown, ChevronUp, Settings
} from 'lucide-react';
import { api } from '../../services/api';
import { NotificationBell } from '../../components/common/NotificationBell';
import { LocationPickerMap } from '../../components/map/LocationPickerMap';
import { useAuth } from '../../context/AuthContext';
import {
  BusinessClaim, DeviceAuthorizationRequest, AdminNotification,
  PlatformAdministrator, Cafe
} from '../../types';

export const AdminDashboardPage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const navigate = useNavigate();

  const [stats, setStats] = useState<any>(null);
  const [claims, setClaims] = useState<BusinessClaim[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [deviceRequests, setDeviceRequests] = useState<DeviceAuthorizationRequest[]>([]);
  const [notifications, setNotifications] = useState<AdminNotification[]>([]);
  const [platformAdmins, setPlatformAdmins] = useState<PlatformAdministrator[]>([]);
  const [cafes, setCafes] = useState<Cafe[]>([]);
  const [editingLocationCafe, setEditingLocationCafe] = useState<Cafe | null>(null);
  const [securityData, setSecurityData] = useState<{ summary_24h?: any; events?: any[] } | null>(null);
  const [securityLoading, setSecurityLoading] = useState(false);
  const [dirOverview, setDirOverview] = useState<any>(null);
  const [dirBusinesses, setDirBusinesses] = useState<Cafe[]>([]);
  const [dirLoading, setDirLoading] = useState(false);
  const [dirQ, setDirQ] = useState('');
  const [dirCity, setDirCity] = useState('');
  const [dirStatus, setDirStatus] = useState('');
  const [dirHistory, setDirHistory] = useState<{ cafeName: string; items: any[] } | null>(null);
  const [showAddDirForm, setShowAddDirForm] = useState(false);
  const [newDirBiz, setNewDirBiz] = useState({ name: '', address: '', city: 'Birtamode', business_type: 'cafe', phone: '', description: '' });
  const [activeTab, setActiveTab] = useState<'overview' | 'directory' | 'cafes' | 'devices' | 'claims' | 'notifications' | 'administrators' | 'reports' | 'import' | 'subscriptions' | 'security'>('overview');

  const loadDirectoryData = async (qVal = dirQ, cityVal = dirCity, statusVal = dirStatus) => {
    setDirLoading(true);
    try {
      const [ov, listRes] = await Promise.all([
        api.getAdminDirectoryOverview().catch(() => null),
        api.getAdminDirectoryBusinesses({ q: qVal, city: cityVal, listing_status: statusVal }).catch(() => ({ results: [] })),
      ]);
      setDirOverview(ov);
      setDirBusinesses(Array.isArray(listRes) ? listRes : (listRes?.results || []));
    } finally {
      setDirLoading(false);
    }
  };

  // Subscription management state
  const [subOverview, setSubOverview] = useState<any>(null);
  const [subRequests, setSubRequests] = useState<any[]>([]);
  const [subHistory, setSubHistory] = useState<any[]>([]);
  const [subPlans, setSubPlans] = useState<any[]>([]);
  const [subLoading, setSubLoading] = useState(false);
  const [subSearchQ, setSubSearchQ] = useState('');
  const [subPlanFilter, setSubPlanFilter] = useState('');
  const [subStatusFilter, setSubStatusFilter] = useState('');
  const [subPage, setSubPage] = useState(1);
  const [subReqFilter, setSubReqFilter] = useState('');
  // Assign subscription form
  const [assignCafeCode, setAssignCafeCode] = useState('');
  const [assignPlanId, setAssignPlanId] = useState('');
  const [assignDays, setAssignDays] = useState('30');
  const [assignPrivileges, setAssignPrivileges] = useState<Record<string, boolean | number>>({});
  const [assignPayRef, setAssignPayRef] = useState('');
  const [assignNotes, setAssignNotes] = useState('');
  const [isAssigning, setIsAssigning] = useState(false);
  const [assignResult, setAssignResult] = useState<any>(null);
  const [assignError, setAssignError] = useState<string | null>(null);
  // Action on existing subscription
  const [actionSubId, setActionSubId] = useState('');
  const [actionType, setActionType] = useState('suspend');
  const [actionReason, setActionReason] = useState('');
  const [isActioning, setIsActioning] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Delegate Admin Form State
  const [delegateEmail, setDelegateEmail] = useState('');
  const [delegateName, setDelegateName] = useState('');
  const [delegateNotes, setDelegateNotes] = useState('');
  const [isDelegating, setIsDelegating] = useState(false);
  const [delegateError, setDelegateError] = useState<string | null>(null);
  const [delegateSuccess, setDelegateSuccess] = useState<string | null>(null);

  // CSV Import State
  const [csvText, setCsvText] = useState(
    'name,address,city,district,latitude,longitude,price_range,phone,tagline,description\n' +
    'Sunset Coffee Bar,Mukti Chowk,Birtamode,Jhapa,26.6340,87.9860,moderate,+977-23-549999,Sunset views,Cozy sunset hangout\n'
  );
  const [dryRun, setDryRun] = useState(true);
  const [importResult, setImportResult] = useState<any>(null);
  const [isImporting, setIsImporting] = useState(false);

  useEffect(() => {
    if (!user || !isAdmin) {
      navigate('/login?redirect=/admin');
      return;
    }

    const loadAdminData = async () => {
      try {
        setIsLoading(true);
        const [dashStats, claimsRes, reportsRes, devRes, notifRes, adminRes, cafesRes] = await Promise.all([
          api.getAdminDashboard().catch(() => null),
          api.getUserClaims().catch(() => []),
          api.getAdminReports().catch(() => []),
          api.getAdminDeviceRequests().catch(() => []),
          api.getAdminNotifications().catch(() => []),
          api.getPlatformAdministrators().catch(() => []),
          api.getAdminCafes().catch(() => []),
        ]);
        const toArray = (res: any) => (Array.isArray(res) ? res : res?.results || []);
        setStats(dashStats);
        setClaims(toArray(claimsRes));
        setReports(toArray(reportsRes));
        setDeviceRequests(toArray(devRes));
        setNotifications(toArray(notifRes));
        setPlatformAdmins(toArray(adminRes));
        setCafes(toArray(cafesRes));
      } catch (err) {
        console.error('Admin loading error:', err);
      } finally {
        setIsLoading(false);
      }
    };

    loadAdminData();
  }, [user, isAdmin]);

  const loadSubData = async (q = subSearchQ, plan = subPlanFilter, st = subStatusFilter, page = subPage) => {
    setSubLoading(true);
    try {
      const [overview, requests, history, plans] = await Promise.all([
        api.getAdminSubscriptionOverview({ q, plan, status: st, page }).catch(() => null),
        api.getAdminSubscriptionRequests({ status: subReqFilter || undefined }).catch(() => []),
        api.getAdminSubscriptionHistory(q || undefined).catch(() => []),
        api.getAdminSubscriptionPlans().catch(() => []),
      ]);
      setSubOverview(overview);
      const requestData: any = requests;
      const historyData: any = history;
      setSubRequests(Array.isArray(requestData) ? requestData : requestData?.results || []);
      setSubHistory(Array.isArray(historyData) ? historyData : historyData?.results || []);
      setSubPlans(Array.isArray(plans) ? plans : []);
    } finally {
      setSubLoading(false);
    }
  };

  const handleAssignSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    setAssignError(null);
    setAssignResult(null);
    if (!assignCafeCode.trim() || !assignPlanId) {
      setAssignError('Cafe Code and Plan are required.');
      return;
    }
    try {
      setIsAssigning(true);
      const res = await api.assignAdminSubscription({
        cafe_code: assignCafeCode.trim().toUpperCase(),
        plan_id: Number(assignPlanId),
        duration_days: Number(assignDays) || 30,
        privilege_overrides: assignPrivileges,
        payment_reference: assignPayRef.trim(),
        notes: assignNotes.trim(),
      });
      setAssignResult(res);
      await loadSubData();
    } catch (err: any) {
      setAssignError(err.message || 'Assignment failed.');
    } finally {
      setIsAssigning(false);
    }
  };

  const handleCreateSubscriptionPlan = async () => {
    const name = window.prompt('Plan name (for example, Featured Showcase):');
    if (!name?.trim()) return;
    const code = window.prompt('Unique plan code (lowercase, for example, featured):');
    if (!code?.trim()) return;
    const price = Number(window.prompt('Monthly/period price in NPR:', '0'));
    const duration = Number(window.prompt('Duration in days:', '30'));
    if (!Number.isFinite(price) || price < 0 || !Number.isInteger(duration) || duration < 0) {
      alert('Enter a valid non-negative price and whole number duration.');
      return;
    }
    try {
      await api.createAdminSubscriptionPlan({
        name: name.trim(), code: code.trim().toLowerCase(), price, currency: 'NPR',
        billing_period: 'custom', duration_days: duration, description: '',
        features: [], default_privileges: {}, is_active: true,
        display_order: subPlans.length + 1,
      });
      await loadSubData();
    } catch (err: any) {
      alert(err.message || 'Could not create the plan.');
    }
  };

  const handleEditSubscriptionPlan = async (plan: any) => {
    const name = window.prompt('Plan name:', plan.name);
    if (name === null) return;
    const description = window.prompt('Plan description:', plan.description || '');
    if (description === null) return;
    const priceText = window.prompt(`Price in NPR for ${plan.name}:`, String(plan.price));
    if (priceText === null) return;
    const durationText = window.prompt(`Duration in days for ${plan.name}:`, String(plan.duration_days));
    if (durationText === null) return;
    const orderText = window.prompt(`Display order for ${plan.name}:`, String(plan.display_order));
    if (orderText === null) return;
    const price = Number(priceText);
    const duration = Number(durationText);
    const order = Number(orderText);
    const featuresText = window.prompt('Display features (JSON list of strings):', JSON.stringify(plan.features || [], null, 2));
    if (featuresText === null) return;
    const privilegesText = window.prompt('Plan privileges (JSON object):', JSON.stringify(plan.effective_privileges || plan.default_privileges || {}, null, 2));
    if (!Number.isFinite(price) || price < 0 || !Number.isInteger(duration) || duration < 0 || !Number.isInteger(order) || privilegesText === null) return;
    try {
      const features = JSON.parse(featuresText);
      if (!Array.isArray(features) || features.some((feature) => typeof feature !== 'string')) throw new Error('Features must be a JSON list of strings.');
      const privileges = JSON.parse(privilegesText);
      if (!privileges || typeof privileges !== 'object' || Array.isArray(privileges)) throw new Error('Privileges must be a JSON object.');
      await api.updateAdminSubscriptionPlan(plan.id, { name: name.trim(), description, price, duration_days: duration, display_order: order, features, default_privileges: privileges });
      await loadSubData();
    } catch (err: any) {
      alert(err.message || 'Could not update the plan.');
    }
  };

  const handleToggleSubscriptionPlan = async (plan: any) => {
    try {
      await api.updateAdminSubscriptionPlan(plan.id, { is_active: !plan.is_active });
      await loadSubData();
    } catch (err: any) {
      alert(err.message || 'Could not change plan availability.');
    }
  };

  const handleSubscriptionAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actionSubId) return;
    try {
      setIsActioning(true);
      await api.performAdminSubscriptionAction(Number(actionSubId), {
        action: actionType as any,
        reason: actionReason.trim(),
      });
      alert(`Action '${actionType}' applied to subscription #${actionSubId}.`);
      setActionSubId('');
      setActionReason('');
      await loadSubData();
    } catch (err: any) {
      alert(err.message || 'Action failed.');
    } finally {
      setIsActioning(false);
    }
  };

  const handleReviewSubRequest = async (id: number, decision: 'approve' | 'reject') => {
    const notes = window.prompt(`Notes for ${decision}:`, '') ?? null;
    if (notes === null) return;
    const rejection_reason = decision === 'reject' ? (window.prompt('Rejection reason:') || '') : '';
    try {
      await api.reviewAdminSubscriptionRequest(id, { decision, admin_notes: notes, rejection_reason });
      await loadSubData();
      alert(`Request ${decision}d.`);
    } catch (err: any) {
      alert(err.message || 'Action failed.');
    }
  };

  const handleClaimDecision = async (claimId: number, decision: 'approve' | 'reject') => {
    const adminNotes = window.prompt(`Enter notes for ${decision} action:`, 'Verified against PAN/business registration');
    if (adminNotes === null) return;
    try {
      await api.reviewAdminClaim(claimId, decision, adminNotes, decision === 'reject' ? adminNotes : '');
      setClaims((prev) => prev.filter((c) => c.id !== claimId));
      alert(`Claim successfully ${decision}d.`);
    } catch (err: any) {
      alert(err.message || 'Action failed.');
    }
  };

  const handleDeviceDecision = async (requestId: number, decision: 'approve' | 'reject') => {
    const adminNotes = window.prompt(`Enter verification notes for ${decision}:`, 'Verified operator identity via phone call');
    if (adminNotes === null) return;
    try {
      await api.reviewAdminDeviceRequest(requestId, decision, adminNotes);
      setDeviceRequests((prev) => prev.filter((r) => r.id !== requestId));
      alert(`Device authorization ${decision}d successfully.`);
    } catch (err: any) {
      alert(err.message || 'Action failed.');
    }
  };

  const handleCafeModeration = async (cafeId: number, action: string) => {
    try {
      await api.reviewAdminCafe(cafeId, action);
      alert(`Cafe status updated.`);
      const updated = await api.getAdminCafes();
      setCafes(updated.results || updated);
    } catch (err: any) {
      alert(err.message || 'Action failed.');
    }
  };

  const handleGoogleSync = async (cafe: Cafe) => {
    const placeId = window.prompt(`Enter Google Place ID for ${cafe.name} (leave empty to keep existing):`, cafe.google_place_id || '');
    if (placeId === null) return;
    try {
      const res = await api.syncAdminCafeGoogle(cafe.id, placeId.trim() || undefined);
      alert(res.success ? 'Google Places synchronized successfully!' : 'Google Places synchronization recorded status: ' + res.google_sync_status);
      const updated = await api.getAdminCafes();
      setCafes(updated.results || updated);
    } catch (err: any) {
      alert(err.message || 'Failed to sync Google Places.');
    }
  };

  const handleMarkNotificationRead = async (id: number) => {
    try {
      await api.markAdminNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch (err) {
      console.error(err);
    }
  };

  const handleDelegateAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (platformAdmins.length >= 2) {
      setDelegateError('Maximum limit of 2 platform administrators reached.');
      return;
    }
    try {
      setIsDelegating(true);
      setDelegateError(null);
      setDelegateSuccess(null);
      await api.delegatePlatformAdministrator({
        email: delegateEmail.trim().toLowerCase(),
        full_name: delegateName.trim(),
        notes: delegateNotes.trim(),
      });
      setDelegateSuccess(`Administrator successfully delegated. Count is now 2/2.`);
      setDelegateEmail('');
      setDelegateName('');
      setDelegateNotes('');
      const updated = await api.getPlatformAdministrators();
      setPlatformAdmins(Array.isArray(updated) ? updated : (updated as any)?.results || []);
    } catch (err: any) {
      setDelegateError(err.message || 'Delegation failed.');
    } finally {
      setIsDelegating(false);
    }
  };

  const handleRunCSVImport = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setIsImporting(true);
      setImportResult(null);
      const res = await api.importCafesCSVText(csvText, dryRun);
      setImportResult(res);
      if (!dryRun) {
        const freshStats = await api.getAdminDashboard();
        setStats(freshStats);
      }
    } catch (err: any) {
      alert(err.message || 'Import error.');
    } finally {
      setIsImporting(false);
    }
  };

  if (!user || !isAdmin) return null;

  const pendingDevices = deviceRequests.filter((d) => d.status === 'pending');
  const pendingClaimsCount = claims.filter((c) => c.status === 'pending').length;
  const unreadNotifs = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Admin Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-sage-100 text-sage-600 border border-sage-300">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>Administrator Control Panel</span>
          </div>
          <h1 className="font-serif text-3xl font-bold text-espresso mt-1">Platform Operations</h1>
          <p className="text-xs text-subtext">Jhapa, Nepal &bull; Real Database Controls</p>
        </div>
        <div className="flex items-center gap-2">
          <NotificationBell scope="admin" onNavigate={(url) => url && navigate(url)} />
          <div className="px-3 py-1.5 rounded-xl bg-white border border-latte text-xs font-semibold text-espresso flex items-center gap-2">
            <Users className="w-4 h-4 text-caramel" />
            <span>Admins: <strong>{platformAdmins.length}/2</strong></span>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-latte/60 pb-1 overflow-x-auto">
        {[
          { id: 'overview', label: 'Overview' },
          { id: 'directory', label: 'Master Directory' },
          { id: 'cafes', label: `Cafes (${cafes.length})` },
          { id: 'devices', label: `Device Authorizations (${pendingDevices.length})` },
          { id: 'claims', label: `Claims (${pendingClaimsCount})` },
          { id: 'notifications', label: `Alerts (${unreadNotifs})` },
          { id: 'administrators', label: `Administrators (${platformAdmins.length}/2)` },
          { id: 'reports', label: `Reports (${reports.filter((r) => r.status === 'pending').length})` },
          { id: 'import', label: 'CSV Bulk Import' },
          { id: 'subscriptions', label: `Subscriptions${subOverview?.metrics?.pending_requests ? ` (${subOverview.metrics.pending_requests})` : ''}` },
          { id: 'security', label: 'Security Monitor' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => {
              setActiveTab(tab.id as any);
              if (tab.id === 'directory' && !dirOverview) loadDirectoryData();
              if (tab.id === 'subscriptions' && !subOverview) loadSubData();
              if (tab.id === 'security' && !securityData) {
                setSecurityLoading(true);
                api.getAdminSecurityEvents().then(setSecurityData).catch(() => setSecurityData({ events: [] })).finally(() => setSecurityLoading(false));
              }
            }}
            className={`px-3.5 py-2 rounded-xl text-xs sm:text-sm font-bold whitespace-nowrap transition-colors ${
              activeTab === tab.id
                ? 'bg-espresso text-cream shadow-warm'
                : 'text-subtext hover:text-espresso hover:bg-cream-100'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Overview */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Total Cafes</span>
              <p className="font-serif text-2xl font-bold text-espresso mt-1">{stats?.total_cafes || 0}</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Published Cafes</span>
              <p className="font-serif text-2xl font-bold text-emerald-600 mt-1">{stats?.published_cafes || 0}</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Verified Cafes</span>
              <p className="font-serif text-2xl font-bold text-sage-600 mt-1">{stats?.verified_cafes || 0}</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Total Users</span>
              <p className="font-serif text-2xl font-bold text-espresso mt-1">{stats?.total_users || 0}</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Pending Devices</span>
              <p className="font-serif text-2xl font-bold text-amber-600 mt-1">{pendingDevices.length}</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm">
              <span className="text-[11px] font-bold uppercase text-subtext">Unread Alerts</span>
              <p className="font-serif text-2xl font-bold text-rose-600 mt-1">{unreadNotifs}</p>
            </div>
          </div>
        </div>
      )}

      {/* Tab 2: Cafes Moderation & Google Places */}
      {activeTab === 'cafes' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl font-bold text-espresso">Cafe Directory Moderation</h2>
            <span className="text-xs text-subtext">{cafes.length} total registered cafes</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-cream-100 text-espresso font-bold uppercase border-b border-latte">
                <tr>
                  <th className="p-3">Cafe Name</th>
                  <th className="p-3">Location</th>
                  <th className="p-3">Publication</th>
                  <th className="p-3">Verification</th>
                  <th className="p-3">Google Places</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-latte/50">
                {cafes.map((cafe) => (
                  <tr key={cafe.id} className="hover:bg-cream-50/50">
                    <td className="p-3 font-bold text-espresso">
                      <div>{cafe.name}</div>
                      <div className="text-[10px] text-subtext font-mono font-normal">slug: {cafe.slug}</div>
                    </td>
                    <td className="p-3 text-subtext">{cafe.address}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        cafe.publication_status === 'published' ? 'bg-emerald-100 text-emerald-800' :
                        cafe.publication_status === 'pending_review' ? 'bg-amber-100 text-amber-800' :
                        'bg-gray-100 text-gray-700'
                      }`}>
                        {cafe.publication_status}
                      </span>
                    </td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        cafe.verification_status === 'verified' ? 'bg-sage-100 text-sage-700' : 'bg-gray-100 text-gray-600'
                      }`}>
                        {cafe.verification_status}
                      </span>
                    </td>
                    <td className="p-3 text-subtext">
                      {cafe.google_rating ? (
                        <div className="flex items-center gap-1 font-bold text-amber-600">
                          <Star className="w-3 h-3 fill-amber-500 text-amber-500" />
                          <span>{cafe.google_rating} ({cafe.google_user_ratings_total || 0})</span>
                        </div>
                      ) : (
                        <span className="text-[11px] text-subtext italic">Rating unavailable</span>
                      )}
                    </td>
                    <td className="p-3 text-right space-x-1 whitespace-nowrap">
                      {cafe.publication_status !== 'published' && (
                        <button
                          onClick={() => handleCafeModeration(cafe.id, 'publish')}
                          className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-600 text-white hover:bg-emerald-700"
                        >
                          Publish
                        </button>
                      )}
                      {cafe.publication_status === 'published' && (
                        <button
                          onClick={() => handleCafeModeration(cafe.id, 'suspend')}
                          className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-300"
                        >
                          Suspend
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => setEditingLocationCafe(cafe)}
                        className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-cream-100 text-espresso border border-latte hover:bg-latte/40"
                      >
                        Pin Map
                      </button>
                      {cafe.verification_status !== 'verified' && (
                        <button
                          onClick={() => handleCafeModeration(cafe.id, 'verify')}
                          className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-sage-600 text-white hover:bg-sage-700"
                        >
                          Verify
                        </button>
                      )}
                      <button
                        onClick={() => handleGoogleSync(cafe)}
                        className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-cream-200 text-espresso hover:bg-latte-200 inline-flex items-center gap-1"
                        title="Sync with Google Places API"
                      >
                        <RefreshCw className="w-2.5 h-2.5" />
                        <span>Google Sync</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {editingLocationCafe && (
            <div className="pt-4">
              <div className="flex justify-between items-center mb-2">
                <span className="text-xs font-bold text-espresso">
                  Editing Location: {editingLocationCafe.name}
                </span>
                <button
                  type="button"
                  onClick={() => setEditingLocationCafe(null)}
                  className="text-xs font-semibold text-subtext hover:text-espresso"
                >
                  Close
                </button>
              </div>
              <LocationPickerMap
                title={`Admin Location Picker — ${editingLocationCafe.name}`}
                initialLat={editingLocationCafe.latitude}
                initialLng={editingLocationCafe.longitude}
                onSave={async (lat, lng) => {
                  const updated = await api.updateCafe(editingLocationCafe.id, { latitude: lat, longitude: lng });
                  setCafes((prev) =>
                    prev.map((c) =>
                      c.id === editingLocationCafe.id
                        ? { ...c, latitude: updated.latitude, longitude: updated.longitude }
                        : c
                    )
                  );
                  setEditingLocationCafe({ ...editingLocationCafe, latitude: updated.latitude, longitude: updated.longitude });
                }}
              />
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Operator Device Authorizations */}
      {activeTab === 'devices' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-serif text-xl font-bold text-espresso">Operator Device Authorizations</h2>
              <p className="text-xs text-subtext">Operators are restricted to 1 active device session. Review secondary device requests.</p>
            </div>
            <span className="px-3 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800">
              {pendingDevices.length} Pending
            </span>
          </div>

          {deviceRequests.length === 0 ? (
            <p className="text-xs text-subtext py-8 text-center">No operator device authorization requests recorded.</p>
          ) : (
            <div className="divide-y divide-latte/50">
              {deviceRequests.map((req) => (
                <div key={req.id} className="py-4 flex flex-col md:flex-row justify-between gap-4">
                  <div className="space-y-1 text-xs">
                    <div className="flex items-center gap-2">
                      <Smartphone className="w-4 h-4 text-caramel" />
                      <strong className="text-espresso font-serif text-sm">{req.device_name}</strong>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        req.status === 'approved' ? 'bg-emerald-100 text-emerald-800' :
                        req.status === 'rejected' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'
                      }`}>
                        {req.status}
                      </span>
                    </div>
                    <p className="text-subtext">Operator: <strong>{req.username}</strong> ({req.user_email})</p>
                    <p className="text-subtext">IP: <code className="font-mono">{req.ip_address || 'unknown'}</code> &bull; Requested: {new Date(req.created_at).toLocaleString()}</p>
                    {req.admin_notes && (
                      <p className="text-espresso font-mono text-[11px] bg-cream-50 p-2 rounded-lg border border-latte mt-1">
                        Admin Note: {req.admin_notes}
                      </p>
                    )}
                  </div>

                  {req.status === 'pending' && (
                    <div className="flex items-center gap-2 self-start md:self-center">
                      <button
                        onClick={() => handleDeviceDecision(req.id, 'approve')}
                        className="px-4 py-2 rounded-full text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700 shadow-warm"
                      >
                        Authorize Device
                      </button>
                      <button
                        onClick={() => handleDeviceDecision(req.id, 'reject')}
                        className="px-4 py-2 rounded-full text-xs font-bold bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 4: Business Claims */}
      {activeTab === 'claims' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
          <h2 className="font-serif text-xl font-bold text-espresso">Business Ownership Claims</h2>
          {claims.length === 0 ? (
            <p className="text-xs text-subtext py-6 text-center">No pending claims.</p>
          ) : (
            <div className="divide-y divide-latte/50">
              {claims.map((claim) => (
                <div key={claim.id} className="py-4 flex flex-col md:flex-row justify-between gap-4">
                  <div className="space-y-1 text-xs">
                    <p className="font-serif text-base font-bold text-espresso">{claim.cafe_name}</p>
                    <p className="text-subtext">Claimant: <strong className="text-espresso">{claim.claimant_username}</strong> ({claim.business_role})</p>
                    <p className="text-subtext">Contact: {claim.contact_phone} &bull; {claim.contact_email}</p>
                    <div className="mt-2 p-2.5 bg-cream-50 rounded-xl border border-latte text-espresso font-mono text-[11px]">
                      Proof: {claim.evidence_reference}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 self-start md:self-center">
                    <button
                      type="button"
                      onClick={() => handleClaimDecision(claim.id, 'approve')}
                      className="px-4 py-2 rounded-full text-xs font-bold bg-sage-600 text-white hover:bg-sage-700 shadow-warm"
                    >
                      Approve Claim
                    </button>
                    <button
                      type="button"
                      onClick={() => handleClaimDecision(claim.id, 'reject')}
                      className="px-4 py-2 rounded-full text-xs font-bold bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 5: Notifications Center */}
      {activeTab === 'notifications' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl font-bold text-espresso">Admin Notification Center</h2>
            <button
              onClick={() => api.markAllAdminNotificationsRead().then(() => setNotifications(prev => prev.map(n => ({ ...n, is_read: true }))))}
              className="text-xs font-bold text-caramel hover:underline"
            >
              Mark All Read
            </button>
          </div>

          {notifications.length === 0 ? (
            <p className="text-xs text-subtext py-6 text-center">No alerts at this time.</p>
          ) : (
            <div className="divide-y divide-latte/50">
              {notifications.map((notif) => (
                <div key={notif.id} className={`py-3.5 flex items-start justify-between gap-4 ${!notif.is_read ? 'bg-amber-50/50 -mx-3 px-3 rounded-xl' : ''}`}>
                  <div className="space-y-1 text-xs">
                    <div className="flex items-center gap-2">
                      <Bell className={`w-3.5 h-3.5 ${notif.severity === 'warning' ? 'text-amber-600' : 'text-caramel'}`} />
                      <strong className="text-espresso">{notif.title}</strong>
                      <span className="text-[10px] text-subtext">{new Date(notif.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-subtext">{notif.message}</p>
                  </div>
                  {!notif.is_read && (
                    <button
                      onClick={() => handleMarkNotificationRead(notif.id)}
                      className="text-xs text-subtext hover:text-espresso p-1"
                      title="Mark as read"
                    >
                      <Check className="w-4 h-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 6: Platform Administrators & 2-Admin Limit */}
      {activeTab === 'administrators' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Active Administrators List */}
          <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-serif text-xl font-bold text-espresso">Platform Administrators</h2>
                <p className="text-xs text-subtext">CafeKhoj security policy strictly enforces a maximum of 2 administrators.</p>
              </div>
              <span className={`px-3 py-1 rounded-full text-xs font-bold ${
                platformAdmins.length >= 2 ? 'bg-rose-100 text-rose-800' : 'bg-sage-100 text-sage-800'
              }`}>
                {platformAdmins.length}/2 Assigned
              </span>
            </div>

            <div className="divide-y divide-latte/50">
              {platformAdmins.map((adm) => (
                <div key={adm.id} className="py-3 flex items-center justify-between text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <strong className="text-espresso font-serif">{adm.first_name || adm.username} {adm.last_name}</strong>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        adm.is_primary ? 'bg-caramel text-white' : 'bg-cream-200 text-espresso'
                      }`}>
                        {adm.is_primary ? 'Primary Project Owner' : 'Secondary Administrator'}
                      </span>
                    </div>
                    <div className="text-subtext mt-0.5">{adm.email}</div>
                    {adm.notes && <div className="text-[10px] text-subtext italic mt-0.5">{adm.notes}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Delegate Second Administrator Form */}
          <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
            <h2 className="font-serif text-xl font-bold text-espresso">Provision Second Administrator</h2>
            <p className="text-xs text-subtext">
              Designate a trusted secondary team member. Cannot exceed 2 total platform administrator accounts.
            </p>

            {delegateError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0 text-rose-500" />
                <span>{delegateError}</span>
              </div>
            )}

            {delegateSuccess && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-emerald-600" />
                <span>{delegateSuccess}</span>
              </div>
            )}

            {platformAdmins.length >= 2 ? (
              <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-900 text-xs space-y-1">
                <strong>Capacity Reached (2/2):</strong>
                <p>The maximum limit of 2 platform administrators is currently filled. To delegate to a different person, revoke an administrator first.</p>
              </div>
            ) : (
              <form onSubmit={handleDelegateAdmin} className="space-y-3">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-espresso mb-1">Email Address</label>
                  <input
                    required
                    type="email"
                    value={delegateEmail}
                    onChange={(e) => setDelegateEmail(e.target.value)}
                    placeholder="second_admin@cafekhoj.np"
                    className="w-full text-xs p-3 rounded-xl border border-latte bg-cream-50/50 text-espresso focus:outline-none focus:border-caramel"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-espresso mb-1">Full Name</label>
                  <input
                    type="text"
                    value={delegateName}
                    onChange={(e) => setDelegateName(e.target.value)}
                    placeholder="Operations Lead"
                    className="w-full text-xs p-3 rounded-xl border border-latte bg-cream-50/50 text-espresso focus:outline-none focus:border-caramel"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-espresso mb-1">Assignment Notes</label>
                  <input
                    type="text"
                    value={delegateNotes}
                    onChange={(e) => setDelegateNotes(e.target.value)}
                    placeholder="Co-founder / Operations Lead"
                    className="w-full text-xs p-3 rounded-xl border border-latte bg-cream-50/50 text-espresso focus:outline-none focus:border-caramel"
                  />
                </div>
                <button
                  type="submit"
                  disabled={isDelegating}
                  className="w-full py-2.5 rounded-full text-xs font-bold bg-espresso text-cream hover:bg-espresso-700 transition-colors shadow-warm flex items-center justify-center gap-2"
                >
                  {isDelegating && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>{isDelegating ? 'Delegating...' : 'Designate 2nd Administrator'}</span>
                </button>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Tab 7: Reports */}
      {activeTab === 'reports' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-4">
          <h2 className="font-serif text-xl font-bold text-espresso">Content Moderation Reports</h2>
          {reports.length === 0 ? (
            <p className="text-xs text-subtext py-6 text-center">No community reports.</p>
          ) : (
            <div className="divide-y divide-latte/50">
              {reports.map((rep) => (
                <div key={rep.id} className="py-4 flex justify-between items-center text-xs">
                  <div>
                    <strong>{rep.reason}</strong>
                    <p className="text-subtext">{rep.details}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 9: Subscription Management */}
      {activeTab === 'subscriptions' && (
        <div className="space-y-6">
          {/* Refresh + Search Bar */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex-1 min-w-[200px] relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-subtext" />
              <input
                type="text"
                value={subSearchQ}
                onChange={(e) => setSubSearchQ(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (setSubPage(1), loadSubData(subSearchQ, subPlanFilter, subStatusFilter, 1))}
                placeholder="Search by Cafe ID, name..."
                className="w-full pl-8 pr-3 py-2 text-xs rounded-xl border border-latte bg-white text-espresso focus:outline-none focus:border-caramel"
              />
            </div>
            <select
              value={subPlanFilter}
              onChange={(e) => setSubPlanFilter(e.target.value)}
              className="text-xs px-3 py-2 rounded-xl border border-latte bg-white text-espresso"
            >
              <option value="">All Plans</option>
              <option value="free">Free Explorer</option>
              <option value="featured">Featured Showcase</option>
              <option value="premium">Premium Business</option>
              <option value="business_plus">Business Plus</option>
            </select>
            <select
              value={subStatusFilter}
              onChange={(e) => setSubStatusFilter(e.target.value)}
              className="text-xs px-3 py-2 rounded-xl border border-latte bg-white text-espresso"
            >
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="expired">Expired</option>
              <option value="suspended">Suspended</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <button
              onClick={() => (setSubPage(1), loadSubData(subSearchQ, subPlanFilter, subStatusFilter, 1))}
              disabled={subLoading}
              className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 flex items-center gap-1.5"
            >
              {subLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
              <span>Search</span>
            </button>
          </div>

          {/* Metrics Overview */}
          {subOverview?.metrics && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {[
                { label: 'Total Cafes', val: subOverview.metrics.total_cafes, color: 'text-espresso' },
                { label: 'Free Explorer', val: subOverview.metrics.free_explorer_cafes, color: 'text-subtext' },
                { label: 'Featured', val: subOverview.metrics.featured_showcase_cafes, color: 'text-amber-600' },
                { label: 'Premium', val: subOverview.metrics.premium_business_cafes, color: 'text-caramel' },
                { label: 'Business Plus', val: subOverview.metrics.business_plus_cafes, color: 'text-sage-600' },
                { label: 'Pending Requests', val: subOverview.metrics.pending_requests, color: 'text-rose-600' },
                { label: 'Expiring Soon', val: subOverview.metrics.expiring_soon, color: 'text-amber-600' },
                { label: 'Expired', val: subOverview.metrics.expired_subscriptions, color: 'text-rose-600' },
                { label: 'Pending Renewals', val: subOverview.metrics.pending_renewals, color: 'text-amber-600' },
                { label: 'Cancellations', val: subOverview.metrics.pending_cancellations, color: 'text-subtext' },
                { label: 'Active Subs', val: subOverview.metrics.active_subscriptions, color: 'text-emerald-600' },
                { label: 'Revenue (NPR)', val: `₨${Number(subOverview.metrics.recorded_revenue_npr || 0).toLocaleString()}`, color: 'text-sage-600' },
              ].map((m) => (
                <div key={m.label} className="bg-white rounded-2xl p-3.5 border border-latte shadow-warm">
                  <span className="text-[10px] font-bold uppercase text-subtext block">{m.label}</span>
                  <p className={`font-serif text-xl font-bold mt-1 ${m.color}`}>{m.val ?? 0}</p>
                </div>
              ))}
            </div>
          )}

          {/* Cafe Subscription Records Table */}
          {subOverview?.records && subOverview.records.length > 0 && (
            <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
              <h3 className="font-serif text-base font-bold text-espresso">Cafe Subscription Records</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-cream-100 text-espresso font-bold uppercase border-b border-latte">
                    <tr>
                      <th className="p-2.5">Cafe ID</th>
                      <th className="p-2.5">Cafe Name</th>
                      <th className="p-2.5">Plan</th>
                      <th className="p-2.5">Status</th>
                      <th className="p-2.5">Expires</th>
                      <th className="p-2.5">Days Left</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-latte/50">
                    {subOverview.records.map((rec: any) => (
                      <tr key={rec.cafe_id} className="hover:bg-cream-50/50">
                        <td className="p-2.5 font-mono font-bold text-caramel">{rec.cafe_code || `#${rec.cafe_id}`}</td>
                        <td className="p-2.5 font-semibold text-espresso">{rec.cafe_name}</td>
                        <td className="p-2.5">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                            rec.plan_code === 'business_plus' ? 'bg-sage-100 text-sage-700' :
                            rec.plan_code === 'premium' ? 'bg-caramel/10 text-caramel' :
                            rec.plan_code === 'featured' ? 'bg-amber-100 text-amber-800' :
                            'bg-cream-200 text-subtext'
                          }`}>{rec.plan_name}</span>
                        </td>
                        <td className="p-2.5">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                            rec.is_active ? 'bg-emerald-100 text-emerald-800' :
                            rec.status === 'expired' ? 'bg-rose-100 text-rose-800' :
                            'bg-amber-100 text-amber-800'
                          }`}>{rec.status}</span>
                        </td>
                        <td className="p-2.5 text-subtext">
                          {rec.ends_at ? new Date(rec.ends_at).toLocaleDateString() : '∞'}
                        </td>
                        <td className={`p-2.5 font-bold ${
                          (rec.remaining_days ?? 999) <= 3 ? 'text-rose-600' :
                          (rec.remaining_days ?? 999) <= 7 ? 'text-amber-600' : 'text-espresso'
                        }`}>
                          {rec.ends_at ? `${rec.remaining_days ?? 0}d` : '∞'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          {subOverview && (
            <div className="flex items-center justify-between text-xs text-subtext">
              <span>{subOverview.record_count || 0} cafe records · page {subOverview.page || 1} of {subOverview.pages || 1}</span>
              <div className="flex gap-2">
                <button type="button" disabled={(subOverview.page || 1) <= 1 || subLoading}
                  onClick={() => { const next = Math.max(1, (subOverview.page || 1) - 1); setSubPage(next); loadSubData(subSearchQ, subPlanFilter, subStatusFilter, next); }}
                  className="px-3 py-1.5 rounded-full border border-latte disabled:opacity-40">Previous</button>
                <button type="button" disabled={(subOverview.page || 1) >= (subOverview.pages || 1) || subLoading}
                  onClick={() => { const next = (subOverview.page || 1) + 1; setSubPage(next); loadSubData(subSearchQ, subPlanFilter, subStatusFilter, next); }}
                  className="px-3 py-1.5 rounded-full border border-latte disabled:opacity-40">Next</button>
              </div>
            </div>
          )}

          {/* Subscription Requests */}
          <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <h3 className="font-serif text-base font-bold text-espresso">Subscription Requests</h3>
              <select
                value={subReqFilter}
                onChange={(e) => { setSubReqFilter(e.target.value); loadSubData(); }}
                className="text-xs px-3 py-1.5 rounded-xl border border-latte bg-white text-espresso"
              >
                <option value="">All Statuses</option>
                <option value="PENDING">Pending</option>
                <option value="APPROVED">Approved</option>
                <option value="REJECTED">Rejected</option>
              </select>
            </div>
            {subRequests.length === 0 ? (
              <p className="text-xs text-subtext py-4 text-center">No subscription requests.</p>
            ) : (
              <div className="divide-y divide-latte/50">
                {subRequests.map((req: any) => (
                  <div key={req.id} className="py-3.5 flex flex-col md:flex-row justify-between gap-3">
                    <div className="space-y-1 text-xs">
                      <div className="flex items-center gap-2 flex-wrap">
                        <code className="font-mono font-bold text-caramel">{req.cafe_code || `#${req.cafe}`}</code>
                        <strong className="text-espresso">{req.cafe_name}</strong>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          req.status === 'PENDING' ? 'bg-amber-100 text-amber-800' :
                          req.status === 'APPROVED' ? 'bg-emerald-100 text-emerald-800' :
                          'bg-rose-100 text-rose-800'
                        }`}>{req.status}</span>
                        <span className="text-subtext capitalize">{req.request_type}</span>
                      </div>
                      <p className="text-subtext">Plan: <strong className="text-espresso">{req.plan_name}</strong> &bull; NPR {req.amount_npr} &bull; Ref: <code className="font-mono">{req.request_reference}</code></p>
                      <p className="text-subtext">By: {req.owner_username} &bull; {new Date(req.created_at).toLocaleDateString()}</p>
                      {req.rejection_reason && <p className="text-rose-700">Rejected: {req.rejection_reason}</p>}
                    </div>
                    {req.status === 'PENDING' && (
                      <div className="flex items-center gap-2 self-start">
                        <button
                          onClick={() => handleReviewSubRequest(req.id, 'approve')}
                          className="px-3 py-1.5 rounded-full text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700"
                        >
                          Approve
                        </button>
                        <button
                          onClick={() => handleReviewSubRequest(req.id, 'reject')}
                          className="px-3 py-1.5 rounded-full text-xs font-bold bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Plan Catalog */}
          <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <div>
                <h3 className="font-serif text-base font-bold text-espresso">Plan Management</h3>
                <p className="text-xs text-subtext">Configure NPR pricing, duration, feature copy, privileges, display order, and availability.</p>
              </div>
              <button type="button" onClick={handleCreateSubscriptionPlan}
                className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600">
                Create Plan
              </button>
            </div>
            <div className="divide-y divide-latte/50">
              {subPlans.map((plan: any) => (
                <div key={plan.id} className="py-3 flex items-center justify-between gap-3 flex-wrap text-xs">
                  <div>
                    <strong className="text-espresso">{plan.name}</strong>
                    <span className="ml-2 font-mono text-subtext">{plan.code}</span>
                    <p className="text-subtext">NPR {plan.price} · {plan.duration_days} days · order {plan.display_order} · {plan.is_active ? 'Active' : 'Inactive'}</p>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => handleEditSubscriptionPlan(plan)} className="px-3 py-1.5 rounded-full border border-latte text-espresso">Edit</button>
                    <button type="button" onClick={() => handleToggleSubscriptionPlan(plan)} className="px-3 py-1.5 rounded-full border border-latte text-espresso">{plan.is_active ? 'Deactivate' : 'Activate'}</button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Manual Plan Assignment */}
          <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-4">
            <div>
              <h3 className="font-serif text-base font-bold text-espresso">Manual Plan Assignment</h3>
              <p className="text-xs text-subtext">Assign and activate any plan for any cafe without requiring an owner request.</p>
            </div>
            {assignResult && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs">
                <strong>Assigned:</strong> {assignResult.subscription?.plan?.name} to {assignResult.subscription?.cafe_code || assignResult.subscription?.cafe_name} &bull; Expires: {assignResult.subscription?.ends_at ? new Date(assignResult.subscription.ends_at).toLocaleDateString() : 'Never'}
              </div>
            )}
            {assignError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{assignError}</span>
              </div>
            )}
            <form onSubmit={handleAssignSubscription} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Cafe ID (e.g. CK-000001)</label>
                <input
                  required
                  type="text"
                  value={assignCafeCode}
                  onChange={(e) => setAssignCafeCode(e.target.value)}
                  placeholder="CK-000001"
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso font-mono"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Plan</label>
                <select
                  required
                  value={assignPlanId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    setAssignPlanId(nextId);
                    const plan = subPlans.find((p: any) => p.id === Number(nextId));
                    setAssignPrivileges({ ...(plan?.effective_privileges || {}) });
                  }}
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                >
                  <option value="">Select plan...</option>
                  {subPlans.map((p: any) => (
                    <option key={p.id} value={p.id}>{p.name} — NPR {p.price}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Duration (days)</label>
                <input
                  type="number"
                  min="1"
                  value={assignDays}
                  onChange={(e) => setAssignDays(e.target.value)}
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Payment Reference</label>
                <input
                  type="text"
                  value={assignPayRef}
                  onChange={(e) => setAssignPayRef(e.target.value)}
                  placeholder="Fonepay/eSewa ref..."
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Notes</label>
                <input
                  type="text"
                  value={assignNotes}
                  onChange={(e) => setAssignNotes(e.target.value)}
                  placeholder="Admin notes..."
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                />
              </div>
              {assignPlanId && (() => {
                const selectedPlan = subPlans.find((p: any) => p.id === Number(assignPlanId));
                const defaults = selectedPlan?.effective_privileges || {};
                return Object.keys(defaults).length ? (
                  <fieldset className="sm:col-span-3 rounded-xl border border-latte p-3">
                    <legend className="px-1 text-[10px] font-bold uppercase text-espresso">Review & Customize Privileges</legend>
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                      {Object.keys(defaults).map((key) => (
                        <label key={key} className="flex items-center gap-2 text-xs text-espresso">
                          {typeof defaults[key] === 'boolean' ? (
                            <input type="checkbox" checked={Boolean(assignPrivileges[key])}
                              onChange={(e) => setAssignPrivileges((prev) => ({ ...prev, [key]: e.target.checked }))} />
                          ) : (
                            <input type="number" min="0" className="w-16 px-2 py-1 rounded border border-latte"
                              value={Number(assignPrivileges[key] ?? defaults[key])}
                              onChange={(e) => setAssignPrivileges((prev) => ({ ...prev, [key]: Number(e.target.value) }))} />
                          )}
                          <span>{key.replace(/_/g, ' ')}</span>
                        </label>
                      ))}
                    </div>
                  </fieldset>
                ) : null;
              })()}
              <div className="sm:col-span-3 flex justify-end">
                <button
                  type="submit"
                  disabled={isAssigning}
                  className="px-6 py-2.5 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm flex items-center gap-1.5"
                >
                  {isAssigning && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>Assign & Activate</span>
                </button>
              </div>
            </form>
          </div>

          {/* Subscription Lifecycle Actions */}
          <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-4">
            <div>
              <h3 className="font-serif text-base font-bold text-espresso">Subscription Lifecycle Actions</h3>
              <p className="text-xs text-subtext">Apply suspend, reactivate, cancel, renew, or revoke to an existing subscription by ID.</p>
            </div>
            <form onSubmit={handleSubscriptionAction} className="flex flex-wrap gap-3 items-end">
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Subscription ID</label>
                <input
                  required
                  type="number"
                  value={actionSubId}
                  onChange={(e) => setActionSubId(e.target.value)}
                  placeholder="e.g. 42"
                  className="w-28 text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Action</label>
                <select
                  value={actionType}
                  onChange={(e) => setActionType(e.target.value)}
                  className="text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                >
                  <option value="suspend">Suspend</option>
                  <option value="reactivate">Reactivate</option>
                  <option value="cancel">Cancel</option>
                  <option value="renew">Renew</option>
                  <option value="revoke_privileges">Revoke Privileges</option>
                </select>
              </div>
              <div className="flex-1 min-w-[160px]">
                <label className="block text-[10px] font-bold uppercase text-espresso mb-1">Reason</label>
                <input
                  type="text"
                  value={actionReason}
                  onChange={(e) => setActionReason(e.target.value)}
                  placeholder="Reason..."
                  className="w-full text-xs p-2.5 rounded-xl border border-latte bg-cream-50 text-espresso"
                />
              </div>
              <button
                type="submit"
                disabled={isActioning}
                className="px-5 py-2.5 rounded-full text-xs font-bold bg-espresso text-cream hover:bg-espresso-700 flex items-center gap-1.5"
              >
                {isActioning && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Apply Action</span>
              </button>
            </form>
          </div>

          {/* Subscription History */}
          {subHistory.length > 0 && (
            <div className="bg-white rounded-3xl p-5 border border-latte shadow-warm space-y-3">
              <h3 className="font-serif text-base font-bold text-espresso">Subscription History</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-cream-100 text-espresso font-bold uppercase border-b border-latte">
                    <tr>
                      <th className="p-2.5">Cafe ID</th>
                      <th className="p-2.5">Action</th>
                      <th className="p-2.5">From</th>
                      <th className="p-2.5">To</th>
                      <th className="p-2.5">Actor</th>
                      <th className="p-2.5">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-latte/50">
                    {subHistory.slice(0, 50).map((h: any) => (
                      <tr key={h.id} className="hover:bg-cream-50/50">
                        <td className="p-2.5 font-mono font-bold text-caramel">{h.cafe_code || `#${h.cafe}`}</td>
                        <td className="p-2.5 font-semibold text-espresso capitalize">{h.action.replace(/_/g, ' ')}</td>
                        <td className="p-2.5 text-subtext">{h.from_plan_code || '—'}</td>
                        <td className="p-2.5 text-caramel font-semibold">{h.to_plan_code || '—'}</td>
                        <td className="p-2.5 text-subtext">{h.actor_username || 'system'}</td>
                        <td className="p-2.5 text-subtext">{new Date(h.created_at).toLocaleDateString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 8: CSV Bulk Import */}
      {activeTab === 'import' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-6">
          <div>
            <h2 className="font-serif text-xl font-bold text-espresso">CSV Bulk Import & Verification</h2>
            <p className="text-xs text-subtext">Upload Jhapa cafe data with automated duplicate detection and schema validation.</p>
          </div>

          <form onSubmit={handleRunCSVImport} className="space-y-4">
            <textarea
              rows={8}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              className="w-full font-mono text-xs p-4 rounded-2xl border border-latte bg-cream-50/50 text-espresso focus:outline-none focus:border-caramel"
            />

            <div className="flex items-center gap-3">
              <label className="flex items-center gap-2 text-xs font-semibold cursor-pointer">
                <input
                  type="checkbox"
                  checked={dryRun}
                  onChange={(e) => setDryRun(e.target.checked)}
                  className="rounded border-latte text-caramel focus:ring-caramel accent-caramel"
                />
                <span>Dry Run (Validate schema & duplicates without saving to database)</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={isImporting}
              className="px-6 py-2.5 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 transition-colors shadow-warm flex items-center gap-2"
            >
              {isImporting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{isImporting ? 'Processing...' : dryRun ? 'Run Verification Dry-Run' : 'Execute Production Import'}</span>
            </button>
          </form>

          {importResult && (
            <div className="p-4 rounded-2xl bg-cream-100 border border-latte font-mono text-xs space-y-2">
              <div className="font-bold text-espresso">Import Results:</div>
              <pre className="whitespace-pre-wrap text-[11px] text-espresso-700">
                {JSON.stringify(importResult, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}

      {activeTab === 'security' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-serif text-xl font-bold text-espresso">Anti-Bot & Brute-Force Security Monitor</h2>
              <p className="text-xs text-subtext">24-hour Cloudflare Turnstile, rate-limit, and authentication lockout telemetry.</p>
            </div>
            <button
              type="button"
              onClick={() => {
                setSecurityLoading(true);
                api.getAdminSecurityEvents().then(setSecurityData).catch(() => {}).finally(() => setSecurityLoading(false));
              }}
              className="px-3 py-1.5 rounded-full text-xs font-bold border border-latte text-espresso hover:bg-cream-50"
            >
              {securityLoading ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>

          {securityData?.summary_24h && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: 'Failed Logins (24h)', value: securityData.summary_24h.failed_logins ?? 0 },
                { label: 'Lockouts (24h)', value: securityData.summary_24h.lockouts ?? 0 },
                { label: 'Turnstile Rejections (24h)', value: securityData.summary_24h.turnstile_failures ?? 0 },
                { label: 'Admin Logins (24h)', value: securityData.summary_24h.admin_logins ?? 0 },
              ].map((stat) => (
                <div key={stat.label} className="p-3 rounded-2xl bg-cream-50 border border-latte">
                  <div className="text-[11px] text-subtext">{stat.label}</div>
                  <div className="text-xl font-bold text-espresso">{stat.value}</div>
                </div>
              ))}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-latte text-subtext">
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Event</th>
                  <th className="py-2 pr-3">Severity</th>
                  <th className="py-2 pr-3">IP</th>
                  <th className="py-2 pr-3">Target / Action</th>
                </tr>
              </thead>
              <tbody>
                {(securityData?.events || []).map((ev: any) => (
                  <tr key={ev.id} className="border-b border-latte/40">
                    <td className="py-2 pr-3 whitespace-nowrap text-subtext">{new Date(ev.created_at).toLocaleString()}</td>
                    <td className="py-2 pr-3 font-mono text-espresso">{ev.event_type}</td>
                    <td className="py-2 pr-3 uppercase font-bold">{ev.severity}</td>
                    <td className="py-2 pr-3 font-mono">{ev.ip_address || '-'}</td>
                    <td className="py-2 pr-3 text-subtext">{ev.identifier || ev.action || ev.endpoint || '-'}</td>
                  </tr>
                ))}
                {(!securityData?.events || securityData.events.length === 0) && (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-subtext">No security events recorded yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'directory' && (
        <div className="bg-white rounded-3xl p-6 border border-latte shadow-warm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-xl font-bold text-espresso">Master Business Directory (Birtamode &amp; Damak)</h2>
              <p className="text-xs text-subtext">Manage all discovered food &amp; beverage businesses across UNVERIFIED, CLAIMED, and VERIFIED states.</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setShowAddDirForm((v) => !v)}
                className="px-3.5 py-2 rounded-full text-xs font-bold bg-espresso text-cream hover:bg-espresso-700"
              >
                {showAddDirForm ? 'Close Form' : '+ Add Business'}
              </button>
              <a
                href={api.getAdminDirectoryTemplateUrl()}
                className="px-3.5 py-2 rounded-full text-xs font-bold border border-latte text-espresso hover:bg-cream-50"
              >
                CSV Template
              </a>
              <a
                href={api.getAdminDirectoryExportUrl()}
                className="px-3.5 py-2 rounded-full text-xs font-bold border border-latte text-espresso hover:bg-cream-50"
              >
                Export CSV
              </a>
            </div>
          </div>

          {dirOverview && (
            <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-9 gap-2.5">
              {[
                { label: 'Total', val: dirOverview.total_businesses },
                { label: 'Verified', val: dirOverview.verified_businesses },
                { label: 'Claimed', val: dirOverview.claimed_businesses },
                { label: 'Unverified', val: dirOverview.unverified_businesses },
                { label: 'Active', val: dirOverview.active_businesses },
                { label: 'Temp Closed', val: dirOverview.temporarily_closed_businesses },
                { label: 'Perm Closed', val: dirOverview.permanently_closed_businesses },
                { label: 'Birtamode', val: dirOverview.birtamode_businesses },
                { label: 'Damak', val: dirOverview.damak_businesses },
              ].map((s) => (
                <div key={s.label} className="p-2.5 rounded-2xl bg-cream-50 border border-latte text-center">
                  <div className="text-[11px] text-subtext">{s.label}</div>
                  <div className="text-lg font-bold text-espresso">{s.val ?? 0}</div>
                </div>
              ))}
            </div>
          )}

          {showAddDirForm && (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api.createAdminDirectoryBusiness({
                    ...newDirBiz,
                    description: newDirBiz.description || `${newDirBiz.name} located at ${newDirBiz.address}, ${newDirBiz.city}.`,
                  });
                  setNewDirBiz({ name: '', address: '', city: 'Birtamode', business_type: 'cafe', phone: '', description: '' });
                  setShowAddDirForm(false);
                  loadDirectoryData();
                } catch (err: any) {
                  alert(err?.message || 'Failed to add business.');
                }
              }}
              className="p-4 rounded-2xl bg-cream-50 border border-latte grid grid-cols-1 sm:grid-cols-3 gap-3"
            >
              <input required placeholder="Business Name" value={newDirBiz.name} onChange={(e) => setNewDirBiz({ ...newDirBiz, name: e.target.value })} className="p-2.5 rounded-xl border border-latte text-xs bg-white" />
              <input required placeholder="Street Address" value={newDirBiz.address} onChange={(e) => setNewDirBiz({ ...newDirBiz, address: e.target.value })} className="p-2.5 rounded-xl border border-latte text-xs bg-white" />
              <input required placeholder="City (e.g. Birtamode, Damak)" value={newDirBiz.city} onChange={(e) => setNewDirBiz({ ...newDirBiz, city: e.target.value })} className="p-2.5 rounded-xl border border-latte text-xs bg-white" />
              <select value={newDirBiz.business_type} onChange={(e) => setNewDirBiz({ ...newDirBiz, business_type: e.target.value })} className="p-2.5 rounded-xl border border-latte text-xs bg-white">
                <option value="cafe">Cafe</option>
                <option value="coffee_shop">Coffee Shop</option>
                <option value="restaurant">Restaurant</option>
                <option value="bakery">Bakery</option>
                <option value="tea_shop">Tea Shop / Chiya Pasal</option>
                <option value="khaja_ghar">Khaja Ghar</option>
                <option value="fast_food">Fast-Food Outlet</option>
                <option value="dessert_shop">Dessert Shop</option>
                <option value="lounge">Lounge</option>
              </select>
              <input placeholder="Phone" value={newDirBiz.phone} onChange={(e) => setNewDirBiz({ ...newDirBiz, phone: e.target.value })} className="p-2.5 rounded-xl border border-latte text-xs bg-white" />
              <button type="submit" className="px-4 py-2 rounded-xl bg-caramel text-white text-xs font-bold hover:bg-caramel-600">
                Save Unverified Listing
              </button>
            </form>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <input
              placeholder="Search name, address, phone, CK-ID..."
              value={dirQ}
              onChange={(e) => setDirQ(e.target.value)}
              className="flex-1 min-w-[200px] p-2.5 rounded-xl border border-latte text-xs bg-cream-50/50"
            />
            <select value={dirCity} onChange={(e) => setDirCity(e.target.value)} className="p-2.5 rounded-xl border border-latte text-xs bg-cream-50/50">
              <option value="">All Cities</option>
              <option value="Birtamode">Birtamode</option>
              <option value="Damak">Damak</option>
            </select>
            <select value={dirStatus} onChange={(e) => setDirStatus(e.target.value)} className="p-2.5 rounded-xl border border-latte text-xs bg-cream-50/50">
              <option value="">All Statuses</option>
              <option value="VERIFIED">VERIFIED</option>
              <option value="CLAIMED">CLAIMED</option>
              <option value="UNVERIFIED">UNVERIFIED</option>
            </select>
            <button
              type="button"
              onClick={() => loadDirectoryData(dirQ, dirCity, dirStatus)}
              className="px-4 py-2.5 rounded-xl bg-espresso text-cream text-xs font-bold"
            >
              {dirLoading ? 'Loading...' : 'Filter'}
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-latte text-subtext">
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Business</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">City</th>
                  <th className="py-2 pr-3">Listing Status</th>
                  <th className="py-2 pr-3">Operational</th>
                  <th className="py-2 pr-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {dirBusinesses.map((b) => (
                  <tr key={b.id} className="border-b border-latte/40">
                    <td className="py-2 pr-3 font-mono">{b.cafe_code}</td>
                    <td className="py-2 pr-3 font-bold text-espresso">{b.name}</td>
                    <td className="py-2 pr-3">{b.business_type || 'cafe'}</td>
                    <td className="py-2 pr-3">{b.location?.city}</td>
                    <td className="py-2 pr-3 font-bold">{b.listing_status || 'UNVERIFIED'}</td>
                    <td className="py-2 pr-3">{b.operational_status || 'ACTIVE'}</td>
                    <td className="py-2 pr-3 flex flex-wrap gap-1.5">
                      {b.listing_status !== 'VERIFIED' ? (
                        <button type="button" onClick={() => api.transitionAdminDirectoryStatus(b.id, { listing_status: 'VERIFIED' }).then(() => loadDirectoryData())} className="px-2 py-1 rounded bg-emerald-50 text-emerald-700 font-semibold">Verify</button>
                      ) : (
                        <button type="button" onClick={() => api.transitionAdminDirectoryStatus(b.id, { listing_status: 'UNVERIFIED' }).then(() => loadDirectoryData())} className="px-2 py-1 rounded bg-amber-50 text-amber-800 font-semibold">Unverify</button>
                      )}
                      <button type="button" onClick={() => api.transitionAdminDirectoryStatus(b.id, { operational_status: 'TEMPORARILY_CLOSED' }).then(() => loadDirectoryData())} className="px-2 py-1 rounded bg-cream-100 text-espresso font-semibold">Temp Close</button>
                      <button type="button" onClick={() => api.getAdminDirectoryHistory(b.id).then((items) => setDirHistory({ cafeName: b.name, items }))} className="px-2 py-1 rounded bg-cream-100 text-caramel font-semibold">History</button>
                      <button type="button" onClick={() => api.archiveAdminDirectoryBusiness(b.id).then(() => loadDirectoryData())} className="px-2 py-1 rounded bg-rose-50 text-rose-700 font-semibold">Archive</button>
                    </td>
                  </tr>
                ))}
                {dirBusinesses.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-subtext">No directory businesses matched your filters.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {dirHistory && (
            <div className="p-4 rounded-2xl bg-cream-50 border border-latte space-y-2">
              <div className="flex items-center justify-between">
                <strong className="text-xs text-espresso">Status History: {dirHistory.cafeName}</strong>
                <button type="button" onClick={() => setDirHistory(null)} className="text-xs text-caramel font-bold">Close</button>
              </div>
              {dirHistory.items.length === 0 ? (
                <p className="text-xs text-subtext">No status transitions recorded.</p>
              ) : (
                <ul className="space-y-1 text-xs">
                  {dirHistory.items.map((h: any) => (
                    <li key={h.id}>
                      <span className="font-mono">{h.previous_status} → {h.new_status}</span> ({h.changed_by_username || 'system'}) — {h.reason}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
