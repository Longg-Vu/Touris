import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import AdminLayout from '../../components/admin/AdminLayout';
import { adminBookingAPI, adminUserAPI } from '../../api/services';
import { useAuth } from '../../context/AuthContext';
import './AdminBookingsPage.css';

/* ─── Hằng số ─────────────────────────────────────────── */
const STATUS_OPTIONS = [
  { value: '',          label: 'Tất cả trạng thái' },
  { value: 'pending',   label: 'Chờ xác nhận'       },
  { value: 'confirmed', label: 'Đã xác nhận'         },
  { value: 'completed', label: 'Hoàn thành'          },
  { value: 'cancelled', label: 'Đã huỷ'             },
];

const STATUS_LABEL = {
  pending:   'Chờ xác nhận',
  confirmed: 'Đã xác nhận',
  completed: 'Hoàn thành',
  cancelled: 'Đã huỷ',
};

const PAYMENT_BADGE = {
  unpaid:         { label: 'Chưa TT',       bg: '#fef3c7', color: '#b45309', icon: '⏳' },
  pending:        { label: 'Chờ thanh toán', bg: '#e0f2fe', color: '#0369a1', icon: '🕒' },
  paid:           { label: 'Đã thanh toán', bg: '#dcfce7', color: '#15803d', icon: '💳' },
  refund_pending: { label: 'Chờ hoàn tiền', bg: '#f3e8ff', color: '#7c3aed', icon: '💸' },
  refunded:       { label: 'Đã hoàn tiền',  bg: '#ccfbf1', color: '#0f766e', icon: '✅' },
};

