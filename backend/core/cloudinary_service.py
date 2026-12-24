import logging
import os
from io import BytesIO
from django.conf import settings
from PIL import Image, UnidentifiedImageError

import cloudinary
import cloudinary.uploader

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_MIME_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
ALLOWED_PILLOW_FORMATS = {'JPEG', 'PNG', 'WEBP'}
# Cap decoded pixel count (~25 megapixels) to defend against decompression bombs
Image.MAX_IMAGE_PIXELS = 25_000_000

CLOUDINARY_FOLDER_MAP = {
    'cafe_cover': 'cafekhoj/cafes/covers',
    'cafe_gallery': 'cafekhoj/cafes/galleries',
    'cafe_interior': 'cafekhoj/cafes/interiors',
    'cafe_exterior': 'cafekhoj/cafes/exteriors',
    'menu': 'cafekhoj/menus',
    'food': 'cafekhoj/food',
    'profile': 'cafekhoj/profiles',
    'banner': 'cafekhoj/banners',
}


class CloudinaryConfigurationError(Exception):
    """Raised when Cloudinary credentials are missing."""


class ImageValidationError(Exception):
    """Raised when an uploaded file fails extension, MIME, size, or image integrity checks."""


class CloudinaryUploadError(Exception):
    """Raised when Cloudinary fails to store or delete an image."""


def is_cloudinary_configured() -> bool:
    return bool(
        getattr(settings, 'CLOUDINARY_CLOUD_NAME', '')
        and getattr(settings, 'CLOUDINARY_API_KEY', '')
        and getattr(settings, 'CLOUDINARY_API_SECRET', '')
    )


def configure_cloudinary() -> None:
    if not is_cloudinary_configured():
        raise CloudinaryConfigurationError(
            "Cloudinary is not configured. Please set CLOUDINARY_CLOUD_NAME, "
            "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET in your environment."
        )
    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True,
    )


def validate_image_file(uploaded_file) -> bytes:
    """
    Validates uploaded image size, extension, MIME type, and actual image payload via Pillow.
    Returns raw bytes on success.
    """
    if uploaded_file is None:
        raise ImageValidationError("No image file was provided.")

    max_bytes = getattr(settings, 'CLOUDINARY_MAX_UPLOAD_BYTES', 5 * 1024 * 1024)
    file_size = getattr(uploaded_file, 'size', None)
    if file_size is not None and file_size > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ImageValidationError(f"Image file exceeds the maximum allowed size of {max_mb} MB.")

    filename = getattr(uploaded_file, 'name', '') or ''
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ImageValidationError(
            "Unsupported image extension. Allowed formats: JPG, JPEG, PNG, WEBP."
        )

    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower().split(';')[0].strip()
    if content_type and content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise ImageValidationError(
            "Unsupported image MIME type. Allowed types: image/jpeg, image/png, image/webp."
        )

    raw_bytes = uploaded_file.read()
    if hasattr(uploaded_file, 'seek'):
        uploaded_file.seek(0)

    if not raw_bytes:
        raise ImageValidationError("Uploaded image file is empty.")
    if len(raw_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ImageValidationError(f"Image file exceeds the maximum allowed size of {max_mb} MB.")

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            if (img.format or '').upper() not in ALLOWED_PILLOW_FORMATS:
                raise ImageValidationError(
                    "Invalid image binary format. Allowed formats: JPEG, PNG, WEBP."
                )
            img.verify()
    except Image.DecompressionBombError as exc:
        raise ImageValidationError("Image dimensions exceed safe limits.") from exc
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError("The uploaded file is not a valid image.") from exc

    return raw_bytes


def get_cloudinary_folder(image_type: str, cafe_id=None) -> str:
    base_folder = CLOUDINARY_FOLDER_MAP.get(image_type, CLOUDINARY_FOLDER_MAP['cafe_gallery'])
    if cafe_id and image_type in ('cafe_cover', 'cafe_gallery', 'cafe_interior', 'cafe_exterior', 'menu', 'food', 'banner'):
        return f"{base_folder}/{cafe_id}"
    return base_folder


def upload_image_to_cloudinary(uploaded_file, image_type: str = 'cafe_gallery', cafe_id=None) -> dict:
    """
    Validates an uploaded image and uploads it to Cloudinary under an organized folder.
    Returns secure_url, public_id, width, height, format, and bytes.
    """
    raw_bytes = validate_image_file(uploaded_file)
    configure_cloudinary()
    folder = get_cloudinary_folder(image_type, cafe_id=cafe_id)

    try:
        result = cloudinary.uploader.upload(
            BytesIO(raw_bytes),
            folder=folder,
            resource_type='image',
            unique_filename=True,
            overwrite=False,
        )
    except Exception as exc:
        logger.error("Cloudinary upload failed for folder=%s: %s", folder, exc.__class__.__name__)
        raise CloudinaryUploadError("Failed to upload image to cloud storage. Please try again.") from exc

    secure_url = result.get('secure_url')
    public_id = result.get('public_id')
    if not secure_url or not public_id:
        raise CloudinaryUploadError("Cloud storage did not return a valid image URL.")

    return {
        'secure_url': secure_url,
        'public_id': public_id,
        'image_type': image_type if image_type in CLOUDINARY_FOLDER_MAP else 'cafe_gallery',
        'width': result.get('width'),
        'height': result.get('height'),
        'format': result.get('format'),
        'bytes': result.get('bytes'),
    }


def delete_image_from_cloudinary(public_id: str) -> bool:
    """
    Safely deletes an image resource from Cloudinary by public_id.
    Returns True if deleted or no public_id was stored; False on remote failure.
    """
    if not public_id:
        return True
    if not is_cloudinary_configured():
        logger.warning("Skipping Cloudinary deletion because Cloudinary is not configured.")
        return False
    try:
        configure_cloudinary()
        res = cloudinary.uploader.destroy(public_id, resource_type='image', invalidate=True)
        return res.get('result') in ('ok', 'not found')
    except Exception as exc:
        logger.error("Cloudinary deletion failed for public_id=%s: %s", public_id, exc.__class__.__name__)
        return False
