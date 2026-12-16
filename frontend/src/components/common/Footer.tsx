import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  MapPin,
  ShieldCheck,
  ChevronDown,
  ArrowUpRight,
  Mail,
} from 'lucide-react';

interface FooterSection {
  id: 'explore' | 'locations' | 'business';
  title: string;
  links: { label: string; to: string; isCta?: boolean }[];
}

const FOOTER_SECTIONS: FooterSection[] = [
  {
    id: 'explore',
    title: 'Explore',
    links: [
      { label: 'All Cafes', to: '/explore' },
      { label: 'Interactive Map', to: '/map' },
      { label: 'Specialty Coffee', to: '/categories/coffee-lovers' },
      { label: 'Study with Wi-Fi', to: '/categories/study-session' },
      { label: 'Date Night Spots', to: '/categories/date-night' },
      { label: 'Curated Collections', to: '/collections' },
    ],
  },
  {
    id: 'locations',
    title: 'Discover Jhapa',
    links: [
      { label: 'Cafes in Birtamode', to: '/locations/birtamode' },
      { label: 'Cafes in Damak', to: '/locations/damak' },
      { label: 'Jhapa District Guide', to: '/locations/jhapa' },
      { label: 'Student Friendly Hubs', to: '/collections/study-friendly-birtamode' },
    ],
  },
  {
    id: 'business',
    title: 'For Businesses',
    links: [
      { label: 'Merchant Portal', to: '/business' },
      { label: 'Claim Your Listing', to: '/business/claim', isCta: true },
      { label: 'Plans & Pricing', to: '/business/billing' },
      { label: 'About CafeKhoj', to: '/about' },
      { label: 'Contact Support', to: '/contact' },
    ],
  },
];

