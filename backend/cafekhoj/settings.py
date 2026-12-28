import os
import ipaddress
import secrets
import sys
from pathlib import Path
from datetime import timedelta
import dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present (local development) without overriding platform env vars
dotenv.load_dotenv(BASE_DIR / '.env', override=False)

IS_TESTING = 'test' in sys.argv or any('pytest' in arg for arg in sys.argv)
IS_COLLECTSTATIC = 'collectstatic' in sys.argv

# ---------------------------------------------------------------------------
# SECURITY
# ---------------------------------------------------------------------------

# Default to False so production hosts that omit the variable are safe.
# Set DEBUG=True explicitly in your local .env for development.
DEBUG = os.getenv('DEBUG', 'False').lower() in ('true', '1', 't')

_PLACEHOLDER_PREFIXES = (
    'change-me',
    'your-',
    'cafekhoj-dev-insecure',
    'django-insecure-',
    '${{',
    '<',
)

def _is_placeholder_secret(value: str) -> bool:
    lowered = value.lower()
    return any(lowered.startswith(prefix) or prefix in lowered for prefix in _PLACEHOLDER_PREFIXES)


SECRET_KEY = os.getenv('SECRET_KEY', '').strip()

# Refuse to start in production without a strong, non-placeholder SECRET_KEY.
if not DEBUG and not IS_COLLECTSTATIC and not IS_TESTING:
    if not SECRET_KEY or len(SECRET_KEY) < 32 or _is_placeholder_secret(SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY must be set via environment variable to a secure random value "
            "(at least 32 characters) in production (DEBUG=False). "
            "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(50))\""
        )
elif not SECRET_KEY or _is_placeholder_secret(SECRET_KEY):
    # Ephemeral runtime key for local dev/testing/collectstatic when no .env key is provided.
    SECRET_KEY = secrets.token_urlsafe(50)

_DEFAULT_ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver', 'cafekhoj-api.onrender.com']
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        'ALLOWED_HOSTS',
        ','.join(_DEFAULT_ALLOWED_HOSTS),
    ).split(',')
    if host.strip()
]
# Automatically permit Render's dynamic external hostname if present
_render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME')
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_host)

# ---------------------------------------------------------------------------
# APPLICATION DEFINITION
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'django_filters',

    # Local apps
    'core',
    'cafes',
    'reviews',
    'business',
]

try:
    import whitenoise  # noqa: F401
    HAS_WHITENOISE = True
except ImportError:
    HAS_WHITENOISE = False

MIDDLEWARE = [
    # CorsMiddleware must be before any middleware that generates responses.
    'corsheaders.middleware.CorsMiddleware',
    # SecurityMiddleware must be second; WhiteNoise is inserted after it when staticfiles/ exists or in prod.
    'django.middleware.security.SecurityMiddleware',
]

MIDDLEWARE.extend([
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.SecurityHeadersMiddleware',
])

ROOT_URLCONF = 'cafekhoj.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'cafekhoj.wsgi.application'

# ---------------------------------------------------------------------------
# DATABASE
# ---------------------------------------------------------------------------

# Check primary and fallback database environment variables
raw_db_url = os.getenv('DATABASE_URL', '').strip()
if not raw_db_url or raw_db_url.startswith('${{'):
    for alt_var in ('INTERNAL_DATABASE_URL', 'POSTGRES_URL', 'RENDER_POSTGRES_URL'):
        candidate = os.getenv(alt_var, '').strip()
        if candidate and not candidate.startswith('${{'):
            raw_db_url = candidate
            break

DATABASE_URL = raw_db_url


