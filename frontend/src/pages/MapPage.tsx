import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { CafeMap } from '../components/map/CafeMap';
import { StarRating } from '../components/common/StarRating';
import { api } from '../services/api';
import { Cafe, Category } from '../types';
import {
  Search, SlidersHorizontal, Navigation, MapPin, List, Map as MapIcon,
  X, Clock, AlertCircle, RefreshCw, ExternalLink, Compass, Loader2
} from 'lucide-react';
import { useLocation } from '../context/LocationContext';
import {
  calculateHaversineKm,
  fetchRoadRoute,
  formatDistanceLabel,
  geocodeAddress,
  getMapConfig,
  getOsmDirectionsUrl,
  hasValidCoordinates,
  isCafeOpenNow,
  RouteResult,
} from '../utils/mapConfig';

export const MapPage: React.FC = () => {
  const { selectedCity, locations, userCoords, requestUserLocation, isLocating, geoPermission } = useLocation();
  const locationError = geoPermission === 'denied' ? 'Location access is denied in your browser.' : null;
  const [cafes, setCafes] = useState<Cafe[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCafe, setSelectedCafe] = useState<Cafe | null>(null);

  // Filters & Search
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [cityFilter, setCityFilter] = useState(selectedCity || '');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [minRating, setMinRating] = useState('');
  const [priceRange, setPriceRange] = useState('');
  const [openNowOnly, setOpenNowOnly] = useState(false);
  const [sortBy, setSortBy] = useState<'rating' | 'nearest'>('rating');

  // UI & Routing State
  const [isLoading, setIsLoading] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);
  const [mobileView, setMobileView] = useState<'map' | 'list'>('map');
  const [showMobileFilters, setShowMobileFilters] = useState(false);
  const [routeProfile, setRouteProfile] = useState<'driving' | 'foot'>('driving');
  const [activeRoute, setActiveRoute] = useState<RouteResult | null>(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [routeError, setRouteError] = useState<string | null>(null);
  const [geocodedPoint, setGeocodedPoint] = useState<{ lat: number; lng: number; label: string } | null>(null);

  const hasGeocoder = Boolean(getMapConfig().geocodingUrl);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(searchInput.trim()), 350);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    api.getCategories().then(setCategories).catch(() => {});
  }, []);

  const loadCafes = useCallback(async () => {
    setIsLoading(true);
    setApiError(null);
    try {
      const refCoords = geocodedPoint || userCoords;
      const params: Record<string, string | number | boolean | undefined> = {
        has_coordinates: true,
        city: cityFilter || undefined,
        category: selectedCategory || undefined,
        min_rating: minRating || undefined,
        price: priceRange || undefined,
        open_now: openNowOnly ? true : undefined,
        search: debouncedSearch || undefined,
        sort: sortBy === 'nearest' && refCoords ? 'nearest' : 'highest_rated',
        lat: refCoords?.lat,
        lng: refCoords?.lng,
      };
      const res = await api.getCafes(params);
      const list: Cafe[] = (res?.results || res || []).filter((c: Cafe) =>
        hasValidCoordinates(c.latitude, c.longitude)
      );
      setCafes(list);
      if (list.length > 0 && (!selectedCafe || !list.some((c) => c.id === selectedCafe.id))) {
        setSelectedCafe(list[0]);
      } else if (list.length === 0) {
        setSelectedCafe(null);
      }
    } catch (err: any) {
      setApiError(err?.message || 'Unable to load cafe coordinates.');
    } finally {
      setIsLoading(false);
    }
  }, [cityFilter, selectedCategory, minRating, priceRange, openNowOnly, debouncedSearch, sortBy, userCoords, geocodedPoint]);

  useEffect(() => {
    loadCafes();
  }, [loadCafes]);

  const cafesWithDistance = useMemo(() => {
    const origin = geocodedPoint || userCoords;
    return cafes.map((cafe) => {
      if (!origin || !hasValidCoordinates(cafe.latitude, cafe.longitude)) return cafe;
      const km = calculateHaversineKm(origin.lat, origin.lng, Number(cafe.latitude), Number(cafe.longitude));
      return { ...cafe, distance_km: Number(km.toFixed(2)) };
    });
  }, [cafes, userCoords, geocodedPoint]);

  const handleSortNearest = async () => {
    setSortBy('nearest');
    if (!userCoords) {
      await requestUserLocation();
    }
  };

  const handleAddressGeocode = async () => {
    if (!debouncedSearch || !hasGeocoder) return;
    const match = await geocodeAddress(debouncedSearch);
    if (match) {
      setGeocodedPoint(match);
      setSortBy('nearest');
    }
  };

  const handleGetDirections = async (cafe: Cafe, profileOverride?: 'driving' | 'foot') => {
    if (!hasValidCoordinates(cafe.latitude, cafe.longitude)) return;
    setSelectedCafe(cafe);
    const profile = profileOverride || routeProfile;
    let origin = userCoords;
    if (!origin) {
      origin = await requestUserLocation();
    }
    if (!origin) {
      setActiveRoute(null);
      setRouteError('Enable location permission or use the OpenStreetMap link below.');
      return;
    }

    setRouteLoading(true);
    setRouteError(null);
    try {
      const route = await fetchRoadRoute(
        origin,
        { lat: Number(cafe.latitude), lng: Number(cafe.longitude) },
        profile
      );
      setActiveRoute(route);
    } catch {
      setActiveRoute(null);
      setRouteError('Road routing is temporarily unavailable. Use OpenStreetMap Directions instead.');
    } finally {
      setRouteLoading(false);
    }
  };

  const filterControls = (
    <div className="space-y-3">
      <div className="relative">
        <Search className="w-4 h-4 text-subtext absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search cafe name or address..."
          className="w-full pl-9 pr-3 py-2 rounded-xl border border-latte bg-white text-xs text-espresso focus:outline-none focus:ring-2 focus:ring-caramel/40"
        />
      </div>

      {hasGeocoder && debouncedSearch && (
        <button
          type="button"
          onClick={handleAddressGeocode}
          className="w-full text-left px-3 py-1.5 rounded-lg bg-cream-100 text-[11px] font-semibold text-espresso hover:bg-latte/40 flex items-center gap-1.5"
        >
          <Compass className="w-3.5 h-3.5 text-caramel" />
          <span>Center map near "{debouncedSearch}"</span>
        </button>
      )}

      <div className="grid grid-cols-2 gap-2">
        <select
          value={cityFilter}
          onChange={(e) => setCityFilter(e.target.value)}
          aria-label="Filter by city"
          className="px-2.5 py-2 rounded-xl border border-latte bg-white text-xs text-espresso"
        >
          <option value="">All Cities</option>
          {(Array.from(new Set(locations.map((l) => l.city))) as string[]).map((city) => (
            <option key={city} value={city}>{city}</option>
          ))}
        </select>

        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          aria-label="Filter by category"
          className="px-2.5 py-2 rounded-xl border border-latte bg-white text-xs text-espresso"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.slug}>{c.name}</option>
          ))}
        </select>

        <select
          value={minRating}
          onChange={(e) => setMinRating(e.target.value)}
          aria-label="Minimum rating"
          className="px-2.5 py-2 rounded-xl border border-latte bg-white text-xs text-espresso"
        >
          <option value="">Any Rating</option>
          <option value="4.5">4.5★ & up</option>
          <option value="4.0">4.0★ & up</option>
          <option value="3.5">3.5★ & up</option>
        </select>

        <select
          value={priceRange}
          onChange={(e) => setPriceRange(e.target.value)}
          aria-label="Price range"
          className="px-2.5 py-2 rounded-xl border border-latte bg-white text-xs text-espresso"
        >
          <option value="">Any Price</option>
          <option value="budget">Budget</option>
          <option value="moderate">Moderate</option>
          <option value="premium">Premium</option>
        </select>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="inline-flex items-center gap-2 text-xs font-semibold text-espresso cursor-pointer">
          <input
            type="checkbox"
            checked={openNowOnly}
            onChange={(e) => setOpenNowOnly(e.target.checked)}
            className="rounded border-latte text-caramel focus:ring-caramel"
          />
          <Clock className="w-3.5 h-3.5 text-caramel" />
          <span>Open Now</span>
        </label>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setSortBy('rating')}
            className={`px-2.5 py-1 rounded-full text-[11px] font-bold ${
              sortBy === 'rating' ? 'bg-espresso text-white' : 'bg-white border border-latte text-espresso'
            }`}
          >
            Top Rated
          </button>
          <button
            type="button"
            onClick={handleSortNearest}
            className={`px-2.5 py-1 rounded-full text-[11px] font-bold ${
              sortBy === 'nearest' ? 'bg-caramel text-white' : 'bg-white border border-latte text-espresso'
            }`}
          >
            Nearest
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-4 sm:py-6 space-y-4 overflow-x-hidden">
      {/* Header + Mobile View Controls */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h1 className="font-serif text-xl sm:text-2xl font-bold text-espresso">Explore Cafe Map</h1>
          <p className="text-xs text-subtext">
            Interactive OpenStreetMap discovery across {cityFilter || 'Jhapa & Nepal'} ({cafesWithDistance.length} mapped cafes)
          </p>
        </div>

        <div className="flex items-center gap-2 lg:hidden">
          <button
            type="button"
            onClick={() => setShowMobileFilters((v) => !v)}
            className="px-3 py-2 rounded-xl bg-white border border-latte text-xs font-bold text-espresso flex items-center gap-1.5 min-h-[40px]"
          >
            <SlidersHorizontal className="w-3.5 h-3.5 text-caramel" />
            <span>Filters</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileView((v) => (v === 'map' ? 'list' : 'map'))}
            className="px-3 py-2 rounded-xl bg-espresso text-white text-xs font-bold flex items-center gap-1.5 min-h-[40px]"
          >
            {mobileView === 'map' ? <List className="w-3.5 h-3.5" /> : <MapIcon className="w-3.5 h-3.5" />}
            <span>{mobileView === 'map' ? 'List View' : 'Map View'}</span>
          </button>
        </div>
      </div>

      {/* Collapsible Mobile Filter Panel */}
      {showMobileFilters && (
        <div className="lg:hidden bg-cream-50 p-4 rounded-2xl border border-latte shadow-sm">
          {filterControls}
        </div>
      )}

      {locationError && (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 px-4 py-2.5 rounded-xl text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 text-amber-600" />
          <span>{locationError}</span>
        </div>
      )}

      {apiError && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 px-4 py-3 rounded-xl text-xs flex items-center justify-between gap-3">
          <span>{apiError}</span>
          <button
            type="button"
            onClick={loadCafes}
            className="px-3 py-1.5 rounded-lg bg-rose-700 text-white font-bold flex items-center gap-1 shrink-0"
          >
            <RefreshCw className="w-3 h-3" />
            Retry
          </button>
        </div>
      )}

      {/* Main Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Desktop Left Sidebar / Mobile List View */}
        <div className={`lg:col-span-4 space-y-4 ${mobileView === 'list' ? 'block' : 'hidden lg:block'}`}>
          <div className="hidden lg:block bg-white p-4 rounded-2xl border border-latte shadow-sm">
            {filterControls}
          </div>

          <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
            {isLoading ? (
              Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="h-24 rounded-2xl bg-latte/30 animate-pulse" />
              ))
            ) : cafesWithDistance.length === 0 ? (
              <div className="p-6 bg-white rounded-2xl border border-latte text-center text-xs text-subtext">
                No mapped cafes match your current filters. Try clearing filters or changing city.
              </div>
            ) : (
              cafesWithDistance.map((c) => {
                const distLabel = formatDistanceLabel(c.distance_km);
                const openNow = isCafeOpenNow(c.opening_hours);
                return (
                  <div
                    key={c.id}
                    onClick={() => {
                      setSelectedCafe(c);
                      setMobileView('map');
                    }}
                    className={`cursor-pointer rounded-2xl p-3.5 bg-white border transition-all ${
                      selectedCafe?.id === c.id
                        ? 'border-caramel ring-2 ring-caramel/30 shadow-warm'
                        : 'border-latte hover:border-caramel/50'
                    }`}
                  >
                    <div className="flex justify-between items-start gap-2">
                      <h4 className="font-serif text-sm font-bold text-espresso line-clamp-1">{c.name}</h4>
                      <span className="text-xs font-bold text-caramel shrink-0">
                        ★ {Number(c.average_rating).toFixed(1)}
                      </span>
                    </div>
                    <p className="text-[11px] text-subtext truncate mt-0.5 flex items-center gap-1">
                      <MapPin className="w-3 h-3 text-caramel shrink-0" />
                      <span>{c.address}</span>
                    </p>
                    <div className="mt-2 flex items-center justify-between text-[11px]">
                      <div className="flex items-center gap-2">
                        {distLabel && <span className="font-semibold text-espresso">{distLabel}</span>}
                        {openNow !== null && (
                          <span className={openNow ? 'text-emerald-700 font-semibold' : 'text-rose-600'}>
                            {openNow ? 'Open now' : 'Closed'}
                          </span>
                        )}
                      </div>
                      <Link
                        to={`/cafes/${c.slug}`}
                        onClick={(e) => e.stopPropagation()}
                        className="font-bold text-caramel hover:underline"
                      >
                        Details →
                      </Link>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Interactive Map + Directions Summary */}
        <div className={`lg:col-span-8 space-y-3 ${mobileView === 'map' ? 'block' : 'hidden lg:block'}`}>
          <CafeMap
            cafes={cafesWithDistance}
            selectedCafeId={selectedCafe?.id}
            onSelectCafe={(cafe) => {
              setSelectedCafe(cafe);
              setActiveRoute(null);
              setRouteError(null);
            }}
            onRequestDirections={(cafe) => handleGetDirections(cafe)}
            routeCoordinates={activeRoute?.coordinates || []}
            height="620px"
          />

          {/* Selected Cafe Bottom Card / Directions Bar */}
          {selectedCafe && (
            <div className="bg-white rounded-2xl p-4 border border-latte shadow-warm space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-serif text-base font-bold text-espresso truncate">{selectedCafe.name}</h3>
                    <StarRating rating={selectedCafe.average_rating} size="sm" showScore={true} />
                    {formatDistanceLabel(selectedCafe.distance_km) && (
                      <span className="text-[11px] px-2 py-0.5 rounded-full bg-cream-100 text-espresso font-semibold">
                        {formatDistanceLabel(selectedCafe.distance_km)} (straight-line)
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-subtext truncate mt-0.5">{selectedCafe.address}</p>
                </div>

                <div className="flex items-center gap-2 flex-wrap shrink-0">
                  <div className="inline-flex rounded-xl border border-latte overflow-hidden text-[11px] font-bold">
                    <button
                      type="button"
                      onClick={() => {
                        setRouteProfile('driving');
                        if (activeRoute) handleGetDirections(selectedCafe, 'driving');
                      }}
                      className={`px-2.5 py-1.5 ${routeProfile === 'driving' ? 'bg-espresso text-white' : 'bg-white text-espresso'}`}
                    >
                      Drive
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRouteProfile('foot');
                        if (activeRoute) handleGetDirections(selectedCafe, 'foot');
                      }}
                      className={`px-2.5 py-1.5 ${routeProfile === 'foot' ? 'bg-espresso text-white' : 'bg-white text-espresso'}`}
                    >
                      Walk
                    </button>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleGetDirections(selectedCafe)}
                    disabled={routeLoading || isLocating}
                    className="px-4 py-2 rounded-xl bg-caramel text-white text-xs font-bold hover:bg-caramel-600 flex items-center gap-1.5 disabled:opacity-60"
                  >
                    {routeLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Navigation className="w-3.5 h-3.5" />}
                    <span>Get Directions</span>
                  </button>

                  <Link
                    to={`/cafes/${selectedCafe.slug}`}
                    className="px-4 py-2 rounded-xl bg-cream-100 text-espresso text-xs font-bold hover:bg-latte/40"
                  >
                    View Details
                  </Link>
                </div>
              </div>

              {activeRoute && (
                <div className="px-3 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-center justify-between gap-2 flex-wrap">
                  <span>
                    <strong>Road Route ({activeRoute.profile === 'foot' ? 'Walking' : 'Driving'}):</strong>{' '}
                    {activeRoute.distanceKm} km · approx. {activeRoute.durationMinutes} min
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveRoute(null)}
                    className="text-emerald-800 hover:underline inline-flex items-center gap-1 font-semibold"
                  >
                    <X className="w-3 h-3" /> Clear route
                  </button>
                </div>
              )}

              {routeError && (
                <div className="px-3 py-2 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center justify-between gap-2 flex-wrap">
                  <span>{routeError}</span>
                  <a
                    href={getOsmDirectionsUrl(selectedCafe.latitude, selectedCafe.longitude)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-bold text-espresso underline inline-flex items-center gap-1"
                  >
                    Open in OpenStreetMap <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