/* ─── Modal Chuyển HDV (Reassign) ─────────────────────── */
function ReassignModal({ booking, guides, onClose, onReassign, loading }) {
  const [selectedGuideId, setSelectedGuideId] = useState(
    booking?.assigned_guide_id ?? ''
  );

  if (!booking) return null;

  return (
    <div className="abm-modal-overlay" onClick={onClose}>
      <div className="abm-modal" style={{ maxWidth: 420 }} onClick={(e) => e.stopPropagation()}>
        <button className="abm-modal-close" onClick={onClose}>✕</button>

        <div className="abm-modal-header">
          <h2>🔄 Chuyển HDV phụ trách</h2>
        </div>

        <div className="abm-modal-body" style={{ padding: '1rem 1.5rem' }}>
          {/* Info đơn */}
          <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8, padding: '12px 14px', marginBottom: 16 }}>
            <div style={{ fontSize: 13, color: '#64748b', marginBottom: 4 }}>Đơn đặt</div>
            <div style={{ fontWeight: 700, color: '#0f172a', fontSize: 15 }}>
              #{booking.id} {booking.booking_code ? `(${booking.booking_code})` : ''}
            </div>
            <div style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>{booking.tour_title}</div>
          </div>

          {/* Hiện tại */}
          <div style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>
              HDV phụ trách hiện tại
            </div>
            <div style={{
              display: 'flex', alignItems: 'center', gap: 8,
              background: booking.assigned_guide_id ? '#eff6ff' : '#fef9c3',
              border: `1px solid ${booking.assigned_guide_id ? '#bfdbfe' : '#fde68a'}`,
              borderRadius: 8, padding: '8px 12px'
            }}>
              <span style={{ fontSize: 18 }}>{booking.assigned_guide_id ? '👤' : '⚠️'}</span>
              <span style={{ fontSize: 13.5, fontWeight: 600, color: booking.assigned_guide_id ? '#1e40af' : '#92400e' }}>
                {booking.assigned_guide_name || 'Chưa gán HDV'}
              </span>
            </div>
          </div>

          {/* Chọn HDV mới */}
          <div>
            <label style={{ fontSize: 12, fontWeight: 600, color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.05em', display: 'block', marginBottom: 6 }}>
              Chuyển sang HDV
            </label>
            <select
              value={selectedGuideId}
              onChange={(e) => setSelectedGuideId(e.target.value)}
              style={{
                width: '100%', padding: '10px 12px', border: '1.5px solid #e2e8f0',
                borderRadius: 8, fontSize: 14, color: '#1e293b',
                background: '#fff', cursor: 'pointer', outline: 'none'
              }}
            >
              <option value="">— Không gán HDV —</option>
              {guides.map(g => (
                <option key={g.id} value={g.id}>
                  {g.first_name ? `${g.first_name} ${g.last_name || ''}`.trim() : g.username}
                  {g.id === booking.assigned_guide_id ? ' (Hiện tại)' : ''}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="abm-modal-actions">
          <button
            className="abm-btn abm-btn-confirm"
            onClick={() => onReassign(booking.id, selectedGuideId || '')}
            disabled={loading}
          >
            {loading ? '...' : '🔄 Xác nhận chuyển HDV'}
          </button>
          <button className="abm-btn abm-btn-close" onClick={onClose}>Huỷ</button>
        </div>
      </div>
    </div>
  );
}

/* ─── Modal Huỷ đơn kèm Lý do (Admin / HDV) ───────────── */
const ADMIN_CANCEL_PRESETS = [
  'Khách hàng gọi điện yêu cầu huỷ đơn',
  'Khách đặt nhầm ngày / muốn đổi lịch khởi hành',
  'Đoàn không đủ số lượng tối thiểu để khởi hành',
  'Lý do thời tiết / bất khả kháng',
  'Khác',
];

function CancelBookingModal({ booking, onClose, onConfirmCancel, loading }) {
  const [preset, setPreset] = useState(ADMIN_CANCEL_PRESETS[0]);
  const [customReason, setCustomReason] = useState('');

  if (!booking) return null;
  const isPaid = booking.payment_status === 'paid';
  const finalReason = preset === 'Khác' ? customReason.trim() : preset;

  return (
    <div className="abm-modal-overlay" onClick={() => { if (!loading) onClose(); }}>
      <div className="abm-modal" style={{ maxWidth: 460 }} onClick={(e) => e.stopPropagation()}>
        <button className="abm-modal-close" onClick={onClose} disabled={loading}>✕</button>

        <div className="abm-modal-header">
          <h2>❌ Huỷ đơn #{booking.id} {booking.booking_code ? `(${booking.booking_code})` : ''}</h2>
        </div>

        <div className="abm-modal-body" style={{ padding: '1rem 1.5rem' }}>
          <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8, padding: '10px 12px', marginBottom: 12, fontSize: 13 }}>
            <div style={{ fontWeight: 700, color: '#0f172a' }}>{booking.tour_title}</div>
            <div style={{ color: '#475569', marginTop: 3 }}>
              Khách: <strong>{booking.contact_name}</strong> ({booking.contact_phone}) · Ngày đi: <strong>{new Date(booking.travel_date).toLocaleDateString('vi-VN')}</strong>
            </div>
          </div>

          <div style={{
            padding: '9px 12px',
            borderRadius: 8,
            fontSize: 12.5,
            marginBottom: 12,
            background: isPaid ? '#f3e8ff' : '#eff6ff',
            border: `1px solid ${isPaid ? '#d8b4fe' : '#bfdbfe'}`,
            color: isPaid ? '#5b21b6' : '#1e40af',
          }}>
            {isPaid
              ? `💸 Đơn này ĐÃ THANH TOÁN (${Number(booking.total_price).toLocaleString('vi-VN')} ₫). Khi huỷ, hệ thống sẽ tự chuyển sang trạng thái "Chờ hoàn tiền" để đối soát.`
              : 'ℹ️ Đơn này CHƯA thanh toán. Khi huỷ sẽ tự nhả chỗ trống và không phát sinh hoàn tiền.'}
          </div>

          <label style={{ fontSize: 12.5, fontWeight: 700, color: '#334155', display: 'block', marginBottom: 6 }}>
            Lý do huỷ đơn *
          </label>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 10 }}>
            {ADMIN_CANCEL_PRESETS.map((opt) => (
              <label
                key={opt}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '7px 10px',
                  borderRadius: 8,
                  border: `1.5px solid ${preset === opt ? '#ef4444' : '#e2e8f0'}`,
                  background: preset === opt ? '#fef2f2' : '#f8fafc',
                  fontSize: 13,
                  cursor: 'pointer',
                }}
              >
                <input
                  type="radio"
                  name="admin_cancel_reason"
                  checked={preset === opt}
                  onChange={() => setPreset(opt)}
                />
                <span>{opt}</span>
              </label>
            ))}
          </div>

          {preset === 'Khác' && (
            <textarea
              rows={3}
              maxLength={300}
              placeholder="Nhập lý do huỷ cụ thể (tối đa 300 ký tự)..."
              value={customReason}
              onChange={(e) => setCustomReason(e.target.value)}
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '8px 10px',
                borderRadius: 8,
                border: '1.5px solid #cbd5e1',
                fontSize: 13,
                fontFamily: 'inherit',
              }}
            />
          )}
        </div>

        <div className="abm-modal-actions">
          <button
            className="abm-btn abm-btn-cancel"
            onClick={() => onConfirmCancel(booking.id, finalReason)}
            disabled={loading || (preset === 'Khác' && !customReason.trim())}
          >
            {loading ? '...' : '❌ Xác nhận huỷ đơn'}
          </button>
          <button className="abm-btn abm-btn-close" onClick={onClose} disabled={loading}>Đóng</button>
        </div>
      </div>
    </div>
  );
}

