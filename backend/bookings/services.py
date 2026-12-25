"""
BOOKINGS APP - Services
=======================
Nghiệp vụ dùng chung cho đặt tour:
  1. Sức chứa theo TỪNG NGÀY KHỞI HÀNH (mỗi ngày đi có tối đa `target_participants` khách).
  2. Tự động hoàn thành các đơn đã qua ngày đi (không cần cron/Celery).
"""

import re
import threading
import time
from collections import defaultdict
from datetime import time as dt_time, timedelta

from django.db import connection
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Booking, PaymentTransaction


# ─────────────────────────────────────────────────────────────────────────────
# 1. SỨC CHỨA THEO NGÀY KHỞI HÀNH & TIẾN ĐỘ TỪNG ĐỢT ĐOÀN
# ─────────────────────────────────────────────────────────────────────────────
def get_tour_capacity(tour):
    """Số khách tối đa cho MỖI ngày khởi hành của tour."""
    return tour.target_participants or 20


def get_tour_departure_time(tour):
    """Lấy (giờ, phút) khởi hành đầu tiên trong lịch trình tour (mặc định 08:00)."""
    dep_hour, dep_min = 8, 0
    itinerary = getattr(tour, 'itinerary', None)
    if isinstance(itinerary, list) and len(itinerary) > 0:
        first_item = itinerary[0]
        first_time_str = str(first_item.get('time', '') if isinstance(first_item, dict) else '')
        m = re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b', first_time_str)
        if m:
            dep_hour = int(m.group(1))
            dep_min = int(m.group(2))
    return dep_hour, dep_min


def get_min_bookable_date(tour):
    """
    Ngày khởi hành gần nhất CÒN NHẬN KHÁCH của tour:
    - Nếu hiện tại đã qua giờ khởi hành hôm nay -> tính từ ngày mai trở đi.
    - Ngược lại -> tính từ hôm nay.
    """
    now_local = timezone.localtime()
    today = now_local.date()
    dep_hour, dep_min = get_tour_departure_time(tour)
    if now_local.time() >= dt_time(dep_hour, dep_min):
        return today + timedelta(days=1)
    return today


def get_upcoming_departures_summary(tour, bookings_iterable=None):
    """
    Nguồn dữ liệu duy nhất (Single Source of Truth) cho Tiến độ đoàn & Báo Sale:
    - Gom các đơn đang hoạt động (pending/confirmed) có `travel_date >= min_bookable_date`
      theo TỪNG NGÀY KHỞI HÀNH (đợt đi), sắp xếp từ gần nhất đến xa nhất.
    - Tách riêng các đơn quá khứ / đã hoàn thành sang `history_bookings` để không cộng lẫn.
    - `primary`: thông số của đợt khởi hành sắp tới gần nhất (dùng cho Dashboard & bảng Tour).
    """
    target = get_tour_capacity(tour)
    min_date = get_min_bookable_date(tour)

    if bookings_iterable is None:
        all_bookings = list(
            tour.bookings.select_related('user')
            .exclude(status=Booking.STATUS_CANCELLED)
            .order_by('travel_date', '-created_at')
        )
    else:
        all_bookings = [b for b in bookings_iterable if b.status != Booking.STATUS_CANCELLED]

    upcoming_by_date = defaultdict(list)
    history_bookings = []

    for b in all_bookings:
        if b.status in (Booking.STATUS_PENDING, Booking.STATUS_CONFIRMED) and b.travel_date >= min_date:
            upcoming_by_date[b.travel_date].append(b)
        else:
            history_bookings.append(b)

    departures = []
    for d in sorted(upcoming_by_date.keys()):
        day_bookings = upcoming_by_date[d]
        booked = sum(b.num_adults + b.num_children for b in day_bookings)
        confirmed = sum(b.num_adults + b.num_children for b in day_bookings if b.status == Booking.STATUS_CONFIRMED)
        pending = sum(b.num_adults + b.num_children for b in day_bookings if b.status == Booking.STATUS_PENDING)
        remaining = max(0, target - booked)
        fill_rate = min(100, round((booked / target) * 100)) if target > 0 else 100
        departures.append({
            'date': d.isoformat(),
            'date_display': d.strftime('%d/%m/%Y'),
            'date_short': d.strftime('%d/%m'),
            'target_participants': target,
            'booked_guests': booked,
            'confirmed_guests': confirmed,
            'pending_guests': pending,
            'remaining_needed': remaining,
            'fill_rate': fill_rate,
            'has_shortage': booked < target,
            'bookings_count': len(day_bookings),
            'bookings': day_bookings,
        })

    history_bookings.sort(key=lambda b: (b.travel_date, b.created_at), reverse=True)
    history_guests = sum(b.num_adults + b.num_children for b in history_bookings)
    history_dates = sorted({b.travel_date for b in history_bookings}, reverse=True)
    history_names = []
    for b in history_bookings:
        name = (b.contact_name or '').strip()
        if name and name not in history_names:
            history_names.append(name)
    last_history_date = history_dates[0] if history_dates else None
    history_summary = {
        'total_guests': history_guests,
        'bookings_count': len(history_bookings),
        'departures_count': len(history_dates),
        'last_date': last_history_date.isoformat() if last_history_date else None,
        'last_date_short': last_history_date.strftime('%d/%m') if last_history_date else None,
        'last_date_display': last_history_date.strftime('%d/%m/%Y') if last_history_date else None,
        'customer_names': history_names[:2],
        'customers_more': max(0, len(history_names) - 2),
    }

    if departures:
        first = departures[0]
        primary = {
            'date': first['date'],
            'date_display': first['date_display'],
            'date_short': first['date_short'],
            'target_participants': target,
            'booked_guests': first['booked_guests'],
            'confirmed_guests': first['confirmed_guests'],
            'pending_guests': first['pending_guests'],
            'remaining_needed': first['remaining_needed'],
            'fill_rate': first['fill_rate'],
            'has_shortage': first['has_shortage'],
            'bookings_count': first['bookings_count'],
            'other_departures_count': max(0, len(departures) - 1),
        }
    else:
        primary = {
            'date': None,
            'date_display': None,
            'date_short': None,
            'target_participants': target,
            'booked_guests': 0,
            'confirmed_guests': 0,
            'pending_guests': 0,
            'remaining_needed': target,
            'fill_rate': 0,
            'has_shortage': True,
            'bookings_count': 0,
            'other_departures_count': 0,
        }

    return {
        'primary': primary,
        'departures': departures,
        'history_bookings': history_bookings,
        'history_guests': history_guests,
        'history_summary': history_summary,
    }


