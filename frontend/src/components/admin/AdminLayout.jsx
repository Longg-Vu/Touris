import { useRef, useState } from 'react';
import { NavLink, useNavigate, Navigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import NotificationBell from './NotificationBell';
import './AdminLayout.css';

/**
 * AdminLayout – Sidebar layout bọc ngoài tất cả trang Admin.
 * Render: Sidebar bên trái + Content bên phải.
 * Tự redirect về trang chủ nếu không phải Admin/Staff.
 */
function AdminLayout({ children, title }) {
  const { user, isAdmin, canAccessAdmin, loading } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuToggleRef = useRef(null);
  const menuCloseRef = useRef(null);

  function closeMenu() {
    setMenuOpen(false);
    menuToggleRef.current?.focus();
  }

  // Đang tải thông tin user → chưa biết quyền, chờ
  if (loading) return null;

  // Nếu không phải admin hoặc staff → redirect
  if (!canAccessAdmin) {
    return <Navigate to="/" replace />;
  }

  const displayName = user?.first_name
    ? `${user.first_name} ${user.last_name || ''}`.trim()
    : user?.username || (isAdmin ? 'Admin' : 'Nhân viên');

  const navItems = isAdmin
    ? [
        { to: '/admin',               icon: '📊', label: 'Tổng quan', end: true },
        { to: '/admin/tours',         icon: '🗺️', label: 'Quản lý Tour' },
        { to: '/admin/bookings',      icon: '📋', label: 'Quản lý đơn đặt' },
        { to: '/admin/consultations', icon: '📞', label: 'Yêu cầu tư vấn' },
        { to: '/admin/chats',         icon: '💬', label: 'Live Chat trực tuyến' },
        { to: '/admin/users',         icon: '👥', label: 'Quản lý người dùng' },
      ]
    : [
        { to: '/admin',               icon: '📊', label: 'Tổng quan tour dẫn', end: true },
        { to: '/admin/tours',         icon: '🗺️', label: 'Tour của tôi' },
        { to: '/admin/bookings',      icon: '📋', label: 'Đơn đặt tour' },
        { to: '/admin/consultations', icon: '📞', label: 'Khách cần gọi lại' },
        { to: '/admin/chats',         icon: '💬', label: 'Live Chat khách hỏi' },
      ];

  return (
    <div className="admin-layout" onKeyDown={(event) => {
      if (menuOpen && event.key === 'Escape') closeMenu();
    }}>
      {menuOpen && <button type="button" tabIndex={-1} className="admin-menu-backdrop" onClick={closeMenu} aria-label="Đóng điều hướng quản trị" />}
      {/* ── Sidebar ─────────────────────────────────────── */}
      <aside id="admin-navigation" className={`admin-sidebar${menuOpen ? ' is-open' : ''}`}>
        <div className="admin-sidebar-header">
          <div className="admin-sidebar-logo">
            <span className="admin-sidebar-logo-icon">🌍</span>
            <div>
              <div className="admin-sidebar-logo-name">Tourism</div>
              <div className="admin-sidebar-logo-sub">
                {isAdmin ? 'Quản trị hệ thống' : 'Kênh Hướng dẫn viên'}
              </div>
            </div>
          </div>
          <button type="button" className="admin-menu-close" ref={menuCloseRef} onClick={closeMenu} aria-label="Đóng điều hướng quản trị">×</button>
        </div>

        <nav className="admin-sidebar-nav" aria-label="Điều hướng quản trị">
          <div className="admin-sidebar-section-label">ĐIỀU HƯỚNG</div>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `admin-sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <span className="admin-sidebar-link-icon">{item.icon}</span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="admin-sidebar-footer">
          <div className="admin-sidebar-user">
            <div className="admin-sidebar-user-avatar">
              {user?.avatar
                ? <img src={user.avatar} alt={displayName} />
                : displayName.slice(0, 2).toUpperCase()
              }
            </div>
            <div className="admin-sidebar-user-info">
              <div className="admin-sidebar-user-name">{displayName}</div>
              <div className="admin-sidebar-user-role">
                {isAdmin ? '⚡ Quản trị viên' : '👷 Hướng dẫn viên'}
              </div>
            </div>
          </div>
          <button
            className="admin-sidebar-back-btn"
            onClick={() => navigate('/')}
          >
            ← Về trang chủ
          </button>
        </div>
      </aside>

      {/* ── Main Content ─────────────────────────────────── */}
      <main className="admin-main">
        <header className="admin-main-header">
          <div className="admin-main-header-left">
            <button
              type="button"
              ref={menuToggleRef}
              className="admin-menu-toggle"
              aria-controls="admin-navigation"
              aria-expanded={menuOpen}
              aria-label="Mở điều hướng quản trị"
              onClick={() => {
                setMenuOpen(true);
                requestAnimationFrame(() => menuCloseRef.current?.focus());
              }}
            >
              <span aria-hidden="true">☰</span>
            </button>
            <h1 className="admin-main-title">{title || 'Hệ thống Quản trị'}</h1>
          </div>
          <div className="admin-main-header-right">
            <NotificationBell />
          </div>
        </header>
        <div className="admin-main-body">
          {children}
        </div>
      </main>
    </div>
  );
}

export default AdminLayout;
