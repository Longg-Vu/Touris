"""
BƯỚC 2: SERIALIZERS - Chuyển đổi dữ liệu Python ↔ JSON

Khi Frontend gọi API, Django trả về JSON.
Serializer có nhiệm vụ:
  - Đọc object Model từ DB → chuyển thành dict Python → trả về JSON
  - (Chiều ngược lại: nhận JSON → validate → lưu vào DB)

Luồng:
  DB → Model object → Serializer → JSON → Frontend
"""

import re
from django.utils import timezone
from rest_framework import serializers
from .models import Tour, Destination, Category, SaleAlert, Favorite

_FAKE_PROMO_PATTERN = re.compile(
    r'(sale|giảm|giam|ưu\s*đãi|uu\s*dai|klook|khuyến\s*mãi|khuyen\s*mai|\d+\s*%)',
    re.IGNORECASE,
)


def sanitize_promo_for_sale(raw_promo, sale_percent=0):
    """
    Chỉ giữ nhãn promo giảm giá khi tour thực sự đang có sale_percent > 0.
    Loại bỏ các nhãn giảm giá ảo từ dữ liệu crawl cũ ('Sale • Giảm 10%', 'Klook chọn lọc',...)
    khi tour không hề giảm giá.
    """
    pct = int(sale_percent or 0)
    text = str(raw_promo or '').strip()
    if pct > 0:
        return text or f'Giảm {pct}%'
    if not text or _FAKE_PROMO_PATTERN.search(text):
        return ''
    return text


class CategorySerializer(serializers.ModelSerializer):
    """Serialize danh mục (chỉ trả về id và name)"""
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']


class DestinationSerializer(serializers.ModelSerializer):
    """
    Serialize điểm đến cho trang chủ và dropdown bộ lọc.
    tour_count được tính tự động từ số lượng tour thực tế đang hiển thị (is_active=True).
    """
    tour_count = serializers.SerializerMethodField()

    class Meta:
        model = Destination
        fields = ['id', 'name', 'slug', 'image_url', 'tour_count']

    def get_tour_count(self, obj):
        if hasattr(obj, 'calculated_tour_count'):
            return obj.calculated_tour_count
        return obj.tours.filter(is_active=True).count()


class TourListSerializer(serializers.ModelSerializer):
    """
    Serialize tour cho danh sách (trang chủ + trang danh sách tour).
    Dùng SerializerMethodField để lấy tên danh mục và điểm đến thay vì chỉ trả ID.
    """
    # Lấy tên thay vì ID của category và destination
    category_name = serializers.CharField(source='category.name', read_only=True)
    destination_name = serializers.CharField(source='destination.name', read_only=True)
    
    # Chuyển Decimal sang float để JSON serialize được
    price_adult = serializers.DecimalField(max_digits=12, decimal_places=0)
    rating = serializers.DecimalField(max_digits=3, decimal_places=1)
    sale_price = serializers.SerializerMethodField(read_only=True)
    promo = serializers.SerializerMethodField(read_only=True)
    sale_start_date_display = serializers.SerializerMethodField(read_only=True)
    sale_target_date_display = serializers.SerializerMethodField(read_only=True)

    def get_sale_price(self, obj):
        if (obj.is_priority_sale or (obj.sale_percent or 0) > 0) and (obj.sale_percent or 0) > 0:
            return round(float(obj.price_adult) * (100 - obj.sale_percent) / 100)
        return float(obj.price_adult)

    def get_promo(self, obj):
        return sanitize_promo_for_sale(obj.promo, obj.sale_percent)

    def get_sale_start_date_display(self, obj):
        return obj.sale_start_date.strftime('%d/%m/%Y') if obj.sale_start_date else None

    def get_sale_target_date_display(self, obj):
        return obj.sale_target_date.strftime('%d/%m/%Y') if obj.sale_target_date else None

    class Meta:
        model = Tour
        fields = [
            'id',
            'name',
            'category_name',
            'destination_name',
            'price_adult',
            'sale_price',
            'thumbnail',
            'rating',
            'review_count',
            'booked_count',
            'tags',
            'promo',
            'is_hot',
            'is_featured',
            'is_priority_sale',
            'sale_percent',
            'sale_start_date',
            'sale_start_date_display',
            'sale_target_date',
            'sale_target_date_display',
        ]


