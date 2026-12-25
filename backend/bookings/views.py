"""
BOOKINGS APP - Views
=====================
Xử lý các HTTP request liên quan đến đặt tour.

Endpoints (Customer):
  POST   /api/bookings/bookings/                → tạo booking mới
  GET    /api/bookings/bookings/                → lấy danh sách booking của user
  GET    /api/bookings/bookings/{id}/           → xem chi tiết booking
  POST   /api/bookings/bookings/{id}/cancel/    → huỷ booking
  POST   /api/bookings/bookings/{id}/pay/       → giả lập thanh toán

Endpoints (Admin/Staff):
  GET    /api/bookings/admin/bookings/                    → xem tất cả đơn
  GET    /api/bookings/admin/bookings/{id}/               → xem chi tiết đơn
  POST   /api/bookings/admin/bookings/{id}/confirm/       → xác nhận đơn
  POST   /api/bookings/admin/bookings/{id}/complete/      → hoàn thành đơn
  POST   /api/bookings/admin/bookings/{id}/cancel/        → huỷ đơn
  GET    /api/bookings/stats/                             → thống kê dashboard
"""

from datetime import datetime
from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.db.models.functions import TruncMonth
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from accounts.permissions import IsStaffOrSuperUser
from tourism_backend.throttling import (
    BookingCreateRateThrottle,
    BookingLookupRateThrottle,
    BookingPayRateThrottle,
    ConsultationRateThrottle,
)
from .models import Booking, ConsultationRequest, PaymentTransaction
from .services import (
    auto_complete_past_bookings,
    expire_unpaid_bookings,
    get_upcoming_departures_summary,
    sync_expired_or_filled_sales,
)
from .vnpay import (
    build_vnpay_payment_url,
    generate_txn_ref,
    get_client_ip,
    get_vnpay_message,
    is_vnpay_configured,
    verify_vnpay_signature,
)
from .serializers import (
    BookingCreateSerializer,
    BookingListSerializer,
    AdminBookingSerializer,
    ConsultationCreateSerializer,
    ConsultationCustomerSerializer,
    AdminConsultationSerializer,
    AdminConsultationUpdateSerializer,
)



