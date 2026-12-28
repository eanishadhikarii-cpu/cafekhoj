import React, { useEffect, useMemo, useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Link } from 'react-router-dom';
import { Cafe } from '../../types';
import { StarRating } from '../common/StarRating';
import { Navigation, MapPin, AlertTriangle } from 'lucide-react';
import { useLocation } from '../../context/LocationContext';
import {
  calculateHaversineKm,
  formatDistanceLabel,
  getMapConfig,
  getOsmDirectionsUrl,
  hasValidCoordinates,
  isCafeOpenNow,
} from '../../utils/mapConfig';

const createCoffeeIcon = (isSelected: boolean) =>
  L.divIcon({
    className: 'custom-coffee-pin',
    html: `
      <div style="
        width: ${isSelected ? '38px' : '32px'};
        height: ${isSelected ? '38px' : '32px'};
        background: ${isSelected ? '#C7834B' : '#241711'};
        border: 2px solid #FFFFFF;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 12px rgba(36,23,17,0.35);
        color: #F8F3EA;
        font-size: ${isSelected ? '16px' : '14px'};
        cursor: pointer;
      ">☕</div>
    `,
    iconSize: [isSelected ? 38 : 32, isSelected ? 38 : 32],
    iconAnchor: [isSelected ? 19 : 16, isSelected ? 19 : 16],
    popupAnchor: [0, -18],
  });

const createClusterIcon = (count: number) =>
  L.divIcon({
    className: 'custom-cluster-pin',
    html: `
      <div style="
        width: 38px;
        height: 38px;
        background: #493126;
        border: 3px solid #F8F3EA;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 14px rgba(36,23,17,0.35);
        color: #FFFFFF;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
      ">${count}</div>
    `,
    iconSize: [38, 38],
    iconAnchor: [19, 19],
  });

interface MapControllerProps {
  cafes: Cafe[];
  selectedCafeId?: number | null;
  focusCenter: [number, number] | null;
  focusZoom: number | null;
  onZoomChange: (z: number) => void;
}

const MapController: React.FC<MapControllerProps> = ({
  cafes,
  selectedCafeId,
  focusCenter,
  focusZoom,
  onZoomChange,
}) => {
  const map = useMapEvents({
    zoomend: () => onZoomChange(map.getZoom()),
  });

  useEffect(() => {
    if (focusCenter && focusZoom) {
      map.setView(focusCenter, focusZoom, { animate: true });
    }
  }, [focusCenter, focusZoom, map]);

  useEffect(() => {
    if (selectedCafeId || focusCenter) return;
    const valid = cafes.filter((c) => hasValidCoordinates(c.latitude, c.longitude));
    if (valid.length > 1) {
      const bounds = L.latLngBounds(
        valid.map((c) => [Number(c.latitude), Number(c.longitude)] as [number, number])
      );
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
    } else if (valid.length === 1) {
      map.setView([Number(valid[0].latitude), Number(valid[0].longitude)], 15);
    }
  }, [cafes, selectedCafeId, focusCenter, map]);

  return null;
};

interface CafeMapProps {
  cafes: Cafe[];
  selectedCafeId?: number | null;
  onSelectCafe?: (cafe: Cafe) => void;
  onRequestDirections?: (cafe: Cafe) => void;
  routeCoordinates?: [number, number][];
  height?: string;
  defaultCenter?: [number, number];
  defaultZoom?: number;
}