def configure_database(
    database_url: str,
    debug: bool,
    base_dir: Path,
    is_collectstatic: bool = False,
    is_testing: bool = False,
) -> dict:
    """
    Safely configure Django database backend with strict production safeguards.
    Supports Supabase direct, session pooler, transaction pooler, and Render PostgreSQL.
    Strictly forbids SQLite in production runtime.
    Robustly handles bracketed domain hostnames and passwords with special characters.
    """
    url_str = (database_url or '').strip()

    if is_testing:
        # Keep automated test runs isolated from remote/production Supabase databases
        # unless an explicit TEST_DATABASE_URL is configured for CI.
        test_db_url = os.getenv('TEST_DATABASE_URL', '').strip()
        if not test_db_url:
            return {
                'default': {
                    'ENGINE': 'django.db.backends.sqlite3',
                    'NAME': ':memory:',
                }
            }
        url_str = test_db_url

    if url_str.startswith('postgres://') or url_str.startswith('postgresql://'):
        import re
        import urllib.parse

        # 1. Sanitize accidental square brackets around hostnames
        # Python's urllib.parse treats @[hostname] as an IPv6 literal and raises ValueError if not valid IPv6.
        # If brackets enclose a standard domain (containing dots/letters other than pure hex), remove the brackets.
        def _unbracket(m):
            h = m.group(1)
            if '.' in h and not re.match(r'^[0-9a-fA-F:]+$', h):
                return '@' + h
            return m.group(0)

        cleaned_url = re.sub(r'@\[([a-zA-Z0-9.-]+)\]', _unbracket, url_str)

        # 2. Handle passwords with special characters (like '@' or '#') by splitting at the LAST '@' in the netloc
        prefix = 'postgres://' if cleaned_url.startswith('postgres://') else 'postgresql://'
        rest = cleaned_url[len(prefix):]
        path_and_query = ''
        if '/' in rest:
            netloc, path_and_query = rest.split('/', 1)
            path_and_query = '/' + path_and_query
        else:
            netloc = rest

        if '@' in netloc:
            userinfo, hostinfo = netloc.rsplit('@', 1)
            if ':' in userinfo:
                user, pwd = userinfo.split(':', 1)
            else:
                user, pwd = userinfo, ''
            safe_user = urllib.parse.quote(urllib.parse.unquote(user))
            safe_pwd = urllib.parse.quote(urllib.parse.unquote(pwd))
            cleaned_url = f'{prefix}{safe_user}:{safe_pwd}@{hostinfo}{path_and_query}'

        _url = urllib.parse.urlparse(cleaned_url)
        _options = {}
        _qs = urllib.parse.parse_qs(_url.query)
        _sslmode = _qs.get('sslmode', [None])[0]

        # Enforce SSL for managed cloud databases (Supabase, Render, AWS, etc.)
        _is_cloud_db = bool(
            _url.hostname and (
                'supabase.co' in _url.hostname
                or 'supabase.com' in _url.hostname
                or 'render.com' in _url.hostname
            )
        )
        if _sslmode:
            _options['sslmode'] = _sslmode
        elif _is_cloud_db:
            # Managed cloud databases require SSL regardless of DEBUG status
            _options['sslmode'] = 'require'

        # Supabase / PgBouncer Transaction Pooler optimization (port 6543)
        # Transaction pooling requires disabling server-side cursors and setting connection max age to 0
        _is_transaction_pooler = (_url.port == 6543)
        _options.setdefault('connect_timeout', 10)

        return {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': _url.path.lstrip('/') or 'postgres',
                'USER': urllib.parse.unquote(_url.username or ''),
                'PASSWORD': urllib.parse.unquote(_url.password or ''),
                'HOST': _url.hostname,
                'PORT': _url.port or 5432,
                'CONN_MAX_AGE': 0 if _is_transaction_pooler else 60,
                'CONN_HEALTH_CHECKS': not _is_transaction_pooler,
                'DISABLE_SERVER_SIDE_CURSORS': _is_transaction_pooler,
                **({'OPTIONS': _options} if _options else {}),
            }
        }

    if is_collectstatic:
        # During collectstatic (build phase), no database queries are executed.
        # An ephemeral in-memory sqlite engine allows static assets to compile cleanly.
        return {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': ':memory:',
            }
        }

    if not debug and not is_testing:
        if url_str.startswith('${{'):
            raise RuntimeError(
                f"DATABASE_URL is set to unresolved syntax '{url_str}'. "
                "In the Render web dashboard, '${{...}}' syntax is not expanded. "
                "Please copy the actual PostgreSQL connection string from Supabase (or Render) and paste it into "
                "the DATABASE_URL environment variable on your Render service."
            )
        raise RuntimeError(
            "DATABASE_URL must be configured with a PostgreSQL connection string in production (DEBUG=False). "
            "SQLite is prohibited in production."
        )

    return {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': base_dir / 'db.sqlite3',
        }
    }


