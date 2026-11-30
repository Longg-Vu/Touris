"""
BOOKINGS APP - VNPay Payment Gateway (v2.1.0)
==============================================
Hỗ trợ tạo URL thanh toán VNPay và xác thực chữ ký HMAC-SHA512 cho ReturnURL & IPN.
Đăng ký tài khoản Sandbox miễn phí tại: https://sandbox.vnpayment.vn/devreg/
"""

import hashlib
import hmac
import random
import re
import string
import time
import unicodedata
from urllib.parse import quote_plus

from django.conf import settings


VNPAY_RESPONSE_MESSAGES = {
    '00': 'Giao dịch thanh toán thành công.',
    '07': 'Trừ tiền thành công nhưng giao dịch bị nghi ngờ (liên quan tới lừa đảo hoặc bất thường).',
    '09': 'Thẻ/Tài khoản của quý khách chưa đăng ký dịch vụ InternetBanking tại ngân hàng.',
    '10': 'Quý khách xác thực thông tin thẻ/tài khoản không đúng quá 3 lần.',
    '11': 'Đã hết hạn chờ thanh toán. Vui lòng thực hiện lại giao dịch.',
    '12': 'Thẻ/Tài khoản của quý khách hiện đang bị khóa.',
    '13': 'Quý khách nhập sai mật khẩu xác thực giao dịch (OTP). Vui lòng thử lại.',
    '24': 'Quý khách đã huỷ giao dịch thanh toán trên cổng VNPay.',
    '51': 'Tài khoản của quý khách không đủ số dư để thực hiện giao dịch.',
    '65': 'Tài khoản của quý khách đã vượt quá hạn mức giao dịch trong ngày.',
    '75': 'Ngân hàng thanh toán hiện đang bảo trì. Vui lòng thử lại sau.',
    '79': 'Quý khách nhập sai mật khẩu thanh toán quá số lần quy định.',
    '99': 'Giao dịch không thành công do lỗi không xác định. Vui lòng thử lại.',
}


def get_vnpay_message(response_code):
    code = str(response_code or '').strip()
    return VNPAY_RESPONSE_MESSAGES.get(code, f'Giao dịch không thành công (mã lỗi VNPay: {code or "unknown"}).')


def is_vnpay_configured():
    return bool(getattr(settings, 'VNPAY_TMN_CODE', '') and getattr(settings, 'VNPAY_HASH_SECRET', ''))


def get_client_ip(request):
    """Lấy địa chỉ IPv4 hợp lệ của khách (VNPay không chấp nhận IPv6 ::1)."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = (request.META.get('REMOTE_ADDR') or '').strip()

    if not ip or ':' in ip:
        return '127.0.0.1'
    return ip


def to_ascii_order_info(text):
    """Bỏ dấu tiếng Việt và ký tự đặc biệt để VNPay ký chữ ký ổn định 100%."""
    raw = str(text or '').replace('Đ', 'D').replace('đ', 'd')
    normalized = unicodedata.normalize('NFKD', raw)
    ascii_only = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    cleaned = re.sub(r'[^a-zA-Z0-9\s\-]', '', ascii_only)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned[:200] or 'Thanh toan don dat tour'


def generate_txn_ref(booking):
    """Sinh mã giao dịch duy nhất thuần chữ + số gửi sang VNPay."""
    rand4 = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"BK{booking.id}T{int(time.time())}{rand4}"


def _hmac_sha512(secret_key, data_str):
    return hmac.new(
        secret_key.encode('utf-8'),
        data_str.encode('utf-8'),
        hashlib.sha512,
    ).hexdigest()


def build_vnpay_payment_url(txn_ref, amount_vnd, order_info, client_ip, create_dt, expire_dt, bank_code=''):
    """
    Tạo URL chuyển hướng sang cổng thanh toán VNPay theo đúng đặc tả v2.1.0:
    - Số tiền nhân 100 (theo quy định VNPay)
    - Sắp xếp tham số theo thứ tự alphabet, encode bằng quote_plus
    - Ký bằng HMAC-SHA512 với VNPAY_HASH_SECRET
    """
    params = {
        'vnp_Version': '2.1.0',
        'vnp_Command': 'pay',
        'vnp_TmnCode': settings.VNPAY_TMN_CODE,
        'vnp_Amount': str(int(amount_vnd) * 100),
        'vnp_CurrCode': 'VND',
        'vnp_TxnRef': str(txn_ref),
        'vnp_OrderInfo': to_ascii_order_info(order_info),
        'vnp_OrderType': 'other',
        'vnp_Locale': 'vn',
        'vnp_ReturnUrl': settings.VNPAY_RETURN_URL,
        'vnp_IpAddr': client_ip or '127.0.0.1',
        'vnp_CreateDate': create_dt.strftime('%Y%m%d%H%M%S'),
        'vnp_ExpireDate': expire_dt.strftime('%Y%m%d%H%M%S'),
    }
    if bank_code:
        params['vnp_BankCode'] = str(bank_code).strip()

    sorted_items = sorted((k, v) for k, v in params.items() if v is not None and str(v) != '')
    query_string = '&'.join(f"{k}={quote_plus(str(v))}" for k, v in sorted_items)
    secure_hash = _hmac_sha512(settings.VNPAY_HASH_SECRET, query_string)
    return f"{settings.VNPAY_PAYMENT_URL}?{query_string}&vnp_SecureHash={secure_hash}"


def verify_vnpay_signature(query_params):
    """
    Kiểm tra chữ ký HMAC-SHA512 từ VNPay trả về (dùng cho cả ReturnURL lẫn IPN).
    Trả về True nếu chữ ký khớp 100%, False nếu bị chỉnh sửa hoặc thiếu chữ ký.
    """
    secret = getattr(settings, 'VNPAY_HASH_SECRET', '')
    if not secret:
        return False

    received_hash = str(query_params.get('vnp_SecureHash', '') or '').strip()
    if not received_hash:
        return False

    vnp_items = []
    for k, v in query_params.items():
        if not str(k).startswith('vnp_'):
            continue
        if k in ('vnp_SecureHash', 'vnp_SecureHashType'):
            continue
        if v is None or str(v) == '':
            continue
        vnp_items.append((k, str(v)))

    vnp_items.sort(key=lambda item: item[0])
    hash_data = '&'.join(f"{k}={quote_plus(v)}" for k, v in vnp_items)
    expected_hash = _hmac_sha512(secret, hash_data)
    return hmac.compare_digest(expected_hash.lower(), received_hash.lower())
