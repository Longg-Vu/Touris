from hashlib import sha256
from secrets import token_urlsafe

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail.backends.dummy import EmailBackend as DummyEmailBackend
from django.db import transaction
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.html import format_html
from django.utils.http import urlsafe_base64_encode


CLAIM_SALT = 'tourism.guest-orders'


def guest_username(email):
    return 'guest-' + sha256(email.encode()).hexdigest()


def get_guest_account(email, name, phone):
    User = get_user_model()
    account = User.objects.filter(email__iexact=email).order_by('pk').first()
    if account is not None:
        return account

    first, _, rest = name.partition(' ')
    # Dùng tên ổn định để hai yêu cầu đồng thời cùng email dùng chung tài khoản.
    account, _ = User.objects.get_or_create(
        username=guest_username(email),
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


def can_email_guest_account(user, email):
    return (
        user is not None and user.is_active and not user.is_staff and not user.is_superuser
        and user.email.casefold() == email.casefold()
    )


def needs_guest_password(user, email):
    return (
        can_email_guest_account(user, email) and user.username == guest_username(email)
        and not user.has_usable_password()
    )


def guest_account_email(user, email):
    if not can_email_guest_account(user, email):
        return '', ''

    if user.has_usable_password():
        token = signing.dumps({'user': user.pk, 'email': user.email}, salt=CLAIM_SALT)
        url = settings.BACKEND_URL + reverse('account-claim-guest-requests', kwargs={'token': token})
        action = 'Xác nhận email để thêm đơn đặt tour và yêu cầu tư vấn vào tài khoản'
    else:
        url = account_password_url(user)
        action = 'Đặt mật khẩu để đăng nhập và theo dõi đơn đặt tour, yêu cầu tư vấn'
    text = f'\nEmail đăng nhập: {email}\n{action}: {url}\n'
    html = format_html(
        '<div style="background: #eef2ff; border: 1.5px solid #c7d2fe; border-radius: 10px; padding: 18px; margin: 18px 0;">'
        '<h3 style="color: #4338ca; margin: 0 0 10px; font-size: 16px;">🔐 Tài khoản Tourism của bạn</h3>'
        '<p style="margin: 0 0 14px; font-size: 15px; color: #1e293b; line-height: 1.6;">'
        'Email đăng nhập: <strong>{}</strong>'
        '</p>'
        '<a href="{}" style="display: inline-block; background: #4f46e5; color: #ffffff; padding: 10px 18px; border-radius: 6px; font-size: 15px; font-weight: 600; text-decoration: none;">'
        '{}'
        '</a>'
        '</div>',
        email, url, action,
    )
    return text, html


def send_guest_booking_email(user, email, build_message):
    if needs_guest_password(user, email):
        # Chỉ lần gửi thành công đầu tiên được cấp mật khẩu cho cùng một tài khoản khách.
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().filter(pk=user.pk).first()
            if needs_guest_password(user, email):
                password = token_urlsafe(18)
                login_url = f'{settings.FRONTEND_URL}/login'
                text = (
                    f'\nEmail đăng nhập: {email}\nMật khẩu: {password}\n'
                    f'Đăng nhập để theo dõi đơn đặt tour: {login_url}\n'
                )
                html = format_html(
                    '<div style="background: #eef2ff; border: 1.5px solid #c7d2fe; border-radius: 10px; padding: 18px; margin: 18px 0;">'
                    '<h3 style="color: #4338ca; margin: 0 0 10px; font-size: 16px;">🔐 Thông tin tài khoản đăng nhập của bạn</h3>'
                    '<p style="margin: 0 0 8px; font-size: 15px; color: #1e293b; line-height: 1.6;">'
                    'Email đăng nhập: <strong>{}</strong>'
                    '</p>'
                    '<p style="margin: 0 0 14px; font-size: 15px; color: #1e293b; line-height: 1.6;">'
                    'Mật khẩu: <code style="background: #ffffff; border: 1px solid #c7d2fe; padding: 4px 10px; border-radius: 6px; font-size: 16px; font-weight: 700; color: #4338ca; letter-spacing: 0.5px;">{}</code>'
                    '</p>'
                    '<a href="{}" style="display: inline-block; background: #4f46e5; color: #ffffff; padding: 10px 18px; border-radius: 6px; font-size: 15px; font-weight: 600; text-decoration: none;">'
                    'Đăng nhập để theo dõi đơn đặt tour →'
                    '</a>'
                    '</div>',
                    email, password, login_url,
                )
                message = build_message(text, html)
                if isinstance(message.get_connection(), DummyEmailBackend):
                    raise OSError('Hệ thống chưa cấu hình gửi email.')

                user.set_password(password)
                user.save(update_fields=['password'])
                claim_guest_requests(user)
                if not message.send():
                    raise OSError('Không gửi được email thông tin đăng nhập.')
                return

    build_message(*guest_account_email(user, email)).send()


def claim_guest_requests(user):
    from bookings.models import Booking, ConsultationRequest

    Booking.objects.filter(user__isnull=True, contact_email__iexact=user.email).update(user=user)
    ConsultationRequest.objects.filter(user__isnull=True, email__iexact=user.email).update(user=user)
