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
    explore: false,
    locations: false,
    business: false,
  });

  const toggleSection = (id: string) => {
    setOpenSections((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <footer className="bg-espresso text-cream-100 border-t border-coffee-700/80 mt-4">
      <div className="max-w-[1200px] mx-auto px-4 sm:px-6 pt-9 pb-7 sm:pt-10 sm:pb-8">
        {/* Main 4-Column Desktop Grid & Mobile Stacked Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 pb-6 border-b border-coffee-700/70 items-start">
          {/* Column 1: Brand */}
          <div className="lg:col-span-4 space-y-2.5">
            <Link
              to="/"
              className="inline-flex items-center gap-2.5 group focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded-lg"
            >
              <img
                src="/logo.png"
                alt="CafeKhoj logo"
                className="w-9 h-9 rounded-full object-cover border border-caramel/40 flex-shrink-0 group-hover:scale-105 transition-transform"
              />
              <div>
                <span className="font-serif text-lg font-bold tracking-tight text-cream block leading-none">
                  Cafe<span className="text-caramel">Khoj</span>
                </span>
                <span className="text-[11px] font-medium text-caramel tracking-wide mt-0.5 block">
                  Find Your Vibe. Discover Your Cafe.
                </span>
              </div>
            </Link>

            <p className="text-xs text-latte-200 leading-relaxed max-w-xs break-words">
              Discover specialty coffee, cozy study spaces and hidden gems across Jhapa.
            </p>

            <div className="pt-0.5">
              <a
                href="mailto:cafekhojnp@gmail.com"
                className="inline-flex items-center gap-1.5 text-xs text-latte-200 hover:text-caramel transition-colors whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
              >
                <Mail className="w-3.5 h-3.5 text-caramel flex-shrink-0" />
                <span>cafekhojnp@gmail.com</span>
              </a>
            </div>
          </div>

          {/* Desktop / Tablet Columns 2, 3, 4 */}
          <div className="hidden md:grid lg:col-span-8 md:grid-cols-3 gap-6 lg:gap-8">
            {FOOTER_SECTIONS.map((section) => (
              <nav key={section.id} aria-label={section.title} className="space-y-2.5">
                <h3 className="font-serif text-xs font-bold text-cream uppercase tracking-wider">
                  {section.title}
                </h3>
                <ul className="space-y-1.5 text-xs text-latte-200">
                  {section.links.map((item) => (
                    <li key={item.to}>
                      {item.isCta ? (
                        <Link
                          to={item.to}
                          className="inline-flex items-center gap-1 text-caramel hover:text-white font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
                        >
                          <span>{item.label}</span>
                          <ArrowUpRight className="w-3 h-3" />
                        </Link>
                      ) : (
                        <Link
                          to={item.to}
                          className="inline-block hover:text-caramel transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
                        >
                          {item.label}
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>

                {section.id === 'locations' && (
                  <div className="pt-1 flex items-center gap-1.5 text-[11px] text-latte-300">
                    <MapPin className="w-3 h-3 text-caramel flex-shrink-0" />
                    <span>Birtamode &amp; Jhapa, Koshi Province, Nepal</span>
                  </div>
                )}
              </nav>
            ))}
          </div>

          {/* Mobile Compact Collapsible Accordions (< 768px) */}
          <div className="md:hidden divide-y divide-coffee-700/70 border-t border-coffee-700/70">
            {FOOTER_SECTIONS.map((section) => {
              const isOpen = !!openSections[section.id];
              const panelId = `footer-panel-${section.id}`;
              return (
                <div key={section.id}>
                  <button
                    type="button"
                    onClick={() => toggleSection(section.id)}
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    className="w-full min-h-[44px] py-2 flex items-center justify-between text-left font-serif text-xs font-bold uppercase tracking-wider text-cream focus:outline-none focus-visible:ring-2 focus-visible:ring-caramel rounded"
                  >
                    <span>{section.title}</span>
                    <ChevronDown
                      className={`w-4 h-4 text-caramel transition-transform duration-200 ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>

                  {isOpen && (
                    <nav id={panelId} aria-label={section.title} className="pb-3 pt-0.5 space-y-1">
                      <ul className="space-y-1 text-xs text-latte-200">
                        {section.links.map((item) => (
                          <li key={item.to}>
                            <Link
                              to={item.to}
                              className={`flex items-center min-h-[36px] py-1 transition-colors ${
                                item.isCta
                                  ? 'text-caramel font-semibold hover:text-white gap-1'
                                  : 'text-latte-200 hover:text-caramel'
                              }`}
                            >
                              <span>{item.label}</span>
                              {item.isCta && <ArrowUpRight className="w-3 h-3" />}
                            </Link>
                          </li>
                        ))}
                      </ul>

                      {section.id === 'locations' && (
                        <div className="pt-1 flex items-center gap-1.5 text-[11px] text-latte-300">
                          <MapPin className="w-3 h-3 text-caramel flex-shrink-0" />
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

        {/* Compact Trust Strip */}
        <div className="py-3 border-b border-coffee-700/70 flex items-center gap-2 text-[11px] text-latte-200">
          <ShieldCheck className="w-3.5 h-3.5 text-sage-400 flex-shrink-0" />
          <p className="leading-snug">
            <span className="font-semibold text-cream">Honest, Independent Reviews.</span>{' '}
            Demo records are clearly identified.
          </p>
        </div>

        {/* Compact Bottom Bar */}
        <div className="pt-4 flex flex-col-reverse sm:flex-row items-start sm:items-center justify-between gap-2.5 text-[11px] text-latte-300">
          <p>© 2026 CafeKhoj Nepal. All rights reserved.</p>

          <nav aria-label="Legal and support" className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <Link to="/privacy" className="hover:text-caramel transition-colors">
              Privacy Policy
            </Link>
            <span aria-hidden="true" className="text-coffee-500">|</span>
            <Link to="/terms" className="hover:text-caramel transition-colors">
              Terms of Service
            </Link>
            <span aria-hidden="true" className="text-coffee-500">|</span>
            <Link to="/contact" className="hover:text-caramel transition-colors">
              Contact Support
            </Link>
          </nav>
        </div>
      </div>
    </footer>
  );
};
