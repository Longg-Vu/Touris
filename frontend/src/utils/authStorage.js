/**
 * Lưu JWT token theo từng tab bằng sessionStorage:
 * - Trong cùng 1 tab (F5, chuyển trang, hoặc thanh toán VNPay quay về /payment/return): vẫn giữ đăng nhập.
 * - Mở tab mới vào website: chưa đăng nhập (mở song song nhiều tài khoản ở nhiều tab không đụng nhau).
 * - Đóng tab / trình duyệt: tự động đăng xuất.
 * Tự động dọn token cũ từng lưu ở localStorage (nếu có).
 */

const ACCESS_KEY = 'access_token';
const REFRESH_KEY = 'refresh_token';

export function clearLegacyLocalTokens() {
  try {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  } catch {
    // ignore storage errors
  }
}

export function getAccessToken() {
  try {
    return sessionStorage.getItem(ACCESS_KEY);
  } catch {
    return null;
  }
}

export function getRefreshToken() {
  try {
    return sessionStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

export function setAuthTokens(access, refresh) {
  clearLegacyLocalTokens();
  try {
    if (access) sessionStorage.setItem(ACCESS_KEY, access);
    if (refresh) sessionStorage.setItem(REFRESH_KEY, refresh);
  } catch {
    // ignore storage errors
  }
}

export function clearAuthTokens() {
  clearLegacyLocalTokens();
  try {
    sessionStorage.removeItem(ACCESS_KEY);
    sessionStorage.removeItem(REFRESH_KEY);
  } catch {
    // ignore storage errors
  }
}