DATABASES = configure_database(
    database_url=DATABASE_URL,
    debug=DEBUG,
    base_dir=BASE_DIR,
    is_collectstatic=IS_COLLECTSTATIC,
    is_testing=IS_TESTING,
)

AUTH_USER_MODEL = 'core.User'

# ---------------------------------------------------------------------------
# CACHE (Shared Redis in production when REDIS_URL is set, LocMemCache in dev/test)
# ---------------------------------------------------------------------------
REDIS_URL = os.getenv('REDIS_URL', '').strip()
REDIS_SOCKET_CONNECT_TIMEOUT = float(os.getenv('REDIS_SOCKET_CONNECT_TIMEOUT', '2'))
REDIS_SOCKET_TIMEOUT = float(os.getenv('REDIS_SOCKET_TIMEOUT', '2'))
REDIS_HEALTH_CHECK_INTERVAL = int(os.getenv('REDIS_HEALTH_CHECK_INTERVAL', '30'))
REDIS_MAX_CONNECTIONS = int(os.getenv('REDIS_MAX_CONNECTIONS', '20'))
RATE_LIMIT_KEY_PREFIX = os.getenv('RATE_LIMIT_KEY_PREFIX', 'cafekhoj:rl').strip() or 'cafekhoj:rl'
# Separate override used by isolated Redis integration tests; leave empty in production
# so REDIS_URL is reused.
RATE_LIMIT_REDIS_URL = ''
# Non-sensitive scopes (analytics, search, helpful) also fail closed by default.
# Set to True only if availability on non-sensitive routes outweighs strict limiting during Redis outages.
THROTTLE_FAIL_OPEN_NON_SENSITIVE = os.getenv('THROTTLE_FAIL_OPEN_NON_SENSITIVE', 'False').lower() in ('true', '1', 't')
THROTTLE_FAIL_CLOSED_WAIT_SECONDS = int(os.getenv('THROTTLE_FAIL_CLOSED_WAIT_SECONDS', '60'))
# Optional burst limits checked atomically alongside DEFAULT_THROTTLE_RATES (sustained).
# Example: {'login': '3/10s', 'upload': '5/10s'}
THROTTLE_BURST_RATES = {}

if REDIS_URL and not IS_TESTING:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
            'OPTIONS': {
                'socket_connect_timeout': REDIS_SOCKET_CONNECT_TIMEOUT,
                'socket_timeout': REDIS_SOCKET_TIMEOUT,
            },
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'cafekhoj-local-cache',
        }
    }

# ---------------------------------------------------------------------------
# PASSWORD VALIDATION
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ---------------------------------------------------------------------------
# INTERNATIONALISATION
# ---------------------------------------------------------------------------

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# STATIC & MEDIA FILES
# ---------------------------------------------------------------------------

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

if HAS_WHITENOISE and not IS_TESTING and (not DEBUG or STATIC_ROOT.exists()):
    MIDDLEWARE.insert(2, 'whitenoise.middleware.WhiteNoiseMiddleware')
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ---------------------------------------------------------------------------
# REST FRAMEWORK
# ---------------------------------------------------------------------------

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'core.authentication.CookieJWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 12,
    'DEFAULT_FILTER_BACKENDS': (
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ),
    'NON_FIELD_ERRORS_KEY': 'error',
    'EXCEPTION_HANDLER': 'core.exceptions.cafekhoj_exception_handler',
    'DEFAULT_THROTTLE_RATES': {
        'login': '5/min',
        'admin_login': '10/15m',
        'register': '5/15m',
        'otp_verify': '5/15m',
        'otp_resend': '5/hour',
        'password_reset_request': '10/15m',
        'password_reset_confirm': '5/15m',
        'public_inquiry': '5/15m',
        'analytics': '60/min',
        'upload': '20/min',
        'review_create': '10/hour',
        'search': '60/min',
        'helpful': '30/min',
        'token_refresh': '30/min',
    },
}

# ---------------------------------------------------------------------------
# SIMPLE JWT & HTTPONLY COOKIE AUTHENTICATION
# ---------------------------------------------------------------------------

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=2),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

