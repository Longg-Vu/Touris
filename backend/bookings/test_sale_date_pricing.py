from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from tours.models import Tour
from .models import Booking


class DateScopedSalePricingTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.today = timezone.localdate()
        self.tour = Tour.objects.create(
            name='Tour Hạ Long Flash Sale Test',
            price_adult=1490000,
            thumbnail='https://tourism.example/halong.jpg',
            is_priority_sale=True,
            sale_percent=20,
            sale_start_date=self.today,
            sale_target_date=self.today + timedelta(days=1),
            promo='Ưu đãi chốt đoàn - Giảm 20%',
        )
        self.admin = get_user_model().objects.create_superuser(
            username='admin_sale_test',
            email='admin_sale_test@example.com',
            password='AdminSalePass#2026',
        )

    def _book_for_date(self, travel_date, adults=1, children=1):
        resp = self.api.post(reverse('booking-list'), {
            'tour': self.tour.pk,
            'travel_date': travel_date.isoformat(),
            'num_adults': adults,
            'num_children': children,
            'contact_name': 'Nguyễn Thị Mai',
            'contact_email': 'mai.test@example.com',
            'contact_phone': '0912345678',
        }, format='json', secure=True)
        self.assertEqual(resp.status_code, 201, resp.data)
        return Booking.objects.get(pk=resp.data['id'])

    def test_booking_inside_sale_window_gets_discounted_price(self):
        target_day = self.today + timedelta(days=1)
        booking = self._book_for_date(target_day, adults=1, children=1)
        self.assertEqual(int(booking.price_adult), 1192000)
        self.assertEqual(int(booking.price_child), 834400)
        self.assertEqual(int(booking.total_price), 2026400)

        avail = self.api.get(
            f'/api/tours/tours/{self.tour.pk}/availability/',
            {'date': target_day.isoformat()},
            secure=True,
        )
        self.assertEqual(avail.status_code, 200, avail.data)
        self.assertTrue(avail.data['is_sale_applied'])
        self.assertEqual(avail.data['sale_percent'], 20)
        self.assertEqual(avail.data['effective_price_adult'], 1192000.0)

    def test_booking_after_sale_target_date_charges_regular_price(self):
        outside_day = self.today + timedelta(days=2)
        booking = self._book_for_date(outside_day, adults=1, children=1)
        self.assertEqual(int(booking.price_adult), 1490000)
        self.assertEqual(int(booking.price_child), 1043000)
        self.assertEqual(int(booking.total_price), 2533000)

        avail = self.api.get(
            f'/api/tours/tours/{self.tour.pk}/availability/',
            {'date': outside_day.isoformat()},
            secure=True,
        )
        self.assertEqual(avail.status_code, 200, avail.data)
        self.assertFalse(avail.data['is_sale_applied'])
        self.assertEqual(avail.data['sale_percent'], 0)
        self.assertEqual(avail.data['effective_price_adult'], 1490000.0)

    def test_booking_before_sale_start_date_charges_regular_price(self):
        self.tour.sale_percent = 25
        self.tour.sale_start_date = self.today + timedelta(days=3)
        self.tour.sale_target_date = self.today + timedelta(days=5)
        self.tour.save(update_fields=['sale_percent', 'sale_start_date', 'sale_target_date'])

        before_booking = self._book_for_date(self.today + timedelta(days=1), adults=1, children=0)
        self.assertEqual(int(before_booking.price_adult), 1490000)

        during_booking = self._book_for_date(self.today + timedelta(days=4), adults=1, children=0)
        self.assertEqual(int(during_booking.price_adult), 1117500)

    def test_unlimited_sale_without_end_date_applies_from_start_date(self):
        self.tour.sale_start_date = self.today
        self.tour.sale_target_date = None
        self.tour.save(update_fields=['sale_start_date', 'sale_target_date'])

        future_booking = self._book_for_date(self.today + timedelta(days=10), adults=1, children=0)
        self.assertEqual(int(future_booking.price_adult), 1192000)

    def test_admin_activate_and_deactivate_sale_manages_date_range(self):
        self.api.force_authenticate(user=self.admin)
        start = self.today + timedelta(days=1)
        end = self.today + timedelta(days=3)

        bad_resp = self.api.post(
            f'/api/tours/admin/tours/{self.tour.pk}/activate-sale/',
            {
                'sale_percent': 30,
                'sale_start_date': end.isoformat(),
                'sale_target_date': start.isoformat(),
            },
            format='json',
        )
        self.assertEqual(bad_resp.status_code, 400)

        ok_resp = self.api.post(
            f'/api/tours/admin/tours/{self.tour.pk}/activate-sale/',
            {
                'sale_percent': 30,
                'sale_start_date': start.isoformat(),
                'sale_target_date': end.isoformat(),
            },
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 200, ok_resp.data)
        self.assertEqual(ok_resp.data['sale_start_date'], start.isoformat())
        self.assertEqual(ok_resp.data['sale_target_date'], end.isoformat())
        self.assertEqual(ok_resp.data['sale_start_date_display'], start.strftime('%d/%m/%Y'))
        self.assertEqual(ok_resp.data['sale_target_date_display'], end.strftime('%d/%m/%Y'))

        detail_resp = self.api.get(f'/api/tours/tours/{self.tour.pk}/')
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(detail_resp.data['sale_start_date'], start.isoformat())
        self.assertEqual(detail_resp.data['sale_target_date'], end.isoformat())
        self.assertEqual(detail_resp.data['sale_start_date_display'], start.strftime('%d/%m/%Y'))
        self.assertEqual(detail_resp.data['sale_target_date_display'], end.strftime('%d/%m/%Y'))

        off_resp = self.api.post(f'/api/tours/admin/tours/{self.tour.pk}/deactivate-sale/')
        self.assertEqual(off_resp.status_code, 200)
        self.tour.refresh_from_db()
        self.assertIsNone(self.tour.sale_start_date)
        self.assertIsNone(self.tour.sale_target_date)
        self.assertEqual(self.tour.sale_percent, 0)