def expire_unpaid_bookings():
    """
    Tự động huỷ các đơn giữ chỗ CHƯA THANH TOÁN đã quá hạn `expires_at`
    (15 phút cho thanh toán online VNPay / 24 giờ cho tiền mặt tại văn phòng)
    để giải phóng ngay chỗ trống cho khách khác đặt.
    """
    now = timezone.now()
    expired_ids = list(
        Booking.objects.filter(
            status=Booking.STATUS_PENDING,
            payment_status__in=[Booking.PAYMENT_UNPAID, Booking.PAYMENT_PENDING],
            expires_at__isnull=False,
            expires_at__lt=now,
        ).values_list('id', flat=True)
    )
    if not expired_ids:
        return 0

    Booking.objects.filter(id__in=expired_ids, status=Booking.STATUS_PENDING).update(
        status=Booking.STATUS_CANCELLED,
        updated_at=now,
    )
    PaymentTransaction.objects.filter(
        booking_id__in=expired_ids,
        status=PaymentTransaction.STATUS_INITIATED,
    ).update(
        status=PaymentTransaction.STATUS_EXPIRED,
        updated_at=now,
    )
    return len(expired_ids)


def get_booked_guests(tour, travel_date, skip_expire=False):
    """Tổng số khách (người lớn + trẻ em) của các đơn chưa huỷ, đúng ngày `travel_date`."""
    if not skip_expire:
        expire_unpaid_bookings()
    agg = (
        Booking.objects
        .filter(tour=tour, travel_date=travel_date)
        .exclude(status=Booking.STATUS_CANCELLED)
        .aggregate(
            adults=Coalesce(Sum('num_adults'), 0),
            children=Coalesce(Sum('num_children'), 0),
        )
    )
    return (agg['adults'] or 0) + (agg['children'] or 0)


def get_availability(tour, travel_date):
    """Trả về sức chứa / đã đặt / còn lại của tour trong đúng 1 ngày."""
    capacity = get_tour_capacity(tour)
    booked = get_booked_guests(tour, travel_date)
    return {
        'date': travel_date.isoformat(),
        'capacity': capacity,
        'booked': booked,
        'remaining': max(0, capacity - booked),
    }


def get_full_dates(tour, days=90):
    """Danh sách các ngày (trong `days` ngày tới) đã kín chỗ của tour."""
    today = timezone.localdate()
    capacity = get_tour_capacity(tour)
    rows = (
        Booking.objects
        .filter(tour=tour, travel_date__gte=today, travel_date__lte=today + timedelta(days=days))
        .exclude(status=Booking.STATUS_CANCELLED)
        .values('travel_date')
        .annotate(total=Sum(F('num_adults') + F('num_children')))
        .order_by('travel_date')
    )
    return [r['travel_date'].isoformat() for r in rows if (r['total'] or 0) >= capacity]