/* ─── Modal Xem chi tiết đơn ──────────────────────────── */
function BookingDetailModal({ booking, onClose, onConfirm, onComplete, onCancel, onMarkRefunded, onOpenReassign, actionLoading, isAdmin }) {
  if (!booking) return null;

  const canConfirm    = booking.status === 'pending';
  const canComplete   = booking.status === 'confirmed';
  const canCancel     = booking.status !== 'cancelled' && booking.status !== 'completed';
  const canMarkRefund = isAdmin && booking.payment_status === 'refund_pending';
  const payBadge      = PAYMENT_BADGE[booking.payment_status] || PAYMENT_BADGE.unpaid;
  const txn           = booking.latest_transaction;

  // Kiểm tra xem đơn đã bị reassign (assigned_guide khác tour.guide)
  const isReassigned = booking.assigned_guide_id && booking.tour_guide_id &&
    booking.assigned_guide_id !== booking.tour_guide_id;

  return (
    <div className="abm-modal-overlay" onClick={onClose}>
      <div className="abm-modal" onClick={(e) => e.stopPropagation()}>
        <button className="abm-modal-close" onClick={onClose}>✕</button>

        <div className="abm-modal-header">
          <h2>Chi tiết đơn đặt #{booking.id} {booking.booking_code ? `(${booking.booking_code})` : ''}</h2>
          <span className={`abm-status-badge abm-status-${booking.status}`}>
            {STATUS_LABEL[booking.status]}
          </span>
        </div>

        <div className="abm-modal-body">
          {/* Thông tin tour */}
          <div className="abm-modal-section">
            <h4>🗺️ Thông tin tour</h4>
            <div className="abm-modal-tour">
              {booking.tour_thumbnail && (
                <img src={booking.tour_thumbnail} alt={booking.tour_title} />
              )}
              <div>
                <div className="abm-modal-tour-name">{booking.tour_title}</div>
                <div className="abm-modal-tour-meta">
                  Ngày khởi hành: <strong>{new Date(booking.travel_date).toLocaleDateString('vi-VN')}</strong>
                </div>
                <div className="abm-modal-tour-meta">
                  Người lớn: <strong>{booking.num_adults}</strong>
                  {booking.num_children > 0 && ` · Trẻ em: `}
                  {booking.num_children > 0 && <strong>{booking.num_children}</strong>}
                </div>
              </div>
            </div>
          </div>

          {/* HDV phụ trách */}
          <div className="abm-modal-section">
            <h4>🧭 HDV phụ trách đơn này</h4>
            <div style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
              background: booking.assigned_guide_id ? '#eff6ff' : '#fef9c3',
              border: `1px solid ${booking.assigned_guide_id ? '#bfdbfe' : '#fde68a'}`,
              borderRadius: 10, padding: '10px 14px', gap: 10
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 20 }}>{booking.assigned_guide_id ? '👤' : '⚠️'}</span>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14, color: booking.assigned_guide_id ? '#1e40af' : '#92400e' }}>
                    {booking.assigned_guide_name || 'Chưa gán HDV'}
                  </div>
                  {isReassigned && (
                    <div style={{ fontSize: 11.5, color: '#64748b', marginTop: 2 }}>
                      ℹ️ Đã chuyển (HDV tour gốc: {booking.tour_guide_name})
                    </div>
                  )}
                  {!booking.assigned_guide_id && booking.tour_guide_name && (
                    <div style={{ fontSize: 11.5, color: '#92400e', marginTop: 2 }}>
                      HDV tour: {booking.tour_guide_name} (chưa gán vào đơn)
                    </div>
                  )}
                </div>
              </div>
              {isAdmin && (
                <button
                  className="abm-btn"
                  style={{ background: '#e0f2fe', color: '#0369a1', padding: '6px 12px', fontSize: 12.5 }}
                  onClick={() => { onClose(); onOpenReassign(booking); }}
                >
                  🔄 Chuyển HDV
                </button>
              )}
            </div>
          </div>

          {/* Thông tin khách */}
          <div className="abm-modal-section">
            <h4>👤 Khách hàng</h4>
            <div className="abm-modal-grid">
              <div className="abm-modal-field">
                <label>Họ tên liên hệ</label>
                <span>{booking.contact_name}</span>
              </div>
              <div className="abm-modal-field">
                <label>Số điện thoại</label>
                <span>
                  <a href={`tel:${booking.contact_phone}`} style={{ color: '#0284c7', textDecoration: 'none' }}>
                    {booking.contact_phone}
                  </a>
                </span>
              </div>
              <div className="abm-modal-field">
                <label>Email</label>
                <span>{booking.contact_email}</span>
              </div>
              <div className="abm-modal-field">
                <label>Tài khoản hệ thống</label>
                <span>
                  {booking.is_guest ? '👤 Khách vãng lai' : `${booking.customer_name} (${booking.customer_email || '—'})`}
                </span>
              </div>
            </div>
            {booking.special_request && (
              <div className="abm-modal-special">
                <label>Yêu cầu đặc biệt / Ghi chú</label>
                <p>{booking.special_request}</p>
              </div>
            )}
            {booking.status === 'cancelled' && booking.cancel_reason && (
              <div style={{
                marginTop: 10,
                padding: '9px 12px',
                borderRadius: 8,
                background: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#991b1b',
                fontSize: 13,
              }}>
                <strong>❌ Lý do huỷ đơn:</strong> {booking.cancel_reason}
                {booking.cancelled_at && (
                  <div style={{ fontSize: 11.5, color: '#b91c1c', marginTop: 3 }}>
                    Huỷ lúc: {new Date(booking.cancelled_at).toLocaleString('vi-VN')}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Giá tiền & Giao dịch thanh toán */}
          <div className="abm-modal-section">
            <h4 style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <span>💰 Thanh toán</span>
              <span style={{
                fontSize: 12,
                fontWeight: 700,
                padding: '3px 10px',
                borderRadius: 999,
                background: payBadge.bg,
                color: payBadge.color,
              }}>
                {payBadge.icon} {booking.payment_method === 'cash' && booking.payment_status === 'pending'
                  ? 'Chờ thu tiền mặt'
                  : payBadge.label}
              </span>
            </h4>
            <div className="abm-modal-pricing">
              <div className="abm-modal-pricing-row">
                <span>Giá người lớn × {booking.num_adults}</span>
                <span>{(Number(booking.price_adult) * booking.num_adults).toLocaleString('vi-VN')} ₫</span>
              </div>
              {booking.num_children > 0 && (
                <div className="abm-modal-pricing-row">
                  <span>Giá trẻ em × {booking.num_children}</span>
                  <span>{(Number(booking.price_child) * booking.num_children).toLocaleString('vi-VN')} ₫</span>
                </div>
              )}
              <div className="abm-modal-pricing-row abm-total">
                <span>Tổng tiền</span>
                <span>{Number(booking.total_price).toLocaleString('vi-VN')} ₫</span>
              </div>
              {booking.payment_method_display && (
                <div className="abm-modal-pricing-row" style={{ fontSize: 12.5, color: '#475569' }}>
                  <span>Phương thức</span>
                  <strong>{booking.payment_method_display}{txn?.bank_code ? ` (${txn.bank_code})` : ''}</strong>
                </div>
              )}
              {txn?.provider_txn_no && (
                <div className="abm-modal-pricing-row" style={{ fontSize: 12.5, color: '#0369a1' }}>
                  <span>Mã giao dịch VNPay</span>
                  <strong style={{ fontFamily: 'monospace' }}>{txn.provider_txn_no}</strong>
                </div>
              )}
              {booking.paid_at && (
                <div className="abm-modal-pricing-row" style={{ fontSize: 12.5, color: '#15803d' }}>
                  <span>Thời điểm thanh toán</span>
                  <span>{new Date(booking.paid_at).toLocaleString('vi-VN')}</span>
                </div>
              )}
              {booking.status === 'pending' && booking.expires_at && (
                <div className="abm-modal-pricing-row" style={{ fontSize: 12.5, color: '#b45309' }}>
                  <span>Hạn giữ chỗ</span>
                  <span>{new Date(booking.expires_at).toLocaleString('vi-VN')}</span>
                </div>
              )}
            </div>
          </div>

          {/* Thời gian */}
          <div className="abm-modal-section abm-modal-times">
            <span>Đặt lúc: {new Date(booking.created_at).toLocaleString('vi-VN')}</span>
            <span>Cập nhật: {new Date(booking.updated_at).toLocaleString('vi-VN')}</span>
          </div>
        </div>

        {/* Actions */}
        <div className="abm-modal-actions">
          {canConfirm && (
            <button
              className="abm-btn abm-btn-confirm"
              onClick={() => onConfirm(booking.id)}
              disabled={actionLoading}
            >
              {actionLoading ? '...' : (booking.payment_method === 'cash' ? '💵 Xác nhận thu tiền mặt' : '✅ Xác nhận đơn')}
            </button>
          )}
          {canMarkRefund && (
            <button
              className="abm-btn abm-btn-complete"
              style={{ background: '#7c3aed' }}
              onClick={() => onMarkRefunded(booking.id)}
              disabled={actionLoading}
            >
              {actionLoading ? '...' : '💸 Đánh dấu đã hoàn tiền'}
            </button>
          )}
          {canComplete && (
            <button
              className="abm-btn abm-btn-complete"
              onClick={() => onComplete(booking.id)}
              disabled={actionLoading}
            >
              {actionLoading ? '...' : '🏁 Hoàn thành tour'}
            </button>
          )}
          {canCancel && (
            <button
              className="abm-btn abm-btn-cancel"
              onClick={() => { onClose(); onCancel(booking); }}
              disabled={actionLoading}
            >
              {actionLoading ? '...' : '❌ Huỷ đơn'}
            </button>
          )}
          <button className="abm-btn abm-btn-close" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}

/* ─── Main Component ────────────────────────────────────── */
function AdminBookingsPage() {
  const { isAdmin } = useAuth();
  const [searchParams] = useSearchParams();
  const [bookings, setBookings]                   = useState([]);
  const [loading, setLoading]                     = useState(true);
  const [error, setError]                         = useState('');
  const [search, setSearch]                       = useState(searchParams.get('search') || '');
  const [statusFilter, setStatusFilter]           = useState(searchParams.get('status') || '');
  const [paymentStatusFilter, setPaymentStatusFilter] = useState(searchParams.get('payment_status') || '');
  const [guideFilter, setGuideFilter]             = useState('');   // chỉ Admin dùng
  const [selected, setSelected]                   = useState(null); // modal chi tiết
  const [reassignTarget, setReassignTarget]       = useState(null); // modal reassign
  const [cancelTarget, setCancelTarget]           = useState(null); // modal nhập lý do huỷ
  const [actionLoading, setActionLoading]         = useState(false);
  const [toast, setToast]                         = useState('');
  const [guides, setGuides]                       = useState([]);   // danh sách HDV

  // Đồng bộ khi bấm từ Chuông thông báo / Dashboard sang trang Quản lý đơn
  useEffect(() => {
    const urlStatus = searchParams.get('status');
    const urlPayStatus = searchParams.get('payment_status');
    const urlSearch = searchParams.get('search');
    if (urlPayStatus !== null) {
      setPaymentStatusFilter(urlPayStatus);
      setStatusFilter('');
      setPage(1);
    } else if (urlStatus !== null) {
      setStatusFilter(urlStatus);
      setPaymentStatusFilter('');
      setPage(1);
    }
    if (urlSearch !== null) {
      setSearch(urlSearch);
      setPage(1);
    }
  }, [searchParams]);

  // Phân trang & Đếm trạng thái
  const [page, setPage]                 = useState(1);
  const [totalCount, setTotalCount]     = useState(0);
  const PAGE_SIZE                       = 15;
  const totalPages                      = Math.ceil(totalCount / PAGE_SIZE) || 1;
  const [statusCounts, setStatusCounts] = useState({});

  /* ── Fetch danh sách HDV (chỉ Admin) ──────────────── */
  useEffect(() => {
    if (isAdmin) {
      adminUserAPI.getGuides()
        .then(res => setGuides(res.data?.results ?? res.data ?? []))
        .catch(() => {});
    }
  }, [isAdmin]);

  /* ── Fetch thống kê trạng thái (toàn bộ, không bị chia trang) ── */
  const fetchStatusCounts = useCallback(async () => {
    try {
      const params = {};
      if (search) params.search = search;
      if (isAdmin && guideFilter) params.guide = guideFilter;
      const res = await adminBookingAPI.getStatusCounts(params);
      setStatusCounts(res.data || {});
    } catch {
      // Fallback im lặng nếu lỗi mạng
    }
  }, [search, guideFilter, isAdmin]);

  useEffect(() => {
    const timer = setTimeout(() => fetchStatusCounts(), 300);
    return () => clearTimeout(timer);
  }, [fetchStatusCounts]);

  /* ── Fetch dữ liệu danh sách đơn ───────────────────── */
  const fetchBookings = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (statusFilter)        params.status         = statusFilter;
      if (paymentStatusFilter) params.payment_status = paymentStatusFilter;
      if (search)              params.search         = search;
      if (isAdmin && guideFilter) params.guide       = guideFilter;

      const res = await adminBookingAPI.getAll(params);
      if (res.data?.results !== undefined) {
        setBookings(res.data.results);
        setTotalCount(res.data.count || 0);
      } else {
        setBookings(res.data || []);
        setTotalCount(Array.isArray(res.data) ? res.data.length : 0);
      }
    } catch (err) {
      console.error(err);
      setError('Không thể tải danh sách đơn. Vui lòng thử lại.');
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, paymentStatusFilter, guideFilter, isAdmin]);

  useEffect(() => {
    const timer = setTimeout(() => fetchBookings(), 300);
    return () => clearTimeout(timer);
  }, [fetchBookings]);

  /* ── Handler chuyển bộ lọc (tự động về trang 1) ───── */
  const handleSearchChange = (e) => {
    setSearch(e.target.value);
    setPage(1);
  };

  const handleSearchClear = () => {
    setSearch('');
    setPage(1);
  };

  const handleStatusChange = (val) => {
    setStatusFilter(val);
    setPaymentStatusFilter('');
    setPage(1);
  };

  const handleRefundPendingTab = () => {
    setStatusFilter('');
    setPaymentStatusFilter('refund_pending');
    setPage(1);
  };

  const handleGuideChange = (e) => {
    setGuideFilter(e.target.value);
    setPage(1);
  };

  /* ── Toast helper ─────────────────────────────────── */
  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 3500);
  };

  /* ── Actions ──────────────────────────────────────── */
  const handleAction = async (id, actionFn, msg) => {
    setActionLoading(true);
    try {
      await actionFn(id);
      showToast(msg);
      setSelected(null);
      fetchBookings();
      fetchStatusCounts();
    } catch (err) {
      showToast(err.response?.data?.detail || 'Có lỗi xảy ra. Vui lòng thử lại.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleConfirm      = (id) => handleAction(id, adminBookingAPI.confirm,      '✅ Đã xác nhận thu tiền & duyệt đơn!');
  const handleComplete     = (id) => handleAction(id, adminBookingAPI.complete,     '🏁 Tour đã hoàn thành!');
  const handleMarkRefunded = (id) => handleAction(id, adminBookingAPI.markRefunded, '💸 Đã đánh dấu hoàn tiền & gửi email cho khách!');

  const handleConfirmCancelWithReason = async (id, reason) => {
    setActionLoading(true);
    try {
      await adminBookingAPI.cancel(id, { reason });
      showToast('❌ Đã huỷ đơn và gửi thông báo cho khách!');
      setCancelTarget(null);
      setSelected(null);
      fetchBookings();
      fetchStatusCounts();
    } catch (err) {
      showToast(err.response?.data?.detail || 'Huỷ đơn thất bại. Vui lòng thử lại.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleReassign = async (bookingId, guideId) => {
    setActionLoading(true);
    try {
      await adminBookingAPI.reassign(bookingId, guideId !== '' ? guideId : null);
      showToast('🔄 Đã chuyển HDV phụ trách thành công!');
      setReassignTarget(null);
      fetchBookings();
      fetchStatusCounts();
    } catch (err) {
      showToast(err.response?.data?.detail || 'Không thể chuyển HDV. Vui lòng thử lại.');
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <AdminLayout title={isAdmin ? '📋 Quản lý đơn đặt tour (Toàn hệ thống)' : '📋 Đơn đặt các tour bạn phụ trách'}>

      {/* Toast */}
      {toast && <div className="abm-toast">{toast}</div>}

      {/* ── Banner mô tả vai trò (chỉ HDV) ─────────────── */}
      {!isAdmin && (
        <div style={{
          background: 'linear-gradient(135deg, #eff6ff 0%, #e0f2fe 100%)',
          border: '1px solid #bfdbfe',
          borderRadius: 10,
          padding: '12px 16px',
          marginBottom: 16,
          fontSize: 13.5,
          color: '#1e40af',
          display: 'flex',
          alignItems: 'center',
          gap: 10,
        }}>
          <span style={{ fontSize: 20 }}>🧭</span>
          <span>
            Bạn đang xem các đơn đặt thuộc <strong>tour bạn phụ trách</strong>.
            Bạn có thể <strong>Xác nhận</strong> (khi khách đã thanh toán tiền mặt tại văn phòng), <strong>Hoàn thành</strong> sau khi dẫn tour, hoặc <strong>Huỷ</strong> nếu khách yêu cầu.
          </span>
        </div>
      )}

      {/* ── Bộ lọc ────────────────────────────────────── */}
      <div className="abm-filter-bar">
        <div className="abm-search-wrap">
          <span className="abm-search-icon">🔍</span>
          <input
            className="abm-search"
            type="text"
            placeholder={isAdmin ? 'Tìm theo tên khách, SĐT, email, tên tour, mã đơn...' : 'Tìm khách, SĐT, tên tour của bạn...'}
            value={search}
            onChange={handleSearchChange}
          />
          {search && (
            <button className="abm-search-clear" onClick={handleSearchClear}>✕</button>
          )}
        </div>

        {/* Lọc theo HDV – chỉ Admin */}
        {isAdmin && guides.length > 0 && (
          <select
            value={guideFilter}
            onChange={handleGuideChange}
            style={{
              padding: '0.65rem 1rem',
              border: '1.5px solid #e2e8f0',
              borderRadius: '0.5rem',
              fontSize: '0.875rem',
              color: '#1e293b',
              background: '#fff',
              cursor: 'pointer',
              minWidth: 180,
            }}
          >
            <option value="">👥 Tất cả HDV</option>
            {guides.map(g => (
              <option key={g.id} value={g.id}>
                {g.first_name ? `${g.first_name} ${g.last_name || ''}`.trim() : g.username}
              </option>
            ))}
          </select>
        )}

        <div className="abm-status-tabs">
          {STATUS_OPTIONS.map((opt) => {
            const count = opt.value ? statusCounts[opt.value] : statusCounts['all'];
            return (
              <button
                key={opt.value}
                className={`abm-status-tab ${!paymentStatusFilter && statusFilter === opt.value ? 'active' : ''}`}
                onClick={() => handleStatusChange(opt.value)}
              >
                {opt.label}
                {count !== undefined && count > 0 && (
                  <span className="abm-tab-count">{count}</span>
                )}
              </button>
            );
          })}
          <button
            type="button"
            className={`abm-status-tab ${paymentStatusFilter === 'refund_pending' ? 'active' : ''}`}
            onClick={handleRefundPendingTab}
            style={
              paymentStatusFilter === 'refund_pending'
                ? { background: '#7c3aed', borderColor: '#7c3aed', color: '#fff' }
                : (statusCounts.refund_pending > 0 ? { borderColor: '#d8b4fe', color: '#7c3aed', background: '#faf5ff' } : undefined)
            }
          >
            💸 Chờ hoàn tiền
            {statusCounts.refund_pending > 0 && (
              <span
                className="abm-tab-count"
                style={paymentStatusFilter === 'refund_pending' ? { background: 'rgba(255,255,255,0.25)', color: '#fff' } : { background: '#7c3aed', color: '#fff' }}
              >
                {statusCounts.refund_pending}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* ── Error ─────────────────────────────────────── */}
      {error && <div className="abm-error">⚠️ {error}</div>}

      {/* ── Loading ───────────────────────────────────── */}
      {loading && (
        <div className="abm-loading">
          <div className="abm-spinner" />
          <span>Đang tải...</span>
        </div>
      )}

      {/* ── Bảng đơn hàng ─────────────────────────────── */}
      {!loading && !error && (
        <>
          <div className="abm-table-wrap">
            <table className="abm-table">
              <thead>
                <tr>
                  <th>#ID</th>
                  <th>Khách hàng</th>
                  <th>Tour</th>
                  <th>Ngày đi</th>
                  <th>Khách</th>
                  <th>Tổng tiền</th>
                  {isAdmin && <th>HDV phụ trách</th>}
                  <th>Ngày đặt</th>
                  <th>Thanh toán</th>
                  <th>Trạng thái</th>
                  <th>Hành động</th>
                </tr>
              </thead>
              <tbody>
                {bookings.length === 0 ? (
                  <tr>
                    <td colSpan={isAdmin ? 11 : 10} className="abm-empty">
                      <div>
                        <div className="abm-empty-icon">📭</div>
                        <div>
                          {isAdmin
                            ? 'Không tìm thấy đơn nào phù hợp'
                            : 'Bạn chưa có đơn nào thuộc tour mình phụ trách'}
                        </div>
                      </div>
                    </td>
                  </tr>
                ) : (
                  bookings.map((b) => (
                    <tr key={b.id} className="abm-row">
                      <td className="abm-td-id">
                        <div style={{ fontWeight: 700 }}>#{b.id}</div>
                        {b.booking_code && (
                          <div style={{ fontSize: '0.72rem', color: '#6366f1', fontWeight: 600 }}>
                            {b.booking_code}
                          </div>
                        )}
                      </td>
                      <td>
                        <div className="abm-td-customer">
                          <strong>{b.contact_name}</strong>
                          <span>
                            <a href={`tel:${b.contact_phone}`} style={{ color: '#0284c7', textDecoration: 'none' }}>
                              {b.contact_phone}
                            </a>
                          </span>
                          {b.is_guest && (
                            <span style={{ fontSize: '0.7rem', color: '#d97706', fontWeight: 600, background: '#fef3c7', padding: '1px 6px', borderRadius: 4, width: 'fit-content' }}>
                              👤 Vãng lai
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="abm-td-tour" title={b.tour_title}>
                        {b.tour_title}
                      </td>
                      <td className="abm-td-date">
                        {new Date(b.travel_date).toLocaleDateString('vi-VN')}
                      </td>
                      <td className="abm-td-guests">
                        {b.num_adults} NL
                        {b.num_children > 0 && ` + ${b.num_children} TE`}
                      </td>
                      <td className="abm-td-price">
                        {Number(b.total_price).toLocaleString('vi-VN')} ₫
                      </td>

                      {/* Cột HDV – chỉ Admin */}
                      {isAdmin && (
                        <td>
                          {b.assigned_guide_name ? (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                              <span style={{
                                fontSize: '0.8rem', fontWeight: 600,
                                color: '#1e40af', background: '#eff6ff',
                                padding: '2px 8px', borderRadius: 6, display: 'inline-block'
                              }}>
                                👤 {b.assigned_guide_name}
                              </span>
                              {/* Badge nếu đã reassign */}
                              {b.assigned_guide_id && b.tour_guide_id && b.assigned_guide_id !== b.tour_guide_id && (
                                <span style={{ fontSize: '0.65rem', color: '#7c3aed', fontWeight: 500 }}>
                                  ↩ Đã chuyển
                                </span>
                              )}
                            </div>
                          ) : (
                            <span style={{
                              fontSize: '0.78rem', color: '#92400e',
                              background: '#fef9c3', padding: '2px 8px',
                              borderRadius: 6, display: 'inline-block', fontWeight: 600
                            }}>
                              ⚠️ Chưa gán
                            </span>
                          )}
                        </td>
                      )}

                      <td className="abm-td-created">
                        {new Date(b.created_at).toLocaleDateString('vi-VN')}
                      </td>
                      <td>
                        {(() => {
                          const pb = PAYMENT_BADGE[b.payment_status] || PAYMENT_BADGE.unpaid;
                          const txn = b.latest_transaction;
                          const label = b.payment_method === 'cash' && b.payment_status === 'pending'
                            ? 'Chờ thu tiền mặt'
                            : pb.label;
                          return (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                              <span style={{
                                fontSize: '0.73rem',
                                fontWeight: 700,
                                padding: '2px 8px',
                                borderRadius: 999,
                                background: pb.bg,
                                color: pb.color,
                                width: 'fit-content',
                                whiteSpace: 'nowrap',
                              }}>
                                {pb.icon} {label}
                              </span>
                              {b.payment_method && (
                                <span style={{ fontSize: '0.7rem', color: '#64748b' }}>
                                  {b.payment_method === 'vnpay'
                                    ? `VNPay${txn?.bank_code ? ` · ${txn.bank_code}` : ''}`
                                    : (b.payment_method === 'cash' ? 'Tiền mặt VP' : b.payment_method_display)}
                                </span>
                              )}
                              {txn?.provider_txn_no && (
                                <span style={{ fontSize: '0.68rem', color: '#0369a1', fontFamily: 'monospace' }}>
                                  GD: {txn.provider_txn_no}
                                </span>
                              )}
                            </div>
                          );
                        })()}
                      </td>
                      <td>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                          <span className={`abm-status-badge abm-status-${b.status}`}>
                            {STATUS_LABEL[b.status]}
                          </span>
                          {b.status === 'cancelled' && b.cancel_reason && (
                            <span
                              title={b.cancel_reason}
                              style={{
                                fontSize: '0.68rem',
                                color: '#991b1b',
                                maxWidth: 140,
                                whiteSpace: 'nowrap',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                              }}
                            >
                              {b.cancel_reason}
                            </span>
                          )}
                        </div>
                      </td>
                      <td>
                        <div className="abm-actions-cell">
                          {/* Xem chi tiết */}
                          <button
                            className="abm-action-btn abm-action-view"
                            onClick={() => setSelected(b)}
                            title="Xem chi tiết"
                          >
                            👁️
                          </button>
                          {/* Xác nhận nhanh / Thu tiền mặt */}
                          {b.status === 'pending' && (
                            <button
                              className="abm-action-btn abm-action-confirm"
                              onClick={() => handleConfirm(b.id)}
                              title={b.payment_method === 'cash' ? 'Xác nhận đã thu tiền mặt' : 'Xác nhận đơn'}
                            >
                              {b.payment_method === 'cash' ? '💵' : '✅'}
                            </button>
                          )}
                          {/* Đánh dấu đã hoàn tiền – chỉ Admin */}
                          {isAdmin && b.payment_status === 'refund_pending' && (
                            <button
                              className="abm-action-btn"
                              style={{ background: '#f3e8ff', color: '#7c3aed', border: '1px solid #ddd6fe' }}
                              onClick={() => handleMarkRefunded(b.id)}
                              title="Đánh dấu đã hoàn tiền cho khách"
                            >
                              💸
                            </button>
                          )}
                          {/* Hoàn thành nhanh */}
                          {b.status === 'confirmed' && (
                            <button
                              className="abm-action-btn abm-action-complete"
                              onClick={() => handleComplete(b.id)}
                              title="Hoàn thành tour"
                            >
                              🏁
                            </button>
                          )}
                          {/* Huỷ nhanh (mở modal chọn lý do) */}
                          {b.status !== 'cancelled' && b.status !== 'completed' && (
                            <button
                              className="abm-action-btn abm-action-cancel"
                              onClick={() => setCancelTarget(b)}
                              title="Huỷ đơn"
                            >
                              ❌
                            </button>
                          )}
                          {/* Chuyển HDV – chỉ Admin */}
                          {isAdmin && (
                            <button
                              className="abm-action-btn"
                              style={{ background: '#e0f2fe', color: '#0369a1', border: '1px solid #bae6fd' }}
                              onClick={() => setReassignTarget(b)}
                              title="Chuyển HDV phụ trách"
                            >
                              🔄
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* ── Thanh phân trang ─────────────────────────────── */}
          <div className="abm-pagination-bar">
            <div className="abm-pagination-info">
              Hiển thị <strong>{bookings.length}</strong> / <strong>{totalCount}</strong> đơn
              {totalPages > 1 && ` (Trang ${page}/${totalPages})`}
              {isAdmin && guideFilter && guides.length > 0 && (
                <span style={{ marginLeft: 8, color: '#64748b' }}>
                  · Đang lọc theo HDV: <strong>
                    {(() => {
                      const g = guides.find(g => String(g.id) === String(guideFilter));
                      return g ? (g.first_name ? `${g.first_name} ${g.last_name || ''}`.trim() : g.username) : '—';
                    })()}
                  </strong>
                </span>
              )}
            </div>

            {totalPages > 1 && (
              <div className="abm-pagination-btns">
                <button
                  className="abm-page-btn"
                  onClick={() => setPage(1)}
                  disabled={page === 1}
                  title="Trang đầu"
                >
                  «
                </button>
                <button
                  className="abm-page-btn"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  title="Trang trước"
                >
                  ‹ Trước
                </button>

                {/* Số trang với dấu ba chấm */}
                {Array.from({ length: totalPages }, (_, i) => i + 1)
                  .filter((p) => p === 1 || p === totalPages || Math.abs(p - page) <= 2)
                  .reduce((acc, p, idx, arr) => {
                    if (idx > 0 && p - arr[idx - 1] > 1) acc.push('...');
                    acc.push(p);
                    return acc;
                  }, [])
                  .map((p, i) =>
                    p === '...' ? (
                      <span key={`ellipsis-${i}`} className="abm-page-ellipsis">…</span>
                    ) : (
                      <button
                        key={p}
                        className={`abm-page-btn abm-page-num ${page === p ? 'active' : ''}`}
                        onClick={() => setPage(p)}
                      >
                        {p}
                      </button>
                    )
                  )}

                <button
                  className="abm-page-btn"
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  title="Trang sau"
                >
                  Sau ›
                </button>
                <button
                  className="abm-page-btn"
                  onClick={() => setPage(totalPages)}
                  disabled={page === totalPages}
                  title="Trang cuối"
                >
                  »
                </button>
              </div>
            )}
          </div>
        </>
      )}

      {/* ── Modal chi tiết ────────────────────────────── */}
      <BookingDetailModal
        booking={selected}
        onClose={() => setSelected(null)}
        onConfirm={handleConfirm}
        onComplete={handleComplete}
        onCancel={(b) => setCancelTarget(b)}
        onMarkRefunded={handleMarkRefunded}
        onOpenReassign={(b) => setReassignTarget(b)}
        actionLoading={actionLoading}
        isAdmin={isAdmin}
      />

      {/* ── Modal Huỷ đơn kèm lý do ───────────────────── */}
      <CancelBookingModal
        booking={cancelTarget}
        onClose={() => setCancelTarget(null)}
        onConfirmCancel={handleConfirmCancelWithReason}
        loading={actionLoading}
      />

      {/* ── Modal Chuyển HDV ──────────────────────────── */}
      {isAdmin && (
        <ReassignModal
          booking={reassignTarget}
          guides={guides}
          onClose={() => setReassignTarget(null)}
          onReassign={handleReassign}
          loading={actionLoading}
        />
      )}
    </AdminLayout>
  );
}

export default AdminBookingsPage;