export const Footer: React.FC = () => {
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({
    explore: true,
    locations: false,
    business: false,
  });

  const toggleSection = (id: string) => {
    setOpenSections((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <footer className="bg-espresso text-cream-100 border-t border-coffee-700 mt-16 sm:mt-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-12 sm:pt-16 pb-8 sm:pb-10 space-y-8 sm:space-y-10">
        {/* Main 4-Column Desktop Grid + Mobile Stacked Header & Accordions */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-8 lg:gap-10 pb-8 sm:pb-10 border-b border-coffee-700/80">
          {/* Column 1: Brand Identity */}
          <div className="md:col-span-12 lg:col-span-5 space-y-4">
            <Link
              to="/"
              className="inline-flex items-center gap-3 group focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded-xl"
            >
              <img
                src="/logo.png"
                alt="CafeKhoj logo"
                className="w-11 h-11 sm:w-12 sm:h-12 rounded-full object-cover shadow-warm border border-caramel/40 flex-shrink-0 group-hover:scale-105 transition-transform"
              />
              <div>
                <span className="font-serif text-2xl font-bold tracking-tight text-cream block leading-none">
                  Cafe<span className="text-caramel">Khoj</span>
                </span>
                <span className="text-[11px] font-medium text-caramel/90 tracking-wide mt-1 block">
                  Find Your Vibe. Discover Your Cafe.
                </span>
              </div>
            </Link>

            <p className="text-xs sm:text-[13px] text-latte-200 leading-relaxed max-w-md break-words">
              Nepal&apos;s dedicated cafe discovery and community review platform, highlighting specialty brews, study nooks, date-night ambiance, and local artisans across Jhapa District.
            </p>

            {/* Configured Contact / Support Link */}
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <a
                href="mailto:cafekhojnp@gmail.com"
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded-full bg-coffee-700/60 hover:bg-coffee-700 border border-coffee-600/80 text-xs text-cream-100 hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel"
              >
                <Mail className="w-3.5 h-3.5 text-caramel flex-shrink-0" />
                <span>cafekhojnp@gmail.com</span>
              </a>
            </div>
          </div>

          {/* Desktop / Tablet Columns 2, 3, 4 */}
          <div className="hidden md:grid md:col-span-12 lg:col-span-7 md:grid-cols-3 gap-8">
            {FOOTER_SECTIONS.map((section) => (
              <nav key={section.id} aria-label={section.title} className="space-y-3.5">
                <h3 className="font-serif text-sm font-bold text-cream uppercase tracking-wider">
                  {section.title}
                </h3>
                <ul className="space-y-2 text-xs text-latte-200">
                  {section.links.map((item) => (
                    <li key={item.to}>
                      {item.isCta ? (
                        <Link
                          to={item.to}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 -ml-1 rounded-full bg-caramel/15 hover:bg-caramel text-caramel hover:text-white font-semibold border border-caramel/40 transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel"
                        >
                          <span>{item.label}</span>
                          <ArrowUpRight className="w-3.5 h-3.5" />
                        </Link>
                      ) : (
                        <Link
                          to={item.to}
                          className="inline-block py-1 hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
                        >
                          {item.label}
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>

                {section.id === 'locations' && (
                  <div className="pt-2 flex items-start gap-1.5 text-[11px] text-latte-300 leading-snug">
                    <MapPin className="w-3.5 h-3.5 text-caramel flex-shrink-0 mt-0.5" />
                    <span>Birtamode &amp; Jhapa, Koshi Province, Nepal</span>
                  </div>
                )}
              </nav>
            ))}
          </div>

          {/* Mobile Collapsible Accordions (< 768px) */}
          <div className="md:hidden divide-y divide-coffee-700/80 border-t border-b border-coffee-700/80">
            {FOOTER_SECTIONS.map((section) => {
              const isOpen = !!openSections[section.id];
              const panelId = `footer-panel-${section.id}`;
              return (
                <div key={section.id} className="py-1">
                  <button
                    type="button"
                    onClick={() => toggleSection(section.id)}
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    className="w-full min-h-[48px] py-3 flex items-center justify-between text-left font-serif text-sm font-bold text-cream tracking-wide focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded-lg"
                  >
                    <span>{section.title}</span>
                    <ChevronDown
                      className={`w-4 h-4 text-caramel transition-transform duration-200 ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>

                  {isOpen && (
                    <nav id={panelId} aria-label={section.title} className="pb-4 pt-1 space-y-1">
                      <ul className="space-y-1 text-xs text-latte-200">
                        {section.links.map((item) => (
                          <li key={item.to}>
                            {item.isCta ? (
                              <Link
                                to={item.to}
                                className="inline-flex items-center gap-1.5 min-h-[44px] px-4 py-2 my-1 rounded-full bg-caramel/15 hover:bg-caramel text-caramel hover:text-white font-semibold border border-caramel/40 transition-all"
                              >
                                <span>{item.label}</span>
                                <ArrowUpRight className="w-3.5 h-3.5" />
                              </Link>
                            ) : (
                              <Link
                                to={item.to}
                                className="flex items-center min-h-[42px] py-1.5 text-latte-200 hover:text-caramel transition-colors"
                              >
                                {item.label}
                              </Link>
                            )}
                          </li>
                        ))}
                      </ul>

                      {section.id === 'locations' && (
                        <div className="pt-2 flex items-center gap-1.5 text-[11px] text-latte-300">
                          <MapPin className="w-3.5 h-3.5 text-caramel flex-shrink-0" />
                          <span>Birtamode &amp; Jhapa, Koshi Province, Nepal</span>
                        </div>
                      )}
                    </nav>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Trust and Transparency Section */}
        <div className="rounded-2xl bg-coffee-700/40 border border-coffee-600/60 px-4 py-4 sm:px-6 sm:py-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-sage-600/20 border border-sage-400/30 flex items-center justify-center flex-shrink-0">
            <ShieldCheck className="w-4 h-4 text-sage-400" />
          </div>
          <div className="space-y-0.5 text-xs leading-relaxed">
            <p className="font-bold text-cream">Honest, Independent Reviews.</p>
            <p className="text-latte-200">
              Demo records are clearly identified. We believe in transparent cafe discovery and authentic community experiences.
            </p>
          </div>
        </div>

        {/* Secondary Navigation & Copyright */}
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 pt-2 text-xs text-latte-300">
          <nav aria-label="Legal and support" className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Link
              to="/privacy"
              className="py-1 hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
            >
              Privacy Policy
            </Link>
            <span aria-hidden="true" className="text-coffee-500">•</span>
            <Link
              to="/terms"
              className="py-1 hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
            >
              Terms of Service
            </Link>
            <span aria-hidden="true" className="text-coffee-500">•</span>
            <Link
              to="/contact"
              className="py-1 hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
            >
              Contact Support
            </Link>
          </nav>

          <p className="text-[11px] sm:text-xs text-latte-300/90">
            © 2026 CafeKhoj Nepal. All rights reserved.
          </p>
        </div>
      </div>
    </footer>
  );
};