JWT_ACCESS_COOKIE_NAME = 'cafekhoj_access'
JWT_REFRESH_COOKIE_NAME = 'cafekhoj_refresh'
JWT_COOKIE_SECURE = os.getenv('JWT_COOKIE_SECURE', 'True' if (not DEBUG and not IS_TESTING) else 'False').lower() in ('true', '1', 't')
# Cross-origin Vercel -> Render requires SameSite=None over HTTPS; local Vite proxy is same-origin (Lax).
JWT_COOKIE_SAMESITE = os.getenv('JWT_COOKIE_SAMESITE', 'None' if (not DEBUG and not IS_TESTING) else 'Lax')

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------

# In development (DEBUG=True) allow all origins so the Vite dev server works
# without needing to list every local port. In production this is False and
# only the explicitly listed origins in CORS_ALLOWED_ORIGINS are permitted.
CORS_ALLOW_ALL_ORIGINS = DEBUG


def _default_origins(debug: bool, include_api: bool = False) -> list[str]:
    origins = ['https://cafekhoj.vercel.app']
    if include_api:
        origins.append('https://cafekhoj-api.onrender.com')
    if debug:
        origins.extend(['http://localhost:5173', 'http://127.0.0.1:5173'])
        if not include_api:
            origins.extend(['http://localhost:3000', 'http://127.0.0.1:3000'])
    return origins

CORS_ALLOWED_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in os.getenv(
        'CORS_ALLOWED_ORIGINS',
        ','.join(_default_origins(DEBUG)),
    ).split(',')
    if origin.strip()
]

# Do NOT use wildcard origin regexes (e.g. *.vercel.app) with CORS_ALLOW_CREDENTIALS=True.
# Add any explicit preview origin to CORS_ALLOWED_ORIGINS in Render environment variables.

# Explicitly enumerate all allowed headers so the list is never silently
# truncated by a missing or overriding environment variable on Render.
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
    'x-device-id',
    'x-device-name',
]

CORS_ALLOW_CREDENTIALS = True

# ---------------------------------------------------------------------------
# CSRF
# ---------------------------------------------------------------------------
# Required by Django 4.0+ when the backend is served over HTTPS and the
# Django admin or DRF browsable API is accessed from a different origin.
# The JWT API endpoints themselves are stateless and do not use CSRF cookies,
# but the Django admin panel does. Set this to your production backend domain.
CSRF_TRUSTED_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in os.getenv(
        'CSRF_TRUSTED_ORIGINS',
        ','.join(_default_origins(DEBUG, include_api=True)),
    ).split(',')
    if origin.strip()
]

# ---------------------------------------------------------------------------
# HTTPS / SECURE COOKIE SETTINGS
# ---------------------------------------------------------------------------
# These are all False by default so local development works over plain HTTP.
# Set each to True via environment variables on your production host.

_DEFAULT_PROD_SECURE = 'True' if (not DEBUG and not IS_TESTING) else 'False'

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
# Only trust visitor-IP headers when the socket peer matches an explicitly
# configured ingress proxy. Leave empty until the deployment's proxy CIDRs
# have been verified; never infer trust from the presence of a header.
try:
    TRUSTED_PROXY_CIDRS = [
        ipaddress.ip_network(cidr.strip(), strict=True)
        for cidr in os.getenv('TRUSTED_PROXY_CIDRS', '').split(',')
        if cidr.strip()
    ]
except ValueError as exc:
    raise RuntimeError('TRUSTED_PROXY_CIDRS contains an invalid network.') from exc
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = os.getenv('SECURE_REFERRER_POLICY', 'strict-origin-when-cross-origin')
X_FRAME_OPTIONS = 'DENY'
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', _DEFAULT_PROD_SECURE).lower() in ('true', '1', 't')
SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', _DEFAULT_PROD_SECURE).lower() in ('true', '1', 't')
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = os.getenv('CSRF_COOKIE_SECURE', _DEFAULT_PROD_SECURE).lower() in ('true', '1', 't')
CSRF_COOKIE_SAMESITE = os.getenv('CSRF_COOKIE_SAMESITE', 'None' if (not DEBUG and not IS_TESTING) else 'Lax')
SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '31536000' if (not DEBUG and not IS_TESTING) else '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv('SECURE_HSTS_INCLUDE_SUBDOMAINS', _DEFAULT_PROD_SECURE).lower() in ('true', '1', 't')
SECURE_HSTS_PRELOAD = os.getenv('SECURE_HSTS_PRELOAD', 'False').lower() in ('true', '1', 't')

