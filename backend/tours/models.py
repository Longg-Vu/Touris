"""
BƯỚC 1: MODELS - Định nghĩa cấu trúc bảng trong Database

Mỗi class = 1 bảng trong PostgreSQL.
Django sẽ tự tạo bảng khi chạy lệnh migrate.

Luồng dữ liệu:
  PostgreSQL DB
    ↓
  models.py (định nghĩa cấu trúc bảng - ĐÂY)
    ↓
  serializers.py (chuyển object Python → JSON)
    ↓
  views.py (xử lý request, trả về response)
    ↓
  urls.py (định nghĩa đường dẫn API)
    ↓
  Frontend React gọi axios
"""

from django.db import models
from django.conf import settings
from django.utils import timezone


class Destination(models.Model):
    """
    Bảng điểm đến du lịch (Đà Nẵng, Hà Nội, Phú Quốc...)
    Tương ứng với phần 'Bạn muốn đi chơi ở đâu?' trên trang chủ.
    """
    name = models.CharField(max_length=200, verbose_name='Tên điểm đến')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug URL')
    image_url = models.URLField(max_length=500, verbose_name='URL ảnh đại diện')
    # tour_count sẽ được tính tự động, nhưng lưu cache để hiển thị nhanh
    tour_count = models.PositiveIntegerField(default=0, verbose_name='Số hoạt động')
    is_active = models.BooleanField(default=True, verbose_name='Hiển thị')
    order = models.PositiveSmallIntegerField(default=0, verbose_name='Thứ tự hiển thị')

    class Meta:
        db_table = 'destinations'
        ordering = ['order', 'name']
        verbose_name = 'Điểm đến'
        verbose_name_plural = 'Điểm đến'

    def __str__(self):
        return self.name


class Category(models.Model):
    """
    Bảng danh mục tour (Cáp treo, Tour, Công viên...)
    """
    name = models.CharField(max_length=100, verbose_name='Tên danh mục')
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        db_table = 'categories'
        verbose_name = 'Danh mục'
        verbose_name_plural = 'Danh mục'

    def __str__(self):
        return self.name


