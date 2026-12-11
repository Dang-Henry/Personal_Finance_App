// Test luồng màn hình với FakeFinanceApi (backend giả trong bộ nhớ). Phần đọc JSON thật của
// backend được kiểm ở test/api_contract_test.dart.
import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:personal_finance_app/data/finance_api.dart';
import 'package:personal_finance_app/features/home/home_screen.dart';

class FakeFinanceApi implements FinanceApi {
  UserSettings settings = const UserSettings(
    monthlyIncome: 8000000,
    fixedExpenses: 0,
    savingsGoal: 0,
  );
  final saved = <ConfirmDraft>[];
  final confirmAttempts = <List<ConfirmDraft>>[];
  int failNextConfirms = 0;
  int failCategories = 0;
  int failSummary = 0;
  int settingsUpdates = 0;
  Completer<void>? settingsGate;
  Completer<void>? summaryGate;
  Completer<void>? categoriesGate;
  String? parseAiError;
  int parseCalls = 0;
  final deleted = <String>[];
  String? lastRaw;
  List<ProposedTransaction> proposals = const [
    ProposedTransaction(
      amount: 35000,
      categoryCode: 'ca_phe_giai_tri',
      categoryId: 2,
      note: 'cà phê',
      transactionDate: '2026-12-11',
      confidenceScore: 0.95,
      parsedBy: 'regex',
    ),
    ProposedTransaction(
      amount: 80000,
      categoryCode: 'di_chuyen',
      categoryId: 4,
      note: 'đổ xăng',
      transactionDate: '2026-12-11',
      confidenceScore: 0.95,
      parsedBy: 'regex',
    ),
  ];

  static const cats = [
    Category(id: 1, code: 'an_uong', name: 'Ăn uống', isFixed: false),
    Category(
      id: 2,
      code: 'ca_phe_giai_tri',
      name: 'Cà phê & Giải trí',
      isFixed: false,
    ),
    Category(
      id: 4,
      code: 'di_chuyen',
      name: 'Di chuyển & Xăng xe',
      isFixed: false,
    ),
  ];

  int get spent => saved.fold(0, (s, d) => s + d.amount);

  /// Giống backend: Python `//` làm tròn xuống, âm thì về 0 và bật cờ.
  int get _rawWeekly {
    final diff =
        settings.monthlyIncome - settings.fixedExpenses - settings.savingsGoal;
    return (diff / 4).floor();
  }

  int get weekly => _rawWeekly < 0 ? 0 : _rawWeekly;

  @override
  Future<BudgetSummary> getSummary() async {
    if (summaryGate != null) await summaryGate!.future;
    if (failSummary > 0) {
      failSummary--;
      throw StateError('hết thời gian chờ');
    }
    return _summary();
  }

  BudgetSummary _summary() => BudgetSummary(
    weekStart: DateTime(2026, 12, 7),
    weekEnd: DateTime(2026, 12, 13),
    weeklyGuiltFree: weekly,
    planExceedsIncome: _rawWeekly < 0,
    carryOver: 0,
    available: weekly,
    spent: spent,
    remaining: weekly - spent,
    isOverBudget: spent > weekly,
    lastWeekSpent: 0,
    lastWeekAvailable: null,
    lastWeekOverspent: 0,
  );

  @override
  Future<List<Category>> getCategories() async {
    if (categoriesGate != null) await categoriesGate!.future;
    if (failCategories > 0) {
      failCategories--;
      throw StateError('mạng chập chờn');
    }
    return cats;
  }

  @override
  Future<List<TransactionRecord>> listTransactions() async => [
    for (final d in saved)
      TransactionRecord(
        id: d.id,
        amount: d.amount,
        categoryId: d.categoryId,
        note: d.note,
        transactionDate: d.transactionDate,
      ),
  ];

  @override
  Future<ParseResult> parse(String rawInput, String inputMethod) async {
    lastRaw = rawInput;
    parseCalls++;
    return ParseResult(
      transactions: proposals,
      route: parseAiError == null ? 'ok' : 'ask_user',
      signals: const [],
      aiError: parseAiError,
    );
  }

