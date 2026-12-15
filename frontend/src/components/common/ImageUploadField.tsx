import React, { useRef, useState } from 'react';
import { Upload, X, CheckCircle2, AlertCircle, Loader2, Image as ImageIcon } from 'lucide-react';
import { api } from '../../services/api';
import { getOptimizedImageUrl } from '../../utils/cloudinary';

const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

export type UploadImageType =
  | 'cafe_cover'
  | 'cafe_gallery'
  | 'cafe_interior'
  | 'cafe_exterior'
  | 'menu'
  | 'food'
  | 'profile'
  | 'banner';

interface ImageUploadFieldProps {
  label: string;
  imageType: UploadImageType;
  cafeId?: number;
  value: string;
  onChange: (url: string, publicId?: string) => void;
  helperText?: string;
  allowUrlInput?: boolean;
}

export const ImageUploadField: React.FC<ImageUploadFieldProps> = ({
  label,
  imageType,
  cafeId,
  value,
  onChange,
  helperText = 'JPG, JPEG, PNG, or WEBP up to 5 MB. Optimized automatically via Cloudinary.',
  allowUrlInput = true,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  const [previewUrl, setPreviewUrl] = useState<string>('');
  const [isUploading, setIsUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || isUploading) return;

    setErrorMsg(null);
    setSuccessMsg(null);

    if (!ALLOWED_TYPES.includes(file.type)) {
      setErrorMsg('Unsupported file format. Please select a JPG, JPEG, PNG, or WEBP image.');
      e.target.value = '';
      return;
    }

    if (file.size > MAX_SIZE_BYTES) {
      setErrorMsg('Image exceeds the 5 MB limit. Please choose a smaller file.');
      e.target.value = '';
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
    setIsUploading(true);
    setProgress(5);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await api.uploadImage(file, {
        imageType,
        cafeId,
        signal: controller.signal,
        onProgress: (pct) => setProgress(pct),
      });

      onChange(res.secure_url, res.public_id);
      setSuccessMsg('Image uploaded and optimized.');
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to upload image.');
      setPreviewUrl('');
    } finally {
      setIsUploading(false);
      abortRef.current = null;
      URL.revokeObjectURL(objectUrl);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    setIsUploading(false);
    setProgress(0);
    setPreviewUrl('');
  };

  const displayPreview = previewUrl || (value ? getOptimizedImageUrl(value, { width: 400, crop: 'limit' }) : '');

  return (
    <div className="space-y-2.5">
      <label className="block text-xs font-bold uppercase tracking-wider text-espresso">
        {label}
      </label>

      <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-3.5 rounded-2xl border border-latte bg-cream-50/50">
        {/* Preview Box */}
        <div className="w-24 h-20 rounded-xl overflow-hidden border border-latte bg-cream-100 flex items-center justify-center flex-shrink-0 relative">
          {displayPreview ? (
            <img
              src={displayPreview}
              alt="Preview"
              className="w-full h-full object-cover"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).style.display = 'none';
              }}
            />
          ) : (
            <ImageIcon className="w-6 h-6 text-subtext/60" />
          )}
          {isUploading && (
            <div className="absolute inset-0 bg-espresso/60 flex items-center justify-center">
              <Loader2 className="w-5 h-5 text-white animate-spin" />
            </div>
          )}
        </div>

        {/* Upload Controls */}
        <div className="flex-1 w-full space-y-2 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              onChange={handleFileChange}
              disabled={isUploading}
              className="hidden"
            />
            <button
              type="button"
              disabled={isUploading}
              onClick={() => fileInputRef.current?.click()}
              className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-espresso text-cream hover:bg-espresso-700 disabled:opacity-50 transition-colors flex items-center gap-1.5"
            >
              <Upload className="w-3.5 h-3.5 text-caramel" />
              <span>{isUploading ? `Uploading (${progress}%)` : value ? 'Replace Image' : 'Upload Image'}</span>
            </button>

            {isUploading && (
              <button
                type="button"
                onClick={handleCancel}
                className="min-h-[40px] px-3 py-2 rounded-xl text-xs font-semibold bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200 flex items-center gap-1"
              >
                <X className="w-3.5 h-3.5" />
                <span>Cancel</span>
              </button>
            )}

            {value && !isUploading && (
              <button
                type="button"
                onClick={() => {
                  onChange('', '');
                  setSuccessMsg(null);
                  setErrorMsg(null);
                }}
                className="min-h-[40px] px-3 py-2 rounded-xl text-xs font-semibold text-subtext hover:text-rose-600 hover:bg-rose-50 transition-colors"
              >
                Clear
              </button>
            )}
          </div>

          {/* Progress Bar */}
          {isUploading && (
            <div className="w-full h-1.5 bg-latte/50 rounded-full overflow-hidden">
              <div
                className="h-full bg-caramel transition-all duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
          )}

          {/* Optional Direct URL input for backward compatibility */}
          {allowUrlInput && (
            <input
              type="url"
              value={value}
              onChange={(e) => onChange(e.target.value, '')}
              disabled={isUploading}
              placeholder="Or paste an existing image URL (https://...)"
              className="w-full text-xs p-2 rounded-xl border border-latte bg-white text-espresso focus:outline-none focus:border-caramel"
            />
          )}

          <p className="text-[11px] text-subtext">{helperText}</p>
        </div>
      </div>

      {errorMsg && (
        <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-rose-500" />
          <span>{errorMsg}</span>
        </div>
      )}

      {successMsg && !errorMsg && (
        <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-emerald-600" />
          <span>{successMsg}</span>
        </div>
      )}
    </div>
  );
};
