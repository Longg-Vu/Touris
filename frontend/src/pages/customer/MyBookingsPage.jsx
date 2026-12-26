import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { bookingAPI, paymentAPI } from '../../api/services';
import { useAuth } from '../../context/AuthContext';
import './MyBookingsPage.css';
import { formatCurrency as fmt } from '../../utils/helpers';


const STATUS_CONFIG = {
  pending:   { label: 'Chờ xác nhận', color: '#f59e0b', bg: '#fefce8', icon: '⏳' },
  confirmed: { label: 'Đã xác nhận',  color: '#10b981', bg: '#f0fdf4', icon: '✅' },
  cancelled: { label: 'Đã huỷ',       color: '#ef4444', bg: '#fef2f2', icon: '❌' },
  completed: { label: 'Hoàn thành',   color: '#6366f1', bg: '#eef2ff', icon: '🎉' },
};

const PAYMENT_STATUS_BADGE = {
  unpaid:         { label: 'Chưa thanh toán',     color: '#b45309', bg: '#fef3c7', icon: '⏳' },
  pending:        { label: 'Chờ thanh toán',      color: '#0369a1', bg: '#e0f2fe', icon: '🕒' },
  paid:           { label: 'Đã thanh toán',       color: '#15803d', bg: '#dcfce7', icon: '💳' },
  refund_pending: { label: 'Chờ hoàn tiền',       color: '#7c3aed', bg: '#f3e8ff', icon: '💸' },
  refunded:       { label: 'Đã hoàn tiền',        color: '#0f766e', bg: '#ccfbf1', icon: '✅' },
};

