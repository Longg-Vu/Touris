from unittest.mock import patch

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from tourism_backend.throttling import get_request_ip


class RequestIpTests(SimpleTestCase):
    def request(self, **meta):
        return RequestFactory().get('/', **meta)

    @override_settings(PRODUCTION=True)
    def test_production_uses_cloudflare_header_and_ignores_forwarded_for(self):
        request = self.request(
            REMOTE_ADDR='172.18.0.5',
            HTTP_CF_CONNECTING_IP='203.0.113.9',
            HTTP_X_FORWARDED_FOR='1.2.3.4',
        )
        self.assertEqual(get_request_ip(request), '203.0.113.9')

    @override_settings(PRODUCTION=True)
    def test_production_falls_back_to_remote_addr(self):
        request = self.request(REMOTE_ADDR='172.18.0.5', HTTP_X_FORWARDED_FOR='1.2.3.4')
        self.assertEqual(get_request_ip(request), '172.18.0.5')

    @override_settings(PRODUCTION=False)
    def test_development_ignores_cloudflare_header(self):
        request = self.request(REMOTE_ADDR='127.0.0.1', HTTP_CF_CONNECTING_IP='203.0.113.9')
        self.assertEqual(get_request_ip(request), '127.0.0.1')


class PublicEndpointThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.api = APIClient()

    def test_login_is_rate_limited_per_ip(self):
        rates = dict(SimpleRateThrottle.THROTTLE_RATES, auth_login='2/min')
        payload = {'username': 'nobody', 'password': 'wrong-password'}
        with patch.object(SimpleRateThrottle, 'THROTTLE_RATES', rates):
            first = self.api.post(reverse('auth-login'), payload, format='json')
            second = self.api.post(reverse('auth-login'), payload, format='json')
            third = self.api.post(reverse('auth-login'), payload, format='json')
        self.assertEqual(first.status_code, 401)
        self.assertEqual(second.status_code, 401)
        self.assertEqual(third.status_code, 429)

    def test_chat_init_is_rate_limited_per_ip(self):
        rates = dict(SimpleRateThrottle.THROTTLE_RATES, chat_write='1/min')
        with patch.object(SimpleRateThrottle, 'THROTTLE_RATES', rates):
            first = self.api.post(reverse('chat-init'), {}, format='json')
            second = self.api.post(reverse('chat-init'), {}, format='json')
        self.assertNotEqual(first.status_code, 429)
        self.assertEqual(second.status_code, 429)

    def test_booking_lookup_is_rate_limited_per_ip(self):
        rates = dict(SimpleRateThrottle.THROTTLE_RATES, booking_lookup='1/min')
        with patch.object(SimpleRateThrottle, 'THROTTLE_RATES', rates):
            first = self.api.get(reverse('booking-lookup'), {'phone': '0912345678', 'code': 'X'})
            second = self.api.get(reverse('booking-lookup'), {'phone': '0912345678', 'code': 'X'})
        self.assertNotEqual(first.status_code, 429)
        self.assertEqual(second.status_code, 429)