class TourDetailSerializer(serializers.ModelSerializer):
    """
    Serialize đầy đủ thông tin tour cho trang chi tiết.
    Bao gồm nested objects của category và destination.
    """
    category = CategorySerializer(read_only=True)
    destination = DestinationSerializer(read_only=True)
    price_adult = serializers.DecimalField(max_digits=12, decimal_places=0)
    rating = serializers.DecimalField(max_digits=3, decimal_places=1)
    guide = serializers.SerializerMethodField(read_only=True)
    sale_price = serializers.SerializerMethodField(read_only=True)
    promo = serializers.SerializerMethodField(read_only=True)
    sale_start_date_display = serializers.SerializerMethodField(read_only=True)
    sale_target_date_display = serializers.SerializerMethodField(read_only=True)

    def get_sale_price(self, obj):
        if (obj.is_priority_sale or (obj.sale_percent or 0) > 0) and (obj.sale_percent or 0) > 0:
            return round(float(obj.price_adult) * (100 - obj.sale_percent) / 100)
        return float(obj.price_adult)

    def get_promo(self, obj):
        return sanitize_promo_for_sale(obj.promo, obj.sale_percent)

    def get_sale_start_date_display(self, obj):
        return obj.sale_start_date.strftime('%d/%m/%Y') if obj.sale_start_date else None

    def get_sale_target_date_display(self, obj):
        return obj.sale_target_date.strftime('%d/%m/%Y') if obj.sale_target_date else None

    def get_guide(self, obj):
        if not obj.guide:
            return None
        full_name = f"{obj.guide.first_name} {obj.guide.last_name}".strip()
        return {
            'id': obj.guide.id,
            'name': full_name if full_name else obj.guide.username,
            'avatar': obj.guide.avatar or '',
            'phone': obj.guide.phone or '',
        }

    class Meta:
        model = Tour
        fields = [
            'id',
            'name',
            'category',
            'destination',
            'guide',
            'price_adult',
            'sale_price',
            'thumbnail',
            'rating',
            'review_count',
            'booked_count',
            'target_participants',
            'tags',
            'highlights',
            'itinerary',
            'gallery',
            'promo',
            'is_hot',
            'is_featured',
            'is_priority_sale',
            'sale_percent',
            'sale_start_date',
            'sale_start_date_display',
            'sale_target_date',
            'sale_target_date_display',
            'created_at',
            'updated_at',
        ]


