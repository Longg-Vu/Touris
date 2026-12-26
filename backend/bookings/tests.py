from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.guest_access import account_password_url
from tours.models import Tour
from .models import Booking


@override_settings(BACKEND_URL='https://tourism.example', FRONTEND_URL='https://tourism.example')
class GuestBookingDeploymentTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.tour = Tour.objects.create(name='Tour thử', price_adult=100000, thumbnail='https://tourism.example/test.png')
        self.email = 'khach@example.com'
        self.phone = '0912345678'

    def create_booking(self):
        response = self.api.post(reverse('booking-list'), {
            'tour': self.tour.pk,
            'travel_date': (timezone.localdate() + timedelta(days=2)).isoformat(),
            'num_adults': 1,
            'num_children': 0,
            'contact_name': 'Nguyễn Văn An',
            'contact_email': self.email,
            'contact_phone': self.phone,
        }, format='json', secure=True)
        self.assertEqual(response.status_code, 201, response.data)
        return Booking.objects.get(pk=response.data['id'])

    def test_guest_can_sign_in_and_see_booking_using_emailed_credentials(self):
        booking = self.create_booking()
        user = get_user_model().objects.get(email=self.email)
        self.assertEqual(booking.user_id, user.pk)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.email])
        self.assertIn(booking.booking_code, message.body)
        self.assertIn(f'Email đăng nhập: {self.email}', message.body)
        self.assertIn('https://tourism.example/login', message.body)
        self.assertNotIn('/api/auth/set-password/', message.body)
        password = next(line.removeprefix('Mật khẩu: ') for line in message.body.splitlines()
                        if line.startswith('Mật khẩu: '))
        alt = message.alternatives[0]
        html_body = alt.content if hasattr(alt, 'content') else alt[0]
        self.assertIn(f'>{password}</code>', html_body)

        login = self.api.post(reverse('auth-login'), {'username': self.email, 'password': password},
                              format='json', secure=True)
        self.assertEqual(login.status_code, 200)
        bookings = self.api.get(reverse('booking-list'), secure=True,
                                HTTP_AUTHORIZATION=f'Bearer {login.data["access"]}')
        self.assertEqual(bookings.status_code, 200)
        self.assertEqual([result['id'] for result in bookings.data['results']], [booking.pk])

        self.create_booking()
        self.assertEqual(get_user_model().objects.get(pk=user.pk).password, user.password)
        self.assertNotIn(password, mail.outbox[1].body)
        self.assertIn('/claim-guest/', mail.outbox[1].body)

    def test_failed_email_keeps_guest_eligible_for_credentials_on_next_booking(self):
        with patch('django.core.mail.backends.locmem.EmailBackend.send_messages', return_value=0), \
                self.assertLogs('bookings.serializers', level='ERROR'):
            first = self.create_booking()
        user = get_user_model().objects.get(email=self.email)
        self.assertIsNone(first.user_id)
        self.assertFalse(user.has_usable_password())

        second = self.create_booking()
        first.refresh_from_db()
        self.assertEqual(first.user_id, user.pk)
        self.assertEqual(second.user_id, user.pk)
        self.assertIn('Mật khẩu: ', mail.outbox[0].body)

    def test_legacy_password_link_sets_password_and_attaches_booking(self):
        with patch('django.core.mail.backends.locmem.EmailBackend.send_messages', return_value=0), \
                self.assertLogs('bookings.serializers', level='ERROR'):
            booking = self.create_booking()
        user = get_user_model().objects.get(email=self.email)
        self.assertFalse(user.has_usable_password())
        path = urlsplit(account_password_url(user)).path
        first_page = self.client.get(path, secure=True)
        self.assertEqual(first_page.status_code, 302)
        copied_url = Client().get(first_page.url, secure=True)
        self.assertContains(copied_url, '<h1>Liên kết đặt mật khẩu không hợp lệ</h1>', html=True)
        self.assertNotContains(copied_url, 'name="new_password1"')
        form_page = self.client.get(first_page.url, secure=True)
        self.assertContains(form_page, '<h1>Đặt mật khẩu Tourism</h1>', html=True)
        self.assertContains(form_page, 'name="new_password1"')
        password = 'Mua-he-ben-vinh-2027!'
        response = self.client.post(first_page.url, {'new_password1': password, 'new_password2': password}, secure=True)
        self.assertRedirects(response, 'https://tourism.example/login', fetch_redirect_response=False)
        booking.refresh_from_db()
        self.assertEqual(booking.user_id, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.check_password(password))
        used_link = self.client.get(path, secure=True)
        self.assertContains(used_link, '<h1>Liên kết đặt mật khẩu không hợp lệ</h1>', html=True)

    def test_existing_customer_claims_booking_from_email(self):
        user = get_user_model().objects.create_user(username='guest', email=self.email, password='Mua-he-ben-vinh-2027!')
        booking = self.create_booking()
        self.assertIsNone(booking.user_id)
        link = next(line.split()[-1] for line in mail.outbox[0].body.splitlines() if '/claim-guest/' in line)
        path = urlsplit(link).path
        self.assertEqual(self.client.get(path, secure=True).status_code, 200)
        self.assertIsNone(Booking.objects.get(pk=booking.pk).user_id)
        self.assertEqual(self.client.post(path, secure=True).status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.user_id, user.pk)

    def test_guest_checkout_and_lookup_keep_working(self):
        booking = self.create_booking()
        lookup = reverse('booking-lookup')
        response = self.api.get(lookup, {'phone': self.phone, 'code': booking.booking_code}, secure=True)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)

        response = self.api.post(reverse('booking-pay', args=[booking.pk]), {
            'method': 'cash', 'booking_code': booking.booking_code,
        }, format='json', secure=True)
        self.assertEqual(response.status_code, 200, response.data)
        booking.refresh_from_db()
        self.assertEqual(booking.payment_status, Booking.PAYMENT_PENDING)
