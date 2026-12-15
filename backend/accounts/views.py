from django.contrib.auth import get_user_model
from django.db.models import Count, Sum, Q, Value, DecimalField
from django.db.models.functions import Coalesce
from rest_framework import generics, status, viewsets, filters, permissions
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from tourism_backend.throttling import LoginRateThrottle, RegisterRateThrottle
from .guest_access import account_password_url
from .permissions import IsSuperUser, IsStaffOrSuperUser
from .serializers import (
    RegisterSerializer, UserSerializer, GoogleAuthSerializer, ChangePasswordSerializer,
    AdminUserListSerializer, AdminUserCreateSerializer, AdminUserUpdateSerializer,
    AdminResetUserPasswordSerializer, GuideSerializer,
)
from django.core.mail import send_mail
from django.conf import settings

User = get_user_model()



def get_tokens_for_user(user):
    """Tạo JWT access + refresh token cho user."""
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access':  str(refresh.access_token),
    }


class RegisterView(generics.CreateAPIView):
    """
    POST /api/auth/register/
    Đăng ký tài khoản mới. Trả về user info + JWT tokens.
    """
    queryset           = User.objects.all()
    serializer_class   = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_classes   = [RegisterRateThrottle]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user   = serializer.save()
        tokens = get_tokens_for_user(user)
        return Response({
            'user':    UserSerializer(user).data,
            'tokens':  tokens,
            'message': 'Đăng ký thành công!',
        }, status=status.HTTP_201_CREATED)


