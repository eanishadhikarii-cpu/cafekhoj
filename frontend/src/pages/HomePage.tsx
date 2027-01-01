import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Search, MapPin, Navigation, ArrowRight, Coffee, Utensils,
  Cake, IceCream, CupSoda, Sparkles, ShieldCheck, Store
} from 'lucide-react';
import { CafeCard } from '../components/common/CafeCard';
import { SkeletonLoader } from '../components/common/SkeletonLoader';
import { EmptyState } from '../components/common/EmptyState';
import { api } from '../services/api';
import { FALLBACK_CAFE_IMAGE } from '../utils/cloudinary';
import { useLocation } from '../context/LocationContext';
import { Cafe } from '../types';
import styles from './HomePage.module.css';

const DISCOVERY_CATEGORIES = [
  { label: 'Cafes', slug: 'cafe', icon: Coffee },
  { label: 'Restaurants', slug: 'restaurant', icon: Utensils },
  { label: 'Fast Food', slug: 'fast_food', icon: Store },
  { label: 'Bakeries', slug: 'bakery', icon: Cake },
  { label: 'Desserts', slug: 'dessert_shop', icon: IceCream },
  { label: 'Coffee Shops', slug: 'coffee_shop', icon: Coffee },
  { label: 'Tea Shops', slug: 'tea_shop', icon: CupSoda },
  { label: 'Lounges', slug: 'lounge', icon: Sparkles },
  { label: 'Local Food', slug: 'khaja_ghar', icon: Utensils },
];

