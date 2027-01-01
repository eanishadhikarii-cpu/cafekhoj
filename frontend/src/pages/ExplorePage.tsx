import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Search, SlidersHorizontal, Grid, List, Map as MapIcon, X,
  RotateCcw, Navigation
} from 'lucide-react';
import { CafeCard } from '../components/common/CafeCard';
import { CafeMap } from '../components/map/CafeMap';
import { FilterDrawer } from '../components/common/FilterDrawer';
import { SkeletonLoader } from '../components/common/SkeletonLoader';
import { EmptyState } from '../components/common/EmptyState';
import { api } from '../services/api';
import { Cafe, Category, Facility } from '../types';
import { useLocation } from '../context/LocationContext';
import styles from './ExplorePage.module.css';

export const ExplorePage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { userCoords, requestUserLocation, isLocating } = useLocation();

  const [cafes, setCafes] = useState<Cafe[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [showMap, setShowMap] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedMapCafe, setSelectedMapCafe] = useState<Cafe | null>(null);

  const search = searchParams.get('search') || '';
  const city = searchParams.get('city') || '';
  const category = searchParams.get('category') || '';
  const facility = searchParams.get('facility') || '';
  const price = searchParams.get('price') || '';
  const minRating = searchParams.get('min_rating') || '';
  const listingStatus = searchParams.get('listing_status') || '';
  const businessType = searchParams.get('business_type') || '';
  const sort = searchParams.get('sort') || 'relevance';

  const [searchInput, setSearchInput] = useState(search);

  useEffect(() => {
    setSearchInput(search);
  }, [search]);

  useEffect(() => {
    document.title = 'Explore Places — CafeKhoj';
  }, []);

  useEffect(() => {
    Promise.all([api.getCategories(), api.getFacilities()])
      .then(([cats, facs]) => {
        setCategories(cats);
        setFacilities(facs);
      })
      .catch(console.error);
  }, []);

  useEffect(() => {
    const fetchCafes = async () => {
      try {
        setIsLoading(true);
        setErrorMsg(null);
        const params: Record<string, string> = {};
        if (search) params.search = search;
        if (city) params.city = city;
        if (category) params.category = category;
        if (facility) params.facility = facility;
        if (price) params.price = price;
        if (minRating) params.min_rating = minRating;
        if (listingStatus) params.listing_status = listingStatus;
        if (businessType) params.business_type = businessType;
        if (sort && sort !== 'price_asc') params.sort = sort;

        if (userCoords) {
          params.lat = String(userCoords.lat);
          params.lng = String(userCoords.lng);
        }

        const res = await api.getCafes(params);
        let list: Cafe[] = res.results || res || [];
        if (sort === 'price_asc') {
          const rank: Record<string, number> = { budget: 1, moderate: 2, premium: 3 };
          list = [...list].sort((a, b) => (rank[a.price_range] || 2) - (rank[b.price_range] || 2));
        }
        setCafes(list);
        if (list.length > 0) setSelectedMapCafe(list[0]);
      } catch (err: any) {
        console.error('Failed to load cafes:', err);
        setErrorMsg(err?.message || 'Unable to load places right now. Please try again.');
      } finally {
        setIsLoading(false);
      }
    };

    fetchCafes();
  }, [searchParams, userCoords, reloadKey]);

  const updateFilter = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next);
  };

  const clearAllFilters = () => {
    setSearchInput('');
    setSearchParams(new URLSearchParams());
  };

  const hasActiveFilters = Boolean(
    search || city || category || facility || price || minRating || listingStatus || businessType
  );

  const renderFilterControls = (isDrawer: boolean) => {
    const cls = isDrawer ? styles.drawerSelect : styles.select;
    const wrap = (label: string, control: React.ReactNode) =>
      isDrawer ? (
        <div className={styles.drawerField}>
          <label className={styles.drawerLabel}>{label}</label>
          {control}
        </div>
      ) : (
        control
      );

    return (
      <>
        {wrap(
          'Location',
          <select value={city} onChange={(e) => updateFilter('city', e.target.value)} aria-label="Filter by city" className={`${cls} ck-focus-ring`}>
            <option value="">All Cities</option>
            <option value="Birtamode">Birtamode</option>
            <option value="Damak">Damak</option>
          </select>
        )}
        {wrap(
          'Business Type',
          <select value={businessType} onChange={(e) => updateFilter('business_type', e.target.value)} aria-label="Filter by business type" className={`${cls} ck-focus-ring`}>
            <option value="">All Business Types</option>
            <option value="cafe">Cafe</option>
            <option value="coffee_shop">Coffee Shop</option>
            <option value="restaurant">Restaurant</option>
            <option value="bakery">Bakery</option>
            <option value="tea_shop">Tea Shop / Chiya Pasal</option>
            <option value="dessert_shop">Dessert Shop</option>
            <option value="fast_food">Fast-Food Outlet</option>
            <option value="khaja_ghar">Khaja Ghar</option>
            <option value="lounge">Lounge</option>
          </select>
        )}
        {wrap(
          'Mood / Category',
          <select value={category} onChange={(e) => updateFilter('category', e.target.value)} aria-label="Filter by mood" className={`${cls} ck-focus-ring`}>
            <option value="">All Moods</option>
            {categories.map((c) => (
              <option key={c.id} value={c.slug}>{c.name}</option>
            ))}
          </select>
        )}
        {wrap(
          'Price Range',
          <select value={price} onChange={(e) => updateFilter('price', e.target.value)} aria-label="Filter by price" className={`${cls} ck-focus-ring`}>
            <option value="">Any Price</option>
            <option value="budget">Budget (&lt; NPR 250)</option>
            <option value="moderate">Moderate (NPR 250 - 600)</option>
            <option value="premium">Premium (NPR 600+)</option>
          </select>
        )}
        {wrap(
          'Minimum Rating',
          <select value={minRating} onChange={(e) => updateFilter('min_rating', e.target.value)} aria-label="Filter by rating" className={`${cls} ck-focus-ring`}>
            <option value="">Any Rating</option>
            <option value="4.5">4.5+ Stars</option>
            <option value="4.0">4.0+ Stars</option>
            <option value="3.5">3.5+ Stars</option>
          </select>
        )}
        {wrap(
          'Facilities',
          <select value={facility} onChange={(e) => updateFilter('facility', e.target.value)} aria-label="Filter by facility" className={`${cls} ck-focus-ring`}>
            <option value="">Any Facility</option>
            {facilities.map((f) => (
              <option key={f.id} value={f.slug}>{f.name}</option>
            ))}
          </select>
        )}
        {wrap(
          'Listing Status',
          <select value={listingStatus} onChange={(e) => updateFilter('listing_status', e.target.value)} aria-label="Filter by listing status" className={`${cls} ck-focus-ring`}>
            <option value="">All Statuses</option>
            <option value="VERIFIED">Verified</option>
            <option value="CLAIMED">Claimed</option>
            <option value="UNVERIFIED">Unverified</option>
          </select>
        )}
        {wrap(
          'Sort By',
          <select value={sort} onChange={(e) => updateFilter('sort', e.target.value)} aria-label="Sort results" className={`${cls} ck-focus-ring`}>
            <option value="relevance">Recommended</option>
            <option value="highest_rated">Highest Rated</option>
            <option value="most_reviewed">Most Reviewed</option>
            <option value="newest">Recently Added</option>
            <option value="price_asc">Price: Low to High</option>
          </select>
        )}
      </>
    );
  };

  return (
    <div className={`ck-page-container ${styles.page}`}>
      <div className={styles.headerRow}>
        <div>
          <h1 className={styles.title}>
            {city ? `Places in ${city}` : 'Explore Food & Cafe Directory'}
          </h1>
          <p className={styles.subtitle}>
            {isLoading ? 'Searching directory...' : `${cafes.length} ${cafes.length === 1 ? 'place' : 'places'} matching your filters`}
          </p>
        </div>

        <div className={styles.viewToggles}>
          <div className={styles.toggleGroup}>
            <button
              type="button"
              aria-label="Grid view"
              onClick={() => setViewMode('grid')}
              className={`${styles.toggleBtn} ${viewMode === 'grid' ? styles.toggleBtnActive : ''} ck-focus-ring`}
            >
              <Grid size={16} />
            </button>
            <button
              type="button"
              aria-label="List view"
              onClick={() => setViewMode('list')}
              className={`${styles.toggleBtn} ${viewMode === 'list' ? styles.toggleBtnActive : ''} ck-focus-ring`}
            >
              <List size={16} />
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowMap((v) => !v)}
            className={`${styles.mapBtn} ${showMap ? styles.mapBtnActive : ''} ck-focus-ring`}
          >
            <MapIcon size={16} />
            <span>{showMap ? 'Hide Map' : 'Show Map'}</span>
          </button>
        </div>
      </div>

      <div className={styles.toolbar}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updateFilter('search', searchInput.trim());
          }}
          className={styles.searchRow}
        >
          <div className={styles.searchBox}>
            <Search size={17} color="var(--ck-primary)" aria-hidden="true" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search cafes, restaurants, food or locations..."
              aria-label="Search directory"
              className={styles.searchInput}
            />
            {searchInput && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  setSearchInput('');
                  updateFilter('search', '');
                }}
                className={`${styles.clearInputBtn} ck-focus-ring`}
              >
                <X size={15} />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={async () => {
              const coords = await requestUserLocation();
              if (coords) updateFilter('sort', 'nearest');
            }}
            disabled={isLocating}
            className={`${styles.nearBtn} ck-focus-ring`}
          >
            <Navigation size={15} aria-hidden="true" />
            <span>Near Me</span>
          </button>

          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className={`${styles.mobileFilterBtn} ck-focus-ring`}
          >
            <SlidersHorizontal size={15} aria-hidden="true" />
            <span>Filters</span>
          </button>
        </form>

        <div className={styles.desktopFilters}>{renderFilterControls(false)}</div>

        {hasActiveFilters && (
          <div className={styles.activeChips}>
            {search && (
              <span className={styles.chip}>
                Search: {search}
                <button type="button" onClick={() => updateFilter('search', '')} aria-label="Remove search filter" className={styles.chipRemove}><X size={13} /></button>
              </span>
            )}
            {city && (
              <span className={styles.chip}>
                City: {city}
                <button type="button" onClick={() => updateFilter('city', '')} aria-label="Remove city filter" className={styles.chipRemove}><X size={13} /></button>
              </span>
            )}
            {businessType && (
              <span className={styles.chip}>
                Type: {businessType.replace(/_/g, ' ')}
                <button type="button" onClick={() => updateFilter('business_type', '')} aria-label="Remove type filter" className={styles.chipRemove}><X size={13} /></button>
              </span>
            )}
            {price && (
              <span className={styles.chip}>
                Price: {price}
                <button type="button" onClick={() => updateFilter('price', '')} aria-label="Remove price filter" className={styles.chipRemove}><X size={13} /></button>
              </span>
            )}
            {listingStatus && (
              <span className={styles.chip}>
                Status: {listingStatus}
                <button type="button" onClick={() => updateFilter('listing_status', '')} aria-label="Remove status filter" className={styles.chipRemove}><X size={13} /></button>
              </span>
            )}
            <button type="button" onClick={clearAllFilters} className={`${styles.clearAllBtn} ck-focus-ring`}>
              <RotateCcw size={13} aria-hidden="true" />
              <span>Clear All</span>
            </button>
          </div>
        )}
      </div>

      {errorMsg ? (
        <EmptyState
          title="Unable to load places"
          description={errorMsg}
          actionLabel="Retry"
          onAction={() => setReloadKey((k) => k + 1)}
        />
      ) : isLoading ? (
        <SkeletonLoader count={8} />
      ) : cafes.length === 0 ? (
        <EmptyState
          title="No places found."
          description="Try another search or explore a different category."
          actionLabel="Clear Filters"
          onAction={clearAllFilters}
        />
      ) : showMap ? (
        <div className={styles.mapSplit}>
          <CafeMap
            cafes={cafes}
            selectedCafeId={selectedMapCafe?.id}
            onSelectCafe={(cafe) => setSelectedMapCafe(cafe)}
            height="560px"
          />
          <div className={styles.listResults}>
            {cafes.map((cafe) => (
              <CafeCard key={cafe.id} cafe={cafe} layout="horizontal" />
            ))}
          </div>
        </div>
      ) : viewMode === 'list' ? (
        <div className={styles.listResults}>
          {cafes.map((cafe) => (
            <CafeCard key={cafe.id} cafe={cafe} layout="horizontal" />
          ))}
        </div>
      ) : (
        <div className={styles.gridResults}>
          {cafes.map((cafe) => (
            <CafeCard key={cafe.id} cafe={cafe} />
          ))}
        </div>
      )}

      <FilterDrawer
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onClearAll={clearAllFilters}
        resultCount={cafes.length}
      >
        {renderFilterControls(true)}
      </FilterDrawer>
    </div>
  );
};
