import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { paymentAPI } from '../../api/services';
import { useAuth } from '../../context/AuthContext';
import './PaymentReturnPage.css';

const fmt = (n) => Number(n || 0).toLocaleString('vi-VN') + ' ₫';

export default function PaymentReturnPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, openAuthModal } = useAuth();

  const [loading, setLoading]   = useState(true);
  const [result, setResult]     = useState(null);
  const [retrying, setRetrying] = useState(false);
  const [retryErr, setRetryErr] = useState('');

  useEffect(() => {
    window.scrollTo(0, 0);
    document.title = 'Kết quả thanh toán VNPay | Tourism';

    if (!location.search || !location.search.includes('vnp_')) {
      setResult({
        valid_signature: false,
        success: false,
        message: 'Không tìm thấy dữ liệu phản hồi hợp lệ từ cổng thanh toán VNPay.',
      });
      setLoading(false);
      return;
    }

    setLoading(true);
    paymentAPI.verifyVNPayReturn(location.search)
      .then((res) => setResult(res.data))
      .catch((err) => {
        if (err.response?.data) {
          setResult(err.response.data);
        } else {
          setResult({
            valid_signature: false,
            success: false,
            message: 'Không thể kết nối tới máy chủ để xác thực kết quả thanh toán. Vui lòng kiểm tra lại trong Lịch sử đặt tour.',
          });
        }
      })
      .finally(() => setLoading(false));
  }, [location.search]);

  const handleRetryVNPay = async () => {
    const booking = result?.booking;
    if (!booking?.id || retrying) return;
    setRetrying(true);
    setRetryErr('');
    try {
      const res = await paymentAPI.createVNPay(booking.id, {
        booking_code: booking.booking_code || '',
      });
      if (res.data?.payment_url) {
        window.location.href = res.data.payment_url;
      } else {
        setRetryErr('Không thể khởi tạo phiên thanh toán mới.');
        setRetrying(false);
      }
    } catch (err) {
      setRetryErr(err.response?.data?.detail || 'Không thể thanh toán lại lúc này. Vui lòng thử lại.');
      setRetrying(false);
    }
  };

  const booking = result?.booking;
  const txn = result?.transaction;
  const isInvalidSig = result && result.valid_signature === false;
  const isSuccess = Boolean(result?.success);

  return (
    <div className="prp-page">
      <div className="prp-card">
        {loading ? (
          <div className="prp-loading">
            <div className="prp-spinner" />
            <h2>Đang xác thực kết quả giao dịch với VNPay…</h2>
            <p>Vui lòng không đóng trình duyệt trong giây lát.</p>
          </div>
        ) : isSuccess ? (
          <>
            <div className="prp-icon prp-icon--success">✅</div>
            <h1 className="prp-title prp-title--success">Thanh toán thử thành công!</h1>
            <p className="prp-subtitle">
              {result.message || 'Đơn đặt tour của bạn đã được xác nhận và vé điện tử đã được gửi về email.'}
            </p>

            <div className="prp-receipt">
              <div className="prp-receipt-title">🧾 Kết quả giao dịch thử VNPay Sandbox</div>
              <div className="prp-row">
                <span>Mã đơn đặt tour</span>
                <strong>#{booking?.id} {booking?.booking_code ? `(${booking.booking_code})` : ''}</strong>
              </div>
              {booking?.tour_title && (
                <div className="prp-row">
                  <span>Tuyến tour</span>
                  <strong>{booking.tour_title}</strong>
                </div>
              )}
              {booking?.travel_date && (
                <div className="prp-row">
                  <span>Ngày khởi hành</span>
                  <strong>{new Date(booking.travel_date).toLocaleDateString('vi-VN')}</strong>
                </div>
              )}
              <div className="prp-row">
                <span>Số tiền đã thanh toán</span>
                <strong className="prp-amount">{fmt(txn?.amount || booking?.total_price)}</strong>
              </div>
              {txn?.bank_code && (
                <div className="prp-row">
                  <span>Ngân hàng</span>
                  <strong>{txn.bank_code}{txn.card_type ? ` (${txn.card_type})` : ''}</strong>
                </div>
              )}
              {txn?.provider_txn_no && (
                <div className="prp-row">
                  <span>Mã giao dịch VNPay</span>
                  <strong className="prp-code">{txn.provider_txn_no}</strong>
                </div>
              )}
              {txn?.txn_ref && (
                <div className="prp-row">
                  <span>Mã tham chiếu</span>
                  <span>{txn.txn_ref}</span>
                </div>
              )}
              {txn?.paid_at && (
                <div className="prp-row">
                  <span>Thời gian thanh toán</span>
                  <span>{new Date(txn.paid_at).toLocaleString('vi-VN')}</span>
                </div>
              )}
            </div>

            {booking?.contact_email && (
              <div className="prp-email-note">
                📧 Vé điện tử và xác nhận thanh toán đã được gửi tới <strong>{booking.contact_email}</strong>.
              </div>
            )}

            <div className="prp-actions">
              {user ? (
                <button type="button" className="prp-btn prp-btn--primary" onClick={() => navigate('/my-bookings')}>
                  📋 Xem lịch sử đặt tour
                </button>
              ) : (
                <button type="button" className="prp-btn prp-btn--primary" onClick={() => openAuthModal?.('login')}>
                  🔑 Đăng nhập xem vé điện tử
                </button>
              )}
              <Link to="/tours" className="prp-btn prp-btn--secondary">
                🌍 Khám phá thêm tour
              </Link>
            </div>
          </>
        ) : (
          <>
            <div className={`prp-icon ${isInvalidSig ? 'prp-icon--warning' : 'prp-icon--error'}`}>
              {isInvalidSig ? '🛡️' : '❌'}
            </div>
            <h1 className="prp-title prp-title--error">
              {isInvalidSig ? 'Cảnh báo: Chữ ký không hợp lệ!' : 'Thanh toán chưa hoàn tất'}
            </h1>
            <p className="prp-subtitle">{result?.message || 'Giao dịch thanh toán không thành công.'}</p>

            {isInvalidSig && (
              <div className="prp-security-box">
                ⚠️ Hệ thống từ chối xác nhận đơn hàng vì chữ ký bảo mật (HMAC-SHA512) từ đường dẫn trả về không khớp với VNPay. Nếu bạn đã bị trừ tiền, vui lòng liên hệ Hotline <strong>1900 6868</strong>.
              </div>
            )}

            {booking && (
              <div className="prp-receipt">
                <div className="prp-receipt-title">📋 Thông tin đơn đặt tour</div>
                <div className="prp-row">
                  <span>Mã đơn</span>
                  <strong>#{booking.id} {booking.booking_code ? `(${booking.booking_code})` : ''}</strong>
                </div>
                <div className="prp-row">
                  <span>Tuyến tour</span>
                  <strong>{booking.tour_title}</strong>
                </div>
                <div className="prp-row">
                  <span>Tổng tiền</span>
                  <strong className="prp-amount">{fmt(booking.total_price)}</strong>
                </div>
                <div className="prp-row">
                  <span>Trạng thái đơn</span>
                  <strong>{booking.status_display} · {booking.payment_status_display}</strong>
                </div>
                {result?.response_code && (
                  <div className="prp-row">
                    <span>Mã phản hồi VNPay</span>
                    <span className="prp-code">{result.response_code}</span>
                  </div>
                )}
              </div>
            )}

            {retryErr && <div className="prp-retry-error">⚠️ {retryErr}</div>}

            <div className="prp-actions">
              {booking && booking.status === 'pending' && booking.payment_status !== 'paid' && !isInvalidSig && (
                <button
                  type="button"
                  className="prp-btn prp-btn--primary"
                  onClick={handleRetryVNPay}
                  disabled={retrying}
                >
                  {retrying ? '⏳ Đang chuyển sang VNPay...' : '💳 Thử thanh toán lại qua VNPay'}
                </button>
              )}
              {user ? (
                <button type="button" className="prp-btn prp-btn--secondary" onClick={() => navigate('/my-bookings')}>
                  📋 Về Lịch sử đặt tour
                </button>
              ) : (
                <Link to="/" className="prp-btn prp-btn--secondary">
                  🏠 Về trang chủ
                </Link>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
