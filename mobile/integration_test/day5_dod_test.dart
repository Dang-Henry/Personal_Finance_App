// DoD Ngày 5, chạy app thật trên Simulator/điện thoại với backend thật (không có API giả):
// nhập "cà phê 35k, đổ xăng 80k" -> hiện 2 thẻ xác nhận -> bấm Lưu -> Quỹ trên Home giảm 115.000đ.
//
// flutter test integration_test/day5_dod_test.dart -d <simulator-id> \
//   --dart-define=API_BASE_URL=http://localhost:8000
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:personal_finance_app/core/api_client.dart';
import 'package:personal_finance_app/core/config.dart';
import 'package:personal_finance_app/core/device_id.dart';
import 'package:personal_finance_app/core/money.dart';
import 'package:personal_finance_app/data/finance_api.dart';
import 'package:personal_finance_app/main.dart';

/// Pump tới khi `finder` có kết quả (app đang chờ mạng thật nên pumpAndSettle không đủ).
Future<void> pumpUntil(
  WidgetTester tester,
  Finder finder, {
  Duration timeout = const Duration(seconds: 20),
}) async {
  final end = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(end)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (finder.evaluate().isNotEmpty) return;
  }
  fail('Hết ${timeout.inSeconds}s mà không thấy $finder');
}

int fundOnScreen(WidgetTester tester) {
  final text = tester
      .widget<Text>(find.byKey(const Key('fund-remaining')))
      .data!;
  final value = parseAmountInput(text, allowZero: true)!;
  return text.startsWith('-') ? -value : value;
}

/// Thẻ/field trong sheet xác nhận được key theo id của draft (không theo vị trí), nên tìm
/// theo tiền tố key và thứ tự hiển thị.
Finder confirmField(String role, [int? index]) {
  final f = find.byWidgetPredicate(
    (w) =>
        w.key is ValueKey<String> &&
        (w.key! as ValueKey<String>).value.startsWith('confirm-$role-'),
  );
  return index == null ? f : f.at(index);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('cà phê 35k, đổ xăng 80k -> 2 thẻ -> Lưu -> Quỹ giảm 115.000đ', (
    tester,
  ) async {
    final deviceIds = DeviceIdStore(const FlutterSecureStorage());
    final api = HttpFinanceApi(
      createApiClient(baseUrl: apiBaseUrl, deviceId: deviceIds.get),
    );
    // Kế hoạch tháng để quỹ tuần > 0: (20tr - 6tr - 6tr) / 4 = 2tr/tuần.
    await api.updateSettings(
      const UserSettings(
        monthlyIncome: 20000000,
        fixedExpenses: 6000000,
        savingsGoal: 6000000,
      ),
    );

    await tester.pumpWidget(PersonalFinanceApp(api: api));
    await pumpUntil(tester, find.byKey(const Key('fund-remaining')));
    final before = fundOnScreen(tester);

    await tester.enterText(
      find.byKey(const Key('entry-field')),
      'cà phê 35k, đổ xăng 80k',
    );
    await tester.tap(find.byKey(const Key('entry-send')));
    await pumpUntil(tester, confirmField('card', 1));
    // Thẻ có trong cây widget ngay khi sheet bắt đầu trượt lên; chờ animation xong mới bấm.
    await tester.pumpAndSettle();

    expect(confirmField('card', 0), findsOneWidget);
    expect(confirmField('card', 1), findsOneWidget);
    expect(confirmField('card'), findsNWidgets(2));
    expect(find.text('35.000'), findsOneWidget);
    expect(find.text('80.000'), findsOneWidget);

    await tester.tap(find.byKey(const Key('confirm-save')));
    await pumpUntil(tester, find.text('Đã lưu giao dịch.'));
    await tester.pumpAndSettle();

    expect(confirmField('card'), findsNothing);
    final after = fundOnScreen(tester);
    expect(
      before - after,
      115000,
      reason: 'trước ${formatVnd(before)}, sau ${formatVnd(after)}',
    );
  });
}
