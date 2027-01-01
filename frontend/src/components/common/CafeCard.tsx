import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, MapPin, Navigation } from 'lucide-react';
import { Cafe } from '../../types';
import { StarRating } from './StarRating';
import { Badge } from './Badge';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { FALLBACK_CAFE_IMAGE, getOptimizedImageUrl, getResponsiveSrcSet } from '../../utils/cloudinary';
import styles from './CafeCard.module.css';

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

  const isVerified = cafe.listing_status === 'VERIFIED' || cafe.verification_status === 'verified';
  const isClaimed = !isVerified && cafe.listing_status === 'CLAIMED';
  const isUnverified = !isVerified && !isClaimed;

  const rawCoverUrl = cafe.cover_image_url || FALLBACK_CAFE_IMAGE;
  const coverUrl = getOptimizedImageUrl(rawCoverUrl, { width: 600, crop: 'fill' });
  const coverSrcSet = getResponsiveSrcSet(rawCoverUrl, [400, 600, 900]);
  const primaryCategory =
    cafe.categories?.[0]?.name || (cafe.business_type ? cafe.business_type.replace(/_/g, ' ') : 'Cafe');

  return (
    <article className={`${styles.card} ${layout === 'horizontal' ? styles.horizontal : ''}`}>
      <div className={styles.media}>
        <Link to={`/cafes/${cafe.slug}`} className={`${styles.mediaLink} ck-focus-ring`}>
          <img
            src={coverUrl}
            srcSet={coverSrcSet}
            sizes={layout === 'horizontal' ? '(max-width: 640px) 100vw, 224px' : '(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 25vw'}
            alt={cafe.name}
            loading="lazy"
            onError={(e) => {
              const img = e.currentTarget as HTMLImageElement;
              if (img.src !== FALLBACK_CAFE_IMAGE) img.src = FALLBACK_CAFE_IMAGE;
            }}
            className={styles.img}
          />
        </Link>

        <div className={styles.badgeSlot}>
          {isVerified && <Badge type="verified" />}
          {isClaimed && <Badge type="claimed" />}
          {isUnverified && <Badge type="unverified" />}
          {cafe.is_sample_data && <Badge type="sample" />}
        </div>

        <button
          type="button"
          onClick={handleToggleFav}
          disabled={isTogglingFav}
          aria-label={isFavourited ? 'Remove from saved' : 'Save to favourites'}
          className={`${styles.favBtn} ck-focus-ring`}
        >
          <Heart
            size={17}
            color={isFavourited ? '#D92D20' : '#202820'}
            fill={isFavourited ? '#D92D20' : 'none'}
            aria-hidden="true"
          />
        </button>

        {cafe.distance_km !== undefined && (
          <div className={styles.distancePill}>
            <Navigation size={12} color="var(--ck-primary)" aria-hidden="true" />
            <span>{cafe.distance_km} km</span>
          </div>
        )}
      </div>

      <div className={styles.body}>
        <div>
          <div className={styles.topMeta}>
            <Badge type="price" text={cafe.price_range} />
            <span className={styles.categoryText}>{primaryCategory}</span>
          </div>

          <Link to={`/cafes/${cafe.slug}`} className={`${styles.titleLink} ck-focus-ring`}>
            <h3 className={styles.title}>{cafe.name}</h3>
          </Link>

          <p className={styles.locationLine}>
            <MapPin size={13} color="var(--ck-primary)" aria-hidden="true" />
            <span>
              {cafe.location?.neighbourhood ? `${cafe.location.neighbourhood}, ` : ''}
              {cafe.location?.city || cafe.address}
            </span>
          </p>
        </div>

        <div className={styles.footer}>
          <StarRating
            rating={Number(cafe.average_rating || 0)}
            reviewCount={cafe.review_count || 0}
            size="sm"
          />
          <Link to={`/cafes/${cafe.slug}`} className={`${styles.exploreLink} ck-focus-ring`}>
            Explore →
          </Link>
        </div>
      </div>
    </article>
  );
};
