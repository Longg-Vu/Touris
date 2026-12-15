from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
import re
import unicodedata

User = get_user_model()
PHONE_REGEX = re.compile(r'^(0|\+84)((3|5|7|8|9)[0-9]{8}|2[0-9]{9})$')


def _validate_person_name_part(value, label, required=True):
    normalized = unicodedata.normalize('NFC', str(value or ''))
    cleaned = re.sub(r'\s+', ' ', normalized).strip()
    if not cleaned:
        if required:
            raise serializers.ValidationError(f'Vui lòng nhập {label}.')
        return ''
    if len(cleaned) > 50 or (required and len(cleaned) < 2):
        raise serializers.ValidationError(f'{label.capitalize()} phải có từ 2 đến 50 ký tự.' if required else f'{label.capitalize()} không được vượt quá 50 ký tự.')
    is_valid_chars = all(
        ch == ' ' or unicodedata.category(ch)[0] in ('L', 'M')
        for ch in cleaned
    )
    has_letter = any(unicodedata.category(ch)[0] == 'L' for ch in cleaned)
    if not is_valid_chars or not has_letter:
        raise serializers.ValidationError(f'{label.capitalize()} chỉ được chứa chữ cái và khoảng trắng, không chứa số hay ký tự đặc biệt.')
    return cleaned


class EmailOrUsernameTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Cho phép đăng nhập bằng cả Username hoặc Email."""
    def validate(self, attrs):
        login_input = str(attrs.get(self.username_field, '')).strip()
        if login_input and not User.objects.filter(username=login_input).exists():
            matched_user = (
                User.objects.filter(email__iexact=login_input).first()
                or User.objects.filter(username__iexact=login_input).first()
            )
            if matched_user:
                attrs[self.username_field] = matched_user.username
        return super().validate(attrs)


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer đăng ký tài khoản mới."""
    password  = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True, label='Xác nhận mật khẩu')

    class Meta:
        model  = User
        fields = ['username', 'email', 'first_name', 'last_name', 'phone', 'password', 'password2']
        extra_kwargs = {
            'email':      {'required': True},
            'first_name': {'required': True},
        }

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Email này đã được sử dụng.')
        return value.lower()

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Tên đăng nhập này đã tồn tại.')
        return value

    def validate_first_name(self, value):
        return _validate_person_name_part(value, 'họ', required=True)

    def validate_last_name(self, value):
        return _validate_person_name_part(value, 'tên', required=False)

    def validate_phone(self, value):
        if value:
            cleaned = re.sub(r'[\s\.\-\(\)]', '', str(value).strip())
            if not PHONE_REGEX.match(cleaned):
                raise serializers.ValidationError('Số điện thoại không hợp lệ (ví dụ: 0901234567 hoặc +84901234567).')
            return cleaned
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({'password': 'Hai mật khẩu không khớp.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user


class UserSerializer(serializers.ModelSerializer):
    """Serializer thông tin người dùng (profile)."""
    role = serializers.SerializerMethodField()

    class Meta:
        model  = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'phone', 'avatar', 'is_staff', 'is_superuser', 'role'
        ]
        read_only_fields = ['id', 'username', 'email', 'is_staff', 'is_superuser', 'role']

    def get_role(self, obj):
        if obj.is_superuser:
            return 'admin'
        if obj.is_staff:
            return 'staff'
        return 'customer'

    def validate_first_name(self, value):
        return _validate_person_name_part(value, 'họ', required=True)

    def validate_last_name(self, value):
        return _validate_person_name_part(value, 'tên', required=False)

    def validate_phone(self, value):
        if value:
            cleaned = re.sub(r'[\s\.\-\(\)]', '', str(value).strip())
            if not PHONE_REGEX.match(cleaned):
                raise serializers.ValidationError('Số điện thoại không hợp lệ (ví dụ: 0901234567 hoặc +84901234567).')
            return cleaned
        return value


class GoogleAuthSerializer(serializers.Serializer):
    """Serializer nhận credential token từ Google Sign-In."""
    credential = serializers.CharField(required=True)


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer đổi mật khẩu."""
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, validators=[validate_password])
    new_password2 = serializers.CharField(required=True, write_only=True, label='Xác nhận mật khẩu mới')

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password2']:
            raise serializers.ValidationError({'new_password': 'Hai mật khẩu mới không khớp.'})
        return attrs


class GuideSerializer(serializers.ModelSerializer):
    """Serializer danh sách nhân viên / HDV để gán vào tour."""
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name']

    def get_full_name(self, obj):
        name = f"{obj.first_name} {obj.last_name}".strip()
        return name if name else obj.username


class AdminUserListSerializer(serializers.ModelSerializer):
    """Serializer hiển thị thông tin user trong trang quản trị."""
    bookings_count      = serializers.IntegerField(read_only=True, default=0)
    total_spent         = serializers.DecimalField(max_digits=14, decimal_places=0, read_only=True, default=0)
    role                = serializers.SerializerMethodField()
    has_usable_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'phone', 'avatar', 'is_active', 'is_staff', 'is_superuser',
            'role', 'has_usable_password', 'date_joined', 'last_login',
            'bookings_count', 'total_spent'
        ]

    def get_role(self, obj):
        if obj.is_superuser:
            return 'admin'
        if obj.is_staff:
            return 'staff'
        return 'customer'

    def get_has_usable_password(self, obj):
        return obj.has_usable_password()

    def validate_first_name(self, value):
        return _validate_person_name_part(value, 'họ', required=False)

    def validate_last_name(self, value):
        return _validate_person_name_part(value, 'tên', required=False)

    def validate_phone(self, value):
        if value:
            cleaned = re.sub(r'[\s\.\-\(\)]', '', str(value).strip())
            if not PHONE_REGEX.match(cleaned):
                raise serializers.ValidationError('Số điện thoại không hợp lệ (ví dụ: 0901234567 hoặc +84901234567).')
            return cleaned
        return value


class AdminUserCreateSerializer(serializers.ModelSerializer):
    """Serializer tạo tài khoản mới bởi Quản trị viên."""
    password = serializers.CharField(write_only=True, required=True, min_length=6)
    role     = serializers.ChoiceField(choices=['customer', 'staff', 'admin'], default='customer', write_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'phone', 'password', 'role', 'is_active'
        ]

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Email này đã được sử dụng.')
        return value.lower() if value else value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Tên đăng nhập này đã tồn tại.')
        return value

    def validate_first_name(self, value):
        return _validate_person_name_part(value, 'họ', required=False)

    def validate_last_name(self, value):
        return _validate_person_name_part(value, 'tên', required=False)

    def validate_phone(self, value):
        if value:
            cleaned = re.sub(r'[\s\.\-\(\)]', '', str(value).strip())
            if not PHONE_REGEX.match(cleaned):
                raise serializers.ValidationError('Số điện thoại không hợp lệ (ví dụ: 0901234567 hoặc +84901234567).')
            return cleaned
        return value

    def create(self, validated_data):
        role         = validated_data.pop('role', 'customer')
        password     = validated_data.pop('password')
        is_staff     = (role in ['admin', 'staff'])
        is_superuser = (role == 'admin')

        user = User.objects.create_user(
            **validated_data,
            is_staff=is_staff,
            is_superuser=is_superuser
        )
        user.set_password(password)
        user.save()
        return user


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer cập nhật người dùng bởi Quản trị viên.
    Cho phép phân quyền (role), thay đổi trạng thái hoạt động (is_active),
    và cập nhật email cho tài khoản nhân viên/HDV hoặc tài khoản chưa có email.
    """
    role  = serializers.ChoiceField(choices=['customer', 'staff', 'admin'], required=False)
    email = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ['is_active', 'role', 'email']

    def validate(self, attrs):
        request = self.context.get('request')
        instance = self.instance
        if instance:
            new_role = attrs.get('role')
            new_active = attrs.get('is_active', instance.is_active)

            # Không cho Admin tự hạ quyền hoặc tự khóa tài khoản của chính mình
            if request and request.user and request.user.pk == instance.pk:
                if new_role is not None and new_role != 'admin':
                    raise serializers.ValidationError({'role': 'Bạn không thể tự hạ quyền Quản trị viên của chính mình!'})
                if new_active is False:
                    raise serializers.ValidationError({'is_active': 'Bạn không thể tự khóa tài khoản của chính mình!'})

            # Không cho phép hệ thống mất Admin đang hoạt động cuối cùng
            if instance.is_superuser and (new_role in ['customer', 'staff'] or new_active is False):
                active_admins = User.objects.filter(is_superuser=True, is_active=True).exclude(pk=instance.pk).count()
                if active_admins < 1:
                    raise serializers.ValidationError('Không thể hạ quyền hoặc khóa Quản trị viên duy nhất của hệ thống!')

            # Chỉ cho phép cập nhật email cho nhân viên/HDV/Admin hoặc tài khoản chưa có email
            if 'email' in attrs:
                new_email = str(attrs.get('email') or '').strip().lower()
                if new_email != (instance.email or '').strip().lower():
                    will_be_staff = instance.is_staff or instance.is_superuser or new_role in ('staff', 'admin')
                    if not will_be_staff and instance.email:
                        raise serializers.ValidationError({'email': 'Email khách hàng do chính khách hàng tự quản lý.'})
                    if new_email and User.objects.exclude(pk=instance.pk).filter(email__iexact=new_email).exists():
                        raise serializers.ValidationError({'email': 'Email này đang được tài khoản khác sử dụng.'})
                attrs['email'] = new_email
        return attrs

    def update(self, instance, validated_data):
        role = validated_data.pop('role', None)
        if role is not None:
            instance.is_staff     = (role in ['admin', 'staff'])
            instance.is_superuser = (role == 'admin')

        if 'is_active' in validated_data:
            instance.is_active = validated_data['is_active']

        if 'email' in validated_data:
            instance.email = validated_data['email']

        instance.save()
        return instance


class AdminResetUserPasswordSerializer(serializers.Serializer):
    mode         = serializers.ChoiceField(choices=['email_link', 'direct'], required=False)
    email        = serializers.EmailField(required=False, allow_blank=True)
    new_password = serializers.CharField(required=False, allow_blank=True, write_only=True, max_length=128)

    def validate(self, attrs):
        raw_pwd = str(attrs.get('new_password') or '')
        mode = attrs.get('mode') or ('direct' if raw_pwd else 'email_link')
        attrs['mode'] = mode
        if mode == 'direct':
            if len(raw_pwd) < 6:
                raise serializers.ValidationError({'new_password': 'Mật khẩu mới phải có tối thiểu 6 ký tự.'})
            if raw_pwd.isdigit() and len(raw_pwd) < 8:
                raise serializers.ValidationError({'new_password': 'Mật khẩu quá đơn giản (không nên chỉ gồm ít hơn 8 chữ số).'})
        return attrs
