import React from 'react';
import {
  CheckCircle2,
  Minus,
  Sparkles,
  Award,
  Crown,
  Coffee,
  ArrowRight,
  ShieldCheck,
} from 'lucide-react';
import { SubscriptionPlan } from '../../types';

export interface PlanDefinition {
  code: 'free' | 'featured' | 'premium' | 'business_plus';
  name: string;
  price: number;
  priceFormatted: string;
  periodLabel: string;
  badge?: 'Popular' | 'Best Value';
  recommended?: boolean;
  tagline: string;
  cta: string;
  features: string[];
}

export const CANONICAL_PLANS: PlanDefinition[] = [
  {
    code: 'free',
    name: 'Free Explorer',
    price: 0,
    priceFormatted: '0',
    periodLabel: 'Always Free',
    tagline: 'Essential public presence for every cafe in Jhapa.',
    cta: 'Select Free Explorer',
    features: [
      'Verified public listing.',
      'Basic address and map coordinates.',
      'Operating hours display.',
      'Standard search ranking.',
    ],
  },
  {
    code: 'featured',
    name: 'Featured Showcase',
    price: 500,
    priceFormatted: '500',
    periodLabel: 'Per Month',
    badge: 'Popular',
    tagline: 'Stand out in category searches with rich visuals.',
    cta: 'Select Featured Showcase',
    features: [
      'Everything included in Free Explorer.',
      'Featured showcase badge.',
      'Priority category ranking.',
      'Up to 10 photos.',
      'Directions visibility boost.',
    ],
  },
  {
    code: 'premium',
    name: 'Premium Business',
    price: 1000,
    priceFormatted: '1,000',
    periodLabel: 'Per Month',
    badge: 'Best Value',
    recommended: true,
    tagline: 'Complete digital menu, analytics & customer engagement.',
    cta: 'Select Premium Business',
    features: [
      'Everything included in Featured Showcase.',
      'Digital menu and prices editor.',
      'Official review reply privileges.',
      'Listing views and clicks analytics.',
      'Monthly promotional banner.',
    ],
  },
  {
    code: 'business_plus',
    name: 'Business Plus',
    price: 2000,
    priceFormatted: '2,000',
    periodLabel: 'Per Month',
    tagline: 'Maximum homepage reach & dedicated local support.',
    cta: 'Select Business Plus',
    features: [
      'Everything included in Premium Business.',
      'Homepage hero rotational placement.',
      'Advanced visitor trends.',
      'Custom seasonal promotion badge.',
      'Dedicated Jhapa account manager.',
      'Priority customer support.',
    ],
  },
];

interface ComparisonRow {
  feature: string;
  free: boolean;
  featured: boolean;
  premium: boolean;
  business_plus: boolean;
}

const COMPARISON_ROWS: ComparisonRow[] = [
  { feature: 'Verified public listing', free: true, featured: true, premium: true, business_plus: true },
  { feature: 'Basic address & map coordinates', free: true, featured: true, premium: true, business_plus: true },
  { feature: 'Operating hours display', free: true, featured: true, premium: true, business_plus: true },
  { feature: 'Standard search ranking', free: true, featured: true, premium: true, business_plus: true },
  { feature: 'Featured showcase badge', free: false, featured: true, premium: true, business_plus: true },
  { feature: 'Priority category ranking', free: false, featured: true, premium: true, business_plus: true },
  { feature: 'Up to 10 gallery photos', free: false, featured: true, premium: true, business_plus: true },
  { feature: 'Directions visibility boost', free: false, featured: true, premium: true, business_plus: true },
  { feature: 'Digital menu & prices editor', free: false, featured: false, premium: true, business_plus: true },
  { feature: 'Official review reply privileges', free: false, featured: false, premium: true, business_plus: true },
  { feature: 'Listing views & clicks analytics', free: false, featured: false, premium: true, business_plus: true },
  { feature: 'Monthly promotional banner', free: false, featured: false, premium: true, business_plus: true },
  { feature: 'Homepage hero rotational placement', free: false, featured: false, premium: false, business_plus: true },
  { feature: 'Advanced visitor trends', free: false, featured: false, premium: false, business_plus: true },
  { feature: 'Custom seasonal promotion badge', free: false, featured: false, premium: false, business_plus: true },
  { feature: 'Dedicated Jhapa account manager', free: false, featured: false, premium: false, business_plus: true },
  { feature: 'Priority customer support', free: false, featured: false, premium: false, business_plus: true },
];

