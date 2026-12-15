from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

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

    def test_email_sets_password_and_attaches_booking(self):
        booking = self.create_booking()
        self.assertIsNone(booking.user_id)
        user = get_user_model().objects.get(email=self.email)
        self.assertFalse(user.has_usable_password())
        self.assertIn(booking.booking_code, mail.outbox[0].body)
        url = mail.outbox[0].body.split('https://tourism.example/api/auth/set-password/', 1)[1].split()[0]
        first_page = self.client.get('/api/auth/set-password/' + url, secure=True)
        self.assertEqual(first_page.status_code, 302)
        password = 'Mua-he-ben-vinh-2027!'
        response = self.client.post(first_page.url, {'new_password1': password, 'new_password2': password}, secure=True)
        self.assertRedirects(response, 'https://tourism.example/login', fetch_redirect_response=False)
        booking.refresh_from_db()
        self.assertEqual(booking.user_id, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.check_password(password))
        self.assertContains(self.client.get('/api/auth/set-password/' + url, secure=True), 'Liên kết đã hết hạn')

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
