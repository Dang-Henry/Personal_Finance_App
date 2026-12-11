import 'package:flutter_test/flutter_test.dart';
import 'package:personal_finance_app/core/money.dart';

void main() {
  group('formatVnd', () {
    test('groups thousands with dots and appends đ', () {
      expect(formatVnd(115000), '115.000đ');
      expect(formatVnd(1885000), '1.885.000đ');
      expect(formatVnd(0), '0đ');
      expect(formatVnd(999), '999đ');
    });

    test('keeps the minus sign for negative balances', () {
      expect(formatVnd(-250000), '-250.000đ');
    });
  });

  group('parseAmountInput', () {
    test('reads digits typed with or without separators', () {
      expect(parseAmountInput('35000'), 35000);
      expect(parseAmountInput('35.000'), 35000);
      expect(parseAmountInput(' 1.200.000 đ'), 1200000);
    });

    test('caps at the backend limit of 10^12', () {
      expect(parseAmountInput('1.000.000.000.000'), 1000000000000);
      expect(parseAmountInput('1.000.000.000.001'), isNull);
      expect(parseAmountInput('99999999999999999999'), isNull);
    });

    test('rejects empty, zero and non-numeric input', () {
      expect(parseAmountInput(''), isNull);
      expect(parseAmountInput('0'), isNull);
      expect(parseAmountInput('abc'), isNull);
    });
  });

  test('groupDigits formats an editable amount without the currency sign', () {
    expect(groupDigits(35000), '35.000');
  });
}