def send_booking_status_email(booking, action_type, refund_note='', payment_note=''):
    """Gửi email thông báo cho khách hàng khi đơn đặt tour đổi trạng thái (Xác nhận / Hoàn thành / Huỷ / Hoàn tiền)."""
    if not booking.contact_email:
        return
    try:
        from django.conf import settings
        from django.core.mail import EmailMultiAlternatives

        price_fmt = f"{int(booking.total_price):,} ₫".replace(',', '.')
        code_str = booking.booking_code or f"#{booking.id}"
        travel_str = booking.travel_date.strftime('%d/%m/%Y') if hasattr(booking.travel_date, 'strftime') else str(booking.travel_date)

        if action_type == 'confirmed':
            subject = f"[Tourism] Đơn đặt tour {code_str} đã được XÁC NHẬN"
            badge_color = "#10b981"
            status_title = "✅ ĐƠN ĐẶT TOUR ĐÃ ĐƯỢC XÁC NHẬN"
            intro = f"Đơn đặt tour <strong>{booking.tour.name}</strong> (khởi hành ngày <strong>{travel_str}</strong>) của bạn đã được xác nhận thanh toán thành công."
            if payment_note:
                intro += f"<br/><br/>💳 <strong>Thông tin giao dịch:</strong> {payment_note}"
        elif action_type == 'completed':
            subject = f"[Tourism] Cảm ơn bạn đã hoàn thành chuyến đi {booking.tour.name}"
            badge_color = "#4f46e5"
            status_title = "🎉 CHUYẾN ĐI ĐÃ HOÀN THÀNH"
            intro = f"Cảm ơn bạn đã đồng hành cùng Tourism trong chuyến đi <strong>{booking.tour.name}</strong>. Bạn đã có thể truy cập trang tour để viết đánh giá 5 sao chia sẻ trải nghiệm nhé!"
        elif action_type == 'refunded':
            subject = f"[Tourism] Đã HOÀN TIỀN cho đơn đặt tour {code_str}"
            badge_color = "#0284c7"
            status_title = "💸 ĐÃ HOÀN TIỀN THÀNH CÔNG"
            intro = f"Khoản hoàn tiền <strong>{price_fmt}</strong> cho đơn đặt tour <strong>{booking.tour.name}</strong> (mã <strong>{code_str}</strong>) đã được Quản trị viên xử lý hoàn tất."
            if refund_note:
                intro += f"<br/><br/>📝 {refund_note}"
        else:
            subject = f"[Tourism] Thông báo HUỶ đơn đặt tour {code_str}"
            badge_color = "#ef4444"
            status_title = "❌ ĐƠN ĐẶT TOUR ĐÃ ĐƯỢC HUỶ"
            intro = f"Đơn đặt tour <strong>{booking.tour.name}</strong> (mã <strong>{code_str}</strong>, ngày đi <strong>{travel_str}</strong>) đã được huỷ trên hệ thống."
            if getattr(booking, 'cancel_reason', ''):
                intro += f"<br/><br/>📝 <strong>Lý do huỷ:</strong> {booking.cancel_reason}"
            if refund_note:
                intro += f"<br/><br/>💰 <strong>Thông tin hoàn tiền:</strong> {refund_note}"

        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 580px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px; background: #ffffff;">
          <div style="text-align: center; padding-bottom: 14px; border-bottom: 2px solid #f1f5f9;">
            <h2 style="color: #4f46e5; margin: 0;">🌍 Tourism Vietnam</h2>
          </div>
          <div style="padding: 20px 0;">
            <div style="display: inline-block; background: {badge_color}; color: #fff; padding: 5px 12px; border-radius: 6px; font-size: 12px; font-weight: 700; margin-bottom: 14px;">
              {status_title}
            </div>
            <p style="color: #1e293b; font-size: 15px;">Xin chào <strong>{booking.contact_name}</strong>,</p>
            <p style="color: #475569; font-size: 14px; line-height: 1.6;">{intro}</p>
            <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; margin-top: 16px; font-size: 13px; color: #334155; line-height: 1.8;">
              <div>• Mã đơn: <strong>#{booking.id} ({code_str})</strong></div>
              <div>• Tuyến tour: <strong>{booking.tour.name}</strong></div>
              <div>• Ngày khởi hành: <strong>{travel_str}</strong></div>
              <div>• Tổng tiền: <strong style="color: #dc2626;">{price_fmt}</strong></div>
            </div>
          </div>
          <div style="text-align: center; padding-top: 14px; border-top: 1px solid #f1f5f9; color: #94a3b8; font-size: 12px;">
            © 2026 Tourism Project. Hotline hỗ trợ 24/7: 1900 6868
          </div>
        </div>
        """
        plain_body = f"Xin chào {booking.contact_name},\n{status_title}\nMã đơn: {code_str}\nTour: {booking.tour.name}\nNgày khởi hành: {travel_str}\nTổng tiền: {price_fmt}\n{refund_note}"
        from_addr = f"Tourism System <{settings.EMAIL_HOST_USER}>" if getattr(settings, 'EMAIL_HOST_USER', None) else getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@tourism.vn')
        msg = EmailMultiAlternatives(subject, plain_body, from_addr, [booking.contact_email])
        msg.attach_alternative(html_content, "text/html")
        msg.send(fail_silently=True)
    except Exception:
        pass


def notify_staff_booking_cancelled(booking, was_paid):
    """
    Khi khách hàng tự huỷ đơn:
    1. Tạo thông báo trên Chuông Header (`SaleAlert`) cho Admin và HDV phụ trách tour đó.
    2. Gửi email báo động tới HDV phụ trách tour (nếu HDV có email).
    """
    from tours.models import SaleAlert
    from .services import get_availability

    code_str = booking.booking_code or f"#{booking.id}"
    travel_str = booking.travel_date.strftime('%d/%m/%Y') if hasattr(booking.travel_date, 'strftime') else str(booking.travel_date)
    guests_cancelled = booking.num_adults + booking.num_children
    price_fmt = f"{int(booking.total_price):,} ₫".replace(',', '.')

    avail = get_availability(booking.tour, booking.travel_date)
    target = avail['capacity']
    current_booked = avail['booked']
    shortage = avail['remaining']

    reason_line = f"Lý do huỷ: {booking.cancel_reason}\n" if getattr(booking, 'cancel_reason', '') else ""

    # Xác định mô tả thanh toán rõ ràng (VNPay / Tiền mặt đã thu / Chưa thanh toán)
    if was_paid:
        paid_txn = booking.transactions.filter(
            status__in=[PaymentTransaction.STATUS_PAID, PaymentTransaction.STATUS_REFUNDED]
        ).first()
        if booking.payment_method == Booking.METHOD_VNPAY:
            bank_part = f" ({paid_txn.bank_code})" if (paid_txn and paid_txn.bank_code) else ""
            txn_part = f" · Mã GD: {paid_txn.provider_txn_no}" if (paid_txn and paid_txn.provider_txn_no) else ""
            pay_label = f"VNPay{bank_part}{txn_part}"
        elif booking.payment_method == Booking.METHOD_CASH:
            pay_label = "Tiền mặt tại văn phòng"
        else:
            pay_label = booking.get_payment_method_display() if booking.payment_method else "Đã thanh toán"

        alert_type = SaleAlert.TYPE_REFUND_REQUIRED
        title = f"💸 Cần hoàn tiền: Khách huỷ đơn {code_str} ({price_fmt})"
        message = (
            f"Khách {booking.contact_name} ({booking.contact_phone}) vừa huỷ đơn {code_str} "
            f"({guests_cancelled} khách, đợt khởi hành {travel_str}).\n"
            f"{reason_line}"
            f"Đơn ĐÃ THANH TOÁN qua {pay_label} — cần Admin kiểm tra và hoàn tiền 100% ({price_fmt}).\n"
            f"Tiến độ đợt {travel_str} hiện còn {current_booked}/{target} khách (trống {shortage} chỗ)."
        )
    else:
        alert_type = SaleAlert.TYPE_BOOKING_CANCELLED
        method_note = (
            "đăng ký trả tiền mặt tại văn phòng nhưng CHƯA đóng tiền"
            if booking.payment_method == Booking.METHOD_CASH
            else "CHƯA thanh toán"
        )
        title = f"❌ Khách huỷ đơn {code_str} (Chưa thanh toán)"
        message = (
            f"Khách {booking.contact_name} ({booking.contact_phone}) vừa huỷ đơn {code_str} "
            f"({guests_cancelled} khách, đợt khởi hành {travel_str}).\n"
            f"{reason_line}"
            f"Đơn ở trạng thái {method_note} — không cần hoàn tiền, hệ thống đã tự nhả lại {guests_cancelled} chỗ trống.\n"
            f"Tiến độ đợt {travel_str} hiện còn {current_booked}/{target} khách (trống {shortage} chỗ)."
        )

    try:
        SaleAlert.objects.create(
            tour=booking.tour,
            sender=booking.user,
            alert_type=alert_type,
            booking_id=booking.id,
            booking_code=code_str,
            title=title,
            message=message,
            target_participants=target,
            current_booked=current_booked,
            shortage_count=shortage,
        )
    except Exception:
        pass

    # Gửi email thông báo cho HDV phụ trách tour (nếu có email)
    guide = booking.assigned_guide or (booking.tour.guide if booking.tour else None)
    if guide and getattr(guide, 'email', None):
        try:
            from django.conf import settings
            from django.core.mail import EmailMultiAlternatives

            guide_name = f"{guide.first_name} {guide.last_name}".strip() or guide.username
            subject = f"[Tourism HDV] {title}"
            badge_bg = "#7c3aed" if was_paid else "#d97706"
            badge_text = "💸 CẦN XỬ LÝ HOÀN TIỀN" if was_paid else "❌ KHÁCH HUỶ ĐƠN (CHƯA TT)"
            html_content = f"""
            <div style="font-family: Arial, sans-serif; max-width: 580px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px; background: #ffffff;">
              <div style="display: inline-block; background: {badge_bg}; color: #fff; padding: 5px 12px; border-radius: 6px; font-size: 12px; font-weight: 700; margin-bottom: 12px;">
                {badge_text}
              </div>
              <p style="color: #1e293b; font-size: 15px;">Chào HDV <strong>{guide_name}</strong>,</p>
              <p style="color: #475569; font-size: 14px; line-height: 1.6; white-space: pre-line;">{message}</p>
              <p style="color: #64748b; font-size: 12.5px; margin-top: 16px;">
                Vui lòng kiểm tra mục <strong>Quản lý đơn đặt tour</strong> hoặc <strong>Tiến độ đoàn</strong> trên trang quản trị.
              </p>
            </div>
            """
            from_addr = f"Tourism System <{settings.EMAIL_HOST_USER}>" if getattr(settings, 'EMAIL_HOST_USER', None) else getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@tourism.vn')
            msg = EmailMultiAlternatives(subject, message, from_addr, [guide.email])
            msg.attach_alternative(html_content, "text/html")
            msg.send(fail_silently=True)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Customer ViewSet – mỗi user chỉ thấy booking của chính mình
# ─────────────────────────────────────────────────────────────────────────────
def guest_booking_code_matches(request, booking):
    code = str(request.data.get('booking_code') or '').strip().upper()
    return bool(code and booking.booking_code and code == booking.booking_code.upper())


class BookingViewSet(viewsets.ModelViewSet):
    """
    ViewSet quản lý toàn bộ CRUD booking.
    - Khách vãng lai (chưa đăng nhập) có thể tạo đơn mới (create) và thanh toán ngay lúc đặt (pay).
      Hệ thống tự động tạo tài khoản và gửi thông tin đăng nhập qua Email cho khách vãng lai.
    - Xem danh sách đơn (list), xem chi tiết (retrieve) và huỷ đơn (cancel) bắt buộc phải đăng nhập (IsAuthenticated),
      mỗi tài khoản chỉ truy cập được đơn của chính mình.
    """

    http_method_names = ['get', 'post', 'head', 'options']
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.action in ('create', 'pay'):
            return [permissions.AllowAny()]
        return super().get_permissions()

    def get_throttles(self):
        # Chỉ giới hạn các thao tác công khai: tạo đơn, chọn thanh toán, tra cứu đơn
        throttle_by_action = {
            'create': BookingCreateRateThrottle,
            'pay': BookingPayRateThrottle,
            'lookup': BookingLookupRateThrottle,
        }
        throttle_class = throttle_by_action.get(self.action)
        return [throttle_class()] if throttle_class else super().get_throttles()

    def get_queryset(self):
        """Mỗi user chỉ thấy và thao tác trên booking của chính họ."""
        expire_unpaid_bookings()
        if self.request.user and self.request.user.is_authenticated:
            auto_complete_past_bookings()  # Tự hoàn thành đơn đã qua ngày đi (quét tối đa 5 phút/lần)
            return Booking.objects.filter(user=self.request.user).select_related('tour').prefetch_related('transactions')
        if self.action == 'pay':
            return Booking.objects.filter(status=Booking.STATUS_PENDING).select_related('tour').prefetch_related('transactions')
        return Booking.objects.none()

    def get_serializer_class(self):
        """Dùng serializer khác nhau cho create vs list/retrieve."""
        if self.action == 'create':
            return BookingCreateSerializer
        return BookingListSerializer

    def create(self, request, *args, **kwargs):
        """POST /api/bookings/bookings/ – Tạo booking mới (cho cả Khách hàng và Khách vãng lai)."""
        serializer = BookingCreateSerializer(
            data=request.data,
            context={'request': request},
        )
        if serializer.is_valid():
            booking = serializer.save()
            # Trả về dữ liệu đầy đủ (dùng ListSerializer để có tour info)
            out = BookingListSerializer(booking, context={'request': request})
            return Response(out.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], url_path='lookup', permission_classes=[permissions.AllowAny])
    def lookup(self, request):
        """
        GET /api/bookings/bookings/lookup/?phone=...&code=...
        Tra cứu đơn bằng số điện thoại liên hệ và mã đơn.
        """
        phone = str(request.query_params.get('phone', '')).strip()
        code = str(request.query_params.get('code', '')).strip()

        if not phone or not code:
            return Response(
                {'error': 'Vui lòng cung cấp số điện thoại và mã tra cứu đơn.'},
                status=400
            )

        qs = Booking.objects.filter(contact_phone=phone, booking_code__iexact=code).select_related('tour')
        serializer = BookingListSerializer(qs, many=True, context={'request': request})
        return Response({
            'count': qs.count(),
            'results': serializer.data,
        })

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        """
        POST /api/bookings/bookings/{id}/cancel/ – Huỷ booking (chủ đơn đã đăng nhập).
        Body (tuỳ chọn): { "reason": "Đặt nhầm ngày khởi hành..." }

        Chính sách huỷ 3 tầng chuẩn thực tế:
        1. Đơn CHƯA thanh toán: Tự do huỷ bất cứ lúc nào trước giờ khởi hành để nhả chỗ ngay.
        2. Đơn ĐÃ thanh toán — Luật chính: Miễn phí huỷ & hoàn tiền 100% trước giờ khởi hành >= 24 giờ.
        3. Đơn ĐÃ thanh toán — Ngoại lệ ân hạn đặt nhầm (30 phút):
           Dù còn dưới 24h trước giờ đi, nếu vừa đặt trong vòng 30 phút (và vẫn còn >= 2 giờ trước giờ xuất phát)
           thì vẫn cho huỷ miễn phí & hoàn tiền 100% để khách sửa sai khi đặt nhầm ngày/nhầm số người.
        """
        import re
        from datetime import time as dt_time

        booking = self.get_object()

        if booking.status == Booking.STATUS_CANCELLED:
            return Response({'detail': 'Đơn đặt tour này đã được huỷ trước đó.'}, status=400)

        if booking.status == Booking.STATUS_COMPLETED:
            return Response({'detail': 'Không thể huỷ chuyến đi đã hoàn thành.'}, status=400)

        was_paid = (booking.payment_status == Booking.PAYMENT_PAID)
        used_grace_period = False
        now_local = timezone.localtime()

        # Kiểm tra thời điểm khởi hành và chính sách 3 tầng
        if booking.travel_date:
            dep_hour, dep_min = 8, 0
            tour = booking.tour
            if tour and isinstance(getattr(tour, 'itinerary', None), list) and len(tour.itinerary) > 0:
                first_time_str = str(tour.itinerary[0].get('time', '') if isinstance(tour.itinerary[0], dict) else '')
                match_time = re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b', first_time_str)
                if match_time:
                    dep_hour = int(match_time.group(1))
                    dep_min = int(match_time.group(2))

            dep_naive = datetime.combine(booking.travel_date, dt_time(dep_hour, dep_min))
            dep_aware = timezone.make_aware(dep_naive, timezone.get_current_timezone())

            if dep_aware < now_local:
                return Response(
                    {'detail': 'Không thể huỷ đơn đặt tour có thời gian khởi hành đã qua.'},
                    status=400
                )

            # Luật chặn dưới 24h CHỈ áp dụng cho đơn ĐÃ THANH TOÁN (có ngoại lệ ân hạn 30 phút sau khi đặt)
            if was_paid and (dep_aware - now_local) < timedelta(hours=24):
                booked_ref_time = timezone.localtime(booking.paid_at or booking.created_at)
                within_grace = (now_local - booked_ref_time) <= timedelta(minutes=30)
                before_cutoff = (dep_aware - now_local) >= timedelta(hours=2)

                if within_grace and before_cutoff:
                    used_grace_period = True
                else:
                    return Response(
                        {
                            'detail': (
                                f'Đơn đã thanh toán chỉ có thể huỷ trực tuyến trước giờ khởi hành ({dep_hour:02d}:{dep_min:02d} ngày {booking.travel_date.strftime("%d/%m/%Y")}) '
                                f'ít nhất 24 giờ (hoặc trong vòng 30 phút ân hạn ngay sau khi đặt, trước giờ xuất phát tối thiểu 2 giờ). '
                                f'Vui lòng liên hệ Hotline 1900 6868 để được hỗ trợ trực tiếp.'
                            )
                        },
                        status=400
                    )

        reason = str(request.data.get('reason') or '').strip()[:300]
        refund_note = ''
        update_fields = ['status', 'expires_at', 'cancel_reason', 'cancelled_at', 'updated_at']

        if was_paid:
            price_fmt = f"{int(booking.total_price):,} ₫".replace(',', '.')
            policy_label = (
                "huỷ trong thời gian ân hạn 30 phút sau khi đặt"
                if used_grace_period
                else "huỷ đơn trước hạn 24 giờ"
            )
            refund_note = f"Hoàn tiền 100% ({price_fmt}) do {policy_label}. Quản trị viên sẽ liên hệ hoàn tiền trong 1–3 ngày làm việc."
            booking.payment_status = Booking.PAYMENT_REFUND_PENDING
            update_fields.append('payment_status')
        elif booking.payment_status == Booking.PAYMENT_PENDING:
            # Nếu khách chọn trả tiền mặt (hoặc đang khởi tạo VNPay) nhưng CHƯA đóng tiền -> trả về unpaid
            booking.payment_status = Booking.PAYMENT_UNPAID
            update_fields.append('payment_status')

        now = timezone.now()
        booking.status = Booking.STATUS_CANCELLED
        booking.expires_at = None
        booking.cancel_reason = reason
        booking.cancelled_at = now
        booking.save(update_fields=update_fields)

        # Đóng mọi giao dịch đang chờ (chưa thu tiền) sang trạng thái Khách huỷ
        booking.transactions.filter(status=PaymentTransaction.STATUS_INITIATED).update(
            status=PaymentTransaction.STATUS_CANCELLED,
            updated_at=now,
        )

        send_booking_status_email(booking, 'cancelled', refund_note=refund_note)
        notify_staff_booking_cancelled(booking, was_paid)

        out = BookingListSerializer(booking, context={'request': request})
        return Response(out.data)

    @action(detail=True, methods=['post'], url_path='pay')
    def pay(self, request, pk=None):
        """
        POST /api/bookings/bookings/{id}/pay/
        Chỉ dùng cho hình thức Thanh toán tiền mặt tại văn phòng (`method='cash'`):
        - KHÔNG tự chuyển sang CONFIRMED (chỉ Admin/Thu ngân xác nhận sau khi thu tiền thật).
        - Gia hạn giữ chỗ 24 giờ và ghi nhận giao dịch chờ thu tiền mặt.
        Thanh toán trực tuyến phải đi qua cổng VNPay (/api/bookings/payments/vnpay/create/).
        """
        from django.conf import settings

        booking = self.get_object()

        if not request.user.is_authenticated and not guest_booking_code_matches(request, booking):
            return Response({'detail': 'Cần mã tra cứu của đơn để thanh toán.'}, status=403)

        if booking.status != Booking.STATUS_PENDING:
            return Response(
                {'detail': 'Chỉ có thể chọn phương thức thanh toán cho đơn đang chờ xử lý.'},
                status=400,
            )

        if booking.payment_status == Booking.PAYMENT_PAID:
            return Response({'detail': 'Đơn đặt tour này đã được thanh toán.'}, status=400)

        method = str(request.data.get('method', 'cash')).strip().lower()
        if method != Booking.METHOD_CASH:
            return Response(
                {'detail': 'Thanh toán trực tuyến cần thực hiện qua cổng VNPay để xác thực giao dịch tự động.'},
                status=400,
            )

        cash_hours = getattr(settings, 'CASH_HOLD_HOURS', 24)
        now = timezone.now()
        booking.payment_method = Booking.METHOD_CASH
        booking.payment_status = Booking.PAYMENT_PENDING
        booking.expires_at = now + timedelta(hours=cash_hours)
        booking.save(update_fields=['payment_method', 'payment_status', 'expires_at', 'updated_at'])

        # Ghi nhận bản ghi giao dịch chờ thu tiền mặt (nếu chưa có bản ghi initiated)
        if not booking.transactions.filter(provider=PaymentTransaction.PROVIDER_CASH, status=PaymentTransaction.STATUS_INITIATED).exists():
            PaymentTransaction.objects.create(
                booking=booking,
                provider=PaymentTransaction.PROVIDER_CASH,
                txn_ref=generate_txn_ref(booking),
                amount=booking.total_price,
                status=PaymentTransaction.STATUS_INITIATED,
                order_info=f"Dang ky thanh toan tien mat tai van phong cho don {booking.booking_code or booking.id}",
            )

        out = BookingListSerializer(booking, context={'request': request})
        return Response({
            'booking': out.data,
            'message': f'Đã đăng ký thanh toán tiền mặt tại văn phòng! Đơn của bạn được giữ chỗ trong {cash_hours} giờ.',
        })


# ─────────────────────────────────────────────────────────────────────────────
# Phân trang đơn đặt tour cho Admin/HDV
# ─────────────────────────────────────────────────────────────────────────────
class AdminBookingPagination(PageNumberPagination):
    """Pagination cho Admin / HDV quản lý đơn đặt tour."""
    page_size             = 15
    page_size_query_param = 'page_size'
    max_page_size         = 100


# ─────────────────────────────────────────────────────────────────────────────
# Admin ViewSet – xem và quản lý TẤT CẢ đơn
# ─────────────────────────────────────────────────────────────────────────────
class AdminBookingViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet dành cho Admin/Staff quản lý toàn bộ đơn đặt tour.
    - Admin (is_superuser): xem và xử lý toàn bộ đơn + chuyển HDV phụ trách.
    - HDV (is_staff): chỉ xem và xử lý đơn được gán cho mình (assigned_guide=me)
                      hoặc tour mình phụ trách mà chưa được gán cụ thể (fallback).
    """
    permission_classes = [IsStaffOrSuperUser]
    serializer_class   = AdminBookingSerializer
    pagination_class   = AdminBookingPagination

    def get_queryset(self):
        """
        Lấy danh sách booking:
        - Admin: xem tất cả, có thể lọc thêm theo HDV.
        - HDV: chỉ thấy đơn được gán mình (assigned_guide=me)
               HOẶC đơn chưa có assigned_guide nhưng tour do mình dẫn.
        """
        expire_unpaid_bookings()
        auto_complete_past_bookings()  # Tự hoàn thành đơn đã qua ngày đi (quét tối đa 5 phút/lần)
        qs = Booking.objects.select_related(
            'user', 'tour', 'tour__guide', 'assigned_guide'
        ).prefetch_related('transactions').order_by('-created_at')

        user = self.request.user
        if not user.is_superuser:
            # HDV: lấy đơn được gán trực tiếp hoặc fallback theo tour.guide
            qs = qs.filter(
                Q(assigned_guide=user)
                | Q(assigned_guide__isnull=True, tour__guide=user)
            )
        else:
            # Admin: có thể lọc thêm theo HDV cụ thể
            guide_filter = self.request.query_params.get('guide', '')
            if guide_filter:
                qs = qs.filter(assigned_guide_id=guide_filter)

        # Lọc theo trạng thái
        status_filter = self.request.query_params.get('status', '')
        if status_filter:
            qs = qs.filter(status=status_filter)

        # Lọc theo trạng thái thanh toán (vd: refund_pending, paid, unpaid)
        payment_status_filter = self.request.query_params.get('payment_status', '')
        if payment_status_filter:
            qs = qs.filter(payment_status=payment_status_filter)

        # Tìm kiếm theo tên khách, SĐT, tên tour, mã đơn
        search = self.request.query_params.get('search', '')
        if search:
            qs = qs.filter(
                Q(contact_name__icontains=search)
                | Q(contact_phone__icontains=search)
                | Q(contact_email__icontains=search)
                | Q(booking_code__icontains=search)
                | Q(tour__name__icontains=search)
                | Q(user__username__icontains=search)
            )

        return qs

    @action(detail=False, methods=['get'], url_path='status-counts')
    def status_counts(self, request):
        """
        GET /api/bookings/admin/bookings/status-counts/
        Trả về tổng số đơn theo từng trạng thái (toàn bộ, không phân trang),
        tôn trọng quyền Admin / HDV và bộ lọc tìm kiếm / HDV.
        """
        user = request.user
        auto_complete_past_bookings()
        qs = Booking.objects.all()

        if not user.is_superuser:
            qs = qs.filter(
                Q(assigned_guide=user)
                | Q(assigned_guide__isnull=True, tour__guide=user)
            )
        else:
            guide_filter = request.query_params.get('guide', '')
            if guide_filter:
                qs = qs.filter(assigned_guide_id=guide_filter)

        search = request.query_params.get('search', '')
        if search:
            qs = qs.filter(
                Q(contact_name__icontains=search)
                | Q(contact_phone__icontains=search)
                | Q(contact_email__icontains=search)
                | Q(booking_code__icontains=search)
                | Q(tour__name__icontains=search)
                | Q(user__username__icontains=search)
            )

        counts = qs.values('status').annotate(count=Count('id'))
        res = {item['status']: item['count'] for item in counts}
        res['all'] = qs.count()
        res['refund_pending'] = qs.filter(payment_status=Booking.PAYMENT_REFUND_PENDING).count()
        return Response(res)

    @action(detail=True, methods=['post'], url_path='confirm')
    def confirm(self, request, pk=None):
        """POST /api/bookings/admin/bookings/{id}/confirm/ – Admin xác nhận thu tiền & duyệt đơn (pending -> confirmed)."""
        booking = self.get_object()

        if booking.status != Booking.STATUS_PENDING:
            return Response(
                {'detail': 'Chỉ có thể xác nhận đơn đang ở trạng thái Chờ xác nhận.'},
                status=400
            )

        now = timezone.now()
        booking.status = Booking.STATUS_CONFIRMED
        booking.payment_status = Booking.PAYMENT_PAID
        if not booking.payment_method:
            booking.payment_method = Booking.METHOD_CASH
        booking.paid_at = booking.paid_at or now
        booking.expires_at = None
        booking.save(update_fields=['status', 'payment_status', 'payment_method', 'paid_at', 'expires_at', 'updated_at'])

        # Cập nhật hoặc ghi nhận giao dịch tiền mặt đã thu
        cash_txn = booking.transactions.filter(
            provider=PaymentTransaction.PROVIDER_CASH,
            status=PaymentTransaction.STATUS_INITIATED,
        ).first()
        if cash_txn:
            cash_txn.status = PaymentTransaction.STATUS_PAID
            cash_txn.paid_at = now
            cash_txn.response_code = '00'
            cash_txn.save(update_fields=['status', 'paid_at', 'response_code', 'updated_at'])
        elif not booking.transactions.filter(status=PaymentTransaction.STATUS_PAID).exists():
            PaymentTransaction.objects.create(
                booking=booking,
                provider=PaymentTransaction.PROVIDER_CASH,
                txn_ref=generate_txn_ref(booking),
                amount=booking.total_price,
                status=PaymentTransaction.STATUS_PAID,
                response_code='00',
                paid_at=now,
                order_info=f"Admin xac nhan thu tien mat don {booking.booking_code or booking.id}",
            )

        try:
            sync_expired_or_filled_sales(tour_ids=[booking.tour_id], force=True)
        except Exception:
            pass

        send_booking_status_email(
            booking,
            'confirmed',
            payment_note=f"Thanh toán bằng {booking.get_payment_method_display()} (đã xác nhận bởi Quản trị viên).",
        )
        return Response(AdminBookingSerializer(booking).data)

    @action(detail=True, methods=['post'], url_path='complete')
    def complete(self, request, pk=None):
        """POST /api/bookings/admin/bookings/{id}/complete/ – Hoàn thành đơn."""
        booking = self.get_object()

        if booking.status != Booking.STATUS_CONFIRMED:
            return Response({'detail': 'Chỉ có thể hoàn thành đơn đã xác nhận.'}, status=400)

        if booking.travel_date and booking.travel_date > timezone.localdate():
            return Response({'detail': 'Chưa đến ngày khởi hành của chuyến đi, chưa thể đánh dấu hoàn thành.'}, status=400)

        booking.status = Booking.STATUS_COMPLETED
        booking.save(update_fields=['status', 'updated_at'])
        send_booking_status_email(booking, 'completed')
        return Response(AdminBookingSerializer(booking).data)

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        """POST /api/bookings/admin/bookings/{id}/cancel/ – Huỷ đơn bởi Admin/HDV (kèm lý do huỷ & đồng bộ giao dịch)."""
        booking = self.get_object()

        if booking.status in [Booking.STATUS_CANCELLED, Booking.STATUS_COMPLETED]:
            return Response({'detail': 'Không thể huỷ đơn đã hoàn thành hoặc đã huỷ.'}, status=400)

        was_paid = (booking.payment_status == Booking.PAYMENT_PAID)
        reason = str(request.data.get('reason') or '').strip()[:300]
        if not reason:
            actor_label = 'Quản trị viên' if request.user.is_superuser else 'Hướng dẫn viên'
            reason = f'Huỷ bởi {actor_label}'

        refund_note = ''
        update_fields = ['status', 'expires_at', 'cancel_reason', 'cancelled_at', 'updated_at']
        if was_paid:
            price_fmt = f"{int(booking.total_price):,} ₫".replace(',', '.')
            refund_note = f"Hoàn tiền 100% ({price_fmt}) theo xác nhận từ Quản trị viên."
            booking.payment_status = Booking.PAYMENT_REFUND_PENDING
            update_fields.append('payment_status')
        elif booking.payment_status == Booking.PAYMENT_PENDING:
            booking.payment_status = Booking.PAYMENT_UNPAID
            update_fields.append('payment_status')

        now = timezone.now()
        booking.status = Booking.STATUS_CANCELLED
        booking.expires_at = None
        booking.cancel_reason = reason
        booking.cancelled_at = now
        booking.save(update_fields=update_fields)

        booking.transactions.filter(status=PaymentTransaction.STATUS_INITIATED).update(
            status=PaymentTransaction.STATUS_CANCELLED,
            updated_at=now,
        )

        send_booking_status_email(booking, 'cancelled', refund_note=refund_note)
        return Response(AdminBookingSerializer(booking).data)

    @action(detail=True, methods=['post'], url_path='mark-refunded')
    def mark_refunded(self, request, pk=None):
        """POST /api/bookings/admin/bookings/{id}/mark-refunded/ – Admin xác nhận đã hoàn tiền cho khách."""
        if not request.user.is_superuser:
            return Response({'detail': 'Chỉ Quản trị viên mới có quyền xác nhận hoàn tiền.'}, status=403)

        booking = self.get_object()
        if booking.payment_status != Booking.PAYMENT_REFUND_PENDING:
            return Response({'detail': 'Đơn này không ở trạng thái Chờ hoàn tiền.'}, status=400)

        now = timezone.now()
        booking.payment_status = Booking.PAYMENT_REFUNDED
        booking.save(update_fields=['payment_status', 'updated_at'])

        booking.transactions.filter(status=PaymentTransaction.STATUS_PAID).update(
            status=PaymentTransaction.STATUS_REFUNDED,
            updated_at=now,
        )

        price_fmt = f"{int(booking.total_price):,} ₫".replace(',', '.')
        send_booking_status_email(
            booking,
            'refunded',
            refund_note=f"Số tiền {price_fmt} đã được hoàn trả về tài khoản/phương thức thanh toán của quý khách.",
        )
        return Response(AdminBookingSerializer(booking).data)

    @action(detail=True, methods=['post'], url_path='reassign')
    def reassign(self, request, pk=None):
        """
        POST /api/bookings/admin/bookings/{id}/reassign/
        Body: { "guide_id": <int> }
        Chỉ Admin (is_superuser) mới có quyền chuyển HDV phụ trách đơn.
        """
        if not request.user.is_superuser:
            return Response(
                {'detail': 'Chỉ Quản trị viên mới có quyền chuyển HDV phụ trách.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        booking = self.get_object()
        guide_id = request.data.get('guide_id')

        if guide_id is None:
            return Response({'detail': 'Vui lòng cung cấp guide_id.'}, status=400)

        if str(guide_id) == '':
            # Truyền guide_id rỗng = xoá HDV, không gán ai
            booking.assigned_guide = None
            booking.save(update_fields=['assigned_guide', 'updated_at'])
            return Response(AdminBookingSerializer(booking).data)

        from accounts.models import User
        try:
            guide = User.objects.get(pk=guide_id, is_staff=True)
        except User.DoesNotExist:
            return Response({'detail': 'Không tìm thấy HDV hợp lệ với ID này.'}, status=400)

        booking.assigned_guide = guide
        booking.save(update_fields=['assigned_guide', 'updated_at'])

        guide_name = f"{guide.first_name} {guide.last_name}".strip() or guide.username
        return Response({
            **AdminBookingSerializer(booking).data,
            '_message': f'Đã chuyển đơn #{booking.id} cho HDV {guide_name}.',
        })


# ─────────────────────────────────────────────────────────────────────────────
# Stats API – thống kê dashboard
# ─────────────────────────────────────────────────────────────────────────────
@api_view(['GET'])
@permission_classes([IsStaffOrSuperUser])
def dashboard_stats(request):
    """
    GET /api/bookings/stats/
    Trả về toàn bộ số liệu thống kê cho Dashboard:
    - Admin: xem toàn bộ hệ thống
    - Nhân viên (Staff/HDV): chỉ xem số liệu các tour do mình dẫn (tour__guide=request.user)
    """
    from tours.models import Tour
    from accounts.models import User

    now = timezone.localtime()
    user = request.user
    is_admin = user.is_superuser
    auto_complete_past_bookings()  # Đồng bộ trạng thái đơn đã qua ngày đi trước khi thống kê
    sync_expired_or_filled_sales()  # Tự động dọn cờ ưu tiên Sale / Flash Sale đã hết hạn hoặc đủ khách

    # Lọc dữ liệu cơ sở theo vai trò
    if is_admin:
        base_bookings   = Booking.objects.all()
        total_tours     = Tour.objects.filter(is_active=True).count()
        total_customers = User.objects.filter(is_staff=False, is_superuser=False).count()
    else:
        # HDV: đơn được gán trực tiếp hoặc fallback theo tour.guide nếu chưa có assigned_guide
        base_bookings = Booking.objects.filter(
            Q(assigned_guide=user)
            | Q(assigned_guide__isnull=True, tour__guide=user)
        )
        total_tours     = Tour.objects.filter(guide=user, is_active=True).count()
        total_customers = base_bookings.exclude(user__isnull=True).values('user').distinct().count()

    # ── Tổng quan ────────────────────────────────────────────
    total_bookings = base_bookings.count()
    total_revenue  = base_bookings.filter(
        status__in=[Booking.STATUS_CONFIRMED, Booking.STATUS_COMPLETED]
    ).aggregate(total=Sum('total_price'))['total'] or 0

    # Đơn tháng này
    bookings_this_month = base_bookings.filter(
        created_at__year=now.year,
        created_at__month=now.month,
    ).count()

    # Doanh thu tháng này
    revenue_this_month = base_bookings.filter(
        created_at__year=now.year,
        created_at__month=now.month,
        status__in=[Booking.STATUS_CONFIRMED, Booking.STATUS_COMPLETED],
    ).aggregate(total=Sum('total_price'))['total'] or 0

    # ── Phân bổ trạng thái ───────────────────────────────────
    status_counts = base_bookings.values('status').annotate(count=Count('id'))
    status_map    = {item['status']: item['count'] for item in status_counts}

    # ── Doanh thu theo tháng (12 tháng gần nhất) ────────────
    twelve_months_ago = now - timedelta(days=365)
    monthly_revenue_qs = (
        base_bookings
        .filter(
            created_at__gte=twelve_months_ago,
            status__in=[Booking.STATUS_CONFIRMED, Booking.STATUS_COMPLETED],
        )
        .annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(revenue=Sum('total_price'), bookings=Count('id'))
        .order_by('month')
    )

    monthly_revenue = [
        {
            'month': item['month'].strftime('%m/%Y'),
            'revenue': float(item['revenue'] or 0),
            'bookings': item['bookings'],
        }
        for item in monthly_revenue_qs
    ]

    # ── Top 5 tour được đặt nhiều nhất (Chỉ tính đơn hợp lệ: confirmed / completed) ──
    top_tours_qs = (
        base_bookings
        .filter(status__in=[Booking.STATUS_CONFIRMED, Booking.STATUS_COMPLETED])
        .values('tour__id', 'tour__name', 'tour__thumbnail')
        .annotate(
            total_bookings=Count('id'),
            total_revenue=Sum('total_price'),
        )
        .order_by('-total_bookings', '-total_revenue')[:5]
    )

    top_tours = [
        {
            'id':             item['tour__id'],
            'name':           item['tour__name'],
            'thumbnail':      item['tour__thumbnail'],
            'total_bookings': item['total_bookings'],
            'total_revenue':  float(item['total_revenue'] or 0),
        }
        for item in top_tours_qs
    ]

    # ── Đơn mới nhất (5 đơn) ─────────────────────────────────
    recent_bookings = AdminBookingSerializer(
        base_bookings.select_related('user', 'tour').order_by('-created_at')[:5],
        many=True,
    ).data

    # ── Danh sách các tour cần đẩy Sale gấp (Cảnh báo từ HDV) ──
    priority_qs = (
        Tour.objects
        .filter(is_priority_sale=True, is_active=True)
        .select_related('guide')
        .prefetch_related('bookings')
    )
    if not is_admin:
        priority_qs = priority_qs.filter(guide=user)

    priority_sale_tours = []
    for t in priority_qs[:10]:
        summary = get_upcoming_departures_summary(t, bookings_iterable=list(t.bookings.all()))
        primary = summary['primary']
        target = primary['target_participants']
        booked = primary['booked_guests']
        remaining = primary['remaining_needed']
        fill = primary['fill_rate']

        last_alert_str = None
        if t.last_sale_alert_at:
            local_dt = timezone.localtime(t.last_sale_alert_at)
            last_alert_str = local_dt.strftime('%H:%M %d/%m/%Y')

        g_name = None
        if t.guide:
            full = f"{t.guide.first_name} {t.guide.last_name}".strip()
            g_name = full if full else t.guide.username

        priority_sale_tours.append({
            'id': t.id,
            'name': t.name,
            'thumbnail': t.thumbnail,
            'price_adult': float(t.price_adult),
            'sale_percent': t.sale_percent or 0,
            'sale_start_date': t.sale_start_date.isoformat() if t.sale_start_date else None,
            'sale_start_date_display': t.sale_start_date.strftime('%d/%m/%Y') if t.sale_start_date else None,
            'sale_target_date': t.sale_target_date.isoformat() if t.sale_target_date else None,
            'sale_target_date_display': t.sale_target_date.strftime('%d/%m/%Y') if t.sale_target_date else None,
            'guide_name': g_name,
            'target_participants': target,
            'current_booked_guests': booked,
            'remaining_needed': remaining,
            'fill_rate': fill,
            'next_travel_date': primary['date'],
            'next_travel_date_short': primary['date_short'],
            'next_travel_date_display': primary['date_display'],
            'other_departures_count': primary['other_departures_count'],
            'last_sale_alert_at': t.last_sale_alert_at.isoformat() if t.last_sale_alert_at else None,
            'last_sale_alert_display': last_alert_str,
        })

    # ── Danh sách đơn đã thanh toán vừa bị huỷ, ĐANG CHỜ HOÀN TIỀN ──
    refund_pending_qs = (
        base_bookings
        .filter(payment_status=Booking.PAYMENT_REFUND_PENDING)
        .select_related('user', 'tour')
        .prefetch_related('transactions')
        .order_by('-updated_at')
    )
    refund_pending_count = refund_pending_qs.count()
    refund_pending_bookings = AdminBookingSerializer(refund_pending_qs[:6], many=True).data

    return Response({
        'is_scoped': not is_admin,
        'overview': {
            'total_bookings':      total_bookings,
            'total_revenue':       float(total_revenue),
            'total_tours':         total_tours,
            'total_customers':     total_customers,
            'bookings_this_month': bookings_this_month,
            'revenue_this_month':  float(revenue_this_month),
        },
        'status_distribution': {
            'pending':   status_map.get(Booking.STATUS_PENDING,   0),
            'confirmed': status_map.get(Booking.STATUS_CONFIRMED, 0),
            'completed': status_map.get(Booking.STATUS_COMPLETED, 0),
            'cancelled': status_map.get(Booking.STATUS_CANCELLED, 0),
        },
        'monthly_revenue': monthly_revenue,
        'top_tours':        top_tours,
        'recent_bookings':  recent_bookings,
        'priority_sale_tours': priority_sale_tours,
        'refund_pending_count': refund_pending_count,
        'refund_pending_bookings': refund_pending_bookings,
    })


# ─────────────────────────────────────────────────────────────────────────────
# CONSULTATION VIEWSETS
# ─────────────────────────────────────────────────────────────────────────────
class ConsultationViewSet(viewsets.ModelViewSet):
    """
    Customer ViewSet tiếp nhận yêu cầu tư vấn.
    - create: Cho phép bất kỳ ai (AllowAny) gửi yêu cầu tư vấn.
    - list / retrieve: Khách hàng đã đăng nhập có thể xem lịch sử các yêu cầu của mình.
    """
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action == 'create':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_throttles(self):
        if self.action == 'create':
            return [ConsultationRateThrottle()]
        return super().get_throttles()

    def get_serializer_class(self):
        if self.action == 'create':
            return ConsultationCreateSerializer
        return ConsultationCustomerSerializer

    def get_queryset(self):
        if self.request.user and self.request.user.is_authenticated:
            return ConsultationRequest.objects.filter(user=self.request.user).select_related('tour')
        return ConsultationRequest.objects.none()


class AdminConsultationViewSet(viewsets.ModelViewSet):
    """
    Admin & Staff ViewSet quản lý các yêu cầu tư vấn của khách hàng.
    - Admin (is_superuser): xem toàn bộ yêu cầu, đổi trạng thái, ghi chú, gán HDV.
    - HDV / Nhân viên (is_staff): chỉ xem các yêu cầu thuộc tour của mình hoặc được gán cho mình.
    """
    permission_classes = [IsStaffOrSuperUser]
    pagination_class = AdminBookingPagination

    def get_serializer_class(self):
        if self.action in ['update', 'partial_update']:
            return AdminConsultationUpdateSerializer
        return AdminConsultationSerializer

    def get_queryset(self):
        user = self.request.user
        qs = ConsultationRequest.objects.select_related(
            'tour', 'tour__guide', 'tour__destination', 'assigned_to', 'user'
        )

        if not user.is_superuser:
            # HDV / Nhân viên thường chỉ thấy tour do mình phụ trách hoặc được phân công trực tiếp
            qs = qs.filter(Q(assigned_to=user) | Q(tour__guide=user))

        # Filter theo trạng thái
        status_param = self.request.query_params.get('status')
        if status_param and status_param != 'all':
            qs = qs.filter(status=status_param)

        # Search theo tên khách, sđt, email, tên tour, ghi chú
        search = self.request.query_params.get('search')
        if search:
            search = search.strip()
            qs = qs.filter(
                Q(customer_name__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
                | Q(tour__name__icontains=search)
                | Q(admin_note__icontains=search)
            )

        return qs.order_by('-created_at')

    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request):
        """Thống kê số lượng yêu cầu tư vấn theo từng trạng thái."""
        user = request.user
        qs = ConsultationRequest.objects.all()
        if not user.is_superuser:
            qs = qs.filter(Q(assigned_to=user) | Q(tour__guide=user))

        counts = qs.values('status').annotate(count=Count('id'))
        res = {item['status']: item['count'] for item in counts}
        res['all'] = qs.count()
        res['pending'] = res.get(ConsultationRequest.STATUS_PENDING, 0)
        res['contacted'] = res.get(ConsultationRequest.STATUS_CONTACTED, 0)
        res['resolved'] = res.get(ConsultationRequest.STATUS_RESOLVED, 0)
        res['cancelled'] = res.get(ConsultationRequest.STATUS_CANCELLED, 0)
        return Response(res)

    @action(detail=True, methods=['post'], url_path='claim')
    def claim(self, request, pk=None):
        """HDV hoặc Admin tự nhận phụ trách ca tư vấn này."""
        item = self.get_object()
        item.assigned_to = request.user
        if item.status == ConsultationRequest.STATUS_PENDING:
            item.status = ConsultationRequest.STATUS_CONTACTED
        item.save(update_fields=['assigned_to', 'status', 'updated_at'])
        return Response(AdminConsultationSerializer(item).data)


# ─────────────────────────────────────────────────────────────────────────────
# VNPAY PAYMENT ENDPOINTS (Create Payment URL, Return Verify, IPN Webhook)
# ─────────────────────────────────────────────────────────────────────────────
def _process_vnpay_callback(params):
    """
    Xử lý chung cho cả ReturnURL (trình duyệt khách quay về) và IPN (VNPay gọi ngầm server-to-server):
    1. Kiểm tra chữ ký HMAC-SHA512 (chống giả mạo / sửa đường link).
    2. Tìm PaymentTransaction theo vnp_TxnRef và khoá dòng trong transaction.atomic().
    3. Đối chiếu số tiền (vnp_Amount == txn.amount * 100).
    4. Chống xử lý trùng (Idempotency) nếu giao dịch đã xác nhận trước đó.
    5. Cập nhật trạng thái giao dịch + đơn hàng + gửi email vé điện tử khi thành công.
    """
    from django.db import transaction

    if not verify_vnpay_signature(params):
        return {
            'rsp_code': '97',
            'rsp_message': 'Invalid Checksum',
            'valid_signature': False,
            'success': False,
            'response_code': str(params.get('vnp_ResponseCode', '')),
            'message': 'Chữ ký giao dịch VNPay không hợp lệ! Dữ liệu trả về có thể đã bị chỉnh sửa.',
            'transaction': None,
            'booking': None,
        }

    txn_ref = str(params.get('vnp_TxnRef', '') or '').strip()
    if not txn_ref:
        return {
            'rsp_code': '01',
            'rsp_message': 'Order not found',
            'valid_signature': True,
            'success': False,
            'response_code': str(params.get('vnp_ResponseCode', '')),
            'message': 'Thiếu mã giao dịch (vnp_TxnRef).',
            'transaction': None,
            'booking': None,
        }

    try:
        vnp_amount = int(params.get('vnp_Amount', 0))
    except (TypeError, ValueError):
        vnp_amount = -1

    response_code = str(params.get('vnp_ResponseCode', '') or '').strip()
    txn_status_code = str(params.get('vnp_TransactionStatus', '') or '').strip()
    provider_txn_no = str(params.get('vnp_TransactionNo', '') or '').strip()
    bank_code = str(params.get('vnp_BankCode', '') or '').strip()
    card_type = str(params.get('vnp_CardType', '') or '').strip()

    email_to_send = None
    payment_note_for_email = ''

    with transaction.atomic():
        try:
            txn = (
                PaymentTransaction.objects
                .select_for_update()
                .select_related('booking', 'booking__tour')
                .get(txn_ref=txn_ref)
            )
        except PaymentTransaction.DoesNotExist:
            return {
                'rsp_code': '01',
                'rsp_message': 'Order not found',
                'valid_signature': True,
                'success': False,
                'response_code': response_code,
                'message': f'Không tìm thấy giao dịch với mã {txn_ref}.',
                'transaction': None,
                'booking': None,
            }

        booking = Booking.objects.select_for_update().select_related('tour').get(pk=txn.booking_id)

        # Kiểm tra khớp số tiền (VNPay gửi số tiền nhân 100)
        expected_vnp_amount = int(txn.amount) * 100
        if vnp_amount != expected_vnp_amount:
            return {
                'rsp_code': '04',
                'rsp_message': 'Invalid amount',
                'valid_signature': True,
                'success': False,
                'response_code': response_code,
                'message': 'Số tiền thanh toán từ VNPay không khớp với tổng tiền của đơn đặt tour.',
                'transaction': txn,
                'booking': booking,
            }

        # Idempotency: nếu giao dịch này (hoặc đơn này) đã được xác nhận thanh toán trước đó
        if txn.status == PaymentTransaction.STATUS_PAID:
            return {
                'rsp_code': '02',
                'rsp_message': 'Order already confirmed',
                'valid_signature': True,
                'success': True,
                'already_processed': True,
                'response_code': '00',
                'message': 'Giao dịch đã được xác nhận thanh toán thành công.',
                'transaction': txn,
                'booking': booking,
            }

        is_success = (response_code == '00' and txn_status_code in ('00', ''))
        now = timezone.now()
        raw_dict = {k: str(v) for k, v in params.items()}

        if is_success:
            txn.status = PaymentTransaction.STATUS_PAID
            txn.provider_txn_no = provider_txn_no
            txn.bank_code = bank_code
            txn.card_type = card_type
            txn.response_code = response_code
            txn.paid_at = now
            txn.raw_response = raw_dict
            txn.save(update_fields=[
                'status', 'provider_txn_no', 'bank_code', 'card_type',
                'response_code', 'paid_at', 'raw_response', 'updated_at',
            ])

            booking.payment_status = Booking.PAYMENT_PAID
            booking.payment_method = Booking.METHOD_VNPAY
            booking.paid_at = now
            booking.expires_at = None
            if booking.status != Booking.STATUS_COMPLETED:
                booking.status = Booking.STATUS_CONFIRMED
            booking.save(update_fields=[
                'status', 'payment_status', 'payment_method', 'paid_at', 'expires_at', 'updated_at',
            ])

            bank_label = f" qua ngân hàng {bank_code}" if bank_code else ""
            txn_label = f" (Mã GD VNPay: {provider_txn_no})" if provider_txn_no else ""
            payment_note_for_email = f"Thanh toán trực tuyến VNPay{bank_label}{txn_label}."
            email_to_send = booking
            result = {
                'rsp_code': '00',
                'rsp_message': 'Confirm Success',
                'valid_signature': True,
                'success': True,
                'already_processed': False,
                'response_code': response_code,
                'message': 'Thanh toán VNPay thành công! Đơn đặt tour của bạn đã được xác nhận.',
                'transaction': txn,
                'booking': booking,
            }
        else:
            txn.status = (
                PaymentTransaction.STATUS_CANCELLED
                if response_code == '24'
                else PaymentTransaction.STATUS_FAILED
            )
            txn.provider_txn_no = provider_txn_no
            txn.bank_code = bank_code
            txn.card_type = card_type
            txn.response_code = response_code
            txn.raw_response = raw_dict
            txn.save(update_fields=[
                'status', 'provider_txn_no', 'bank_code', 'card_type',
                'response_code', 'raw_response', 'updated_at',
            ])

            if booking.payment_status == Booking.PAYMENT_PENDING:
                booking.payment_status = Booking.PAYMENT_UNPAID
                booking.save(update_fields=['payment_status', 'updated_at'])

            result = {
                'rsp_code': '00',
                'rsp_message': 'Confirm Success',
                'valid_signature': True,
                'success': False,
                'already_processed': False,
                'response_code': response_code,
                'message': get_vnpay_message(response_code),
                'transaction': txn,
                'booking': booking,
            }

    if email_to_send:
        try:
            sync_expired_or_filled_sales(tour_ids=[email_to_send.tour_id], force=True)
        except Exception:
            pass
        send_booking_status_email(email_to_send, 'confirmed', payment_note=payment_note_for_email)

    return result


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([BookingPayRateThrottle])
def vnpay_create_payment(request):
    """
    POST /api/bookings/payments/vnpay/create/
    Body: { "booking_id": <int>, "booking_code": <str optional>, "bank_code": <str optional> }
    Tạo phiên thanh toán VNPay cho đơn đang chờ thanh toán và trả về URL chuyển hướng VNPay.
    """
    from django.conf import settings

    if not is_vnpay_configured():
        return Response(
            {
                'detail': (
                    'VNPay Sandbox chưa được cấu hình. Vui lòng chọn phương thức khác hoặc liên hệ quản trị viên.'
                )
            },
            status=400,
        )

    expire_unpaid_bookings()

    booking_id = request.data.get('booking_id')
    if not booking_id:
        return Response({'detail': 'Thiếu booking_id.'}, status=400)

    try:
        booking = Booking.objects.select_related('tour').get(pk=booking_id)
    except Booking.DoesNotExist:
        return Response({'detail': 'Không tìm thấy đơn đặt tour.'}, status=404)

    # Kiểm tra quyền truy cập đơn
    owns_booking = request.user.is_authenticated and booking.user_id == request.user.pk
    if not (owns_booking or request.user.is_staff or guest_booking_code_matches(request, booking)):
        return Response({'detail': 'Bạn cần mã tra cứu của đơn để thanh toán.'}, status=403)

    if booking.status == Booking.STATUS_CANCELLED:
        return Response({'detail': 'Đơn đặt tour này đã bị huỷ (hoặc hết hạn giữ chỗ). Vui lòng đặt lại đơn mới.'}, status=400)

    if booking.status == Booking.STATUS_COMPLETED:
        return Response({'detail': 'Chuyến đi này đã hoàn thành.'}, status=400)

    if booking.payment_status == Booking.PAYMENT_PAID or booking.status == Booking.STATUS_CONFIRMED:
        return Response({'detail': 'Đơn đặt tour này đã được thanh toán trước đó.'}, status=400)

    if booking.travel_date and booking.travel_date < timezone.localdate():
        return Response({'detail': 'Ngày khởi hành của đơn đặt tour này đã qua.'}, status=400)

    hold_minutes = getattr(settings, 'VNPAY_HOLD_MINUTES', 15)
    now_local = timezone.localtime()
    expire_local = now_local + timedelta(minutes=hold_minutes)
    txn_ref = generate_txn_ref(booking)
    code_label = booking.booking_code or f"BK{booking.id}"
    order_info = f"Thanh toan don dat tour {code_label}"
    bank_code = str(request.data.get('bank_code', '') or '').strip()

    payment_url = build_vnpay_payment_url(
        txn_ref=txn_ref,
        amount_vnd=int(booking.total_price),
        order_info=order_info,
        client_ip=get_client_ip(request),
        create_dt=now_local,
        expire_dt=expire_local,
        bank_code=bank_code,
    )

    txn = PaymentTransaction.objects.create(
        booking=booking,
        provider=PaymentTransaction.PROVIDER_VNPAY,
        txn_ref=txn_ref,
        bank_code=bank_code,
        amount=booking.total_price,
        status=PaymentTransaction.STATUS_INITIATED,
        order_info=order_info,
        payment_url=payment_url,
    )

    booking.payment_method = Booking.METHOD_VNPAY
    booking.payment_status = Booking.PAYMENT_PENDING
    booking.expires_at = timezone.now() + timedelta(minutes=hold_minutes)
    booking.save(update_fields=['payment_method', 'payment_status', 'expires_at', 'updated_at'])

    return Response({
        'payment_url': payment_url,
        'txn_ref': txn.txn_ref,
        'amount': int(booking.total_price),
        'expires_at': booking.expires_at.isoformat(),
        'hold_minutes': hold_minutes,
    })


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def vnpay_return(request):
    """
    GET /api/bookings/payments/vnpay/return/?vnp_Amount=...&vnp_SecureHash=...
    Frontend trang /payment/return gọi API này để xác thực chữ ký VNPay và cập nhật/đọc kết quả giao dịch.
    """
    result = _process_vnpay_callback(request.query_params)
    txn = result.get('transaction')
    booking = result.get('booking')

    payload = {
        'valid_signature': result['valid_signature'],
        'success': result['success'],
        'already_processed': result.get('already_processed', False),
        'response_code': result['response_code'],
        'message': result['message'],
        'transaction': {
            'txn_ref': txn.txn_ref,
            'provider': txn.provider,
            'provider_txn_no': txn.provider_txn_no,
            'bank_code': txn.bank_code,
            'card_type': txn.card_type,
            'amount': int(txn.amount),
            'status': txn.status,
            'status_display': txn.get_status_display(),
            'paid_at': txn.paid_at.isoformat() if txn.paid_at else None,
        } if txn else None,
        'booking': BookingListSerializer(booking, context={'request': request}).data if booking else None,
    }

    http_status = status.HTTP_200_OK if result['valid_signature'] else status.HTTP_400_BAD_REQUEST
    return Response(payload, status=http_status)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def vnpay_ipn(request):
    """
    GET /api/bookings/payments/vnpay/ipn/
    Webhook Server-to-Server chính thức cho VNPay gọi ngầm xác nhận giao dịch.
    Trả về đúng chuẩn JSON { "RspCode", "Message" } của VNPay.
    """
    result = _process_vnpay_callback(request.query_params)
    return Response({
        'RspCode': result['rsp_code'],
        'Message': result['rsp_message'],
    })



