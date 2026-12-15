"""
Django settings for tourism_backend project.
"""

import os
from pathlib import Path
from datetime import timedelta
from urllib.parse import urlsplit
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')

# Quick-start development settings
PRODUCTION = os.environ.get('TOURISM_ENV', 'development') == 'production'
SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-change-this-in-production')
DEBUG = not PRODUCTION and os.environ.get('DEBUG', 'True') == 'True'
ALLOWED_HOSTS = [host.strip() for host in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if host.strip()]
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5173').rstrip('/')
BACKEND_URL = os.environ.get('BACKEND_URL', 'http://localhost:8000').rstrip('/')
DJANGO_ADMIN_PATH = 'django-admin/' if PRODUCTION else 'admin/'
GOOGLE_CLIENT_ID = os.environ.get(
    'GOOGLE_CLIENT_ID',
    '' if PRODUCTION else '392835893354-su3glrrmq6vjlncef8bigi24b2fqajm7.apps.googleusercontent.com',
).strip()

if PRODUCTION:
    if len(SECRET_KEY) < 50 or SECRET_KEY.startswith('django-insecure-'):
        raise ImproperlyConfigured('Thiết lập SECRET_KEY ngẫu nhiên cho production.')
    if any(urlsplit(url).scheme != 'https' or urlsplit(url).hostname not in ALLOWED_HOSTS
           for url in (FRONTEND_URL, BACKEND_URL)):
        raise ImproperlyConfigured('Production yêu cầu URL HTTPS thuộc ALLOWED_HOSTS.')

    # Production Compose chỉ cho Caddy kết nối trực tiếp tới Gunicorn.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
    # Chỉ áp dụng HSTS cho hostname của Tourism, không đăng ký preload.
    SILENCED_SYSTEM_CHECKS = ['security.W005', 'security.W021']


# ========== INSTALLED_APPS ==========
# Đây là nơi KHAI BÁO tất cả app cho Django biết
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party apps (thư viện bên thứ 3)
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',

    # Local apps (app do mình tạo - KHAI BÁO Ở ĐÂY)
    'accounts',      # ← App quản lý tài khoản
    'tours',         # ← App quản lý tour
    'bookings',      # ← App đặt tour & thanh toán
    'reviews',       # ← App đánh giá tour
    'chat',          # ← App Mini Live Chat & Trợ lý ảo
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'tourism_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'tourism_backend.wsgi.application'


# Database - PostgreSQL
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'tourism_db'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Internationalization
LANGUAGE_CODE = 'vi'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True


# Static files
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files (User uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'


# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom User Model - chỉ định model User tùy chỉnh
AUTH_USER_MODEL = 'accounts.User'


# Django REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_FILTER_BACKENDS': (
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 12,
    # Giới hạn tần suất theo IP cho các endpoint công khai (xem tourism_backend/throttling.py).
    # Production siết chặt; môi trường phát triển nới rộng để demo/kiểm thử thoải mái.
    'DEFAULT_THROTTLE_RATES': {
        'auth_login':          '10/min'  if PRODUCTION else '1000/min',
        'auth_register':       '5/hour'  if PRODUCTION else '1000/hour',
        'booking_create':      '10/hour' if PRODUCTION else '1000/hour',
        'booking_pay':         '30/hour' if PRODUCTION else '1000/hour',
        'booking_lookup':      '20/min'  if PRODUCTION else '1000/min',
        'consultation_create': '10/hour' if PRODUCTION else '1000/hour',
        'chat_write':          '60/min'  if PRODUCTION else '1000/min',
        'chat_poll':           '240/min' if PRODUCTION else '10000/min',
    },
}


# Simple JWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(
        minutes=int(os.environ.get('ACCESS_TOKEN_LIFETIME_MINUTES', 60))
    ),
    'REFRESH_TOKEN_LIFETIME': timedelta(
        days=int(os.environ.get('REFRESH_TOKEN_LIFETIME_DAYS', 7))
    ),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}


# CORS Settings
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in os.environ.get(
    'CORS_ALLOWED_ORIGINS', FRONTEND_URL
).split(',') if origin.strip()]

CORS_ALLOW_CREDENTIALS = True


# Email Settings (Gmail SMTP)
# Nếu có cấu hình EMAIL_HOST_USER và EMAIL_HOST_PASSWORD trong .env thì gửi email thật qua Gmail
# Nếu chưa có thì tự động ghi log ra console để không gây lỗi kết nối
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND') or (
    'django.core.mail.backends.smtp.EmailBackend' if os.environ.get('EMAIL_HOST_USER')
    else 'django.core.mail.backends.dummy.EmailBackend' if PRODUCTION
    else 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True') == 'True'
EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL', 'False') == 'True'
EMAIL_TIMEOUT = 10
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL') or EMAIL_HOST_USER or 'no-reply@tourism.vn'
PASSWORD_RESET_TIMEOUT = 24 * 60 * 60


# VNPay Sandbox
VNPAY_TMN_CODE = os.environ.get('VNPAY_TMN_CODE', '').strip()
VNPAY_HASH_SECRET = os.environ.get('VNPAY_HASH_SECRET', '').strip()
VNPAY_PAYMENT_URL = 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html'
VNPAY_RETURN_URL = os.environ.get(
    'VNPAY_RETURN_URL',
    f'{FRONTEND_URL}/payment/return',
).strip()
VNPAY_HOLD_MINUTES = int(os.environ.get('VNPAY_HOLD_MINUTES', 15))
CASH_HOLD_HOURS = int(os.environ.get('CASH_HOLD_HOURS', 24))
