import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, MapPin, Navigation, Star } from 'lucide-react';
import { Cafe } from '../../types';
import { StarRating } from './StarRating';
import { Badge } from './Badge';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { FALLBACK_CAFE_IMAGE, getOptimizedImageUrl, getResponsiveSrcSet } from '../../utils/cloudinary';

interface CafeCardProps {
  cafe: Cafe;
  layout?: 'grid' | 'horizontal';
  onFavouriteChange?: (cafeId: number, isFav: boolean) => void;
}

export const CafeCard: React.FC<CafeCardProps> = ({ cafe, layout = 'grid', onFavouriteChange }) => {
  const { user } = useAuth();
  const [isFavourited, setIsFavourited] = useState<boolean>(!!cafe.is_favourited);
  const [isTogglingFav, setIsTogglingFav] = useState<boolean>(false);

  const handleToggleFav = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!user) {
      window.location.href = '/login?redirect=' + encodeURIComponent(window.location.pathname);
      return;
    }

    try {
      setIsTogglingFav(true);
      const res = await api.toggleFavourite(cafe.id);
      setIsFavourited(res.is_favourited);
      if (onFavouriteChange) onFavouriteChange(cafe.id, res.is_favourited);
    } catch (err) {
      console.error('Failed to toggle favourite:', err);
    } finally {
      setIsTogglingFav(false);
    }
  };

  const isVerified = cafe.verification_status === 'verified';
  const rawCoverUrl = cafe.cover_image_url || FALLBACK_CAFE_IMAGE;
  const coverUrl = getOptimizedImageUrl(rawCoverUrl, { width: 600, crop: 'fill' });
  const coverSrcSet = getResponsiveSrcSet(rawCoverUrl, [400, 600, 900]);

  if (layout === 'horizontal') {
    return (
      <div className="group bg-white rounded-2xl p-3 sm:p-4 border border-latte/60 shadow-warm hover:shadow-warm-lg transition-all duration-300 flex flex-col sm:flex-row gap-4 relative overflow-hidden">
        {/* Cover Photo */}
        <Link to={`/cafes/${cafe.slug}`} className="w-full sm:w-56 h-48 sm:h-auto sm:min-h-[160px] rounded-xl overflow-hidden relative block flex-shrink-0 bg-cream-100">
          <img
            src={coverUrl}
            srcSet={coverSrcSet}
            sizes="(max-width: 640px) 100vw, 224px"
            alt={cafe.name}
            loading="lazy"
            onError={(e) => {
              const img = e.currentTarget as HTMLImageElement;
              if (img.src !== FALLBACK_CAFE_IMAGE) img.src = FALLBACK_CAFE_IMAGE;
            }}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out"
          />
          <button
            type="button"
            onClick={handleToggleFav}
            disabled={isTogglingFav}
            aria-label={isFavourited ? 'Remove from saved' : 'Save to favourites'}
            className="absolute top-2.5 right-2.5 min-h-[44px] min-w-[44px] flex items-center justify-center p-2 rounded-full glass-panel shadow-sm hover:scale-110 active:scale-95 transition-transform focus:outline-none"
          >
            <Heart
              className={`w-4 h-4 transition-colors ${
                isFavourited ? 'text-rose-500 fill-rose-500' : 'text-espresso/70'
              }`}
            />
          </button>
        </Link>

        {/* Content */}
        <div className="flex-1 flex flex-col justify-between min-w-0">
          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5 flex-wrap">
              <div className="flex items-center gap-1.5 flex-wrap">
                {isVerified && <Badge type="verified" />}
                {cafe.is_sample_data && <Badge type="sample" />}
                <Badge type="price" text={cafe.price_range} />
              </div>
              {cafe.distance_km !== undefined && (
                <span className="text-xs font-semibold text-caramel flex items-center gap-1">
                  <Navigation className="w-3 h-3" />
                  {cafe.distance_km} km away
                </span>
              )}
            </div>

            <Link to={`/cafes/${cafe.slug}`} className="block">
              <h3 className="font-serif text-lg sm:text-xl font-bold text-espresso group-hover:text-caramel transition-colors truncate">
                {cafe.name}
              </h3>
            </Link>

            <p className="text-xs text-subtext line-clamp-1 mt-0.5">
              {cafe.tagline || cafe.description}
            </p>

            <div className="flex items-center gap-1.5 text-xs text-subtext mt-2">
              <MapPin className="w-3.5 h-3.5 text-caramel flex-shrink-0" />
              <span className="truncate">{cafe.address}</span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-3 mt-3 border-t border-latte/40 gap-2">
            <StarRating rating={cafe.average_rating} reviewCount={cafe.review_count} size="sm" />
            <Link
              to={`/cafes/${cafe.slug}`}
              className="min-h-[44px] px-3 py-2 rounded-xl text-xs font-bold text-caramel hover:text-espresso flex items-center transition-colors"
            >
              <span>View Details →</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="group bg-white rounded-2xl overflow-hidden border border-latte/60 shadow-warm hover:shadow-warm-lg transition-all duration-300 flex flex-col relative w-full">
      {/* Photo Container */}
      <div className="relative h-48 sm:h-52 w-full overflow-hidden bg-cream-100">
        <Link to={`/cafes/${cafe.slug}`} className="block w-full h-full">
          <img
            src={coverUrl}
            srcSet={coverSrcSet}
            sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
            alt={cafe.name}
            loading="lazy"
            onError={(e) => {
              const img = e.currentTarget as HTMLImageElement;
              if (img.src !== FALLBACK_CAFE_IMAGE) img.src = FALLBACK_CAFE_IMAGE;
            }}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out"
          />
        </Link>

        {/* Top Badges */}
        <div className="absolute top-3 left-3 flex flex-col gap-1 items-start pointer-events-none">
          {isVerified && <Badge type="verified" />}
          {cafe.is_sample_data && <Badge type="sample" />}
        </div>

        {/* Favourite Button (Touch Target >= 44px) */}
        <button
          type="button"
          onClick={handleToggleFav}
          disabled={isTogglingFav}
          aria-label={isFavourited ? 'Remove from saved' : 'Save to favourites'}
          className="absolute top-2.5 right-2.5 min-h-[44px] min-w-[44px] p-2 rounded-full glass-panel shadow-sm hover:scale-110 active:scale-95 transition-transform focus:outline-none flex items-center justify-center"
        >
          <Heart
            className={`w-4 h-4 transition-colors ${
              isFavourited ? 'text-rose-500 fill-rose-500' : 'text-espresso/70'
            }`}
          />
        </button>

        {/* Distance Pill */}
        {cafe.distance_km !== undefined && (
          <div className="absolute bottom-3 left-3 glass-panel px-2.5 py-1 rounded-full text-[11px] font-semibold text-espresso flex items-center gap-1 shadow-sm">
            <Navigation className="w-3 h-3 text-caramel" />
            <span>{cafe.distance_km} km</span>
          </div>
        )}
      </div>

      {/* Body */}
      <div className="p-4 flex-1 flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between gap-2 mb-1.5">
            <Badge type="price" text={cafe.price_range} />
            <span className="text-[11px] font-medium text-subtext truncate max-w-[120px]">
              {cafe.location?.neighbourhood || cafe.location?.city}
            </span>
          </div>

          <Link to={`/cafes/${cafe.slug}`} className="block">
            <h3 className="font-serif text-base sm:text-lg font-bold text-espresso group-hover:text-caramel transition-colors line-clamp-1">
              {cafe.name}
            </h3>
          </Link>

          <p className="text-xs text-subtext line-clamp-2 mt-1 leading-relaxed">
            {cafe.tagline || cafe.description}
          </p>
        </div>

        <div className="pt-3 mt-3 border-t border-latte/40 flex items-center justify-between gap-2">
          <StarRating rating={cafe.average_rating} reviewCount={cafe.review_count} size="sm" />
          <Link
            to={`/cafes/${cafe.slug}`}
            className="min-h-[44px] px-2 py-2 text-xs font-bold text-caramel hover:text-espresso flex items-center transition-colors -mr-2"
          >
            <span>Explore →</span>
          </Link>
        </div>
      </div>
    </div>
  );
};