# ─────────────────────────────────────────────────────────────────────────────
# 2. TỰ ĐỘNG HOÀN THÀNH ĐƠN SAU KHI QUA NGÀY ĐI
# ─────────────────────────────────────────────────────────────────────────────
_SWEEP_INTERVAL_SECONDS = 300      # Tối đa quét 1 lần / 5 phút (khi quét "lười" theo request)
_sweep_lock = threading.Lock()
_last_sweep = 0.0


def _send_completion_emails(booking_ids):
    """Gửi email cảm ơn + mời đánh giá cho các đơn vừa tự hoàn thành."""
    from .views import send_booking_status_email  # import trễ để tránh vòng lặp import
    for booking in Booking.objects.filter(id__in=booking_ids).select_related('tour'):
        send_booking_status_email(booking, 'completed')


def _send_completion_emails_in_thread(booking_ids):
    """Chạy ở thread nền: gửi email xong thì đóng kết nối DB riêng của thread."""
    try:
        _send_completion_emails(booking_ids)
    finally:
        connection.close()


def auto_complete_past_bookings(force=False, wait_for_emails=False):
    """
    Chuyển các đơn `confirmed` đã QUA NGÀY KHỞI HÀNH (travel_date < hôm nay) sang `completed`.

    - force=False: quét "lười", tối đa 1 lần / 5 phút (gọi an toàn trong mỗi request admin).
    - force=True : quét ngay (dùng cho lệnh `manage.py auto_complete_bookings`).
    - wait_for_emails=True: gửi email ngay trong tiến trình (lệnh CLI); False: gửi ở thread nền.
    Trả về số đơn đã được hoàn thành.
    """
    global _last_sweep

    if not force:
        if (time.monotonic() - _last_sweep) < _SWEEP_INTERVAL_SECONDS:
            return 0
        with _sweep_lock:
            if (time.monotonic() - _last_sweep) < _SWEEP_INTERVAL_SECONDS:
                return 0
            _last_sweep = time.monotonic()

    today = timezone.localdate()

    # 0. Giải phóng các đơn giữ chỗ chưa thanh toán đã hết hạn (expires_at < hiện tại)
    expire_unpaid_bookings()

    # 1. Tự động huỷ các đơn CHƯA THANH TOÁN (pending) đã qua ngày khởi hành (hết hạn giữ chỗ)
    Booking.objects.filter(
        status=Booking.STATUS_PENDING,
        travel_date__lt=today,
    ).update(status=Booking.STATUS_CANCELLED, updated_at=timezone.now())

    # 2. Tự động hoàn thành các đơn ĐÃ XÁC NHẬN (confirmed) đã qua ngày khởi hành
    ids = list(
        Booking.objects
        .filter(status=Booking.STATUS_CONFIRMED, travel_date__lt=today)
        .values_list('id', flat=True)
    )
    if not ids:
        sync_expired_or_filled_sales(force=True)
        return 0

    # Lọc lại theo status để tránh ghi đè nếu đơn vừa bị đổi trạng thái ở request khác
    updated = (
        Booking.objects
        .filter(id__in=ids, status=Booking.STATUS_CONFIRMED)
        .update(status=Booking.STATUS_COMPLETED, updated_at=timezone.now())
    )

    if updated:
        if wait_for_emails:
            _send_completion_emails(ids)
        else:
            threading.Thread(target=_send_completion_emails_in_thread, args=(ids,), daemon=True).start()

    sync_expired_or_filled_sales(force=True)
    return updated


# ─────────────────────────────────────────────────────────────────────────────
# 3. TỰ ĐỘNG ĐÓNG CẢNH BÁO SALE & TẮT FLASH SALE KHI QUÁ HẠN HOẶC ĐỦ KHÁCH
# ─────────────────────────────────────────────────────────────────────────────
_SALE_SYNC_INTERVAL_SECONDS = 60
_sale_sync_lock = threading.Lock()
_last_sale_sync = 0.0


def clear_tour_sale_state(tour):
    """
    Tắt cờ ưu tiên đẩy Sale gấp, đặt sale_percent=0, xoá sale_start_date, sale_target_date & last_sale_alert_at,
    dọn nhãn promo tự sinh và đánh dấu đã đọc các cảnh báo thiếu khách (sale_shortage) chưa đọc.
    """
    from tours.models import SaleAlert

    tour.is_priority_sale = False
    tour.sale_percent = 0
    tour.sale_start_date = None
    tour.sale_target_date = None
    tour.last_sale_alert_at = None
    if tour.promo and ('Ưu đãi chốt đoàn' in tour.promo or 'Giảm' in tour.promo):
        tour.promo = ''
    tour.save(update_fields=[
        'is_priority_sale',
        'sale_percent',
        'sale_start_date',
        'sale_target_date',
        'last_sale_alert_at',
        'promo',
        'updated_at',
    ])
    SaleAlert.objects.filter(
        tour=tour,
        alert_type=SaleAlert.TYPE_SALE_SHORTAGE,
        is_read=False,
    ).update(is_read=True)


