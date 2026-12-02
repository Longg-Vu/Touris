"""
BOOKINGS APP - Models
=====================
Bảng quản lý đặt tour của khách hàng.

Luồng nghiệp vụ:
  Khách chọn tour + ngày + số lượng người
    → Tạo Booking (trạng thái PENDING)
    → Thanh toán (trạng thái CONFIRMED)
    → Huỷ nếu cần (trạng thái CANCELLED)
"""

from django.db import models
from django.conf import settings
from tours.models import Tour


class Booking(models.Model):
    """
    Đơn đặt tour của khách hàng.
    Mỗi booking gắn với 1 user và 1 tour cụ thể.
    """

    # ── Trạng thái đơn ─────────────────────────────────────
    STATUS_PENDING   = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_COMPLETED = 'completed'

    STATUS_CHOICES = [
        (STATUS_PENDING,   'Chờ xác nhận'),
        (STATUS_CONFIRMED, 'Đã xác nhận'),
        (STATUS_CANCELLED, 'Đã huỷ'),
        (STATUS_COMPLETED, 'Hoàn thành'),
    ]

    # ── Trạng thái thanh toán (tách bạch với trạng thái chuyến đi) ──
    PAYMENT_UNPAID         = 'unpaid'
    PAYMENT_PENDING        = 'pending'
    PAYMENT_PAID           = 'paid'
    PAYMENT_REFUND_PENDING = 'refund_pending'
    PAYMENT_REFUNDED       = 'refunded'

    PAYMENT_STATUS_CHOICES = [
        (PAYMENT_UNPAID,         'Chưa thanh toán'),
        (PAYMENT_PENDING,        'Chờ thanh toán'),
        (PAYMENT_PAID,           'Đã thanh toán'),
        (PAYMENT_REFUND_PENDING, 'Chờ hoàn tiền'),
        (PAYMENT_REFUNDED,       'Đã hoàn tiền'),
    ]

    # ── Phương thức thanh toán ─────────────────────────────
    METHOD_VNPAY         = 'vnpay'
    METHOD_CASH          = 'cash'
    METHOD_BANK_TRANSFER = 'bank_transfer'

    PAYMENT_METHOD_CHOICES = [
        (METHOD_VNPAY,         'VNPay'),
        (METHOD_CASH,          'Tiền mặt tại văn phòng'),
        (METHOD_BANK_TRANSFER, 'Chuyển khoản ngân hàng'),
    ]

    # ── Khoá ngoại ─────────────────────────────────────────
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='bookings',
        verbose_name='Khách hàng',
    )
    tour = models.ForeignKey(
        Tour,
        on_delete=models.CASCADE,
        related_name='bookings',
        verbose_name='Tour',
    )
    assigned_guide = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_bookings',
        verbose_name='HDV phụ trách đơn',
    )

    # ── Mã tra cứu đơn hàng (dành cho cả khách vãng lai và thành viên) ───
    booking_code = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
        verbose_name='Mã tra cứu đơn',
    )

    # ── Thông tin đặt tour ──────────────────────────────────
    travel_date    = models.DateField(verbose_name='Ngày khởi hành')
    num_adults     = models.PositiveSmallIntegerField(default=1, verbose_name='Số người lớn')
    num_children   = models.PositiveSmallIntegerField(default=0, verbose_name='Số trẻ em')

    # ── Giá tiền (lưu snapshot tại thời điểm đặt) ──────────
    price_adult    = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='Giá người lớn')
    price_child    = models.DecimalField(max_digits=12, decimal_places=0, default=0, verbose_name='Giá trẻ em')
    total_price    = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='Tổng tiền')

    # ── Thông tin liên hệ (do khách nhập khi đặt) ──────────
    contact_name   = models.CharField(max_length=200, verbose_name='Tên liên hệ')
    contact_phone  = models.CharField(max_length=20, verbose_name='SĐT liên hệ')
    contact_email  = models.EmailField(verbose_name='Email liên hệ')
    special_request = models.TextField(blank=True, default='', verbose_name='Yêu cầu đặc biệt')

    # ── Trạng thái ──────────────────────────────────────────
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        verbose_name='Trạng thái',
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default=PAYMENT_UNPAID,
        verbose_name='Trạng thái thanh toán',
    )
    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHOD_CHOICES,
        blank=True,
        default='',
        verbose_name='Phương thức thanh toán',
    )
    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Thời điểm thanh toán',
    )
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Hạn giữ chỗ',
    )
    cancel_reason = models.CharField(
        max_length=300,
        blank=True,
        default='',
        verbose_name='Lý do huỷ đơn',
    )
    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Thời điểm huỷ',
    )

    # ── Timestamps ──────────────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Ngày tạo')
    updated_at = models.DateTimeField(auto_now=True,     verbose_name='Cập nhật lần cuối')

    class Meta:
        db_table  = 'bookings'
        ordering  = ['-created_at']
        verbose_name        = 'Đơn đặt tour'
        verbose_name_plural = 'Đơn đặt tour'

    def __str__(self):
        uname = self.user.username if self.user else (self.contact_name or self.contact_phone or 'Khách vãng lai')
        code_str = f" [{self.booking_code}]" if self.booking_code else ""
        return f'Booking #{self.pk}{code_str} – {uname} – {self.tour.name}'

    def save(self, *args, **kwargs):
        """Tự tính tổng tiền và tạo mã tra cứu nếu chưa có."""
        if not self.total_price:
            self.total_price = (
                self.price_adult * self.num_adults
                + self.price_child * self.num_children
            )
        if not self.booking_code:
            import random
            import string
            from django.utils import timezone
            prefix = timezone.now().strftime('%y%m%d')
            rand_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            self.booking_code = f"BK{prefix}-{rand_suffix}"
        super().save(*args, **kwargs)


