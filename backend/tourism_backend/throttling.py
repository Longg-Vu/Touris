"""
Giới hạn tần suất (rate limit) cho các endpoint công khai (không cần đăng nhập).

Chống spam đặt tour / tư vấn / chat và dò mật khẩu. Mỗi nhóm có một `scope` riêng,
mức giới hạn khai báo trong settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].
"""

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


def get_request_ip(request):
    """
    IP thật của người gọi.

    Production chạy sau Cloudflare -> Caddy -> Gunicorn nên REMOTE_ADDR chỉ là IP của proxy.
    Cloudflare luôn gắn IP khách vào CF-Connecting-IP; không dùng X-Forwarded-For vì
    client có thể tự đặt giá trị này. Ở môi trường phát triển dùng REMOTE_ADDR.
    """
    if getattr(settings, 'PRODUCTION', False):
        cf_ip = (request.META.get('HTTP_CF_CONNECTING_IP') or '').strip()
        if cf_ip:
            return cf_ip
    return (request.META.get('REMOTE_ADDR') or '').strip() or 'unknown'


class IPRateThrottle(SimpleRateThrottle):
    """Giới hạn theo IP; lớp con chỉ cần khai báo `scope`."""

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': get_request_ip(request)}


class LoginRateThrottle(IPRateThrottle):
    scope = 'auth_login'


class RegisterRateThrottle(IPRateThrottle):
    scope = 'auth_register'


class BookingCreateRateThrottle(IPRateThrottle):
    scope = 'booking_create'


class BookingPayRateThrottle(IPRateThrottle):
    scope = 'booking_pay'


class BookingLookupRateThrottle(IPRateThrottle):
    scope = 'booking_lookup'


class ConsultationRateThrottle(IPRateThrottle):
    scope = 'consultation_create'


class ChatWriteRateThrottle(IPRateThrottle):
    scope = 'chat_write'


class ChatPollRateThrottle(IPRateThrottle):
    scope = 'chat_poll'
