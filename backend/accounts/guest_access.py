from hashlib import sha256

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.html import format_html
from django.utils.http import urlsafe_base64_encode


CLAIM_SALT = 'tourism.guest-orders'


def get_guest_account(email, name, phone):
    User = get_user_model()
    account = User.objects.filter(email__iexact=email).order_by('pk').first()
    if account is not None:
        return account

    first, _, rest = name.partition(' ')
    # Dùng tên ổn định để hai yêu cầu đồng thời cùng email dùng chung tài khoản.
    username = 'guest-' + sha256(email.encode()).hexdigest()
    account, _ = User.objects.get_or_create(
        username=username,
        defaults={
            'email': email, 'first_name': rest or first, 'last_name': first if rest else '',
            'phone': phone, 'password': make_password(None),
        },
    )
    return account


def account_password_url(user):
    path = reverse('account-set-password', kwargs={
        'uidb64': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': default_token_generator.make_token(user),
    })
    return f'{settings.BACKEND_URL}{path}'


def guest_account_email(user, email):
    if not user or not user.is_active or user.is_staff or user.is_superuser or user.email.casefold() != email.casefold():
        return '', ''

    if user.has_usable_password():
        token = signing.dumps({'user': user.pk, 'email': user.email}, salt=CLAIM_SALT)
        url = settings.BACKEND_URL + reverse('account-claim-guest-requests', kwargs={'token': token})
        action = 'Xác nhận email để thêm đơn đặt tour và yêu cầu tư vấn vào tài khoản'
    else:
        url = account_password_url(user)
        action = 'Đặt mật khẩu để đăng nhập và theo dõi đơn đặt tour, yêu cầu tư vấn'
    text = f'\nEmail đăng nhập: {email}\n{action}: {url}\n'
    html = format_html('<p>Email đăng nhập: {}<br><a href="{}">{}</a></p>', email, url, action)
    return text, html


def claim_guest_requests(user):
    from bookings.models import Booking, ConsultationRequest

    Booking.objects.filter(user__isnull=True, contact_email__iexact=user.email).update(user=user)
    ConsultationRequest.objects.filter(user__isnull=True, email__iexact=user.email).update(user=user)