# ---------------------------------------------------------------------------
# LOGGING
# ---------------------------------------------------------------------------
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose' if not DEBUG else 'simple',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO' if not DEBUG else 'DEBUG',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['console'],
            'level': 'WARNING' if not DEBUG else 'DEBUG',
            'propagate': False,
        },
    },
}

# ---------------------------------------------------------------------------
# EMAIL CONFIGURATION (OTP Verification & Transactional Alerts)
# ---------------------------------------------------------------------------
# The designated sender is registration@cafekhoj.gmail.com or configured DEFAULT_FROM_EMAIL.
# Uses ConsoleBackend in development unless SMTP credentials are provided in .env.
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 't')
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    'CafeKhoj <cafekhojnp@gmail.com>'
)
EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '10'))

if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
else:
    EMAIL_BACKEND = os.getenv(
        'EMAIL_BACKEND',
        'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend'
    )

# ---------------------------------------------------------------------------
# GOOGLE PLACES & MAPS
# ---------------------------------------------------------------------------
GOOGLE_PLACES_API_KEY = os.getenv('GOOGLE_PLACES_API_KEY', os.getenv('GOOGLE_MAPS_API_KEY', '')).strip()

# ---------------------------------------------------------------------------
# CLOUDINARY IMAGE STORAGE (Server-side only)
# ---------------------------------------------------------------------------
CLOUDINARY_CLOUD_NAME = os.getenv('CLOUDINARY_CLOUD_NAME', '').strip()
CLOUDINARY_API_KEY = os.getenv('CLOUDINARY_API_KEY', '').strip()
CLOUDINARY_API_SECRET = os.getenv('CLOUDINARY_API_SECRET', '').strip()
CLOUDINARY_MAX_UPLOAD_BYTES = int(os.getenv('CLOUDINARY_MAX_UPLOAD_BYTES', str(5 * 1024 * 1024)))

# ---------------------------------------------------------------------------
# SECURITY & POLICIES
# ---------------------------------------------------------------------------
MAX_AUTHORIZED_DEVICES_PER_OPERATOR = 1
MAX_PLATFORM_ADMINISTRATORS = 2
OTP_EXPIRY_MINUTES = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_ATTEMPTS = 5

# ---------------------------------------------------------------------------
# CLOUDFLARE TURNSTILE & ANTI-BOT PROTECTION
# ---------------------------------------------------------------------------
TURNSTILE_ENABLED = os.getenv('TURNSTILE_ENABLED', 'False').lower() in ('true', '1', 't')
TURNSTILE_SECRET_KEY = os.getenv('TURNSTILE_SECRET_KEY', '').strip()
TURNSTILE_ALLOWED_HOSTNAMES = [
    h.strip().lower()
    for h in os.getenv('TURNSTILE_ALLOWED_HOSTNAMES', '').split(',')
    if h.strip()
]
TURNSTILE_TIMEOUT_SECONDS = float(os.getenv('TURNSTILE_TIMEOUT_SECONDS', '5.0'))

if not DEBUG and not IS_TESTING and TURNSTILE_ENABLED and not TURNSTILE_SECRET_KEY:
    raise RuntimeError('TURNSTILE_SECRET_KEY must be set when TURNSTILE_ENABLED=True in production.')

# ---------------------------------------------------------------------------
# ADMIN SECURITY & SESSION POLICY
# ---------------------------------------------------------------------------
ADMIN_MFA_REQUIRED = os.getenv('ADMIN_MFA_REQUIRED', 'False').lower() in ('true', '1', 't')
ADMIN_ACCESS_TOKEN_LIFETIME_MINUTES = int(os.getenv('ADMIN_ACCESS_TOKEN_LIFETIME_MINUTES', '30'))
ADMIN_REFRESH_TOKEN_LIFETIME_HOURS = int(os.getenv('ADMIN_REFRESH_TOKEN_LIFETIME_HOURS', '12'))
