import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Coffee, ShieldCheck, TrendingUp, MessageSquare, ArrowRight } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { SubscriptionPlansSection, PlanDefinition } from '../../components/business/SubscriptionPlansSection';

export const BusinessLandingPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const handleSelectPlan = (plan: PlanDefinition) => {
    const billingTarget = `/business/billing?plan=${encodeURIComponent(plan.code)}`;
    if (!user) {
      navigate(`/login?redirect=${encodeURIComponent(billingTarget)}`);
    } else {
      navigate(billingTarget);
    }
  };

  return (
    <div className="space-y-14 py-10 pb-12">
      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-cream-200 border border-latte text-xs font-semibold text-espresso">
          <Coffee className="w-3.5 h-3.5 text-caramel" />
          <span>CafeKhoj Merchant Network</span>
        </div>
        <h1 className="font-serif text-4xl sm:text-6xl font-bold text-espresso tracking-tight max-w-3xl mx-auto leading-tight">
          Grow Your Cafe Business Across <span className="italic text-caramel">Jhapa</span>
        </h1>
        <p className="text-sm sm:text-base text-subtext max-w-2xl mx-auto leading-relaxed">
          Put your coffee, ambiance, and menu directly in front of thousands of local coffee lovers, students, and visitors searching for their next favourite spot in Birtamode and Damak.
        </p>
        <div className="flex flex-wrap justify-center gap-4 pt-2">
          <Link
            to="/business/claim"
            className="px-8 py-3.5 rounded-full text-xs sm:text-sm font-bold bg-caramel text-white hover:bg-caramel-600 transition-all shadow-warm flex items-center gap-2"
          >
            <span>Claim Your Free Listing</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/business/billing"
            className="px-8 py-3.5 rounded-full text-xs sm:text-sm font-bold bg-espresso text-cream hover:bg-espresso-700 transition-colors shadow-warm"
          >
            View Pricing & Plans
          </Link>
        </div>
      </section>

      {/* Key Benefits Grid */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div className="bg-white rounded-3xl p-8 border border-latte shadow-warm space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-cream-100 text-caramel flex items-center justify-center font-bold">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <h3 className="font-serif text-xl font-bold text-espresso">Verified Ownership</h3>
            <p className="text-xs text-subtext leading-relaxed">
              Showcase a verified authenticity badge. Prevent impersonation and ensure only authorized managers can edit menus, contact details, and hours.
            </p>
          </div>

          <div className="bg-white rounded-3xl p-8 border border-latte shadow-warm space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-cream-100 text-caramel flex items-center justify-center font-bold">
              <MessageSquare className="w-6 h-6" />
            </div>
            <h3 className="font-serif text-xl font-bold text-espresso">Respond to Reviews</h3>
            <p className="text-xs text-subtext leading-relaxed">
              Thank delighted guests, clarify customer queries, and build long-term local trust with official business response privileges.
            </p>
          </div>

          <div className="bg-white rounded-3xl p-8 border border-latte shadow-warm space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-cream-100 text-caramel flex items-center justify-center font-bold">
              <TrendingUp className="w-6 h-6" />
            </div>
            <h3 className="font-serif text-xl font-bold text-espresso">Actionable Analytics</h3>
            <p className="text-xs text-subtext leading-relaxed">
              Understand how many explorers viewed your cafe profile, clicked for Google Maps directions, or visited your website each week.
            </p>
          </div>
        </div>
      </section>

      {/* Shared Subscription Pricing & Comparison Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <SubscriptionPlansSection onSelectPlan={handleSelectPlan} />
      </section>
    </div>
  );
};
