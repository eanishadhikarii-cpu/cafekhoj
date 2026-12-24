import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Building,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Clock,
  ShieldCheck,
  Calendar,
} from 'lucide-react';
import { api } from '../../services/api';
import { SubscriptionPlan, Cafe } from '../../types';
import { useAuth } from '../../context/AuthContext';
import {
  SubscriptionPlansSection,
  CANONICAL_PLANS,
  PlanDefinition,
} from '../../components/business/SubscriptionPlansSection';

export const BusinessBillingPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [plans, setPlans] = useState<SubscriptionPlan[]>([]);
  const [cafes, setCafes] = useState<Cafe[]>([]);
  const [selectedCafeId, setSelectedCafeId] = useState<number>(0);
  const [subscriptionStatus, setSubscriptionStatus] = useState<any>(null);

  const [selectedPlanDef, setSelectedPlanDef] = useState<PlanDefinition | null>(null);
  const [selectedBackendPlan, setSelectedBackendPlan] = useState<SubscriptionPlan | null>(null);
  const [paymentMethodIntent, setPaymentMethodIntent] = useState('Fonepay Direct QR');
  const [notes, setNotes] = useState('');
  const [inquiryResult, setInquiryResult] = useState<any>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    api.getSubscriptionPlans().then(setPlans).catch(console.error);

    if (user) {
      api
        .getBusinessDashboard()
        .then((dashData) => {
          const managed = dashData?.managed_cafes || [];
          setCafes(managed);
          if (managed.length > 0) setSelectedCafeId(managed[0].id);
        })
        .catch(() => {});
    }
  }, [user]);

  // Fetch subscription status when selected cafe changes
  useEffect(() => {
    if (!user || !selectedCafeId) {
      setSubscriptionStatus(null);
      return;
    }
    api
      .getCafeSubscriptionStatus(selectedCafeId)
      .then(setSubscriptionStatus)
      .catch(() => setSubscriptionStatus(null));
  }, [user, selectedCafeId]);

  // Restore preserved ?plan=... selection once user is authenticated and plans are loaded
  useEffect(() => {
    const planCode = searchParams.get('plan');
    if (!user || !planCode || selectedPlanDef) return;
    const def = CANONICAL_PLANS.find((p) => p.code === planCode);
    if (def) {
      const matched = plans.find((bp) => bp.code === def.code) || null;
      setSelectedPlanDef(def);
      setSelectedBackendPlan(matched);
      setInquiryResult(null);
      setErrorMsg(null);
    }
  }, [user, searchParams, plans]);

  const handleSelectPlan = (planDef: PlanDefinition, backendPlan?: SubscriptionPlan) => {
    // 1. Check authentication — redirect to login preserving selected plan
    if (!user) {
      const target = `/business/billing?plan=${encodeURIComponent(planDef.code)}`;
      navigate(`/login?redirect=${encodeURIComponent(target)}`);
      return;
    }

    setErrorMsg(null);
    setInquiryResult(null);
    setSelectedPlanDef(planDef);
    setSelectedBackendPlan(backendPlan || plans.find((bp) => bp.code === planDef.code) || null);
  };

  const handleCloseModal = () => {
    setSelectedPlanDef(null);
    setSelectedBackendPlan(null);
    setInquiryResult(null);
    setErrorMsg(null);
    if (searchParams.has('plan')) {
      const next = new URLSearchParams(searchParams);
      next.delete('plan');
      setSearchParams(next, { replace: true });
    }
  };

  const handleConfirmSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPlanDef || !selectedCafeId) return;

    if (!selectedBackendPlan) {
      setErrorMsg(
        'Subscription plans are not yet initialized in the database. Please run seed_cafekhoj or contact an administrator.'
      );
      return;
    }

    try {
      setIsSubmitting(true);
      setErrorMsg(null);
      const res = Number(selectedBackendPlan.price) > 0
        ? await api.submitSubscriptionRequest({
            cafe_id: selectedCafeId,
            plan_id: selectedBackendPlan.id,
            request_type: activeSub ? 'renewal' : 'new',
            payment_method: paymentMethodIntent,
            reason: notes.trim(),
          })
        : await api.inquireSubscription({
            cafe_id: selectedCafeId,
            plan_id: selectedBackendPlan.id,
            payment_method_intent: 'Free Plan',
            notes: notes.trim(),
          });
      setInquiryResult(res);

      // Refresh active/pending status
      const updatedStatus = await api.getCafeSubscriptionStatus(selectedCafeId).catch(() => null);
      if (updatedStatus) setSubscriptionStatus(updatedStatus);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to process subscription request.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const activeSub = subscriptionStatus?.active_subscription;
  const pendingSub = subscriptionStatus?.pending_subscription;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-10">
      {/* Cafe Selector & Current Subscription Status (for signed-in operators) */}
      {user && cafes.length > 0 && (
        <div className="bg-white rounded-3xl p-5 sm:p-6 border border-latte shadow-warm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <Building className="w-4 h-4 text-caramel flex-shrink-0" />
              <span className="text-xs font-bold text-espresso">Applying plan to cafe:</span>
            </div>
            <select
              value={selectedCafeId}
              onChange={(e) => setSelectedCafeId(Number(e.target.value))}
              className="px-3.5 py-2 rounded-xl border border-latte bg-cream-50 text-xs font-bold text-espresso focus:outline-none focus:border-caramel"
            >
              {cafes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.location?.city})
                </option>
              ))}
            </select>
          </div>

          {(activeSub || pendingSub) && (
            <div className="pt-3 border-t border-latte/50 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {activeSub && (
                <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    <span>Active Plan: {activeSub.plan?.name}</span>
                  </div>
                  <div className="text-[11px] text-emerald-800 flex flex-wrap gap-x-4 gap-y-1">
                    {activeSub.started_at && (
                      <span className="inline-flex items-center gap-1">
                        <Calendar className="w-3 h-3" />
                        Started: {new Date(activeSub.started_at).toLocaleDateString()}
                      </span>
                    )}
                    <span>
                      Expiry: {activeSub.ends_at ? new Date(activeSub.ends_at).toLocaleDateString() : 'Never (Always Free)'}
                    </span>
                  </div>
                </div>
              )}

              {pendingSub && (
                <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold">
                    <Clock className="w-4 h-4 text-amber-600" />
                    <span>Pending Verification: {pendingSub.plan?.name}</span>
                  </div>
                  <p className="text-[11px] font-mono text-amber-800">
                    Ref: {pendingSub.payment_reference}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Pricing Cards + Growth Banner + Comparison Table */}
      <SubscriptionPlansSection
        backendPlans={plans}
        activePlanCode={activeSub?.plan?.code || null}
        onSelectPlan={handleSelectPlan}
      />

      {/* Confirmation & Activation Modal */}
      {selectedPlanDef && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-espresso/60 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-3xl p-6 sm:p-8 border border-latte shadow-warm-xl max-w-lg w-full space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="space-y-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-caramel">
                Confirm Subscription Selection
              </span>
              <h3 className="font-serif text-2xl font-bold text-espresso">
                {selectedPlanDef.name} — NPR {selectedPlanDef.priceFormatted}
              </h3>
              <p className="text-xs text-subtext">{selectedPlanDef.periodLabel}</p>
            </div>

            {cafes.length === 0 ? (
              <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-xs space-y-3">
                <div className="flex items-center gap-2 font-bold">
                  <AlertCircle className="w-4 h-4 text-amber-600 flex-shrink-0" />
                  <span>No Managed Cafe Linked Yet</span>
                </div>
                <p className="leading-relaxed">
                  You need an approved or registered cafe listing before applying a subscription plan.
                </p>
                <div className="flex flex-wrap gap-2 pt-1">
                  <Link
                    to="/business/claim"
                    className="px-4 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600"
                  >
                    Claim or Register Cafe
                  </Link>
                  <button
                    type="button"
                    onClick={handleCloseModal}
                    className="px-4 py-2 rounded-full text-xs font-semibold bg-white border border-latte text-espresso"
                  >
                    Close
                  </button>
                </div>
              </div>
            ) : inquiryResult ? (
              <div className="space-y-4 py-2">
                <div
                  className={`p-4 rounded-2xl border text-left space-y-2 text-xs ${
                    inquiryResult.status === 'active'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-amber-50 border-amber-200 text-amber-900'
                  }`}
                >
                  <p className="font-bold uppercase">
                    Status: {String(inquiryResult.status || 'PENDING').replace('_', ' ')}
                  </p>
                  <p className="leading-relaxed">{inquiryResult.message || `Request ${inquiryResult.request_reference} received. An administrator will verify payment and activate your plan.`}</p>
                  {(inquiryResult.subscription?.payment_reference || inquiryResult.request_reference) && (
                    <p className="text-[11px] font-mono bg-white/80 p-2 rounded-lg border border-latte/50">
                      Reference Code: {inquiryResult.subscription?.payment_reference || inquiryResult.request_reference}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={handleCloseModal}
                  className="w-full py-2.5 rounded-full text-xs font-bold bg-espresso text-cream hover:bg-espresso-700"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleConfirmSubscription} className="space-y-4">
                <div className="p-4 rounded-2xl bg-cream-100/80 border border-latte text-xs text-espresso space-y-1.5">
                  <div className="flex justify-between font-bold">
                    <span>Selected Plan:</span>
                    <span>{selectedPlanDef.name}</span>
                  </div>
                  <div className="flex justify-between font-bold">
                    <span>Price:</span>
                    <span className="text-caramel">
                      NPR {selectedPlanDef.priceFormatted} ({selectedPlanDef.periodLabel})
                    </span>
                  </div>
                  {selectedPlanDef.price === 0 ? (
                    <p className="text-subtext pt-1 leading-relaxed">
                      Free Explorer will be activated immediately at zero cost. Any active paid plan on this cafe will be downgraded to Free Explorer.
                    </p>
                  ) : (
                    <p className="text-subtext pt-1 leading-relaxed flex items-start gap-1.5">
                      <ShieldCheck className="w-4 h-4 text-caramel flex-shrink-0 mt-0.5" />
                      <span>
                        Automated online payment gateway is not configured. Submitting will create a <strong>Pending Payment Verification</strong> request for direct Nepal settlement before activation.
                      </span>
                    </p>
                  )}
                </div>

                {errorMsg && (
                  <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 flex-shrink-0" />
                    <span>{errorMsg}</span>
                  </div>
                )}

                {selectedPlanDef.price > 0 && (
                  <>
                    <div>
                      <label className="block text-xs font-bold uppercase text-espresso mb-1">
                        Preferred Settlement Method
                      </label>
                      <select
                        value={paymentMethodIntent}
                        onChange={(e) => setPaymentMethodIntent(e.target.value)}
                        className="w-full text-xs p-3 rounded-xl border border-latte bg-cream-50/50 text-espresso"
                      >
                        <option value="Fonepay Direct QR">Fonepay Direct QR</option>
                        <option value="eSewa / Khalti Corporate Transfer">eSewa / Khalti Corporate Transfer</option>
                        <option value="Institutional Bank Wire">Institutional Bank Wire</option>
                      </select>
                    </div>

                    <div>
                      <label className="block text-xs font-bold uppercase text-espresso mb-1">
                        Additional Instructions or VAT/PAN Notes
                      </label>
                      <textarea
                        rows={2}
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        placeholder="Enter VAT/PAN details or preferred contact time..."
                        className="w-full text-xs p-3 rounded-xl border border-latte bg-cream-50/50 text-espresso resize-none"
                      />
                    </div>
                  </>
                )}

                <div className="flex flex-col-reverse sm:flex-row justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={handleCloseModal}
                    className="min-h-[42px] px-5 py-2 rounded-full text-xs font-semibold text-subtext hover:bg-cream-100"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="min-h-[42px] px-6 py-2 rounded-full text-xs font-bold bg-caramel text-white hover:bg-caramel-600 shadow-warm flex items-center justify-center gap-1.5"
                  >
                    {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>
                      {selectedPlanDef.price === 0
                        ? 'Confirm & Activate Free Plan'
                        : 'Confirm & Submit Request'}
                    </span>
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
