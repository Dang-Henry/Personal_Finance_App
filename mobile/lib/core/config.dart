/// Địa chỉ backend, đổi khi chạy bằng --dart-define=API_BASE_URL=...
///
/// - iOS Simulator / Chrome trên cùng máy: http://localhost:8000 (mặc định)
/// - Android Emulator: http://10.0.2.2:8000
/// - Điện thoại thật: `http://<IP-LAN-của-máy-chạy-backend>:8000`
const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://localhost:8000',
);
