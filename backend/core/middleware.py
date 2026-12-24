from django.conf import settings


class SecurityHeadersMiddleware:
    """
    Applies defense-in-depth HTTP security headers (CSP, Permissions-Policy,
    Referrer-Policy) without breaking Cloudinary, Leaflet/OSM, or React SPA assets.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        csp = getattr(
            settings,
            'CONTENT_SECURITY_POLICY',
            (
                "default-src 'self'; "
                "img-src 'self' data: blob: https://res.cloudinary.com https://*.tile.openstreetmap.org https://*.basemaps.cartocdn.com; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' data: https://fonts.gstatic.com; "
                "script-src 'self'; "
                "connect-src 'self' https://cafekhoj-api.onrender.com https://api.cloudinary.com; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            ),
        )
        if csp and 'Content-Security-Policy' not in response:
            response['Content-Security-Policy'] = csp

        permissions_policy = getattr(
            settings,
            'PERMISSIONS_POLICY',
            'geolocation=(self), camera=(), microphone=(), payment=()',
        )
        if permissions_policy and 'Permissions-Policy' not in response:
            response['Permissions-Policy'] = permissions_policy

        referrer_policy = getattr(settings, 'SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin')
        if referrer_policy and 'Referrer-Policy' not in response:
            response['Referrer-Policy'] = referrer_policy

        return response
