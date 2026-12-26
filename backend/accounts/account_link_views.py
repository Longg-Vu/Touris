from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.views import INTERNAL_RESET_SESSION_TOKEN, PasswordResetConfirmView
from django.core import signing
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .guest_access import CLAIM_SALT, claim_guest_requests


class AccountPasswordView(PasswordResetConfirmView):
    template_name = 'accounts/account_link.html'
    title = 'Đặt mật khẩu Tourism'

    def get_user(self, uidb64):
        user = super().get_user(uidb64)
        return user if user and user.is_active else None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not context['validlink']:
            context['title'] = 'Liên kết đặt mật khẩu không hợp lệ'
        return context

    def get_success_url(self):
        return f'{settings.FRONTEND_URL}/login'

    @transaction.atomic
    def form_valid(self, form):
        user = get_user_model().objects.select_for_update().filter(pk=self.user.pk, is_active=True).first()
        token = self.request.session.get(INTERNAL_RESET_SESSION_TOKEN)
        if user is None or not self.token_generator.check_token(user, token):
            self.validlink = False
            return self.render_to_response(self.get_context_data())

        self.user = form.user = user
        new_guest = not self.user.has_usable_password() and not self.user.is_staff and not self.user.is_superuser
        response = super().form_valid(form)
        if new_guest:
            claim_guest_requests(self.user)
        return response


@never_cache
@require_http_methods(['GET', 'POST'])
def claim_guest_account(request, token):
    try:
        data = signing.loads(token, salt=CLAIM_SALT, max_age=settings.PASSWORD_RESET_TIMEOUT)
    except signing.BadSignature:
        data = None

    user = None
    if data:
        user = get_user_model().objects.filter(
            pk=data['user'], email=data['email'], is_active=True, is_staff=False, is_superuser=False,
        ).first()

    if user and request.method == 'POST':
        with transaction.atomic():
            claim_guest_requests(user)
        return redirect(f'{settings.FRONTEND_URL}/my-bookings')

    return render(request, 'accounts/account_link.html', {
        'title': 'Xác nhận đơn của bạn', 'validlink': bool(user),
    })
