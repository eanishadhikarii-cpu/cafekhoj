import React from 'react';
import { Link } from 'react-router-dom';
import { Mail, MapPin, ShieldCheck } from 'lucide-react';
import styles from './Footer.module.css';

const FOOTER_COLUMNS = [
  {
    title: 'Explore',
    links: [
      { label: 'All Places', to: '/explore' },
      { label: 'Interactive Map', to: '/map' },
      { label: 'Specialty Coffee', to: '/categories/coffee-lovers' },
      { label: 'Study with Wi-Fi', to: '/categories/study-session' },
      { label: 'Date Night Spots', to: '/categories/date-night' },
    ],
  },
  {
    title: 'Discover Jhapa',
    links: [
      { label: 'Places in Birtamode', to: '/locations/birtamode' },
      { label: 'Places in Damak', to: '/locations/damak' },
      { label: 'Jhapa District Guide', to: '/locations/jhapa' },
      { label: 'Curated Collections', to: '/collections' },
    ],
  },
  {
    title: 'For Businesses',
    links: [
      { label: 'List Your Business', to: '/business', isCta: true },
      { label: 'Claim Your Listing', to: '/business/claim' },
      { label: 'Plans & Pricing', to: '/business/billing' },
      { label: 'About CafeKhoj', to: '/about' },
      { label: 'Contact Support', to: '/contact' },
    ],
  },
];

export const Footer: React.FC = () => {
  return (
    <footer className={styles.footer}>
      <div className={styles.container}>
        <div className={styles.grid}>
          <div className={styles.brandCol}>
            <Link to="/" className={`${styles.brandLink} ck-focus-ring`}>
              <img src="/logo.png" alt="CafeKhoj logo" className={styles.logo} />
              <div>
                <span className={styles.brandName}>
                  Cafe<span className={styles.brandAccent}>Khoj</span>
                </span>
                <span className={styles.tagline}>Find Your Vibe. Discover Your Cafe.</span>
              </div>
            </Link>
            <p className={styles.desc}>
              Discover cafes, restaurants, bakeries, chiya pasals, and local food spots across Birtamode, Damak, and Jhapa.
            </p>
            <a href="mailto:cafekhojnp@gmail.com" className={`${styles.contactLink} ck-focus-ring`}>
              <Mail size={14} color="#E89B50" aria-hidden="true" />
              <span>cafekhojnp@gmail.com</span>
            </a>
          </div>

          {FOOTER_COLUMNS.map((col) => (
            <div key={col.title}>
              <h2 className={styles.colHeading}>{col.title}</h2>
              <ul className={styles.linkList}>
                {col.links.map((item) => (
                  <li key={item.to}>
                    <Link
                      to={item.to}
                      className={`${styles.footerLink} ${item.isCta ? styles.ctaLink : ''} ck-focus-ring`}
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className={styles.trustStrip}>
          <div className={styles.trustItem}>
            <ShieldCheck size={15} color="#E89B50" aria-hidden="true" />
            <span>Honest, independent reviews. Unverified, Claimed, and Verified statuses are clearly labeled.</span>
          </div>
          <div className={styles.trustItem}>
            <MapPin size={14} color="#E89B50" aria-hidden="true" />
            <span>Birtamode &amp; Damak, Jhapa, Nepal</span>
          </div>
        </div>

        <div className={styles.bottomBar}>
          <span>© 2026 CafeKhoj Nepal. All rights reserved.</span>
          <div className={styles.legalLinks}>
            <Link to="/privacy" className={`${styles.footerLink} ck-focus-ring`}>Privacy Policy</Link>
            <Link to="/terms" className={`${styles.footerLink} ck-focus-ring`}>Terms of Service</Link>
            <Link to="/contact" className={`${styles.footerLink} ck-focus-ring`}>Contact</Link>
          </div>
        </div>
      </div>
    </footer>
  );
};
