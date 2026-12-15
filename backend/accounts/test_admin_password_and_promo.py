from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from tours.models import Tour
from tours.serializers import TourListSerializer, sanitize_promo_for_sale

User = get_user_model()


class FakePromoSanitizationTests(TestCase):
    def test_sanitize_promo_hides_fake_discount_when_sale_percent_zero(self):
        self.assertEqual(sanitize_promo_for_sale('Sale • Giảm 10%', 0), '')
        self.assertEqual(sanitize_promo_for_sale('Giảm 20% Sale', 0), '')
        self.assertEqual(sanitize_promo_for_sale('Klook chọn lọc', 0), '')
        self.assertEqual(sanitize_promo_for_sale('Ưu đãi chốt đoàn - Giảm 25%', 25), 'Ưu đãi chốt đoàn - Giảm 25%')
        self.assertEqual(sanitize_promo_for_sale('', 15), 'Giảm 15%')

    def test_tour_serializer_returns_empty_promo_for_non_sale_tour(self):
        fake_tour = Tour.objects.create(
            name='Du thuyền Iris Day Test',
            price_adult=1035000,
            thumbnail='https://example.com/iris.jpg',
            promo='Sale • Giảm 10%',
            sale_percent=0,
            is_priority_sale=False,
        )
        real_sale_tour = Tour.objects.create(
            name='Tour Sale Thật Test',
            price_adult=1000000,
            thumbnail='https://example.com/real.jpg',
            promo='Ưu đãi chốt đoàn - Giảm 20%',
            sale_percent=20,
            is_priority_sale=True,
        )
        self.assertEqual(TourListSerializer(fake_tour).data['promo'], '')
        self.assertEqual(TourListSerializer(real_sale_tour).data['promo'], 'Ưu đãi chốt đoàn - Giảm 20%')


class AdminDirectPasswordResetTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin_test',
            email='admin_test@example.com',
            password='AdminPassword#2026',
        )
        self.guide = User.objects.create(
            username='guide_no_pwd',
            email='',
            first_name='Trần',
            last_name='HDV',
            is_staff=True,
            is_superuser=False,
            is_active=True,
            password=make_password(None),
        )
        self.customer = User.objects.create_user(
            username='cust_one',
            email='cust_one@example.com',
            password='CustPassword#2026',
        )
        self.api = APIClient()

    def test_superuser_can_set_guide_password_directly_without_email(self):
        self.assertFalse(self.guide.has_usable_password())
        self.api.force_authenticate(user=self.admin)

        url = f'/api/auth/admin/users/{self.guide.pk}/reset-password/'
        resp = self.api.post(url, {'mode': 'direct', 'new_password': 'GuidePass#2026'}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['has_usable_password'])

        self.guide.refresh_from_db()
        self.assertTrue(self.guide.has_usable_password())
        self.assertTrue(self.guide.check_password('GuidePass#2026'))

        # Verify guide can log in immediately with the newly set password
        anon_api = APIClient()
        login_resp = anon_api.post(
            reverse('auth-login'),
            {'username': 'guide_no_pwd', 'password': 'GuidePass#2026'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200, login_resp.data)

    def test_direct_password_rejects_short_or_trivial_password(self):
        self.api.force_authenticate(user=self.admin)
        url = f'/api/auth/admin/users/{self.guide.pk}/reset-password/'
        resp_short = self.api.post(url, {'mode': 'direct', 'new_password': '123'}, format='json')
        self.assertEqual(resp_short.status_code, 400)
        resp_digits = self.api.post(url, {'mode': 'direct', 'new_password': '123456'}, format='json')
        self.assertEqual(resp_digits.status_code, 400)

    def test_non_superuser_cannot_reset_password(self):
        self.api.force_authenticate(user=self.guide)
        url = f'/api/auth/admin/users/{self.customer.pk}/reset-password/'
        resp = self.api.post(url, {'mode': 'direct', 'new_password': 'HackerPass#2026'}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_update_guide_email_but_not_existing_customer_email(self):
        self.api.force_authenticate(user=self.admin)
        res_guide = self.api.patch(
            f'/api/auth/admin/users/{self.guide.pk}/',
            {'role': 'staff', 'is_active': True, 'email': 'guide.real@gmail.com'},
            format='json',
        )
        self.assertEqual(res_guide.status_code, 200, res_guide.data)
        self.guide.refresh_from_db()
        self.assertEqual(self.guide.email, 'guide.real@gmail.com')

        res_cust = self.api.patch(
            f'/api/auth/admin/users/{self.customer.pk}/',
            {'role': 'customer', 'is_active': True, 'email': 'changed@gmail.com'},
            format='json',
        )
        self.assertEqual(res_cust.status_code, 400)