class Tour(models.Model):
    """
    Bảng tour - dữ liệu chính của ứng dụng.
    
    Liên kết:
      - category: ForeignKey → Category (nhiều tour thuộc 1 danh mục)
      - destination: ForeignKey → Destination (nhiều tour thuộc 1 điểm đến)
    """
    name = models.CharField(max_length=500, verbose_name='Tên tour')
    
    # ForeignKey: kết nối với bảng Category và Destination
    # SET_NULL: nếu category/destination bị xóa, tour vẫn giữ lại (set NULL)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='tours',
        verbose_name='Danh mục'
    )
    destination = models.ForeignKey(
        Destination,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='tours',
        verbose_name='Điểm đến'
    )
    guide = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='guided_tours',
        verbose_name='Hướng dẫn viên / Phụ trách'
    )
    
    # Giá và hình ảnh
    price_adult = models.DecimalField(
        max_digits=12, decimal_places=0,
        verbose_name='Giá người lớn (VNĐ)'
    )
    thumbnail = models.URLField(max_length=500, verbose_name='URL ảnh thumbnail')
    
    # Thống kê
    rating = models.DecimalField(
        max_digits=3, decimal_places=1,
        default=0, verbose_name='Rating'
    )
    review_count = models.PositiveIntegerField(default=0, verbose_name='Số đánh giá')
    booked_count = models.CharField(
        max_length=20, default='0',
        verbose_name='Số lượt đặt (hiển thị)'
    )
    target_participants = models.PositiveIntegerField(
        default=20,
        verbose_name='Số khách cần / đoàn'
    )
    
    # Tags dạng JSON array, ví dụ: ["Xác nhận tức thời", "Miễn phí huỷ"]
    tags = models.JSONField(default=list, blank=True, verbose_name='Tags')
    
    # Điểm nổi bật, Lịch trình chi tiết & Bộ sưu tập ảnh
    highlights = models.JSONField(default=list, blank=True, verbose_name='Điểm nổi bật')
    itinerary = models.JSONField(default=list, blank=True, verbose_name='Lịch trình chi tiết')
    gallery = models.JSONField(default=list, blank=True, verbose_name='Bộ sưu tập ảnh chi tiết')
    
    # Khuyến mãi
    promo = models.CharField(
        max_length=200, blank=True, null=True,
        verbose_name='Nhãn khuyến mãi'
    )
    
    # Cờ hiển thị & Cảnh báo Sale
    is_hot = models.BooleanField(default=False, verbose_name='Tour Hot')
    is_featured = models.BooleanField(default=False, verbose_name='Tour nổi bật (trang chủ)')
    is_active = models.BooleanField(default=True, verbose_name='Hiển thị')
    is_priority_sale = models.BooleanField(default=False, verbose_name='Cần đẩy Sale gấp')
    sale_percent = models.PositiveSmallIntegerField(default=0, verbose_name='% Giảm giá Sale (0-100)')
    sale_start_date = models.DateField(null=True, blank=True, verbose_name='Ngày bắt đầu áp dụng Sale')
    sale_target_date = models.DateField(null=True, blank=True, verbose_name='Ngày mục tiêu / Hết hạn Sale')
    last_sale_alert_at = models.DateTimeField(null=True, blank=True, verbose_name='Thời điểm gửi cảnh báo Sale')
    
    # Thời gian tạo/cập nhật
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def has_active_sale(self):
        return (self.sale_percent or 0) > 0

    def is_sale_applicable_on(self, travel_date=None):
        """
        Kiểm tra ngày khởi hành `travel_date` có được hưởng giá Flash Sale hay không:
        - Tour phải đang có sale_percent > 0.
        - Nếu không truyền travel_date: kiểm tra Sale chưa hết hạn theo sale_target_date.
        - Nếu có travel_date: phải nằm trong [sale_start_date, sale_target_date] (nếu các mốc này được thiết lập).
        """
        if not self.has_active_sale():
            return False
        if travel_date is None:
            if self.sale_target_date and self.sale_target_date < timezone.localdate():
                return False
            return True
        if self.sale_start_date and travel_date < self.sale_start_date:
            return False
        if self.sale_target_date and travel_date > self.sale_target_date:
            return False
        return True

    def get_price_adult_for_date(self, travel_date=None):
        """Trả về giá người lớn thực tế áp dụng cho ngày khởi hành `travel_date`."""
        if self.is_sale_applicable_on(travel_date):
            discount = (self.price_adult * self.sale_percent) / 100
            return round(self.price_adult - discount)
        return self.price_adult

    @property
    def final_price(self):
        if (self.is_priority_sale or (self.sale_percent or 0) > 0) and (self.sale_percent or 0) > 0:
            discount = (self.price_adult * self.sale_percent) / 100
            return round(self.price_adult - discount)
        return self.price_adult

    class Meta:
        db_table = 'tours'
        ordering = ['-is_featured', '-rating']
        verbose_name = 'Tour'
        verbose_name_plural = 'Tours'

    def __str__(self):
        return self.name


