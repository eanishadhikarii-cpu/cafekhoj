import React, { useEffect, useMemo, useState } from 'react';
import { MapContainer, TileLayer, Marker, useMapEvents, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { getMapConfig, hasValidCoordinates } from '../../utils/mapConfig';
import { MapPin, Save, Loader2 } from 'lucide-react';

const pickerIcon = L.divIcon({
  className: 'location-picker-pin',
  html: `<div style="width:32px;height:32px;background:#C7834B;border:3px solid #FFFFFF;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#FFFFFF;box-shadow:0 4px 12px rgba(36,23,17,0.4);">📍</div>`,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
});

function ClickHandler({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({
    click: (e) => {
      onPick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
    },
  });
  return null;
}

function CenterUpdater({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lng], map.getZoom());
  }, [lat, lng, map]);
  return null;
}

interface LocationPickerMapProps {
  initialLat?: number | string | null;
  initialLng?: number | string | null;
  onSave?: (lat: number, lng: number) => Promise<void>;
  onSelectCoordinates?: (lat: number, lng: number, addressHint?: string) => void;
  title?: string;
}

export const LocationPickerMap: React.FC<LocationPickerMapProps> = ({
  initialLat,
  initialLng,
  onSave,
  onSelectCoordinates,
  title = 'Pin Cafe Coordinates on Map',
}) => {
  const mapConfig = useMemo(() => getMapConfig(), []);
  const startLat = hasValidCoordinates(initialLat, initialLng) ? Number(initialLat) : 26.6343;
  const startLng = hasValidCoordinates(initialLat, initialLng) ? Number(initialLng) : 87.9863;

  const [lat, setLat] = useState<number>(startLat);
  const [lng, setLng] = useState<number>(startLng);
  const [isSaving, setIsSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (hasValidCoordinates(initialLat, initialLng)) {
      setLat(Number(initialLat));
      setLng(Number(initialLng));
    }
  }, [initialLat, initialLng]);

  const handleSave = async () => {
    if (!onSave) return;
    setIsSaving(true);
    setStatusMsg(null);
    try {
      await onSave(lat, lng);
      setStatusMsg('Coordinates saved.');
    } catch (err: any) {
      setStatusMsg(err?.message || 'Failed to save coordinates.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="space-y-3 bg-cream-50 p-4 rounded-2xl border border-latte">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin className="w-4 h-4 text-caramel" />
          <span className="text-xs font-bold text-espresso">{title}</span>
        </div>
        <span className="text-[11px] font-mono text-subtext">
          {lat.toFixed(6)}, {lng.toFixed(6)}
        </span>
      </div>

      <p className="text-[11px] text-subtext">
        Click anywhere on the map or drag the pin to adjust the exact cafe coordinates.
      </p>

      <div className="h-64 rounded-xl overflow-hidden border border-latte">
        <MapContainer center={[lat, lng]} zoom={15} className="w-full h-full">
          <TileLayer
            attribution={mapConfig.attribution}
            url={mapConfig.tileUrl}
            maxZoom={mapConfig.maxZoom}
          />
          <ClickHandler
            onPick={(newLat, newLng) => {
              setLat(newLat);
              setLng(newLng);
              onSelectCoordinates?.(newLat, newLng);
            }}
          />
          <CenterUpdater lat={lat} lng={lng} />
          <Marker
            position={[lat, lng]}
            draggable={true}
            icon={pickerIcon}
            eventHandlers={{
              dragend: (e) => {
                const pos = e.target.getLatLng();
                const nextLat = Number(pos.lat.toFixed(6));
                const nextLng = Number(pos.lng.toFixed(6));
                setLat(nextLat);
                setLng(nextLng);
                onSelectCoordinates?.(nextLat, nextLng);
              },
            }}
          />
        </MapContainer>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs">
          <input
            type="number"
            step="0.000001"
            value={lat}
            onChange={(e) => {
              const nextLat = Number(e.target.value);
              setLat(nextLat);
              onSelectCoordinates?.(nextLat, lng);
            }}
            aria-label="Latitude"
            className="w-28 px-2.5 py-1.5 rounded-lg border border-latte bg-white text-xs font-mono"
          />
          <input
            type="number"
            step="0.000001"
            value={lng}
            onChange={(e) => {
              const nextLng = Number(e.target.value);
              setLng(nextLng);
              onSelectCoordinates?.(lat, nextLng);
            }}
            aria-label="Longitude"
            className="w-28 px-2.5 py-1.5 rounded-lg border border-latte bg-white text-xs font-mono"
          />
        </div>
        {onSave && (
          <button
            type="button"
            onClick={handleSave}
            disabled={isSaving}
            className="px-4 py-2 rounded-xl bg-espresso text-white text-xs font-bold hover:bg-coffee-brown disabled:opacity-60 flex items-center gap-1.5"
          >
            {isSaving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
            <span>{isSaving ? 'Saving...' : 'Save Location'}</span>
          </button>
        )}
      </div>
      {statusMsg && <p className="text-xs font-medium text-espresso">{statusMsg}</p>}
    </div>
  );
};
