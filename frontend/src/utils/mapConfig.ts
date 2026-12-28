import type { OpeningHour } from '../types';

export interface MapProviderConfig {
  tileUrl: string;
  attribution: string;
  maxZoom: number;
  routingBaseUrl: string;
  geocodingUrl: string;
}

export function getMapConfig(): MapProviderConfig {
  const tileUrl =
    (import.meta.env.VITE_MAP_TILE_URL as string | undefined)?.trim() ||
    'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
  const attribution =
    (import.meta.env.VITE_MAP_ATTRIBUTION as string | undefined)?.trim() ||
    '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors';
  const maxZoomRaw = Number(import.meta.env.VITE_MAP_MAX_ZOOM);
  const maxZoom = Number.isFinite(maxZoomRaw) && maxZoomRaw >= 10 && maxZoomRaw <= 22 ? maxZoomRaw : 19;
  const routingBaseUrl =
    (import.meta.env.VITE_ROUTING_URL as string | undefined)?.trim().replace(/\/+$/, '') ||
    'https://router.project-osrm.org/route/v1';
  const geocodingUrl =
    (import.meta.env.VITE_GEOCODING_URL as string | undefined)?.trim().replace(/\/+$/, '') || '';

  return {
    tileUrl,
    attribution,
    maxZoom,
    routingBaseUrl,
    geocodingUrl,
  };
}

export function hasValidCoordinates(lat?: number | string | null, lng?: number | string | null): boolean {
  if (lat === null || lat === undefined || lng === null || lng === undefined || lat === '' || lng === '') {
    return false;
  }
  const nLat = Number(lat);
  const nLng = Number(lng);
  return (
    Number.isFinite(nLat) &&
    Number.isFinite(nLng) &&
    nLat >= -90 &&
    nLat <= 90 &&
    nLng >= -180 &&
    nLng <= 180
  );
}

export function calculateHaversineKm(lat1: number, lng1: number, lat2: number, lng2: number): number {
  const R = 6371;
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * (2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

export function formatDistanceLabel(km?: number | null): string | null {
  if (km === null || km === undefined || !Number.isFinite(km)) return null;
  if (km < 1) {
    return `${Math.max(10, Math.round(km * 1000))} m away`;
  }
  return `${km.toFixed(1)} km away`;
}

export function getOsmDirectionsUrl(lat: number | string, lng: number | string): string {
  return `https://www.openstreetmap.org/directions?to=${encodeURIComponent(`${lat},${lng}`)}`;
}

export function isCafeOpenNow(openingHours?: OpeningHour[]): boolean | null {
  if (!openingHours || openingHours.length === 0) return null;
  // Convert JS getDay() (0=Sun..6=Sat) to Python weekday() (0=Mon..6=Sun)
  const now = new Date();
  const jsDay = now.getDay();
  const pyDay = jsDay === 0 ? 6 : jsDay - 1;
  const today = openingHours.find((oh) => oh.day_of_week === pyDay);
  if (!today) return null;
  if (today.is_closed || !today.opens_at || !today.closes_at) return false;

  const hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  const openStr = today.opens_at.slice(0, 5);
  const closeStr = today.closes_at.slice(0, 5);
  return hhmm >= openStr && hhmm <= closeStr;
}

export interface RouteResult {
  coordinates: [number, number][];
  distanceKm: number;
  durationMinutes: number;
  profile: 'driving' | 'foot';
}

const routeCache = new Map<string, RouteResult>();

export async function fetchRoadRoute(
  from: { lat: number; lng: number },
  to: { lat: number; lng: number },
  profile: 'driving' | 'foot' = 'driving'
): Promise<RouteResult> {
  const cacheKey = `${profile}:${from.lat.toFixed(4)},${from.lng.toFixed(4)}->${to.lat.toFixed(4)},${to.lng.toFixed(4)}`;
  const cached = routeCache.get(cacheKey);
  if (cached) return cached;

  const { routingBaseUrl } = getMapConfig();
  const url = `${routingBaseUrl}/${profile}/${from.lng},${from.lat};${to.lng},${to.lat}?overview=full&geometries=geojson`;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 8000);

  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) {
      throw new Error('Routing provider unavailable');
    }
    const data = await res.json();
    const route = data?.routes?.[0];
    if (!route?.geometry?.coordinates?.length) {
      throw new Error('No road route found');
    }
    const coords: [number, number][] = route.geometry.coordinates.map(
      ([lng, lat]: [number, number]) => [lat, lng]
    );
    const result: RouteResult = {
      coordinates: coords,
      distanceKm: Number((route.distance / 1000).toFixed(2)),
      durationMinutes: Math.max(1, Math.round(route.duration / 60)),
      profile,
    };
    routeCache.set(cacheKey, result);
    return result;
  } finally {
    window.clearTimeout(timeout);
  }
}

export async function geocodeAddress(query: string): Promise<{ lat: number; lng: number; label: string } | null> {
  const { geocodingUrl } = getMapConfig();
  if (!geocodingUrl || !query.trim()) return null;

  const separator = geocodingUrl.includes('?') ? '&' : '?';
  const url = `${geocodingUrl}${separator}q=${encodeURIComponent(query.trim())}&format=json&limit=1`;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 6000);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) return null;
    const data = await res.json();
    const first = Array.isArray(data) ? data[0] : data?.results?.[0];
    if (!first) return null;
    const lat = Number(first.lat ?? first.latitude);
    const lng = Number(first.lon ?? first.lng ?? first.longitude);
    if (!hasValidCoordinates(lat, lng)) return null;
    return {
      lat,
      lng,
      label: String(first.display_name || first.label || query),
    };
  } catch {
    return null;
  } finally {
    window.clearTimeout(timeout);
  }
}
