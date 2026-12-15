import { useState, useRef, useEffect } from 'react';
import './Header.css';
import { Link, NavLink } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useFavorites } from '../../context/FavoritesContext';

function Header() {
  const { user, isAuthenticated, logout, isAdmin, canAccessAdmin, openAuthModal } = useAuth();
  const { favoritesCount } = useFavorites();
  const [openMenu, setOpenMenu] = useState(null);
  const dropdownRef = useRef(null);
  const navRef = useRef(null);
  const navToggleRef = useRef(null);
  const navOpen = openMenu === 'navigation';
  const dropdownOpen = openMenu === 'account';
  const closeMenu = () => setOpenMenu(null);

  useEffect(() => {
    const closeOutside = ({ target }) => {
      setOpenMenu(current => {
        if (current === 'account' && !dropdownRef.current?.contains(target)) return null;
        if (current === 'navigation' && !navRef.current?.contains(target) && !navToggleRef.current?.contains(target)) return null;
        return current;
      });
    };
    document.addEventListener('pointerdown', closeOutside);
    return () => document.removeEventListener('pointerdown', closeOutside);
  }, []);

  function handleEscape(event) {
    if (event.key !== 'Escape' || !openMenu) return;
    closeMenu();
    if (navOpen) navToggleRef.current?.focus();
    else dropdownRef.current?.querySelector('button')?.focus();
  }

  function toggleNavigation(event) {
    setOpenMenu(navOpen ? null : 'navigation');
    if (!navOpen && event.detail === 0) {
      requestAnimationFrame(() => navRef.current?.querySelector('a')?.focus());
    }
  }

  const displayName = user?.first_name
    ? `${user.first_name} ${user.last_name || ''}`.trim()
    : user?.username || '';
  const initials = displayName.slice(0, 2).toUpperCase() || 'KH';

  return (
    <header className="header" onKeyDown={handleEscape}>
      <div className="header-container">
        <Link to="/" className="header-logo" onClick={closeMenu}>
          🌍 Tourism
        </Link>

        <nav id="site-navigation" className={`header-nav${navOpen ? ' is-open' : ''}`} ref={navRef} aria-label="Điều hướng chính">
          <NavLink to="/" end onClick={closeMenu}>Trang chủ</NavLink>
          <NavLink to="/tours" onClick={closeMenu}>Tour du lịch</NavLink>
          <NavLink to="/destinations" onClick={closeMenu}>Điểm đến</NavLink>
          <NavLink to="/favorites" className="header-nav-fav" title="Xem danh sách tour yêu thích" onClick={closeMenu}>
            <span>Yêu thích</span>
            {favoritesCount > 0 && (
              <span className="header-fav-badge" id="header-fav-badge">{favoritesCount}</span>
            )}
          </NavLink>
          <NavLink to="/about" onClick={closeMenu}>Về chúng tôi</NavLink>
          <NavLink to="/contact" onClick={closeMenu}>Liên hệ</NavLink>
          {!isAuthenticated && (
            <button type="button" className="btn-register header-nav-register" onClick={() => { closeMenu(); openAuthModal('register'); }}>
              Đăng ký
            </button>
          )}
        </nav>

        <div className="header-actions">
          {isAuthenticated ? (
            <div className="header-user" ref={dropdownRef}>
              <button
                type="button"
                className="header-avatar-btn"
                onClick={() => setOpenMenu(dropdownOpen ? null : 'account')}
                aria-label="Menu tài khoản"
                aria-expanded={dropdownOpen}
              >
                {user?.avatar
                  ? <img src={user.avatar} alt={displayName} className="header-avatar-img" referrerPolicy="no-referrer" />
                  : <span className="header-avatar-initials">{initials}</span>
                }
                <span className="header-username">{displayName}</span>
                <span className="header-chevron">{dropdownOpen ? '▲' : '▼'}</span>
              </button>

              {dropdownOpen && ( 
                <div className="header-dropdown">
                  <div className="header-dropdown-user">
                    <div className="header-dropdown-name">{displayName}</div>
                    <div className="header-dropdown-email">{user?.email}</div>
                  </div>
                  <div className="header-dropdown-divider" />
                  {canAccessAdmin && (
                    <Link to="/admin" className="header-dropdown-item" onClick={closeMenu}>
                      {isAdmin ? '⚙️ Quản trị hệ thống' : '🎒 Quản lý tour (HDV)'}
                    </Link>
                  )}
                  <Link to="/profile" className="header-dropdown-item" onClick={closeMenu}>
                    👤 Trang cá nhân
                  </Link>
                  <Link to="/my-bookings" className="header-dropdown-item" onClick={closeMenu}>
                    🎫 Đơn đặt của tôi
                  </Link>
                  <Link to="/favorites" className="header-dropdown-item" onClick={closeMenu}>
                    ❤️ Tour yêu thích ({favoritesCount})
                  </Link>
                  <div className="header-dropdown-divider" />
                  <button
                    className="header-dropdown-item header-dropdown-logout"
                    onClick={() => { logout(); closeMenu(); }}
                  >
                    🚪 Đăng xuất
                  </button>
                </div>
              )}
            </div>
          ) : (
            <>
              <button
                id="header-btn-login"
                className="btn-login"
                onClick={() => { closeMenu(); openAuthModal('login'); }}
              >
                Đăng nhập
              </button>
              <button
                id="header-btn-register"
                className="btn-register"
                onClick={() => { closeMenu(); openAuthModal('register'); }}
              >
                Đăng ký
              </button>
            </>
          )}
          <button
            type="button"
            className="header-menu-toggle"
            ref={navToggleRef}
            aria-controls="site-navigation"
            aria-expanded={navOpen}
            aria-label={navOpen ? 'Đóng menu chính' : 'Mở menu chính'}
            onClick={toggleNavigation}
          >
            <span aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}

export default Header;