interface SubscriptionPlansSectionProps {
  backendPlans?: SubscriptionPlan[];
  activePlanCode?: string | null;
  onSelectPlan: (planDef: PlanDefinition, backendPlan?: SubscriptionPlan) => void;
}

export const SubscriptionPlansSection: React.FC<SubscriptionPlansSectionProps> = ({
  backendPlans = [],
  activePlanCode,
  onSelectPlan,
}) => {
  const getIcon = (code: PlanDefinition['code']) => {
    switch (code) {
      case 'free':
        return <Coffee className="w-5 h-5 text-caramel" />;
      case 'featured':
        return <Sparkles className="w-5 h-5 text-caramel" />;
      case 'premium':
        return <Award className="w-5 h-5 text-white" />;
      case 'business_plus':
        return <Crown className="w-5 h-5 text-caramel" />;
    }
  };

  return (
    <div className="space-y-14">
      {/* Header */}
      <div className="text-center max-w-3xl mx-auto space-y-3 px-2">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-cream-200/90 border border-latte text-xs font-bold uppercase tracking-wider text-espresso">
          <ShieldCheck className="w-3.5 h-3.5 text-caramel" />
          <span>Jhapa Merchant Plans</span>
        </div>
        <h2 className="font-serif text-3xl sm:text-4xl lg:text-5xl font-bold text-espresso tracking-tight leading-tight">
          Transparent Investment. Plans Built for Local Cafes.
        </h2>
        <p className="text-sm sm:text-base text-subtext leading-relaxed max-w-2xl mx-auto">
          Choose the right plan to grow your cafe's visibility, attract more customers, and build your digital presence with CafeKhoj.
        </p>
      </div>

      {/* 4 Aligned Pricing Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6 items-stretch">
        {CANONICAL_PLANS.map((plan) => {
          const matchedBackend = backendPlans.find((bp) => bp.code === plan.code);
          const isCurrentActive = activePlanCode === plan.code;
          const isRecommended = !!plan.recommended;

          return (
            <div
              key={plan.code}
              className={`relative rounded-3xl p-6 sm:p-7 flex flex-col justify-between transition-all duration-300 hover:-translate-y-1.5 ${
                isRecommended
                  ? 'bg-espresso text-cream border-2 border-caramel shadow-warm-xl ring-4 ring-caramel/20'
                  : 'bg-white text-espresso border border-latte shadow-warm hover:shadow-warm-lg hover:border-caramel/50'
              }`}
            >
              <div>
                {/* Top Row: Icon + Badge */}
                <div className="flex items-center justify-between gap-2 mb-4 min-h-[36px]">
                  <div
                    className={`w-10 h-10 rounded-2xl flex items-center justify-center shadow-xs ${
                      isRecommended ? 'bg-caramel text-white' : 'bg-cream-100 text-espresso'
                    }`}
                  >
                    {getIcon(plan.code)}
                  </div>

                  {plan.badge && (
                    <span
                      className={`px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider shadow-xs ${
                        plan.badge === 'Best Value'
                          ? 'bg-caramel text-white'
                          : 'bg-amber-100 text-amber-900 border border-amber-300'
                      }`}
                    >
                      {plan.badge}
                    </span>
                  )}

                  {isCurrentActive && (
                    <span className="px-2.5 py-1 rounded-full text-[10px] font-bold uppercase bg-emerald-100 text-emerald-800 border border-emerald-300">
                      Current Plan
                    </span>
                  )}
                </div>

                {/* Title & Tagline */}
                <h3 className={`font-serif text-xl font-bold ${isRecommended ? 'text-cream' : 'text-espresso'}`}>
                  {plan.name}
                </h3>
                <p className={`text-xs mt-1 leading-relaxed min-h-[34px] ${isRecommended ? 'text-latte-200' : 'text-subtext'}`}>
                  {plan.tagline}
                </p>

                {/* Price */}
                <div className={`mt-5 pb-5 border-b flex items-baseline gap-1.5 ${isRecommended ? 'border-coffee-600' : 'border-latte/60'}`}>
                  <span className={`text-xs font-bold uppercase ${isRecommended ? 'text-caramel' : 'text-subtext'}`}>
                    NPR
                  </span>
                  <span className={`font-serif text-3xl sm:text-4xl font-bold tracking-tight ${isRecommended ? 'text-white' : 'text-espresso'}`}>
                    {plan.priceFormatted}
                  </span>
                  <span className={`text-xs font-medium ${isRecommended ? 'text-latte-200' : 'text-subtext'}`}>
                    / {plan.periodLabel}
                  </span>
                </div>

                {/* Feature List */}
                <ul className="mt-5 space-y-3 text-xs">
                  {plan.features.map((feat, idx) => (
                    <li key={idx} className="flex items-start gap-2.5">
                      <CheckCircle2
                        className={`w-4 h-4 flex-shrink-0 mt-0.5 ${
                          isRecommended ? 'text-caramel' : 'text-emerald-600'
                        }`}
                      />
                      <span className={isRecommended ? 'text-cream-100 leading-relaxed' : 'text-espresso-700 leading-relaxed'}>
                        {feat}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* CTA Button */}
              <button
                type="button"
                onClick={() => onSelectPlan(plan, matchedBackend)}
                className={`mt-8 w-full min-h-[46px] py-3 px-4 rounded-full text-xs font-bold transition-all flex items-center justify-center gap-2 shadow-warm active:scale-[0.98] ${
                  isRecommended
                    ? 'bg-caramel text-white hover:bg-caramel-600'
                    : plan.code === 'free'
                    ? 'bg-cream-200 text-espresso hover:bg-latte-200 border border-latte'
                    : 'bg-espresso text-cream hover:bg-espresso-700'
                }`}
              >
                <span>{isCurrentActive ? `Active: ${plan.name}` : plan.cta}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          );
        })}
      </div>

      {/* Growth Callout Banner Below Cards */}
      <div className="rounded-3xl bg-gradient-to-r from-cream-200/90 via-cream-100 to-cream-200/90 border border-latte p-6 sm:p-8 text-center space-y-2 shadow-warm">
        <h3 className="font-serif text-xl sm:text-2xl font-bold text-espresso">
          Grow Your Cafe with CafeKhoj
        </h3>
        <p className="text-xs sm:text-sm text-subtext max-w-2xl mx-auto leading-relaxed">
          Whether you're a small local cafe or an established restaurant, CafeKhoj provides the tools and visibility you need to reach more customers across Jhapa.
        </p>
      </div>

      {/* Feature Comparison Table */}
      <section className="bg-white rounded-3xl p-5 sm:p-8 border border-latte shadow-warm space-y-6">
        <div className="text-center sm:text-left space-y-1">
          <span className="text-[11px] font-bold uppercase tracking-wider text-caramel">Side-by-Side Breakdown</span>
          <h3 className="font-serif text-2xl sm:text-3xl font-bold text-espresso">
            Compare Subscription Benefits
          </h3>
        </div>

        <div className="overflow-x-auto -mx-2 px-2">
          <table className="w-full min-w-[640px] text-xs text-left border-collapse">
            <thead>
              <tr className="border-b-2 border-latte text-espresso">
                <th className="py-3.5 pr-4 font-bold uppercase tracking-wider text-[11px] text-subtext">
                  Feature
                </th>
                <th className="py-3.5 px-3 text-center font-serif text-sm font-bold">
                  Free Explorer
                  <div className="text-[10px] font-sans font-semibold text-subtext">NPR 0</div>
                </th>
                <th className="py-3.5 px-3 text-center font-serif text-sm font-bold">
                  Featured Showcase
                  <div className="text-[10px] font-sans font-semibold text-caramel">NPR 500/mo</div>
                </th>
                <th className="py-3.5 px-3 text-center font-serif text-sm font-bold bg-cream-100/80 rounded-t-2xl">
                  Premium Business
                  <div className="text-[10px] font-sans font-bold text-caramel">NPR 1,000/mo • Best Value</div>
                </th>
                <th className="py-3.5 px-3 text-center font-serif text-sm font-bold">
                  Business Plus
                  <div className="text-[10px] font-sans font-semibold text-subtext">NPR 2,000/mo</div>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-latte/50">
              {COMPARISON_ROWS.map((row) => (
                <tr key={row.feature} className="hover:bg-cream-50/70 transition-colors">
                  <td className="py-3 pr-4 font-medium text-espresso">{row.feature}</td>
                  {(['free', 'featured', 'premium', 'business_plus'] as const).map((key) => {
                    const included = row[key];
                    return (
                      <td
                        key={key}
                        className={`py-3 px-3 text-center ${key === 'premium' ? 'bg-cream-50/80' : ''}`}
                      >
                        {included ? (
                          <CheckCircle2
                            className="w-4 h-4 text-emerald-600 mx-auto"
                            aria-label="Included"
                          />
                        ) : (
                          <Minus
                            className="w-4 h-4 text-gray-300 mx-auto"
                            aria-label="Not included"
                          />
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