export default function MyBookingsPage() {
  const navigate = useNavigate();
  const { user, openAuthModal } = useAuth();

  const [bookings, setBookings]       = useState([]);
  const [loading, setLoading]         = useState(true);
  const [error, setError]             = useState(null);
  const [cancelId, setCancelId]       = useState(null);
  const [filter, setFilter]           = useState('all');

  const [lookupPhone, setLookupPhone]     = useState('');
  const [lookupCode, setLookupCode]       = useState('');
  const [lookupResult, setLookupResult]   = useState(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError]     = useState('');

  // Thanh toán lại qua cổng VNPay cho đơn chưa thanh toán
  const [payingBookingId, setPayingBookingId] = useState(null);

  // Modal xác nhận huỷ & chọn lý do huỷ đơn
  const [cancelTarget, setCancelTarget]       = useState(null);
  const [cancelPreset, setCancelPreset]       = useState('');
  const [cancelCustom, setCancelCustom]       = useState('');
  const [cancelModalErr, setCancelModalErr]   = useState('');

  const CANCEL_PRESETS = [
    'Đặt nhầm ngày khởi hành / muốn đổi ngày khác',
    'Đặt nhầm số lượng người lớn / trẻ em',
    'Thay đổi kế hoạch cá nhân / bận đột xuất',
    'Muốn đổi sang tuyến tour khác',
    'Khác',
  ];

  useEffect(() => {
    try {
      localStorage.removeItem('guest_bookings');
    } catch {}
    setError(null);
    if (user) {
      setLoading(true);
      bookingAPI.getAll()
        .then(res => {
          const data = res.data?.results ?? res.data ?? [];
          setBookings(Array.isArray(data) ? data : []);
        })
        .catch(() => setError('Không thể tải lịch sử đặt tour.'))
        .finally(() => setLoading(false));
    } else {
      setBookings([]);
      setLoading(false);
    }
  }, [user]);

  const handleLookup = async (e) => {
    e.preventDefault();
    setLookupLoading(true);
    setLookupError('');
    setLookupResult(null);
    try {
      const res = await bookingAPI.lookup({ phone: lookupPhone.trim(), code: lookupCode.trim() });
      const booking = res.data?.results?.[0];
      if (booking) {
        setLookupResult(booking);
      } else {
        setLookupError('Không tìm thấy đơn khớp với số điện thoại và mã đơn.');
      }
    } catch (err) {
      setLookupError(err.response?.data?.error || 'Chưa tra cứu được đơn. Vui lòng thử lại.');
    } finally {
      setLookupLoading(false);
    }
  };

  // Mở modal chọn lý do huỷ booking
  const openCancelModal = (booking) => {
    setCancelTarget(booking);
    setCancelPreset(CANCEL_PRESETS[0]);
    setCancelCustom('');
    setCancelModalErr('');
  };

  // Xác nhận huỷ booking (kèm lý do huỷ, áp dụng chính sách 3 tầng)
  const handleConfirmCancel = async () => {
    if (!cancelTarget) return;
    const finalReason = cancelPreset === 'Khác' ? cancelCustom.trim() : cancelPreset;
    if (!finalReason) {
      setCancelModalErr('Vui lòng chọn hoặc nhập lý do huỷ đơn.');
      return;
    }

    const id = cancelTarget.id;
    const isPaid = cancelTarget.payment_status === 'paid';
    setCancelId(id);
    setCancelModalErr('');
    try {
      const res = await bookingAPI.cancel(id, {
        booking_code: cancelTarget.booking_code || '',
        contact_phone: cancelTarget.contact_phone || '',
        reason: finalReason,
      });
      setBookings(prev => prev.map(b => b.id === id ? res.data : b));
      setCancelTarget(null);
      if (isPaid) {
        alert('✅ Đã huỷ đơn thành công! Hệ thống đã ghi nhận yêu cầu hoàn tiền 100% và gửi thông báo cho Quản trị viên & Email của bạn.');
      }
    } catch (err) {
      const detail = err.response?.data?.detail || 'Huỷ đơn thất bại. Vui lòng thử lại.';
      setCancelModalErr(detail);
    } finally {
      setCancelId(null);
    }
  };

  // Chuyển sang cổng thanh toán VNPay cho đơn Pending chưa thanh toán
  const handlePayWithVNPay = async (booking) => {
    if (!booking?.id || payingBookingId) return;
    setPayingBookingId(booking.id);
    try {
      const res = await paymentAPI.createVNPay(booking.id, {
        booking_code: booking.booking_code || '',
      });
      if (res.data?.payment_url) {
        window.location.href = res.data.payment_url;
        return;
      }
      alert('Không thể khởi tạo đường dẫn thanh toán VNPay.');
    } catch (err) {
      alert(`⚠️ ${err.response?.data?.detail || 'Không thể kết nối cổng thanh toán VNPay.'}`);
    } finally {
      setPayingBookingId(null);
    }
  };

  const filtered = filter === 'all'
    ? bookings
    : bookings.filter(b => b.status === filter);

  return (
    <div className="mb-page">
      {/* Header */}
      <div className="mb-hero">
        <div className="mb-hero-inner">
          <nav className="mb-breadcrumb">
            <Link to="/">Trang chủ</Link>
            <span>›</span>
            <span>Lịch sử đặt tour</span>
          </nav>
          <h1 className="mb-heading">🎫 Lịch sử đặt tour</h1>
          <p className="mb-sub">
            {user
              ? `Xin chào ${user.first_name || user.username}, quản lý tất cả các chuyến đi của bạn tại đây.`
              : 'Quản lý và tra cứu các chuyến đi của bạn (Khách vãng lai & Thành viên).'}
          </p>
        </div>
      </div>

      <div className="mb-content">
        {/* Yêu cầu đăng nhập nếu chưa đăng nhập */}
        {!user ? (
          <div className="mb-guest-box" style={{
            background: '#ffffff',
            border: '1.5px solid #e0e7ff',
            borderRadius: 16,
            padding: '40px 28px',
            textAlign: 'center',
            maxWidth: 640,
            margin: '16px auto 32px',
            boxShadow: '0 8px 24px rgba(15, 23, 42, 0.06)'
          }}>
            <div style={{ fontSize: 48, marginBottom: 12 }}>🔒</div>
            <h2 style={{ margin: '0 0 10px', fontSize: 21, color: '#0f172a', fontWeight: 800 }}>
              Đăng nhập để xem & quản lý đơn đặt tour
            </h2>
            <p style={{ margin: '0 auto 22px', fontSize: 14.5, color: '#475569', lineHeight: 1.65, maxWidth: 520 }}>
              Để bảo mật thông tin cá nhân và vé điện tử, mỗi tài khoản có danh sách đơn đặt riêng biệt.
              <br />
              Nếu vừa đặt tour với tư cách khách vãng lai, hãy mở email xác nhận để xem thông tin đăng nhập hoặc thêm đơn vào tài khoản hiện có.
            </p>
            <div style={{ display: 'flex', justifyContent: 'center', gap: 12, flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => openAuthModal && openAuthModal('login')}
                style={{
                  background: '#4f46e5',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: 10,
                  padding: '11px 24px',
                  fontSize: 14.5,
                  fontWeight: 700,
                  cursor: 'pointer',
                  boxShadow: '0 4px 14px rgba(79, 70, 229, 0.35)'
                }}
              >
                🔑 Đăng nhập ngay
              </button>
              <Link
                to="/tours"
                style={{
                  background: '#f8fafc',
                  color: '#334155',
                  border: '1px solid #cbd5e1',
                  borderRadius: 10,
                  padding: '11px 20px',
                  fontSize: 14.5,
                  fontWeight: 600,
                  textDecoration: 'none'
                }}
              >
                🌍 Khám phá các Tour
              </Link>
            </div>
            <form onSubmit={handleLookup} className="mb-guest-lookup">
              <h3>Tra cứu đơn đặt tour</h3>
              <label>Số điện thoại liên hệ
                <input type="tel" value={lookupPhone} onChange={e => setLookupPhone(e.target.value)} required />
              </label>
              <label>Mã đơn đặt tour
                <input value={lookupCode} onChange={e => setLookupCode(e.target.value)} required />
              </label>
              <button type="submit" disabled={lookupLoading}>{lookupLoading ? 'Đang tra cứu…' : 'Tra cứu'}</button>
              {lookupError && <p role="alert">{lookupError}</p>}
              {lookupResult && <p role="status">Đơn <strong>{lookupResult.booking_code}</strong> – {lookupResult.status_display} – {lookupResult.payment_status_display}</p>}
            </form>
          </div>
        ) : (
          <>
        {/* Filter tabs */}
        <div className="mb-tabs">
          {[
            { key: 'all',       label: 'Tất cả',       count: bookings.length },
            { key: 'pending',   label: 'Chờ xác nhận', count: bookings.filter(b=>b.status==='pending').length },
            { key: 'confirmed', label: 'Đã xác nhận',  count: bookings.filter(b=>b.status==='confirmed').length },
            { key: 'completed', label: 'Hoàn thành',   count: bookings.filter(b=>b.status==='completed').length },
            { key: 'cancelled', label: 'Đã huỷ',       count: bookings.filter(b=>b.status==='cancelled').length },
          ].map(tab => (
            <button
              key={tab.key}
              className={`mb-tab ${filter === tab.key ? 'active' : ''}`}
              onClick={() => setFilter(tab.key)}
            >
              {tab.label}
              {tab.count > 0 && <span className="mb-tab-count">{tab.count}</span>}
            </button>
          ))}
        </div>

        {/* States */}
        {loading && (
          <div className="mb-state">
            <div className="mb-spinner" />
            <p>Đang tải dữ liệu…</p>
          </div>
        )}

        {error && (
          <div className="mb-state mb-state--error">
            <span style={{ fontSize: 40 }}>⚠️</span>
            <p>{error}</p>
            <button className="mb-btn-primary" onClick={() => window.location.reload()}>Thử lại</button>
          </div>
        )}

        {!loading && !error && filtered.length === 0 && (
          <div className="mb-empty">
            <div className="mb-empty-icon">🗺️</div>
            <h2>Chưa có booking nào</h2>
            <p>{filter === 'all' ? 'Hãy khám phá và đặt tour ngay hôm nay!' : `Không có booking nào ở trạng thái "${STATUS_CONFIG[filter]?.label}".`}</p>
            <Link to="/tours" className="mb-btn-primary">Khám phá tours</Link>
          </div>
        )}

        {/* Booking list */}
        {!loading && !error && filtered.length > 0 && (
          <div className="mb-list">
            {filtered.map(booking => {
              const sc = STATUS_CONFIG[booking.status] || STATUS_CONFIG.pending;
              const payBadge = PAYMENT_STATUS_BADGE[booking.payment_status] || PAYMENT_STATUS_BADGE.unpaid;
              const txn = booking.latest_transaction;
              const methodSuffix = booking.payment_method === 'vnpay'
                ? ` (VNPay${txn?.bank_code ? ` - ${txn.bank_code}` : ''})`
                : (booking.payment_method === 'cash' ? ' (Tiền mặt)' : '');
              return (
                <div key={booking.id} className="mb-card">
                  {/* Status badge + Payment status badge */}
                  <div className="mb-card-status" style={{ background: sc.bg, color: sc.color, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                      <span>{sc.icon}</span>
                      <span>{sc.label}</span>
                    </div>
                    <span style={{
                      fontSize: 12,
                      fontWeight: 700,
                      padding: '3px 10px',
                      borderRadius: 999,
                      background: payBadge.bg,
                      color: payBadge.color,
                    }}>
                      {payBadge.icon} {booking.payment_method === 'cash' && booking.payment_status === 'pending'
                        ? 'Chờ thu tiền mặt tại văn phòng'
                        : `${payBadge.label}${booking.payment_status === 'paid' ? methodSuffix : ''}`}
                    </span>
                  </div>

                  <div className="mb-card-body">
                    {/* Tour thumbnail */}
                    <Link to={`/tours/${booking.tour}`} className="mb-thumb-wrap">
                      <img
                        src={booking.tour_thumbnail}
                        alt={booking.tour_title}
                        className="mb-thumb"
                      />
                    </Link>

                    {/* Info */}
                    <div className="mb-info">
                      <Link to={`/tours/${booking.tour}`} className="mb-tour-name">
                        {booking.tour_title}
                      </Link>
                      <div className="mb-meta-grid">
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">Mã đặt tour</span>
                          <span className="mb-meta-val">
                            #{booking.id} {booking.booking_code ? <span style={{ color: '#4f46e5', fontWeight: 600 }}>({booking.booking_code})</span> : ''}
                          </span>
                        </div>
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">📅 Ngày đi</span>
                          <span className="mb-meta-val">{booking.travel_date}</span>
                        </div>
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">👥 Số khách</span>
                          <span className="mb-meta-val">
                            {booking.num_adults} NL{booking.num_children > 0 ? ` + ${booking.num_children} TE` : ''}
                          </span>
                        </div>
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">📞 Liên hệ</span>
                          <span className="mb-meta-val">{booking.contact_phone}</span>
                        </div>
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">💰 Tổng tiền</span>
                          <span className="mb-meta-val mb-price">{fmt(booking.total_price)}</span>
                        </div>
                        <div className="mb-meta-item">
                          <span className="mb-meta-label">
                            {booking.status === 'pending' && booking.expires_at ? '⏱️ Hạn giữ chỗ' : '🕐 Đặt lúc'}
                          </span>
                          <span className="mb-meta-val">
                            {booking.status === 'pending' && booking.expires_at
                              ? new Date(booking.expires_at).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })
                              : (booking.created_at ? new Date(booking.created_at).toLocaleDateString('vi-VN') : 'Gần đây')}
                          </span>
                        </div>
                      </div>

                      {txn?.provider_txn_no && booking.payment_status === 'paid' && (
                        <div style={{ fontSize: 12, color: '#0369a1', marginTop: 6 }}>
                          🧾 Mã giao dịch VNPay: <strong>{txn.provider_txn_no}</strong>
                          {txn.bank_code ? ` · Ngân hàng ${txn.bank_code}` : ''}
                        </div>
                      )}

                      {booking.special_request && (
                        <div className="mb-special-req">
                          💬 <em>{booking.special_request}</em>
                        </div>
                      )}

                      {booking.status === 'cancelled' && booking.cancel_reason && (
                        <div style={{
                          marginTop: 8,
                          padding: '7px 10px',
                          borderRadius: 8,
                          background: '#fef2f2',
                          border: '1px solid #fecaca',
                          color: '#991b1b',
                          fontSize: 12.5,
                        }}>
                          ❌ <strong>Lý do huỷ:</strong> {booking.cancel_reason}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="mb-card-actions">
                    <Link to={`/tours/${booking.tour}`} className="mb-btn-outline">
                      Xem tour
                    </Link>
                    {booking.status === 'pending' && booking.payment_status !== 'paid' && (
                      <button
                        type="button"
                        disabled={payingBookingId === booking.id}
                        style={{
                          background: 'linear-gradient(135deg, #0284c7 0%, #2563eb 100%)',
                          color: '#fff',
                          border: 'none',
                          borderRadius: 8,
                          padding: '8px 14px',
                          fontSize: 13,
                          fontWeight: 600,
                          cursor: payingBookingId === booking.id ? 'not-allowed' : 'pointer',
                          opacity: payingBookingId === booking.id ? 0.65 : 1,
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 6
                        }}
                        onClick={() => handlePayWithVNPay(booking)}
                      >
                        {payingBookingId === booking.id ? '⏳ Đang chuyển sang VNPay Sandbox...' : '💳 Thanh toán thử qua VNPay'}
                      </button>
                    )}
                    {booking.status === 'completed' && (
                      <Link
                        to={`/tours/${booking.tour}#tdp-reviews`}
                        className="mb-btn-primary"
                        style={{ padding: '7px 14px', fontSize: 13, textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: 4 }}
                      >
                        ⭐ Viết đánh giá
                      </Link>
                    )}
                    {(booking.status === 'pending' || booking.status === 'confirmed') && (
                      <button
                        className="mb-btn-cancel"
                        onClick={() => openCancelModal(booking)}
                        disabled={cancelId === booking.id}
                      >
                        {cancelId === booking.id ? 'Đang huỷ…' : 'Huỷ booking'}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* CTA */}
        {!loading && !error && bookings.length > 0 && (
          <div className="mb-cta">
            <p>Muốn khám phá thêm điểm đến mới?</p>
            <Link to="/tours" className="mb-btn-primary">Đặt tour mới</Link>
          </div>
        )}
          </>
        )}
      </div>

      {/* ── Modal chọn lý do huỷ đơn ── */}
      {cancelTarget && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.6)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 9999,
            padding: 16,
          }}
          onClick={() => { if (!cancelId) setCancelTarget(null); }}
        >
          <div
            style={{
              background: '#ffffff',
              borderRadius: 16,
              maxWidth: 490,
              width: '100%',
              padding: 24,
              boxShadow: '0 20px 35px rgba(15, 23, 42, 0.22)',
              position: 'relative',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              disabled={Boolean(cancelId)}
              onClick={() => setCancelTarget(null)}
              style={{
                position: 'absolute',
                top: 14,
                right: 14,
                background: 'none',
                border: 'none',
                fontSize: 20,
                cursor: 'pointer',
                color: '#64748b',
              }}
            >
              ✕
            </button>

            <h3 style={{ margin: '0 0 6px', fontSize: 18, color: '#0f172a' }}>
              ❌ Xác nhận huỷ đơn #{cancelTarget.id} {cancelTarget.booking_code ? `(${cancelTarget.booking_code})` : ''}
            </h3>
            <p style={{ margin: '0 0 14px', fontSize: 13, color: '#64748b' }}>
              {cancelTarget.tour_title} · Ngày đi: <strong>{cancelTarget.travel_date}</strong>
            </p>

            {/* Chính sách áp dụng cho đúng đơn này */}
            <div style={{
              padding: '10px 12px',
              borderRadius: 10,
              fontSize: 12.5,
              lineHeight: 1.55,
              marginBottom: 14,
              background: cancelTarget.payment_status === 'paid' ? '#f3e8ff' : '#eff6ff',
              border: `1px solid ${cancelTarget.payment_status === 'paid' ? '#d8b4fe' : '#bfdbfe'}`,
              color: cancelTarget.payment_status === 'paid' ? '#5b21b6' : '#1e40af',
            }}>
              {cancelTarget.payment_status === 'paid' ? (
                <>
                  💰 <strong>Đơn đã thanh toán ({fmt(cancelTarget.total_price)}):</strong> Được hoàn tiền 100% nếu huỷ <strong>trước giờ khởi hành 24 giờ</strong>, hoặc trong <strong>30 phút ân hạn</strong> sau khi đặt (cách giờ xuất phát tối thiểu 2 giờ).
                </>
              ) : (
                <>
                  ℹ️ <strong>Đơn chưa thanh toán:</strong> Huỷ miễn phí bất cứ lúc nào trước giờ khởi hành và hệ thống sẽ nhả lại chỗ trống ngay lập tức.
                </>
              )}
            </div>

            <div style={{ fontSize: 13, fontWeight: 700, color: '#1e293b', marginBottom: 8 }}>
              Vui lòng chọn lý do huỷ đơn *
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 7, marginBottom: 12 }}>
              {CANCEL_PRESETS.map((preset) => (
                <label
                  key={preset}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    padding: '8px 11px',
                    borderRadius: 8,
                    border: `1.5px solid ${cancelPreset === preset ? '#ef4444' : '#e2e8f0'}`,
                    background: cancelPreset === preset ? '#fef2f2' : '#f8fafc',
                    fontSize: 13,
                    color: '#1e293b',
                    cursor: 'pointer',
                  }}
                >
                  <input
                    type="radio"
                    name="cancel_reason_preset"
                    checked={cancelPreset === preset}
                    onChange={() => { setCancelPreset(preset); setCancelModalErr(''); }}
                  />
                  <span>{preset}</span>
                </label>
              ))}
            </div>

            {cancelPreset === 'Khác' && (
              <div style={{ marginBottom: 12 }}>
                <textarea
                  rows={3}
                  maxLength={300}
                  placeholder="Nhập lý do cụ thể của bạn (tối đa 300 ký tự)..."
                  value={cancelCustom}
                  onChange={(e) => { setCancelCustom(e.target.value); setCancelModalErr(''); }}
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    padding: '9px 11px',
                    borderRadius: 8,
                    border: '1.5px solid #cbd5e1',
                    fontSize: 13,
                    fontFamily: 'inherit',
                  }}
                />
                <div style={{ textAlign: 'right', fontSize: 11, color: '#94a3b8' }}>
                  {cancelCustom.length}/300
                </div>
              </div>
            )}

            {cancelModalErr && (
              <div style={{
                background: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#dc2626',
                padding: '9px 12px',
                borderRadius: 8,
                fontSize: 12.5,
                lineHeight: 1.5,
                marginBottom: 12,
              }}>
                ⚠️ {cancelModalErr}
              </div>
            )}

            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button
                type="button"
                disabled={Boolean(cancelId)}
                onClick={() => setCancelTarget(null)}
                style={{
                  padding: '9px 16px',
                  borderRadius: 8,
                  border: '1px solid #cbd5e1',
                  background: '#ffffff',
                  color: '#334155',
                  fontSize: 13.5,
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Giữ lại đơn
              </button>
              <button
                type="button"
                disabled={Boolean(cancelId)}
                onClick={handleConfirmCancel}
                style={{
                  padding: '9px 18px',
                  borderRadius: 8,
                  border: 'none',
                  background: '#dc2626',
                  color: '#ffffff',
                  fontSize: 13.5,
                  fontWeight: 700,
                  cursor: cancelId ? 'not-allowed' : 'pointer',
                  opacity: cancelId ? 0.65 : 1,
                }}
              >
                {cancelId ? '⏳ Đang huỷ...' : '❌ Xác nhận huỷ đơn'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