  @override
  Future<List<TransactionRecord>> confirm(
    String rawInput,
    String inputMethod,
    List<ConfirmDraft> drafts,
  ) async {
    confirmAttempts.add(List.of(drafts));
    if (failNextConfirms > 0) {
      failNextConfirms--;
      throw StateError('mạng chập chờn');
    }
    saved.addAll(drafts);
    return listTransactions();
  }

  @override
  Future<void> deleteTransaction(String id) async {
    deleted.add(id);
    saved.removeWhere((d) => d.id == id);
  }

  @override
  Future<UserSettings> getSettings() async {
    if (settingsGate != null) await settingsGate!.future;
    return settings;
  }

  @override
  Future<void> updateSettings(UserSettings settings) async {
    settingsUpdates++;
    this.settings = settings;
  }
}

Future<void> pumpHome(WidgetTester tester, FakeFinanceApi api) async {
  await tester.binding.setSurfaceSize(const Size(430, 932));
  await tester.pumpWidget(MaterialApp(home: HomeScreen(api: api)));
  await tester.pumpAndSettle();
}

Future<void> submitText(WidgetTester tester, String text) async {
  await tester.enterText(find.byKey(const Key('entry-field')), text);
  await tester.tap(find.byKey(const Key('entry-send')));
  await tester.pumpAndSettle();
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
  keyboardTests();
  reviewTests();
  day5ReviewTests();
  preDay6Tests();

  testWidgets('home shows the remaining guilt-free fund', (tester) async {
    await pumpHome(tester, FakeFinanceApi());
    expect(find.text('2.000.000đ'), findsWidgets);
  });

  testWidgets('typing two expenses opens a sheet with two cards', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    expect(api.lastRaw, 'cà phê 35k, đổ xăng 80k');
    expect(confirmField('card', 0), findsOneWidget);
    expect(confirmField('card', 1), findsOneWidget);
    expect(find.text('35.000'), findsOneWidget);
    expect(find.text('80.000'), findsOneWidget);
  });

  testWidgets('saving lowers the fund by 115.000đ', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.saved.map((d) => d.amount), [35000, 80000]);
    expect(api.saved.map((d) => d.categoryId), [2, 4]);
    expect(confirmField('card'), findsNothing);
    expect(find.text('1.885.000đ'), findsWidgets);
  });

  testWidgets('edited amount and category are what gets saved', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.enterText(confirmField('amount', 0), '40.000');
    await tester.tap(confirmField('category', 0));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ăn uống').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.saved.first.amount, 40000);
    expect(api.saved.first.categoryId, 1);
  });

  testWidgets('save is blocked while an amount is empty', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.enterText(confirmField('amount', 1), '');
    await tester.pump();
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.saved, isEmpty);
    expect(confirmField('card', 1), findsOneWidget);
  });

  testWidgets('removing a card saves only the remaining one', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(confirmField('remove', 0));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.saved.map((d) => d.amount), [80000]);
  });
}

void keyboardOpenOnIphone15Pro(WidgetTester tester) {
  tester.view.devicePixelRatio = 3;
  tester.view.physicalSize = const Size(393 * 3, 852 * 3);
  tester.view.viewInsets = const FakeViewPadding(bottom: 336 * 3);
  addTearDown(tester.view.reset);
}

void keyboardTests() {
  testWidgets('Save stays on screen and tappable while the keyboard is open', (
    tester,
  ) async {
    keyboardOpenOnIphone15Pro(tester);
    final api = FakeFinanceApi();
    await tester.pumpWidget(MaterialApp(home: HomeScreen(api: api)));
    await tester.pumpAndSettle();
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    final save = tester.getRect(find.byKey(const Key('confirm-save')));
    expect(save.bottom, lessThanOrEqualTo(852 - 336));

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved, hasLength(2));
  });
}