class AdminTourSerializer(serializers.ModelSerializer):
    """
    Serialize đầy đủ cho Admin/Staff quản lý tour.
    Hỗ trợ cả READ (hiển thị tên) lẫn WRITE (nhận ID để tạo/sửa).
    """
    category_name    = serializers.CharField(source='category.name',      read_only=True)
    destination_name        = serializers.CharField(source='destination.name',   read_only=True)
    guide_name              = serializers.SerializerMethodField(read_only=True)
    price_adult             = serializers.DecimalField(max_digits=12, decimal_places=0)
    rating                  = serializers.DecimalField(max_digits=3,  decimal_places=1, required=False)
    target_participants     = serializers.IntegerField(required=False, default=20)
    current_booked_guests   = serializers.SerializerMethodField(read_only=True)
    confirmed_booked_guests = serializers.SerializerMethodField(read_only=True)
    remaining_needed        = serializers.SerializerMethodField(read_only=True)
    fill_rate               = serializers.SerializerMethodField(read_only=True)
    has_shortage            = serializers.SerializerMethodField(read_only=True)
    active_bookings_count   = serializers.SerializerMethodField(read_only=True)
    next_travel_date        = serializers.SerializerMethodField(read_only=True)
    next_travel_date_short  = serializers.SerializerMethodField(read_only=True)
    other_departures_count  = serializers.SerializerMethodField(read_only=True)
    completed_guests_total      = serializers.SerializerMethodField(read_only=True)
    completed_bookings_count    = serializers.SerializerMethodField(read_only=True)
    completed_departures_count  = serializers.SerializerMethodField(read_only=True)
    last_completed_date_short   = serializers.SerializerMethodField(read_only=True)
    last_completed_date_display = serializers.SerializerMethodField(read_only=True)
    completed_customer_names    = serializers.SerializerMethodField(read_only=True)
    completed_customers_more    = serializers.SerializerMethodField(read_only=True)
    sale_price                  = serializers.SerializerMethodField(read_only=True)
    sale_start_date_display     = serializers.SerializerMethodField(read_only=True)
    sale_target_date_display    = serializers.SerializerMethodField(read_only=True)

    def get_sale_start_date_display(self, obj):
        return obj.sale_start_date.strftime('%d/%m/%Y') if obj.sale_start_date else None

    def get_sale_target_date_display(self, obj):
        return obj.sale_target_date.strftime('%d/%m/%Y') if obj.sale_target_date else None

    def get_sale_price(self, obj):
        if (obj.is_priority_sale or (obj.sale_percent or 0) > 0) and (obj.sale_percent or 0) > 0:
            return round(float(obj.price_adult) * (100 - obj.sale_percent) / 100)
        return float(obj.price_adult)

    class Meta:
        model  = Tour
        fields = [
            'id',
            'name',
            'category',
            'category_name',
            'destination',
            'destination_name',
            'guide',
            'guide_name',
            'price_adult',
            'sale_price',
            'thumbnail',
            'rating',
            'review_count',
            'booked_count',
            'target_participants',
            'current_booked_guests',
            'confirmed_booked_guests',
            'remaining_needed',
            'fill_rate',
            'has_shortage',
            'active_bookings_count',
            'next_travel_date',
            'next_travel_date_short',
            'other_departures_count',
            'completed_guests_total',
            'completed_bookings_count',
            'completed_departures_count',
            'last_completed_date_short',
            'last_completed_date_display',
            'completed_customer_names',
            'completed_customers_more',
            'tags',
            'highlights',
            'itinerary',
            'gallery',
            'promo',
            'is_hot',
            'is_featured',
            'is_active',
            'is_priority_sale',
            'sale_percent',
            'sale_start_date',
            'sale_start_date_display',
            'sale_target_date',
            'sale_target_date_display',
            'last_sale_alert_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'rating', 'review_count', 'created_at', 'updated_at']

    def validate_price_adult(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError('Giá vé người lớn phải lớn hơn 0.')
        return value

    def validate_sale_percent(self, value):
        if value is not None and (value < 0 or value > 90):
            raise serializers.ValidationError('Phần trăm giảm giá phải nằm trong khoảng từ 0% đến 90%.')
        return value

    def validate_target_participants(self, value):
        if value is not None and value < 1:
            raise serializers.ValidationError('Chỉ tiêu số khách của tour phải từ 1 trở lên.')
        return value

    def validate_booked_count(self, value):
        val = str(value or '0').strip()
        if val.startswith('-'):
            raise serializers.ValidationError('Số lượt đặt không được là số âm.')
        return val

    def validate(self, attrs):
        sale_pct = attrs.get('sale_percent')
        if sale_pct is not None:
            if sale_pct > 0:
                attrs['is_priority_sale'] = True
                if not attrs.get('promo'):
                    attrs['promo'] = f'Giảm {sale_pct}%'
                eff_start = attrs['sale_start_date'] if 'sale_start_date' in attrs else getattr(self.instance, 'sale_start_date', None)
                eff_end = attrs['sale_target_date'] if 'sale_target_date' in attrs else getattr(self.instance, 'sale_target_date', None)
                if eff_start is None:
                    today = timezone.localdate()
                    eff_start = min(today, eff_end) if eff_end else today
                    attrs['sale_start_date'] = eff_start
                if eff_start and eff_end and eff_start > eff_end:
                    raise serializers.ValidationError({
                        'sale_target_date': 'Ngày kết thúc Sale không được sớm hơn ngày bắt đầu Sale.'
                    })
            elif sale_pct == 0 and 'is_priority_sale' not in attrs:
                attrs['is_priority_sale'] = False
                attrs['sale_start_date'] = None
                attrs['sale_target_date'] = None
                attrs['last_sale_alert_at'] = None
        else:
            eff_start = attrs['sale_start_date'] if 'sale_start_date' in attrs else getattr(self.instance, 'sale_start_date', None)
            eff_end = attrs['sale_target_date'] if 'sale_target_date' in attrs else getattr(self.instance, 'sale_target_date', None)
            if eff_start and eff_end and eff_start > eff_end:
                raise serializers.ValidationError({
                    'sale_target_date': 'Ngày kết thúc Sale không được sớm hơn ngày bắt đầu Sale.'
                })
        return attrs

    def get_guide_name(self, obj):
        if not obj.guide:
            return None
        full = f"{obj.guide.first_name} {obj.guide.last_name}".strip()
        return full if full else obj.guide.username

    def _get_departures_summary(self, obj):
        """
        Tính và cache toàn bộ thống kê đợt sắp tới + lịch sử đã đi
        dùng chung 1 nguồn chuẩn với Dashboard và Modal Tiến độ đoàn.
        """
        if not hasattr(obj, '_cached_departures_summary'):
            from bookings.services import get_upcoming_departures_summary
            if hasattr(obj, '_prefetched_objects_cache') and 'bookings' in obj._prefetched_objects_cache:
                bookings_list = list(obj.bookings.all())
            else:
                bookings_list = None
            obj._cached_departures_summary = get_upcoming_departures_summary(
                obj, bookings_iterable=bookings_list
            )
        return obj._cached_departures_summary

    def _get_primary_departure(self, obj):
        return self._get_departures_summary(obj)['primary']

    def _get_history_summary(self, obj):
        return self._get_departures_summary(obj)['history_summary']

    def get_current_booked_guests(self, obj):
        return self._get_primary_departure(obj)['booked_guests']

    def get_confirmed_booked_guests(self, obj):
        return self._get_primary_departure(obj)['confirmed_guests']

    def get_remaining_needed(self, obj):
        return self._get_primary_departure(obj)['remaining_needed']

    def get_fill_rate(self, obj):
        return self._get_primary_departure(obj)['fill_rate']

    def get_has_shortage(self, obj):
        return self._get_primary_departure(obj)['has_shortage']

    def get_active_bookings_count(self, obj):
        return self._get_primary_departure(obj)['bookings_count']

    def get_next_travel_date(self, obj):
        return self._get_primary_departure(obj)['date']

    def get_next_travel_date_short(self, obj):
        return self._get_primary_departure(obj)['date_short']

    def get_other_departures_count(self, obj):
        return self._get_primary_departure(obj)['other_departures_count']

    def get_completed_guests_total(self, obj):
        return self._get_history_summary(obj)['total_guests']

    def get_completed_bookings_count(self, obj):
        return self._get_history_summary(obj)['bookings_count']

    def get_completed_departures_count(self, obj):
        return self._get_history_summary(obj)['departures_count']

    def get_last_completed_date_short(self, obj):
        return self._get_history_summary(obj)['last_date_short']

    def get_last_completed_date_display(self, obj):
        return self._get_history_summary(obj)['last_date_display']

    def get_completed_customer_names(self, obj):
        return self._get_history_summary(obj)['customer_names']

    def get_completed_customers_more(self, obj):
        return self._get_history_summary(obj)['customers_more']


class SaleAlertSerializer(serializers.ModelSerializer):
    """
    Serializer cho danh sách thông báo trên Chuông Header (Báo Sale, Khách huỷ đơn, Chờ hoàn tiền)
    """
    tour_name          = serializers.CharField(source='tour.name', read_only=True)
    tour_thumbnail     = serializers.CharField(source='tour.thumbnail', read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    sender_name        = serializers.SerializerMethodField(read_only=True)
    sender_avatar      = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SaleAlert
        fields = [
            'id',
            'alert_type',
            'alert_type_display',
            'booking_id',
            'booking_code',
            'tour',
            'tour_name',
            'tour_thumbnail',
            'sender',
            'sender_name',
            'sender_avatar',
            'title',
            'message',
            'target_participants',
            'current_booked',
            'shortage_count',
            'is_read',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_sender_name(self, obj):
        if not obj.sender:
            return 'Hệ thống'
        full = f"{obj.sender.first_name} {obj.sender.last_name}".strip()
        return full if full else obj.sender.username

    def get_sender_avatar(self, obj):
        return getattr(obj.sender, 'avatar', None) if obj.sender else None


class FavoriteSerializer(serializers.ModelSerializer):
    """Serialize Tour yêu thích của người dùng"""
    tour = TourListSerializer(read_only=True)
    tour_id = serializers.PrimaryKeyRelatedField(
        queryset=Tour.objects.filter(is_active=True),
        source='tour',
        write_only=True
    )

    class Meta:
        model = Favorite
        fields = ['id', 'tour', 'tour_id', 'created_at']
        read_only_fields = ['id', 'created_at']

