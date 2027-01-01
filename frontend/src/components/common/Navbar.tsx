import React, { useState, useEffect } from 'react';
import { Link, useLocation as useRouterLocation, useNavigate } from 'react-router-dom';
import {
  MapPin, Search, Heart, User as UserIcon, Menu, X,
  ChevronDown, PlusCircle, ShieldCheck, LayoutDashboard, LogOut
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLocation } from '../../context/LocationContext';
import styles from './Navbar.module.css';

export const Navbar: React.FC<{ onOpenSearch?: () => void }> = ({ onOpenSearch }) => {
  const { user, logout, isAdmin, isBusiness } = useAuth();
  const { selectedCity, setSelectedCity, locations } = useLocation();
  const routerLocation = useRouterLocation();
  const navigate = useNavigate();

  const [isScrolled, setIsScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [locationDropdownOpen, setLocationDropdownOpen] = useState(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);

  useEffect(() => {
    const handleScroll = () => setIsScrolled(window.scrollY > 16);
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  useEffect(() => {
    document.body.style.overflow = mobileMenuOpen ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [mobileMenuOpen]);

  useEffect(() => {
    setMobileMenuOpen(false);
    setLocationDropdownOpen(false);
    setUserDropdownOpen(false);
  }, [routerLocation.pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileMenuOpen(false);
        setLocationDropdownOpen(false);
        setUserDropdownOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const navLinks = [
    { label: 'Explore', path: '/explore' },
    { label: 'Map', path: '/map' },
    { label: 'Categories', path: '/categories/coffee-lovers' },
    { label: 'Locations', path: `/locations/${selectedCity.toLowerCase()}` },
  ];

  const uniqueCities = Array.from(new Set(locations.map((l) => l.city))).filter(Boolean);
  if (!uniqueCities.includes('Birtamode')) uniqueCities.unshift('Birtamode');
  if (!uniqueCities.includes('Damak')) uniqueCities.push('Damak');

  const handleMobileNav = (path: string) => {
    setMobileMenuOpen(false);
    navigate(path);
  };

  return (
    <>
      <header className={`${styles.header} ${isScrolled ? styles.headerScrolled : ''}`}>
        <div className={styles.inner}>
          <div className={styles.brandGroup}>
            <Link to="/" className={`${styles.brandLink} ck-focus-ring`}>
              <img src="/logo.png" alt="CafeKhoj logo" className={styles.logoImg} />
              <div>
                <span className={styles.brandTitle}>
                  Cafe<span className={styles.brandAccent}>Khoj</span>
                </span>
                <span className={styles.brandSub}>Jhapa, Nepal</span>
              </div>
            </Link>

            <div className={styles.dropdownWrap}>
              <button
                type="button"
                aria-expanded={locationDropdownOpen}
                onClick={() => setLocationDropdownOpen((v) => !v)}
                className={`${styles.cityBtn} ck-focus-ring`}
              >
                <MapPin size={15} color="var(--ck-primary)" aria-hidden="true" />
                <span>{selectedCity}</span>
                <ChevronDown size={14} aria-hidden="true" />
              </button>

              {locationDropdownOpen && (
                <div className={styles.dropdownMenu} role="menu">
                  <div className={styles.dropdownLabel}>Select Market</div>
                  {uniqueCities.map((city) => (
                    <button
                      key={city}
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setSelectedCity(city);
                        setLocationDropdownOpen(false);
                      }}
                      className={`${styles.dropdownItem} ${selectedCity === city ? styles.dropdownItemActive : ''}`}
                    >
                      <span>{city}</span>
                      {selectedCity === city && <span aria-hidden="true">✓</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <nav className={styles.navLinks} aria-label="Primary navigation">
            {navLinks.map((link) => {
              const active = routerLocation.pathname.startsWith(link.path);
              return (
                <Link
                  key={link.path}
                  to={link.path}
                  className={`${styles.navLink} ${active ? styles.navLinkActive : ''} ck-focus-ring`}
                >
                  {link.label}
                </Link>
              );
            })}
          </nav>

          <div className={styles.actions}>
            <button
              type="button"
              onClick={onOpenSearch}
              aria-label="Search places"
              className={`${styles.searchTrigger} ck-focus-ring`}
            >
              <Search size={16} aria-hidden="true" />
              <span className={styles.searchTriggerText}>Search...</span>
            </button>

            <Link
              to="/profile/favourites"
              aria-label="Saved places"
              className={`${styles.iconBtn} ck-focus-ring`}
            >
              <Heart size={18} aria-hidden="true" />
            </Link>

            <Link to="/business" className={`${styles.businessCta} ck-focus-ring`}>
              <PlusCircle size={15} aria-hidden="true" />
              <span>For Businesses</span>
            </Link>

            {user ? (
              <div className={styles.dropdownWrap} style={{ display: 'block' }}>
                <button
                  type="button"
                  aria-expanded={userDropdownOpen}
                  onClick={() => setUserDropdownOpen((v) => !v)}
                  className={`${styles.cityBtn} ck-focus-ring`}
                >
                  <UserIcon size={15} aria-hidden="true" />
                  <span>{user.first_name || user.username}</span>
                  <ChevronDown size={14} aria-hidden="true" />
                </button>

                {userDropdownOpen && (
                  <div className={`${styles.dropdownMenu} ${styles.dropdownRight}`} role="menu">
                    {isAdmin && (
                      <Link to="/admin" className={styles.dropdownItem} role="menuitem">
                        <span>Admin Dashboard</span>
                        <ShieldCheck size={15} aria-hidden="true" />
                      </Link>
                    )}
                    {isBusiness && (
                      <Link to="/business/dashboard" className={styles.dropdownItem} role="menuitem">
                        <span>Business Portal</span>
                        <LayoutDashboard size={15} aria-hidden="true" />
                      </Link>
                    )}
                    <Link to="/profile" className={styles.dropdownItem} role="menuitem">
                      <span>My Profile</span>
                      <UserIcon size={15} aria-hidden="true" />
                    </Link>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        logout();
                        setUserDropdownOpen(false);
                        navigate('/');
                      }}
                      className={styles.dropdownItem}
                    >
                      <span>Sign Out</span>
                      <LogOut size={15} aria-hidden="true" />
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <Link to="/login" className={`${styles.loginBtn} ck-focus-ring`}>
                Sign In
              </Link>
            )}

            <button
              type="button"
              aria-label="Open menu"
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen(true)}
              className={`${styles.mobileMenuBtn} ck-focus-ring`}
            >
              <Menu size={20} aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      {mobileMenuOpen && (
        <div
          className={styles.mobileDrawerBackdrop}
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileMenuOpen(false);
          }}
        >
          <div className={styles.mobileDrawer}>
            <div className={styles.mobileHeader}>
              <span className={styles.brandTitle}>
                Cafe<span className={styles.brandAccent}>Khoj</span>
              </span>
              <button
                type="button"
                aria-label="Close menu"
                onClick={() => setMobileMenuOpen(false)}
                className={`${styles.mobileMenuBtn} ck-focus-ring`}
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            {navLinks.map((link) => (
              <button
                key={link.path}
                type="button"
                onClick={() => handleMobileNav(link.path)}
                className={`${styles.mobileLink} ck-focus-ring`}
              >
                {link.label}
              </button>
            ))}

            <button
              type="button"
              onClick={() => handleMobileNav('/business')}
              className={`${styles.mobileLink} ck-focus-ring`}
            >
              List Your Business
            </button>

            <hr className={styles.divider} />

            {user ? (
              <>
                {isAdmin && (
                  <button type="button" onClick={() => handleMobileNav('/admin')} className={styles.mobileLink}>
                    Admin Dashboard
                  </button>
                )}
                {isBusiness && (
                  <button type="button" onClick={() => handleMobileNav('/business/dashboard')} className={styles.mobileLink}>
                    Business Portal
                  </button>
                )}
                <button type="button" onClick={() => handleMobileNav('/profile')} className={styles.mobileLink}>
                  My Profile
                </button>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMobileMenuOpen(false);
                    navigate('/');
                  }}
                  className={styles.mobileLink}
                >
                  Sign Out
                </button>
              </>
            ) : (
              <button type="button" onClick={() => handleMobileNav('/login')} className={styles.mobileLink}>
                Sign In / Register
              </button>
            )}
          </div>
        </div>
      )}
    </>
  );
};