def _create_sale_completed_alert(tour, target_date_display, booked, capacity, was_flash_sale, old_percent):
    """Tạo thông báo xanh (sale_completed) trên Chuông Header cho Admin & HDV khi đoàn gom đủ khách."""
    from tours.models import SaleAlert

    recent_cutoff = timezone.now() - timedelta(minutes=2)
    date_suffix = f" (Đợt {target_date_display})" if target_date_display else ""
    title = f"✅ Đủ đoàn: {tour.name}{date_suffix}"
    if SaleAlert.objects.filter(
        tour=tour,
        alert_type=SaleAlert.TYPE_SALE_COMPLETED,
        title=title,
        created_at__gte=recent_cutoff,
    ).exists():
        return None

    sale_note = (
        f"Hệ thống đã tự động tắt Flash Sale -{old_percent}% và khôi phục giá gốc."
        if was_flash_sale
        else "Hệ thống đã tự động gỡ cờ ưu tiên đẩy Sale gấp."
    )
    date_phrase = f" đợt khởi hành {target_date_display}" if target_date_display else ""
    message = (
        f"Tour \"{tour.name}\"{date_phrase} đã gom đủ {booked}/{capacity} khách.\n"
        f"{sale_note}"
    )
    return SaleAlert.objects.create(
        tour=tour,
        sender=None,
        alert_type=SaleAlert.TYPE_SALE_COMPLETED,
        title=title,
        message=message,
        target_participants=capacity,
        current_booked=booked,
        shortage_count=0,
    )


def sync_expired_or_filled_sales(tour_ids=None, force=False):
    """
    Tự động kiểm tra và đóng các cờ ưu tiên Sale / Flash Sale đã hết hạn hoặc đã gom đủ khách:
    1. Đã quá hạn / qua ngày khởi hành (sale_target_date < min_bookable_date):
       -> Tự tắt is_priority_sale, sale_percent=0, sale_target_date=None, dọn promo & đóng alert thiếu khách.
    2. Đợt mục tiêu đã gom đủ khách (booked >= target_participants):
       -> Tự tắt Flash Sale / cờ ưu tiên + tạo thông báo xanh `sale_completed` cho Admin & HDV.
    3. Dữ liệu cảnh báo cũ (legacy) có cảnh báo HDV (last_sale_alert_at != None) nhưng chưa có sale_target_date:
       -> Nếu không còn đợt sắp đi nào (chuyến đã chạy xong) hoặc đợt gần nhất đã đủ khách -> tự tắt.
    """
    global _last_sale_sync
    from tours.models import Tour

    if tour_ids is None and not force:
        now_mono = time.monotonic()
        if (now_mono - _last_sale_sync) < _SALE_SYNC_INTERVAL_SECONDS:
            return 0
        with _sale_sync_lock:
            if (time.monotonic() - _last_sale_sync) < _SALE_SYNC_INTERVAL_SECONDS:
                return 0
            _last_sale_sync = time.monotonic()

    qs = Tour.objects.filter(Q(is_priority_sale=True) | Q(sale_percent__gt=0))
    if tour_ids is not None:
        qs = qs.filter(id__in=tour_ids)

    tours = list(qs)
    if not tours:
        return 0

    expire_unpaid_bookings()

    closed_count = 0
    today_local = timezone.localdate()
    for tour in tours:
        capacity = get_tour_capacity(tour)
        was_flash_sale = (tour.sale_percent or 0) > 0
        old_percent = tour.sale_percent or 0

        if tour.sale_target_date:
            if tour.sale_target_date < today_local:
                clear_tour_sale_state(tour)
                closed_count += 1
                continue

            booked = get_booked_guests(tour, tour.sale_target_date, skip_expire=True)
            if booked >= capacity:
                target_date_display = tour.sale_target_date.strftime('%d/%m/%Y')
                clear_tour_sale_state(tour)
                _create_sale_completed_alert(
                    tour=tour,
                    target_date_display=target_date_display,
                    booked=booked,
                    capacity=capacity,
                    was_flash_sale=was_flash_sale,
                    old_percent=old_percent,
                )
                closed_count += 1
                continue

        elif tour.last_sale_alert_at is not None:
            summary = get_upcoming_departures_summary(tour)
            departures = summary['departures']
            if not departures:
                clear_tour_sale_state(tour)
                closed_count += 1
                continue

            first_dep = departures[0]
            if first_dep['booked_guests'] >= capacity:
                clear_tour_sale_state(tour)
                _create_sale_completed_alert(
                    tour=tour,
                    target_date_display=first_dep['date_display'],
                    booked=first_dep['booked_guests'],
                    capacity=capacity,
                    was_flash_sale=was_flash_sale,
                    old_percent=old_percent,
                )
                closed_count += 1
                continue

    return closed_count
