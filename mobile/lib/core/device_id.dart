import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:uuid/uuid.dart';

/// Định danh ẩn danh của thiết bị (header X-Device-ID). Sinh một lần, lưu trong secure
/// storage để giữ nguyên khi tắt/mở app.
class DeviceIdStore {
  DeviceIdStore(this._storage);

  static const storageKey = 'device_id';

  final FlutterSecureStorage _storage;
  Future<String>? _pending;

  /// Mọi lời gọi (kể cả đồng thời lúc mở app) dùng chung MỘT lần đọc/sinh/ghi, nên chỉ có
  /// một id. Nếu đọc/ghi lỗi thì lần gọi sau thử lại.
  Future<String> get() => _pending ??= _loadOrCreate().catchError((Object e) {
    _pending = null;
    throw e;
  });

  Future<String> _loadOrCreate() async {
    var id = await _storage.read(key: storageKey);
    if (id == null || id.isEmpty) {
      id = const Uuid().v4();
      await _storage.write(key: storageKey, value: id);
    }
    return id;
  }
}