void reviewTests() {
  // Review #2: bấm Lưu lại sau lỗi mạng phải gửi CÙNG id để backend không lưu trùng.
  testWidgets('retrying a failed save reuses the same client ids', (
    tester,
  ) async {
    final api = FakeFinanceApi()..failNextConfirms = 1;
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(confirmField('card', 0), findsOneWidget);

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.confirmAttempts, hasLength(2));
    expect(
      api.confirmAttempts[1].map((d) => d.id),
      api.confirmAttempts[0].map((d) => d.id),
    );
    expect(api.saved, hasLength(2));
  });

  // Review #3: bỏ thẻ đầu thì thẻ còn lại phải hiện đúng danh mục của chính nó.
  testWidgets('removing a card keeps the next card category in sync', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(confirmField('remove', 0));
    await tester.pumpAndSettle();

    expect(
      find.descendant(
        of: confirmField('category', 0),
        matching: find.text('Di chuyển & Xăng xe'),
      ),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved.single.categoryId, 4);
  });

  // Review #4: danh mục đề xuất không có trong danh sách thì phải chọn tay mới được Lưu.
  testWidgets('unknown proposed category blocks save until one is picked', (
    tester,
  ) async {
    final api = FakeFinanceApi()
      ..proposals = const [
        ProposedTransaction(
          amount: 35000,
          categoryCode: 'mot_ma_la',
          categoryId: 99,
          note: 'cà phê',
          transactionDate: '2026-12-11',
          confidenceScore: 0.95,
          parsedBy: 'regex',
        ),
      ];
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k');

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.confirmAttempts, isEmpty);

    await tester.tap(confirmField('category', 0));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ăn uống').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved.single.categoryId, 1);
  });

  // Review #6: chênh lệch âm nhỏ (-2đ) phải báo vượt thu nhập như backend.
  testWidgets('settings preview flags a tiny deficit like the backend', (
    tester,
  ) async {
    await pumpHome(tester, FakeFinanceApi());
    await tester.tap(find.byKey(const Key('open-settings')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('settings-income')),
      '10000000',
    );
    await tester.enterText(find.byKey(const Key('settings-fixed')), '6000000');
    await tester.enterText(
      find.byKey(const Key('settings-savings')),
      '4000002',
    );
    await tester.pump();

    expect(find.textContaining('vượt thu nhập'), findsOneWidget);
    expect(find.textContaining('0đ/tuần'), findsNothing);
  });

  // Review #7: kế hoạch cân bằng đúng (quỹ 0đ) không bị nhắc "nhập thu nhập".
  testWidgets('a balanced plan is not treated as missing settings', (
    tester,
  ) async {
    final api = FakeFinanceApi()
      ..settings = const UserSettings(
        monthlyIncome: 10000000,
        fixedExpenses: 6000000,
        savingsGoal: 4000000,
      );
    await pumpHome(tester, api);
    expect(find.text('Nhập thu nhập tháng để tính quỹ'), findsNothing);
  });

  testWidgets('a user without income is asked to set it up', (tester) async {
    final api = FakeFinanceApi()
      ..settings = const UserSettings(
        monthlyIncome: 0,
        fixedExpenses: 0,
        savingsGoal: 0,
      );
    await pumpHome(tester, api);
    expect(find.text('Nhập thu nhập tháng để tính quỹ'), findsOneWidget);
  });

  // Review #8: số tiền vượt giới hạn backend thì chặn ngay trong app.
  testWidgets('amount above the backend limit blocks save', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.enterText(confirmField('amount', 0), '1.000.000.000.000.000');
    await tester.pump();
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.confirmAttempts, isEmpty);
  });
}

List<ProposedTransaction> manyProposals(int n) => [
  for (var i = 0; i < n; i++)
    ProposedTransaction(
      amount: 10000 + i,
      categoryCode: 'an_uong',
      categoryId: 1,
      note: 'món $i',
      transactionDate: '2026-12-11',
      confidenceScore: 0.95,
      parsedBy: 'regex',
    ),
];

