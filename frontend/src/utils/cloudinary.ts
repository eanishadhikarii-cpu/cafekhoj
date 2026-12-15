export const FALLBACK_CAFE_IMAGE =
  'https://images.unsplash.com/photo-1501339847302-ac426a4a7cbb?auto=format&fit=crop&w=800&q=80';

export interface CloudinaryTransformOptions {
  width?: number;
  height?: number;
  crop?: 'fill' | 'limit' | 'thumb' | 'fit' | 'scale';
  quality?: string;
  format?: string;
}

export function isCloudinaryUrl(url?: string | null): boolean {
  if (!url) return false;
  return url.includes('res.cloudinary.com') && url.includes('/image/upload/');
}

/**
 * Injects Cloudinary f_auto,q_auto and responsive dimension transformations
 * while preserving non-Cloudinary legacy URLs untouched.
 */
export function getOptimizedImageUrl(
  url?: string | null,
  opts: CloudinaryTransformOptions = {}
): string {
  const cleanUrl = (url || '').trim();
  if (!cleanUrl) return FALLBACK_CAFE_IMAGE;
  if (!isCloudinaryUrl(cleanUrl)) return cleanUrl;

  const [prefix, rest] = cleanUrl.split('/image/upload/');
  if (!rest) return cleanUrl;

  const transforms: string[] = [
    `f_${opts.format || 'auto'}`,
    `q_${opts.quality || 'auto'}`,
  ];
  if (opts.width) transforms.push(`w_${opts.width}`);
  if (opts.height) transforms.push(`h_${opts.height}`);
  if (opts.crop) transforms.push(`c_${opts.crop}`);

  const transformSegment = transforms.join(',');

  // Avoid duplicating if transformations are already present right after /image/upload/
  const firstSegment = rest.split('/')[0] || '';
  if (firstSegment.includes('f_auto') || firstSegment.includes('q_auto')) {
    return cleanUrl;
  }

  return `${prefix}/image/upload/${transformSegment}/${rest}`;
}

export function getResponsiveSrcSet(
  url?: string | null,
  widths: number[] = [400, 800, 1200]
): string | undefined {
  if (!isCloudinaryUrl(url)) return undefined;
  return widths
    .map((w) => `${getOptimizedImageUrl(url, { width: w, crop: 'limit' })} ${w}w`)
    .join(', ');
}
