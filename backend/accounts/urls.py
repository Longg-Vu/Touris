from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .account_link_views import AccountPasswordView, claim_guest_account
from .serializers import EmailOrUsernameTokenObtainPairSerializer
from tourism_backend.throttling import LoginRateThrottle
from .views import (
    RegisterView, ProfileView, GoogleLoginView, ChangePasswordView,
    AdminUserViewSet
)

router = DefaultRouter()
router.register(r'admin/users', AdminUserViewSet, basename='admin-users')

urlpatterns = [
    # Quản trị người dùng (Admin/Staff)
    path('', include(router.urls)),

    # Đăng ký tài khoản mới
    path('register/', RegisterView.as_view(), name='auth-register'),

    # Đăng nhập bằng username hoặc email + password → trả về access + refresh token
    path('login/', TokenObtainPairView.as_view(
        serializer_class=EmailOrUsernameTokenObtainPairSerializer,
        throttle_classes=[LoginRateThrottle],
    ), name='auth-login'),

    # Làm mới access token bằng refresh token
    path('refresh/', TokenRefreshView.as_view(), name='auth-refresh'),

    # Xem / cập nhật thông tin cá nhân (cần đăng nhập)
    path('profile/', ProfileView.as_view(), name='auth-profile'),

    # Đổi mật khẩu (cần đăng nhập)
    path('change-password/', ChangePasswordView.as_view(), name='auth-change-password'),
    path('set-password/<uidb64>/<token>/', AccountPasswordView.as_view(), name='account-set-password'),
    path('claim-guest/<token>/', claim_guest_account, name='account-claim-guest-requests'),

    # Đăng nhập bằng Google OAuth
    path('google/', GoogleLoginView.as_view(), name='auth-google'),
]