void day5ReviewTests() {
  // Review Ngày 5 #1: chọn tay danh mục ở thẻ bị bỏ không được "dính" sang thẻ còn lại.
  testWidgets('a hand-picked category on a removed card does not leak', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(confirmField('category', 0));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ăn uống').last);
    await tester.pumpAndSettle();
    await tester.tap(confirmField('remove', 0));
    await tester.pumpAndSettle();

    expect(
      find.descendant(
        of: confirmField('category', 0),
        matching: find.text('Di chuyển & Xăng xe'),
      ),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved.single.categoryId, 4);
  });

  // Review Ngày 5 #7: backend nhận tối đa 20 giao dịch mỗi lần.
  testWidgets('more than 20 cards blocks save with a clear message', (
    tester,
  ) async {
    final api = FakeFinanceApi()..proposals = manyProposals(21);
    await pumpHome(tester, api);
    await submitText(tester, 'hoá đơn dài');

    expect(find.textContaining('tối đa 20'), findsOneWidget);
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.confirmAttempts, isEmpty);

    await tester.tap(confirmField('remove', 0));
    await tester.pumpAndSettle();
    expect(find.textContaining('tối đa 20'), findsNothing);
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved, hasLength(20));
  });

  // Review Ngày 5 #2: ô cài đặt nhập sai không được lưu thành 0.
  for (final bad in ['6.000.000.000.000', '.']) {
    testWidgets(
      'invalid settings value "$bad" shows an error and blocks save',
      (tester) async {
        final api = FakeFinanceApi();
        await pumpHome(tester, api);
        await tester.tap(find.byKey(const Key('open-settings')));
        await tester.pumpAndSettle();
        await tester.enterText(find.byKey(const Key('settings-fixed')), bad);
        await tester.pump();

        expect(find.text('Số tiền không hợp lệ'), findsOneWidget);
        await tester.tap(find.byKey(const Key('settings-save')));
        await tester.pumpAndSettle();
        expect(api.settingsUpdates, 0);
      },
    );
  }

  testWidgets('an empty settings field still counts as 0', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await tester.tap(find.byKey(const Key('open-settings')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('settings-savings')), '');
    await tester.tap(find.byKey(const Key('settings-save')));
    await tester.pumpAndSettle();
    expect(api.settingsUpdates, 1);
    expect(api.settings.savingsGoal, 0);
  });

  // Review Ngày 5 #4: chưa có danh mục thì tải lại trước khi mở sheet.
  testWidgets('submit reloads categories when the first load failed', (
    tester,
  ) async {
    final api = FakeFinanceApi()..failCategories = 1;
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    expect(confirmField('card'), findsNWidgets(2));
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
    expect(api.saved, hasLength(2));
  });

  testWidgets('submit explains when categories still cannot load', (
    tester,
  ) async {
    final api = FakeFinanceApi()..failCategories = 99;
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k');

    expect(confirmField('card'), findsNothing);
    expect(find.textContaining('danh mục'), findsWidgets);
  });

  // Review Ngày 5 #6: làm mới lỗi sau khi lưu không được che mất card quỹ.
  testWidgets('a failed refresh keeps the fund card with a light warning', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');
    api.failSummary = 1;
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('fund-remaining')), findsOneWidget);
    expect(find.byKey(const Key('refresh-warning')), findsOneWidget);
    expect(find.text('Thử lại'), findsNothing);
  });

  // Review Ngày 5 #8: bấm đúp nút cài đặt chỉ mở 1 hộp thoại.
  testWidgets('double tapping settings opens a single dialog', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    api.settingsGate = Completer<void>();

    await tester.tap(find.byKey(const Key('open-settings')));
    await tester.tap(find.byKey(const Key('open-settings')));
    api.settingsGate!.complete();
    await tester.pumpAndSettle();

    expect(find.byType(AlertDialog), findsOneWidget);
  });
}

Future<void> openSettings(WidgetTester tester) async {
  await tester.tap(find.byKey(const Key('open-settings')));
  await tester.pumpAndSettle();
}