class ConsultationRequest(models.Model):
    """
    Yêu cầu tư vấn từ khách hàng quan tâm đến tour.
    Khách có thể gửi từ trang chi tiết tour khi cần tư vấn thông tin đặc thù
    hoặc chưa muốn đặt cọc ngay.
    """
    STATUS_PENDING   = 'pending'
    STATUS_CONTACTED = 'contacted'
    STATUS_RESOLVED  = 'resolved'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING,   'Chờ liên hệ'),
        (STATUS_CONTACTED, 'Đã liên hệ'),
        (STATUS_RESOLVED,  'Đã chốt / Thành công'),
        (STATUS_CANCELLED, 'Đã huỷ'),
    ]

    customer_name = models.CharField(max_length=150, verbose_name='Họ tên khách hàng')
    phone         = models.CharField(max_length=20, verbose_name='Số điện thoại')
    email         = models.EmailField(verbose_name='Email liên hệ')  # Bắt buộc theo yêu cầu
    note          = models.TextField(blank=True, default='', verbose_name='Nội dung cần tư vấn')
    status        = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, verbose_name='Trạng thái')
    admin_note    = models.TextField(blank=True, default='', verbose_name='Ghi chú của tư vấn viên / HDV')

    tour = models.ForeignKey(
        Tour,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='consultations',
        verbose_name='Tour quan tâm',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='consultations',
        verbose_name='Tài khoản khách (nếu có)',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_consultations',
        verbose_name='Nhân viên / HDV phụ trách',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Thời gian tạo')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Thời gian cập nhật')

    class Meta:
        db_table = 'consultation_requests'
        ordering = ['-created_at']
        verbose_name = 'Yêu cầu tư vấn'
        verbose_name_plural = 'Yêu cầu tư vấn'

    def __str__(self):
        tour_str = f" - {self.tour.name}" if self.tour else ""
        return f"[{self.get_status_display()}] {self.customer_name} ({self.phone}){tour_str}"


class PaymentTransaction(models.Model):
    """
    Sổ lưu lịch sử từng giao dịch thanh toán của đơn đặt tour (VNPay / Tiền mặt).
    Một đơn có thể có nhiều lần thử thanh toán (ví dụ: lần 1 huỷ trên VNPay, lần 2 thanh toán thành công).
    """
    PROVIDER_VNPAY = 'vnpay'
    PROVIDER_CASH  = 'cash'

    PROVIDER_CHOICES = [
        (PROVIDER_VNPAY, 'VNPay'),
        (PROVIDER_CASH,  'Tiền mặt tại văn phòng'),
    ]

    STATUS_INITIATED = 'initiated'
    STATUS_PAID      = 'paid'
    STATUS_FAILED    = 'failed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_EXPIRED   = 'expired'
    STATUS_REFUNDED  = 'refunded'

    STATUS_CHOICES = [
        (STATUS_INITIATED, 'Khởi tạo'),
        (STATUS_PAID,      'Thành công'),
        (STATUS_FAILED,    'Thất bại'),
        (STATUS_CANCELLED, 'Khách huỷ'),
        (STATUS_EXPIRED,   'Hết hạn'),
        (STATUS_REFUNDED,  'Đã hoàn tiền'),
    ]

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name='transactions',
        verbose_name='Đơn đặt tour',
    )
    provider = models.CharField(
        max_length=30,
        choices=PROVIDER_CHOICES,
        default=PROVIDER_VNPAY,
        verbose_name='Cổng thanh toán',
    )
    txn_ref = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='Mã giao dịch hệ thống',
    )
    provider_txn_no = models.CharField(
        max_length=100,
        blank=True,
        default='',
        verbose_name='Mã giao dịch cổng TT',
    )
    bank_code = models.CharField(
        max_length=50,
        blank=True,
        default='',
        verbose_name='Ngân hàng',
    )
    card_type = models.CharField(
        max_length=50,
        blank=True,
        default='',
        verbose_name='Loại thẻ',
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        verbose_name='Số tiền',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_INITIATED,
        verbose_name='Trạng thái giao dịch',
    )
    response_code = models.CharField(
        max_length=20,
        blank=True,
        default='',
        verbose_name='Mã phản hồi',
    )
    order_info = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name='Nội dung giao dịch',
    )
    payment_url = models.TextField(
        blank=True,
        default='',
        verbose_name='URL thanh toán',
    )
    raw_response = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Dữ liệu gốc từ cổng TT',
    )
    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Thời điểm thanh toán',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Ngày tạo')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Cập nhật')

    class Meta:
        db_table = 'payment_transactions'
        ordering = ['-created_at']
        verbose_name = 'Giao dịch thanh toán'
        verbose_name_plural = 'Giao dịch thanh toán'

    def __str__(self):
        return f"[{self.get_provider_display()}] {self.txn_ref} ({self.get_status_display()})"


