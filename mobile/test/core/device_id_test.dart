import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:personal_finance_app/core/device_id.dart';

final _uuidV4 = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
);

void main() {
  concurrencyTests();

  test('generates a UUID v4 once and keeps it in secure storage', () async {
    FlutterSecureStorage.setMockInitialValues({});
    const storage = FlutterSecureStorage();

    final first = await DeviceIdStore(storage).get();
    final second = await DeviceIdStore(storage).get();

    expect(first, matches(_uuidV4));
    expect(second, first);
    expect(await storage.read(key: DeviceIdStore.storageKey), first);
  });

  test('returns the id already stored on the device', () async {
    FlutterSecureStorage.setMockInitialValues({
      DeviceIdStore.storageKey: '3f2b8c1e-5a4d-4e0b-9c7a-1d2e3f4a5b6c',
    });
    final id = await DeviceIdStore(const FlutterSecureStorage()).get();
    expect(id, '3f2b8c1e-5a4d-4e0b-9c7a-1d2e3f4a5b6c');
  });
}

void concurrencyTests() {
  // Review #1: 3 request đầu tiên chạy song song phải dùng chung MỘT id đã lưu.
  test('concurrent first calls share one generated id', () async {
    FlutterSecureStorage.setMockInitialValues({});
    const storage = FlutterSecureStorage();
    final store = DeviceIdStore(storage);

    final ids = await Future.wait([store.get(), store.get(), store.get()]);

    expect(ids.toSet(), hasLength(1));
    expect(await storage.read(key: DeviceIdStore.storageKey), ids.first);
  });
}
