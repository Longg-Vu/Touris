/**
 * Format số tiền VNĐ
 */
export function formatCurrency(amount) {
  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
  }).format(Number(amount || 0));
}






// const USD_RATE = 25000; // Tỷ giá quy đổi 1 USD = 25.000 VNĐ

// export function formatCurrency(amountVnd) {
//   const usd = Number(amountVnd || 0) / USD_RATE;
//   return new Intl.NumberFormat('en-US', {
//     style: 'currency',
//     currency: 'USD',
//   }).format(usd); // 1.000.000 VNĐ → "$40.00"
// }

/**
 * Format ngày tháng
 */
export function formatDate(dateString) {
  return new Date(dateString).toLocaleDateString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

/**
 * Rút gọn text
 */
export function truncateText(text, maxLength = 100) {
  if (!text || text.length <= maxLength) return text;
  return text.substring(0, maxLength) + '...';
}