export const CafeMap: React.FC<CafeMapProps> = ({
  cafes,
  selectedCafeId,
  onSelectCafe,
  onRequestDirections,
  routeCoordinates = [],
  height = '500px',
  defaultCenter = [26.6343, 87.9863],
  defaultZoom = 14,
}) => {
  const mapConfig = useMemo(() => getMapConfig(), []);
  const { userCoords, requestUserLocation, isLocating } = useLocation();
  const [currentZoom, setCurrentZoom] = useState<number>(defaultZoom);
  const [focusCenter, setFocusCenter] = useState<[number, number] | null>(null);
  const [focusZoom, setFocusZoom] = useState<number | null>(null);
  const [tileError, setTileError] = useState(false);

  const validCafes = useMemo(
    () => cafes.filter((c) => hasValidCoordinates(c.latitude, c.longitude)),
    [cafes]
  );

  useEffect(() => {
    if (selectedCafeId) {
      const match = validCafes.find((c) => c.id === selectedCafeId);
      if (match) {
        setFocusCenter([Number(match.latitude), Number(match.longitude)]);
        setFocusZoom(16);
      }
    } else {
      setFocusCenter(null);
      setFocusZoom(null);
    }
  }, [selectedCafeId, validCafes]);

  // Grid-based marker clustering when zoomed out with many cafes
  const clusters = useMemo(() => {
    if (currentZoom >= 15 || validCafes.length <= 15) {
      return validCafes.map((cafe) => ({
        key: `cafe-${cafe.id}`,
        lat: Number(cafe.latitude),
        lng: Number(cafe.longitude),
        cafes: [cafe],
      }));
    }
    const gridSize = currentZoom <= 11 ? 0.04 : currentZoom <= 13 ? 0.015 : 0.005;
    const buckets = new Map<string, Cafe[]>();
    for (const cafe of validCafes) {
      const lat = Number(cafe.latitude);
      const lng = Number(cafe.longitude);
      const cellKey = `${Math.floor(lat / gridSize)}:${Math.floor(lng / gridSize)}`;
      const list = buckets.get(cellKey) || [];
      list.push(cafe);
      buckets.set(cellKey, list);
    }
    return Array.from(buckets.entries()).map(([key, group]) => {
      const avgLat = group.reduce((s, c) => s + Number(c.latitude), 0) / group.length;
      const avgLng = group.reduce((s, c) => s + Number(c.longitude), 0) / group.length;
      return { key, lat: avgLat, lng: avgLng, cafes: group };
    });
  }, [validCafes, currentZoom]);

  const handleLocateMe = async () => {
    const coords = await requestUserLocation();
    if (coords) {
      setFocusCenter([coords.lat, coords.lng]);
      setFocusZoom(15);
    }
  };

  return (
    <div className="relative rounded-2xl overflow-hidden border border-latte/60 shadow-warm bg-cream-100" style={{ height }}>
      {tileError && (
        <div className="absolute top-3 left-3 right-28 z-[1000] bg-amber-50 border border-amber-200 text-amber-900 px-3 py-2 rounded-xl text-xs flex items-center gap-2 shadow-sm">
          <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
          <span>Map tiles failed to load from provider. Cafe markers and list remain active.</span>
        </div>
      )}

      <div className="absolute top-3 right-3 z-[1000]">
        <button
          type="button"
          onClick={handleLocateMe}
          disabled={isLocating}
          title="Center on my location"
          className="glass-panel px-3.5 py-2 rounded-xl text-xs font-semibold text-espresso shadow-md hover:bg-white active:scale-95 transition-all flex items-center gap-1.5"
        >
          <Navigation className={`w-3.5 h-3.5 text-caramel ${isLocating ? 'animate-spin' : ''}`} />
          <span>{isLocating ? 'Locating...' : 'Near Me'}</span>
        </button>
      </div>

      <MapContainer center={defaultCenter} zoom={defaultZoom} scrollWheelZoom={true} className="w-full h-full">
        <TileLayer
          attribution={mapConfig.attribution}
          url={mapConfig.tileUrl}
          maxZoom={mapConfig.maxZoom}
          eventHandlers={{
            tileerror: () => setTileError(true),
            tileload: () => {
              if (tileError) setTileError(false);
            },
          }}
        />
        <MapController
          cafes={validCafes}
          selectedCafeId={selectedCafeId}
          focusCenter={focusCenter}
          focusZoom={focusZoom}
          onZoomChange={setCurrentZoom}
        />

        {routeCoordinates.length > 1 && (
          <Polyline positions={routeCoordinates} pathOptions={{ color: '#C7834B', weight: 5, opacity: 0.85 }} />
        )}

        {userCoords && (
          <Marker
            position={[userCoords.lat, userCoords.lng]}
            icon={L.divIcon({
              className: 'user-location-pin',
              html: `<div style="width:18px;height:18px;background:#2563EB;border:3px solid #FFFFFF;border-radius:50%;box-shadow:0 0 10px rgba(37,99,235,0.6);"></div>`,
              iconSize: [18, 18],
              iconAnchor: [9, 9],
            })}
          >
            <Popup>
              <div className="p-1.5 text-xs font-semibold text-espresso">You are here</div>
            </Popup>
          </Marker>
        )}

        {clusters.map((cluster) => {
          if (cluster.cafes.length > 1) {
            return (
              <Marker
                key={cluster.key}
                position={[cluster.lat, cluster.lng]}
                icon={createClusterIcon(cluster.cafes.length)}
                eventHandlers={{
                  click: () => {
                    setFocusCenter([cluster.lat, cluster.lng]);
                    setFocusZoom(Math.min(mapConfig.maxZoom, currentZoom + 2));
                  },
                }}
              />
            );
          }

          const cafe = cluster.cafes[0];
          const isSelected = cafe.id === selectedCafeId;
          const openStatus = isCafeOpenNow(cafe.opening_hours);
          const straightKm = userCoords
            ? calculateHaversineKm(userCoords.lat, userCoords.lng, Number(cafe.latitude), Number(cafe.longitude))
            : cafe.distance_km ?? null;
          const distanceText = formatDistanceLabel(straightKm);

          return (
            <Marker
              key={cafe.id}
              position={[cluster.lat, cluster.lng]}
              icon={createCoffeeIcon(isSelected)}
              eventHandlers={{
                click: () => onSelectCafe?.(cafe),
              }}
            >
              <Popup>
                <div className="w-60 overflow-hidden">
                  {cafe.cover_image_url && (
                    <div className="h-28 w-full overflow-hidden bg-cream-100 rounded-t-lg">
                      <img src={cafe.cover_image_url} alt={cafe.name} className="w-full h-full object-cover" />
                    </div>
                  )}
                  <div className="p-2.5 space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <h4 className="font-serif text-sm font-bold text-espresso line-clamp-1">{cafe.name}</h4>
                      {openStatus !== null && (
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${
                            openStatus ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-700'
                          }`}
                        >
                          {openStatus ? 'Open' : 'Closed'}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between">
                      <StarRating rating={cafe.average_rating} size="sm" showScore={true} />
                      <span className="text-[10px] font-semibold text-caramel uppercase">{cafe.price_range}</span>
                    </div>
                    <p className="text-[11px] text-subtext truncate flex items-center gap-1">
                      <MapPin className="w-3 h-3 text-caramel shrink-0" />
                      <span>{cafe.address}</span>
                    </p>
                    {distanceText && (
                      <p className="text-[11px] font-semibold text-espresso">{distanceText} (straight-line)</p>
                    )}
                    {cafe.description && (
                      <p className="text-[11px] text-coffee-brown line-clamp-2">{cafe.description}</p>
                    )}
                    <div className="pt-2 border-t border-latte/40 flex justify-between items-center gap-2">
                      <Link
                        to={`/cafes/${cafe.slug}`}
                        className="text-xs font-bold text-caramel hover:text-espresso transition-colors"
                      >
                        View Details →
                      </Link>
                      {onRequestDirections ? (
                        <button
                          type="button"
                          onClick={() => onRequestDirections(cafe)}
                          className="text-[11px] font-semibold text-espresso hover:text-caramel underline"
                        >
                          Get Directions
                        </button>
                      ) : (
                        <a
                          href={getOsmDirectionsUrl(cafe.latitude, cafe.longitude)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-[11px] text-subtext hover:text-espresso underline"
                        >
                          Directions
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              </Popup>
            </Marker>
          );
        })}
      </MapContainer>
    </div>
  );
};
