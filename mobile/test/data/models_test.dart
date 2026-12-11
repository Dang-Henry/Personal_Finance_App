import 'package:flutter_test/flutter_test.dart';
import 'package:personal_finance_app/data/models.dart';

void main() {
  test(
    'BudgetSummary reads the /budget/summary payload, including null last week',
    () {
      final s = BudgetSummary.fromJson({
        'week_start': '2026-12-07',
        'week_end': '2026-12-13',
        'weekly_guilt_free': 2000000,
        'plan_exceeds_income': false,
        'carry_over': 0,
        'available': 2000000,
        'spent': 115000,
        'remaining': 1885000,
        'is_over_budget': false,
        'last_week_spent': 0,
        'last_week_available': null,
        'last_week_overspent': 0,
      });
      expect(s.remaining, 1885000);
      expect(s.weekStart, DateTime(2026, 12, 7));
      expect(s.lastWeekAvailable, isNull);
    },
  );

  test('ParseResult reads proposed transactions with nullable amount', () {
    final r = ParseResult.fromJson({
      'transactions': [
        {
          'amount': null,
          'category_code': 'di_chuyen',
          'category_id': 4,
          'note': 'đổ 2 lít xăng',
          'transaction_date': '2026-12-11',
          'date_offset_days': 0,
          'confidence_score': 0.3,
          'parsed_by': 'regex',
        },
      ],
      'route': 'ask_user',
      'signals': <String>[],
      'ai_error': null,
    });
    expect(r.route, 'ask_user');
    expect(r.transactions.single.amount, isNull);
    expect(r.transactions.single.categoryId, 4);
  });

  test('ConfirmDraft serialises what /transactions/confirm expects', () {
    final d = ConfirmDraft(
      id: 'abc',
      amount: 35000,
      categoryId: 2,
      note: 'cà phê',
      transactionDate: '2026-12-11',
      parsedBy: 'regex',
      confidenceScore: 0.95,
    );
    expect(d.toJson(), {
      'id': 'abc',
      'amount': 35000,
      'category_id': 2,
      'note': 'cà phê',
      'transaction_date': '2026-12-11',
      'parsed_by': 'regex',
      'confidence_score': 0.95,
    });
  });
}