class SaleAlert(models.Model):
    """
    Bảng thông báo / cảnh báo hiển thị trên Chuông Header cho Admin & HDV:
    - sale_shortage: HDV báo thiếu khách, cần đẩy Sale gấp
    - sale_completed: Đoàn đã gom đủ khách, hệ thống tự động tắt Flash Sale / gỡ cờ ưu tiên
    - booking_cancelled: Khách hàng tự huỷ đơn (chưa thanh toán)
    - refund_required: Khách hàng huỷ đơn đã thanh toán, cần Admin xử lý hoàn tiền
    """
    TYPE_SALE_SHORTAGE     = 'sale_shortage'
    TYPE_SALE_COMPLETED    = 'sale_completed'
    TYPE_BOOKING_CANCELLED = 'booking_cancelled'
    TYPE_REFUND_REQUIRED   = 'refund_required'

    ALERT_TYPE_CHOICES = [
        (TYPE_SALE_SHORTAGE,     'Báo Sale gom khách'),
        (TYPE_SALE_COMPLETED,    'Đã gom đủ khách'),
        (TYPE_BOOKING_CANCELLED, 'Khách huỷ đơn'),
        (TYPE_REFUND_REQUIRED,   'Cần hoàn tiền'),
    ]

    tour = models.ForeignKey(
        Tour,
        on_delete=models.CASCADE,
        related_name='sale_alerts',
        verbose_name='Tour'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='sent_sale_alerts',
        verbose_name='Người gửi'
    )
    alert_type = models.CharField(
        max_length=30,
        choices=ALERT_TYPE_CHOICES,
        default=TYPE_SALE_SHORTAGE,
        verbose_name='Loại thông báo',
    )
    booking_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='ID đơn đặt tour liên quan',
    )
    booking_code = models.CharField(
        max_length=50,
        blank=True,
        default='',
        verbose_name='Mã đơn đặt tour liên quan',
    )
    title = models.CharField(max_length=255, verbose_name='Tiêu đề cảnh báo')
    message = models.TextField(verbose_name='Nội dung cảnh báo')
    target_participants = models.PositiveIntegerField(default=20, verbose_name='Chỉ tiêu khách')
    current_booked = models.PositiveIntegerField(default=0, verbose_name='Khách hiện tại')
    shortage_count = models.PositiveIntegerField(default=0, verbose_name='Số khách còn thiếu')
    is_read = models.BooleanField(default=False, verbose_name='Đã xem')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Thời gian gửi')

    class Meta:
        db_table = 'tour_sale_alerts'
        ordering = ['-created_at']
        verbose_name = 'Cảnh báo & Thông báo'
        verbose_name_plural = 'Cảnh báo & Thông báo'

    def __str__(self):
        sender_name = self.sender.username if self.sender else 'Hệ thống'
        return f"[{self.get_alert_type_display()}] {self.tour.name} ({sender_name})"


class Favorite(models.Model):
    """
    Bảng lưu danh sách Tour yêu thích của khách hàng đã đăng nhập.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favorites',
        verbose_name='Người dùng'
    )
    tour = models.ForeignKey(
        Tour,
        on_delete=models.CASCADE,
        related_name='favorited_by',
        verbose_name='Tour yêu thích'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Ngày lưu')

    class Meta:
        db_table = 'favorites'
        unique_together = ('user', 'tour')
        ordering = ['-created_at']
        verbose_name = 'Tour yêu thích'
        verbose_name_plural = 'Danh sách Tour yêu thích'

    def __str__(self):
        return f"{self.user.username} ❤️ {self.tour.name}"


# Tự động đồng bộ số lượng tour (tour_count) của Destination khi Tour được thêm, sửa hoặc xóa
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver


@receiver(pre_save, sender=Tour)
def capture_previous_destination_on_tour(sender, instance, **kwargs):
    if instance.pk:
        old_dest_id = Tour.objects.filter(pk=instance.pk).values_list('destination_id', flat=True).first()
        instance._old_destination_id = old_dest_id
    else:
        instance._old_destination_id = None


@receiver([post_save, post_delete], sender=Tour)
def update_destination_tour_count_on_change(sender, instance, **kwargs):
    dest_ids = set()
    if instance.destination_id:
        dest_ids.add(instance.destination_id)
    old_dest_id = getattr(instance, '_old_destination_id', None)
    if old_dest_id:
        dest_ids.add(old_dest_id)
    for dest in Destination.objects.filter(id__in=dest_ids):
        dest.tour_count = dest.tours.filter(is_active=True).count()
        dest.save(update_fields=['tour_count'])
