// Gọi backend THẬT để chắc model Dart đọc đúng JSON server trả về.
// Chạy: PFA_API_URL=http://localhost:8000 flutter test test/api_contract_test.dart
// Không đặt PFA_API_URL thì bỏ qua (CI hoặc máy chưa bật backend).
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:personal_finance_app/core/api_client.dart';
import 'package:personal_finance_app/data/finance_api.dart';
import 'package:uuid/uuid.dart';

final _baseUrl = Platform.environment['PFA_API_URL'];
final _skip = _baseUrl == null
    ? 'đặt PFA_API_URL để chạy với backend thật'
    : null;

void main() {
  late HttpFinanceApi api;

  setUpAll(() {
    if (_baseUrl == null) return;
    final deviceId = 'contract-${const Uuid().v4()}';
    api = HttpFinanceApi(
      createApiClient(baseUrl: _baseUrl!, deviceId: () async => deviceId),
    );
  });

  test('settings, summary and categories round-trip', () async {
    await api.updateSettings(
      const UserSettings(
        monthlyIncome: 20000000,
        fixedExpenses: 6000000,
        savingsGoal: 6000000,
      ),
    );
    final summary = await api.getSummary();
    expect(summary.weeklyGuiltFree, 2000000);
    final cats = await api.getCategories();
    expect(cats.map((c) => c.code), contains('an_uong'));
  }, skip: _skip);

  test('parse -> confirm -> summary and list reflect 115.000đ', () async {
    final before = await api.getSummary();
    final parsed = await api.parse('cà phê 35k, đổ xăng 80k', 'text');
    expect(parsed.transactions.map((t) => t.amount), [35000, 80000]);

    final drafts = [
      for (final t in parsed.transactions)
        ConfirmDraft(
          id: const Uuid().v4(),
          amount: t.amount!,
          categoryId: t.categoryId!,
          note: t.note,
          transactionDate: t.transactionDate,
          parsedBy: t.parsedBy,
          confidenceScore: t.confidenceScore,
        ),
    ];
    final saved = await api.confirm('cà phê 35k, đổ xăng 80k', 'text', drafts);
    expect(saved, hasLength(2));

    final after = await api.getSummary();
    expect(before.remaining - after.remaining, 115000);
    final listed = await api.listTransactions();
    expect(listed.map((t) => t.amount), containsAll([35000, 80000]));

    // Xoá một giao dịch: quỹ được trả lại đúng số tiền đó.
    await api.deleteTransaction(saved.first.id);
    final afterDelete = await api.getSummary();
    expect(afterDelete.remaining - after.remaining, saved.first.amount);
  }, skip: _skip);
}
