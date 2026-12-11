/// Tiền VND luôn là số nguyên (giống backend). Hiển thị dạng "115.000đ".
library;

/// Giới hạn của backend (MAX_AMOUNT = 10^12 VND).
const maxAmount = 1000000000000;

String groupDigits(int value) {
  final digits = value.abs().toString();
  final buffer = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) buffer.write('.');
    buffer.write(digits[i]);
  }
  return value < 0 ? '-$buffer' : buffer.toString();
}

String formatVnd(int value) => '${groupDigits(value)}đ';

/// Đọc số tiền người dùng gõ ("35.000", "35000", "1.200.000 đ"). Rỗng, không có số, vượt
/// 10^12, hoặc 0 (trừ khi `allowZero`) thì trả về null để form chặn nút Lưu.
///
/// `allowZero: true` cho các ô được phép bằng 0 (chi cố định, tiết kiệm trong Kế hoạch tháng).
int? parseAmountInput(String text, {bool allowZero = false}) {
  final digits = text.replaceAll(RegExp(r'[^0-9]'), '');
  // Quá 13 chữ số chắc chắn vượt giới hạn; chặn trước khi parse để không mất chính xác
  // trên Flutter web (int là số thực 53 bit).
  if (digits.isEmpty || digits.length > 13) return null;
  final value = int.tryParse(digits);
  if (value == null || value > maxAmount) return null;
  if (value < 0 || (value == 0 && !allowZero)) return null;
  return value;
}