class ProfileView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/auth/profile/ → Xem thông tin cá nhân
    PATCH /api/auth/profile/ → Cập nhật thông tin cá nhân
    """
    serializer_class   = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class GoogleLoginView(APIView):
    """
    POST /api/auth/google/
    Xác thực Google credential → trả về JWT.
    Tự động tạo tài khoản nếu email chưa tồn tại.
    """
    permission_classes = [AllowAny]
    throttle_classes   = [LoginRateThrottle]

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            return Response(
                {'error': 'Đăng nhập bằng Google chưa được cấu hình.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = serializer.validated_data['credential']

        try:
            # pyrefly: ignore [missing-import]
            from google.oauth2 import id_token
            # pyrefly: ignore [missing-import]
            from google.auth.transport import requests as g_requests

            id_info = id_token.verify_oauth2_token(
                credential,
                g_requests.Request(),
                settings.GOOGLE_CLIENT_ID,
                clock_skew_in_seconds=10,
            )

            if not id_info.get('email_verified', True):
                return Response({'error': 'Email Google này chưa được xác minh.'}, status=400)

            email      = id_info.get('email', '').strip().lower()
            first_name = id_info.get('given_name', '').strip()
            last_name  = id_info.get('family_name', '').strip()
            avatar     = id_info.get('picture', '').strip()

            if not email:
                return Response({'error': 'Không lấy được email từ Google.'}, status=400)

            # Kiểm tra tài khoản đã tồn tại theo email (không phân biệt hoa thường)
            existing_user = User.objects.filter(email__iexact=email).first()
            if existing_user:
                user = existing_user
                created = False
                if not user.is_active:
                    return Response(
                        {'error': 'Tài khoản này hiện đang bị khóa. Vui lòng liên hệ quản trị viên.'},
                        status=status.HTTP_403_FORBIDDEN
                    )
                update_fields = []
                # Chỉ gán ảnh Google khi tài khoản chưa có avatar để không ghi đè ảnh người dùng tự tải lên
                if avatar and not user.avatar:
                    user.avatar = avatar
                    update_fields.append('avatar')
                if first_name and not user.first_name:
                    user.first_name = first_name
                    update_fields.append('first_name')
                if last_name and not user.last_name:
                    user.last_name = last_name
                    update_fields.append('last_name')
                if update_fields:
                    user.save(update_fields=update_fields)
            else:
                # Tự động sinh username duy nhất nếu phần trước @ bị trùng
                base_uname = email.split('@')[0]
                uname = base_uname
                counter = 1
                while User.objects.filter(username__iexact=uname).exists():
                    uname = f"{base_uname}{counter}"
                    counter += 1

                user = User(
                    username=uname,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    avatar=avatar,
                )
                user.set_unusable_password()
                user.save()
                created = True

            tokens = get_tokens_for_user(user)
            return Response({
                'user':    UserSerializer(user).data,
                'tokens':  tokens,
                'created': created,
                'message': 'Đăng nhập Google thành công!',
            })

        except ValueError as e:
            return Response({'error': f'Token Google không hợp lệ: {str(e)}'}, status=400)
        except ImportError:
            return Response({'error': 'Thư viện google-auth chưa được cài đặt trên server.'}, status=500)
        except Exception as e:
            return Response({'error': str(e)}, status=400)


class ChangePasswordView(APIView):
    """
    POST /api/auth/change-password/
    Đổi mật khẩu. Cần đăng nhập.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        if user.has_usable_password():
            old_pw = serializer.validated_data.get('old_password', '')
            if not user.check_password(old_pw):
                return Response(
                    {'old_password': 'Mật khẩu hiện tại không đúng.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        return Response({'message': 'Đổi mật khẩu thành công!'}, status=status.HTTP_200_OK)


# ─────────────────────────────────────────────────────────────────────────────
# Admin User Management – CRUD & Quản trị người dùng cho Staff / Superuser
# ─────────────────────────────────────────────────────────────────────────────

class AdminUserPagination(PageNumberPagination):
    """Pagination cho danh sách người dùng trong trang quản trị."""
    page_size             = 20
    page_size_query_param = 'page_size'
    max_page_size         = 100


class AdminUserViewSet(viewsets.ModelViewSet):
    """
    ViewSet quản trị người dùng (User Management).
    Chỉ Quản trị viên (is_superuser) mới có quyền quản lý tài khoản.
    """
    permission_classes = [IsSuperUser]
    pagination_class   = AdminUserPagination
    filter_backends    = [filters.SearchFilter, filters.OrderingFilter]
    search_fields      = ['username', 'email', 'first_name', 'last_name', 'phone']
    ordering_fields    = ['date_joined', 'last_login', 'username', 'bookings_count', 'total_spent']
    ordering           = ['-date_joined']

    def get_serializer_class(self):
        if self.action == 'create':
            return AdminUserCreateSerializer
        if self.action in ['update', 'partial_update']:
            return AdminUserUpdateSerializer
        if self.action == 'reset_password':
            return AdminResetUserPasswordSerializer
        if self.action == 'guides':
            return GuideSerializer
        return AdminUserListSerializer

    def get_queryset(self):
        qs = User.objects.annotate(
            bookings_count=Count('bookings', distinct=True),
            total_spent=Coalesce(
                Sum('bookings__total_price', filter=Q(bookings__status__in=['confirmed', 'completed'])),
                Value(0),
                output_field=DecimalField()
            )
        ).order_by('-date_joined')

        query_params = getattr(self.request, 'query_params', getattr(self.request, 'GET', {}))

        # Lọc theo vai trò (role: admin, staff, customer)
        role = query_params.get('role', '').lower().strip()
        if role == 'admin':
            qs = qs.filter(is_superuser=True)
        elif role == 'staff':
            qs = qs.filter(is_staff=True, is_superuser=False)
        elif role == 'customer':
            qs = qs.filter(is_superuser=False, is_staff=False)

        # Lọc theo trạng thái hoạt động (is_active)
        is_active = query_params.get('is_active', '').lower().strip()
        if is_active == 'true':
            qs = qs.filter(is_active=True)
        elif is_active == 'false':
            qs = qs.filter(is_active=False)

        return qs

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        if request.user.pk == user.pk:
            return Response(
                {'error': 'Bạn không thể tự xoá tài khoản của chính mình!'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if user.is_superuser and User.objects.filter(is_superuser=True).count() <= 1:
            return Response(
                {'error': 'Không thể xoá Quản trị viên duy nhất của hệ thống!'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='toggle-active')
    def toggle_active(self, request, pk=None):
        """Bật/tắt trạng thái hoạt động (Khoá / Mở khoá) của người dùng."""
        user = self.get_object()
        if request.user.pk == user.pk:
            return Response(
                {'error': 'Bạn không thể tự khoá tài khoản của chính mình!'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if user.is_superuser and user.is_active and User.objects.filter(is_superuser=True, is_active=True).count() <= 1:
            return Response(
                {'error': 'Không thể khoá Quản trị viên đang hoạt động duy nhất của hệ thống!'},
                status=status.HTTP_400_BAD_REQUEST
            )
        user.is_active = not user.is_active
        user.save(update_fields=['is_active'])
        return Response({
            'id':        user.pk,
            'is_active': user.is_active,
            'message':   f'Tài khoản {user.username} đã {"mở khoá" if user.is_active else "bị khoá"}.'
        })

    @action(detail=True, methods=['post'], url_path='reset-password')
    def reset_password(self, request, pk=None):
        user = self.get_object()
        serializer = AdminResetUserPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        mode = serializer.validated_data.get('mode', 'email_link')
        if mode == 'direct':
            new_password = serializer.validated_data['new_password']
            user.set_password(new_password)
            user.save(update_fields=['password'])
            return Response({
                'message': f'Đã đặt mật khẩu trực tiếp cho @{user.username} thành công!',
                'mode': 'direct',
                'has_usable_password': True,
                'email_sent': False,
            })

        if not user.is_active:
            return Response({'error': 'Hãy mở khóa tài khoản trước khi gửi liên kết.'}, status=400)
        if settings.EMAIL_BACKEND.endswith('.dummy.EmailBackend'):
            return Response({'error': 'Hệ thống chưa cấu hình email.'}, status=503)

        email = user.email or serializer.validated_data.get('email')
        if not email:
            return Response({'error': 'Tài khoản cần email để nhận liên kết đặt mật khẩu.'}, status=400)
        if not user.email:
            if User.objects.exclude(pk=user.pk).filter(email__iexact=email).exists():
                return Response({'error': 'Email này đang được tài khoản khác sử dụng.'}, status=400)
            user.email = email
            user.save(update_fields=['email'])

        try:
            send_mail(
                '[Tourism] Đặt lại mật khẩu',
                f'Mở liên kết sau để đặt mật khẩu Tourism trong vòng 24 giờ: {account_password_url(user)}',
                settings.DEFAULT_FROM_EMAIL,
                [email],
            )
        except (OSError, ValueError):
            return Response({'error': 'Chưa gửi được email. Kiểm tra cấu hình và thử lại.'}, status=503)

        return Response({
            'message': f'Đã gửi liên kết đặt mật khẩu cho @{user.username}.',
            'mode': 'email_link',
            'email': email,
            'email_sent': True,
        })

    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request):
        """Trả về thống kê nhanh tổng số lượng người dùng: Khách hàng, Nhân viên và Quản trị viên."""
        total_users     = User.objects.count()
        total_admins    = User.objects.filter(is_superuser=True).count()
        total_staff     = User.objects.filter(is_staff=True, is_superuser=False).count()
        total_customers = User.objects.filter(is_superuser=False, is_staff=False).count()
        total_inactive  = User.objects.filter(is_active=False).count()

        return Response({
            'total_users':     total_users,
            'total_admins':    total_admins,
            'total_staff':     total_staff,
            'total_customers': total_customers,
            'total_inactive':  total_inactive,
        })

    @action(detail=False, methods=['get'], url_path='guides', permission_classes=[IsStaffOrSuperUser])
    def guides(self, request):
        """Danh sách nhân viên / HDV để gán vào tour (cả Admin và Staff đều có thể gọi)."""
        guides_qs = User.objects.filter(is_staff=True, is_active=True).order_by('first_name', 'username')
        serializer = GuideSerializer(guides_qs, many=True)
        return Response(serializer.data)