void preDay6Tests() {
  // Điểm 1: gõ "0" vào ô cài đặt là hợp lệ (giống để trống).
  testWidgets('typing 0 in a settings field is accepted', (tester) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await openSettings(tester);
    await tester.enterText(find.byKey(const Key('settings-fixed')), '0');
    await tester.enterText(find.byKey(const Key('settings-savings')), '0');
    await tester.pump();

    expect(find.text('Số tiền không hợp lệ'), findsNothing);
    await tester.tap(find.byKey(const Key('settings-save')));
    await tester.pumpAndSettle();
    expect(api.settingsUpdates, 1);
    expect(api.settings.fixedExpenses, 0);
  });

  // Điểm 2a: đang tải lại danh mục thì nút Gửi vẫn bị khoá (không gọi parse 2 lần).
  testWidgets('send stays locked while categories reload', (tester) async {
    final api = FakeFinanceApi()..failCategories = 1;
    await pumpHome(tester, api);
    api.categoriesGate = Completer<void>();

    await tester.enterText(find.byKey(const Key('entry-field')), 'cà phê 35k');
    await tester.tap(find.byKey(const Key('entry-send')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('entry-send')));
    await tester.pump();
    expect(api.parseCalls, 1);

    api.categoriesGate!.complete();
    await tester.pumpAndSettle();
    expect(confirmField('card'), findsNWidgets(2));
  });

  // Điểm 2b: không có giao dịch thì hiện lý do từ AI nếu có.
  testWidgets('an empty parse shows the AI message when there is one', (
    tester,
  ) async {
    final api = FakeFinanceApi()
      ..proposals = const []
      ..parseAiError = 'Bạn đã dùng hết 10 lượt AI hôm nay.';
    await pumpHome(tester, api);
    await submitText(tester, 'mua gì đó');
    expect(find.text('Bạn đã dùng hết 10 lượt AI hôm nay.'), findsOneWidget);
  });

  // Điểm 2c: lưu xong thì xoá ô nhập và báo ngay, không chờ tải lại số liệu.
  testWidgets('saving clears the entry and confirms before reloading', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');
    api.summaryGate = Completer<void>();

    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));

    expect(find.text('Đã lưu giao dịch.'), findsOneWidget);
    final entry = tester.widget<TextField>(
      find.byKey(const Key('entry-field')),
    );
    expect(entry.controller!.text, isEmpty);

    api.summaryGate!.complete();
    await tester.pumpAndSettle();
  });

  // Điểm 3a: bỏ thẻ đang được sửa không gây lỗi controller đã dispose.
  testWidgets('removing a card while editing it raises no errors', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.tap(confirmField('amount', 0));
    await tester.enterText(confirmField('amount', 0), '36.000');
    await tester.tap(confirmField('remove', 0));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);

    Navigator.of(tester.element(confirmField('card', 0))).pop();
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  // Điểm 3b: sửa ghi chú ngay trên thẻ, tối đa 500 ký tự.
  testWidgets('the note can be edited on the card and is saved', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');

    await tester.enterText(confirmField('note', 0), 'cà phê với khách');
    await tester.enterText(confirmField('note', 1), 'x' * 600);
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();

    expect(api.saved[0].note, 'cà phê với khách');
    expect(api.saved[1].note.length, 500);
  });

  // Điểm 4: vuốt để xoá giao dịch, có xác nhận, xoá xong cập nhật quỹ.
  Future<void> saveTwo(WidgetTester tester, FakeFinanceApi api) async {
    await pumpHome(tester, api);
    await submitText(tester, 'cà phê 35k, đổ xăng 80k');
    await tester.tap(find.byKey(const Key('confirm-save')));
    await tester.pumpAndSettle();
  }

  testWidgets('swiping a transaction and confirming deletes it', (
    tester,
  ) async {
    final api = FakeFinanceApi();
    await saveTwo(tester, api);
    expect(find.text('1.885.000đ'), findsWidgets);
    final id = api.saved.first.id;

    await tester.drag(find.byKey(ValueKey('tx-$id')), const Offset(-500, 0));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-confirm')));
    await tester.pumpAndSettle();

    expect(api.deleted, [id]);
    expect(find.byKey(ValueKey('tx-$id')), findsNothing);
    expect(find.text('1.920.000đ'), findsWidgets);
  });

  testWidgets('cancelling the delete keeps the transaction', (tester) async {
    final api = FakeFinanceApi();
    await saveTwo(tester, api);
    final id = api.saved.first.id;

    await tester.drag(find.byKey(ValueKey('tx-$id')), const Offset(-500, 0));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('delete-cancel')));
    await tester.pumpAndSettle();

    expect(api.deleted, isEmpty);
    expect(find.byKey(ValueKey('tx-$id')), findsOneWidget);
  });
}