export const HomePage: React.FC = () => {
  const { selectedCity, setSelectedCity, requestUserLocation, isLocating } = useLocation();
  const navigate = useNavigate();

  const [searchQuery, setSearchQuery] = useState('');
  const [featuredPlaces, setFeaturedPlaces] = useState<Cafe[]>([]);
  const [budgetPlaces, setBudgetPlaces] = useState<Cafe[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    document.title = 'CafeKhoj — Find Your Vibe. Discover Your Cafe.';
  }, []);

  useEffect(() => {
    const loadHomeData = async () => {
      try {
        setIsLoading(true);
        setErrorMsg(null);
        const [featuredRes, budgetRes] = await Promise.all([
          api.getCafes({ city: selectedCity, page_size: 4 }),
          api.getCafes({ price: 'budget', page_size: 4 }),
        ]);
        setFeaturedPlaces(featuredRes.results || featuredRes || []);
        setBudgetPlaces(budgetRes.results || budgetRes || []);
      } catch (err: any) {
        console.error('Error loading homepage:', err);
        setErrorMsg(err?.message || 'Unable to load places right now. Please try again.');
      } finally {
        setIsLoading(false);
      }
    };

    loadHomeData();
  }, [selectedCity, reloadKey]);

  const handleHeroSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (searchQuery.trim()) params.set('search', searchQuery.trim());
    if (selectedCity) params.set('city', selectedCity);
    navigate(`/explore?${params.toString()}`);
  };

  const handleNearMe = async () => {
    const coords = await requestUserLocation();
    if (coords) {
      navigate(`/explore?lat=${coords.lat}&lng=${coords.lng}&sort=nearest`);
    } else {
      navigate(`/explore?city=${encodeURIComponent(selectedCity)}`);
    }
  };

  return (
    <div className={styles.page}>
      <section className={styles.hero}>
        <div className="ck-page-container">
          <div className={styles.heroGrid}>
            <div>
              <div className={styles.eyebrow}>
                <MapPin size={14} aria-hidden="true" />
                <span>Birtamode &amp; Damak, Jhapa</span>
              </div>

              <h1 className={styles.heroTitle}>
                Find Your Vibe. <span className={styles.heroAccent}>Discover Your Cafe.</span>
              </h1>

              <p className={styles.heroSub}>
                From hidden coffee spots to your favourite restaurants, discover the places worth visiting around Jhapa.
              </p>

              <form onSubmit={handleHeroSearch} className={styles.searchBar}>
                <div className={styles.searchField}>
                  <Search size={18} color="var(--ck-primary)" aria-hidden="true" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search cafes, restaurants, food or locations..."
                    aria-label="Search cafes, restaurants, food or locations"
                    className={styles.searchInput}
                  />
                </div>

                <select
                  value={selectedCity}
                  onChange={(e) => setSelectedCity(e.target.value)}
                  aria-label="Select city"
                  className={`${styles.citySelect} ck-focus-ring`}
                >
                  <option value="Birtamode">Birtamode</option>
                  <option value="Damak">Damak</option>
                </select>

                <div className={styles.searchActions}>
                  <button
                    type="button"
                    onClick={handleNearMe}
                    disabled={isLocating}
                    className={`${styles.nearBtn} ck-focus-ring`}
                  >
                    <Navigation size={14} aria-hidden="true" />
                    <span>Near Me</span>
                  </button>
                  <button type="submit" className={`${styles.submitBtn} ck-focus-ring`}>
                    Explore Places
                  </button>
                </div>
              </form>

              <div className={styles.heroCtas}>
                <Link to="/business" className={`${styles.secondaryCta} ck-focus-ring`}>
                  List Your Business
                </Link>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.8rem', color: 'var(--ck-text-muted)' }}>
                  <ShieldCheck size={15} color="var(--ck-primary)" aria-hidden="true" />
                  <span>Unverified, Claimed &amp; Verified listings clearly labeled</span>
                </span>
              </div>
            </div>

            <div className={styles.heroVisual}>
              <img
                src="https://images.unsplash.com/photo-1501339847302-ac426a4a7cbb?auto=format&fit=crop&w=900&q=80"
                alt="Specialty coffee and cafe table in Jhapa"
                className={styles.heroImage}
              />
              <div className={styles.heroVisualCaption}>
                <span>Browse menus, reviews, opening hours, and directions without signing up.</span>
                <Link to="/map" className={`${styles.viewAllLink} ck-focus-ring`}>
                  Open Map <ArrowRight size={14} aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="ck-page-container">
        <div className={styles.sectionHeader}>
          <div>
            <h2 className={styles.sectionTitle}>Explore by Category</h2>
            <p className={styles.sectionSub}>Quickly jump to the type of food or drink spot you want right now.</p>
          </div>
          <Link to="/explore" className={`${styles.viewAllLink} ck-focus-ring`}>
            All Categories <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>

        <div className={styles.categoryGrid}>
          {DISCOVERY_CATEGORIES.map((cat) => {
            const Icon = cat.icon;
            return (
              <Link
                key={cat.slug}
                to={`/explore?business_type=${encodeURIComponent(cat.slug)}`}
                className={`${styles.categoryCard} ck-focus-ring`}
              >
                <span className={styles.categoryIcon} aria-hidden="true">
                  <Icon size={18} />
                </span>
                <span>{cat.label}</span>
              </Link>
            );
          })}
        </div>
      </section>

      <section className="ck-page-container">
        <div className={styles.sectionHeader}>
          <div>
            <h2 className={styles.sectionTitle}>Featured Places in {selectedCity}</h2>
            <p className={styles.sectionSub}>Compare ratings, prices, and verification status before visiting.</p>
          </div>
          <Link to={`/explore?city=${encodeURIComponent(selectedCity)}`} className={`${styles.viewAllLink} ck-focus-ring`}>
            View All in {selectedCity} <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>

        {errorMsg ? (
          <EmptyState
            title="Unable to load places"
            description={errorMsg}
            actionLabel="Retry"
            onAction={() => setReloadKey((k) => k + 1)}
          />
        ) : isLoading ? (
          <SkeletonLoader count={4} />
        ) : featuredPlaces.length === 0 ? (
          <EmptyState
            title="No places found in this city yet"
            description="Try exploring all cities or adjusting your filters."
            actionLabel="Explore All Places"
            onAction={() => navigate('/explore')}
          />
        ) : (
          <div className={styles.cardsGrid}>
            {featuredPlaces.slice(0, 4).map((cafe) => (
              <CafeCard key={cafe.id} cafe={cafe} />
            ))}
          </div>
        )}
      </section>

      <section className="ck-page-container">
        <div className={styles.sectionHeader}>
          <div>
            <h2 className={styles.sectionTitle}>Explore by Location</h2>
            <p className={styles.sectionSub}>Browse food and beverage businesses across Jhapa&apos;s key hubs.</p>
          </div>
        </div>

        <div className={styles.locationGrid}>
          <Link to="/explore?city=Birtamode" className={`${styles.locationCard} ck-focus-ring`}>
            <img
              src={FALLBACK_CAFE_IMAGE}
              alt="Cafes and food spots in Birtamode"
              loading="lazy"
              className={styles.locationCardBg}
            />
            <div className={styles.locationOverlay} aria-hidden="true" />
            <div className={styles.locationContent}>
              <h3 className={styles.locationTitle}>Birtamode</h3>
              <p className={styles.locationDesc}>Discover the best places in Birtamode.</p>
              <span className={styles.locationAction}>
                Explore Birtamode <ArrowRight size={15} aria-hidden="true" />
              </span>
            </div>
          </Link>

          <Link to="/explore?city=Damak" className={`${styles.locationCard} ck-focus-ring`}>
            <img
              src="https://images.unsplash.com/photo-1554118811-1e0d58224f24?auto=format&fit=crop&w=900&q=80"
              alt="Cafes and food spots in Damak"
              loading="lazy"
              className={styles.locationCardBg}
            />
            <div className={styles.locationOverlay} aria-hidden="true" />
            <div className={styles.locationContent}>
              <h3 className={styles.locationTitle}>Damak</h3>
              <p className={styles.locationDesc}>Explore food spots around Damak.</p>
              <span className={styles.locationAction}>
                Explore Damak <ArrowRight size={15} aria-hidden="true" />
              </span>
            </div>
          </Link>
        </div>
      </section>

      {budgetPlaces.length > 0 && (
        <section className="ck-page-container">
          <div className={styles.sectionHeader}>
            <div>
              <h2 className={styles.sectionTitle}>Budget-Friendly Places</h2>
              <p className={styles.sectionSub}>Affordable cafes, chiya pasals, and student-friendly eateries under NPR 250.</p>
            </div>
            <Link to="/explore?price=budget" className={`${styles.viewAllLink} ck-focus-ring`}>
              See All Budget Spots <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
          <div className={styles.cardsGrid}>
            {budgetPlaces.slice(0, 4).map((cafe) => (
              <CafeCard key={cafe.id} cafe={cafe} />
            ))}
          </div>
        </section>
      )}

      <section className="ck-page-container">
        <div className={styles.ownerBanner}>
          <div>
            <h2 className={styles.ownerTitle}>Own a Cafe or Restaurant?</h2>
            <p className={styles.ownerSub}>
              Make your business easier to discover. Connect with customers through CafeKhoj.
            </p>
          </div>
          <Link to="/business" className={`${styles.ownerBtn} ck-focus-ring`}>
            List Your Business
          </Link>
        </div>
      </section>
    </div>
  );
};
