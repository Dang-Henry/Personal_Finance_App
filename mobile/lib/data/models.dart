/// Model khớp JSON của backend FastAPI. Tiền là int (VND), ngày là chuỗi YYYY-MM-DD theo giờ VN.
library;

DateTime _date(Object? v) => DateTime.parse(v as String);

class BudgetSummary {
  const BudgetSummary({
    required this.weekStart,
    required this.weekEnd,
    required this.weeklyGuiltFree,
    required this.planExceedsIncome,
    required this.carryOver,
    required this.available,
    required this.spent,
    required this.remaining,
    required this.isOverBudget,
    required this.lastWeekSpent,
    required this.lastWeekAvailable,
    required this.lastWeekOverspent,
  });

  factory BudgetSummary.fromJson(Map<String, dynamic> j) => BudgetSummary(
    weekStart: _date(j['week_start']),
    weekEnd: _date(j['week_end']),
    weeklyGuiltFree: j['weekly_guilt_free'] as int,
    planExceedsIncome: j['plan_exceeds_income'] as bool,
    carryOver: j['carry_over'] as int,
    available: j['available'] as int,
    spent: j['spent'] as int,
    remaining: j['remaining'] as int,
    isOverBudget: j['is_over_budget'] as bool,
    lastWeekSpent: j['last_week_spent'] as int,
    lastWeekAvailable: j['last_week_available'] as int?,
    lastWeekOverspent: j['last_week_overspent'] as int,
  );

  final DateTime weekStart;
  final DateTime weekEnd;
  final int weeklyGuiltFree;
  final bool planExceedsIncome;
  final int carryOver;
  final int available;
  final int spent;
  final int remaining;
  final bool isOverBudget;
  final int lastWeekSpent;

  /// null khi tuần trước chưa có ngân sách.
  final int? lastWeekAvailable;
  final int lastWeekOverspent;
}

class Category {
  const Category({
    required this.id,
    required this.code,
    required this.name,
    required this.isFixed,
  });

  factory Category.fromJson(Map<String, dynamic> j) => Category(
    id: j['id'] as int,
    code: j['code'] as String?,
    name: j['name'] as String,
    isFixed: j['is_fixed'] as bool,
  );

  final int id;
  final String? code;
  final String name;
  final bool isFixed;
}

class ProposedTransaction {
  const ProposedTransaction({
    required this.amount,
    required this.categoryCode,
    required this.categoryId,
    required this.note,
    required this.transactionDate,
    required this.confidenceScore,
    required this.parsedBy,
  });

  factory ProposedTransaction.fromJson(Map<String, dynamic> j) =>
      ProposedTransaction(
        amount: j['amount'] as int?,
        categoryCode: j['category_code'] as String,
        categoryId: j['category_id'] as int?,
        note: j['note'] as String,
        transactionDate: j['transaction_date'] as String,
        confidenceScore: (j['confidence_score'] as num).toDouble(),
        parsedBy: j['parsed_by'] as String,
      );

  /// null khi parser không tìm thấy số tiền ("đổ 2 lít xăng"): người dùng phải nhập.
  final int? amount;
  final String categoryCode;
  final int? categoryId;
  final String note;
  final String transactionDate;
  final double confidenceScore;
  final String parsedBy;
}

class ParseResult {
  const ParseResult({
    required this.transactions,
    required this.route,
    required this.signals,
    required this.aiError,
  });

  factory ParseResult.fromJson(Map<String, dynamic> j) => ParseResult(
    transactions: [
      for (final t in j['transactions'] as List)
        ProposedTransaction.fromJson(t as Map<String, dynamic>),
    ],
    route: j['route'] as String,
    signals: [for (final s in j['signals'] as List) s as String],
    aiError: j['ai_error'] as String?,
  );

  final List<ProposedTransaction> transactions;

  /// "ok" | "ask_user" | "ai_fallback"
  final String route;
  final List<String> signals;
  final String? aiError;
}

class ConfirmDraft {
  const ConfirmDraft({
    required this.id,
    required this.amount,
    required this.categoryId,
    required this.note,
    required this.transactionDate,
    required this.parsedBy,
    this.confidenceScore,
  });

  /// UUID do app sinh: gửi lại khi mạng chập chờn không tạo bản trùng.
  final String id;
  final int amount;
  final int categoryId;
  final String note;
  final String transactionDate;
  final String parsedBy;
  final double? confidenceScore;

  Map<String, dynamic> toJson() => {
    'id': id,
    'amount': amount,
    'category_id': categoryId,
    'note': note,
    'transaction_date': transactionDate,
    'parsed_by': parsedBy,
    'confidence_score': confidenceScore,
  };
}

class TransactionRecord {
  const TransactionRecord({
    required this.id,
    required this.amount,
    required this.categoryId,
    required this.note,
    required this.transactionDate,
  });

  factory TransactionRecord.fromJson(Map<String, dynamic> j) =>
      TransactionRecord(
        id: j['id'] as String,
        amount: j['amount'] as int,
        categoryId: j['category_id'] as int?,
        note: j['note'] as String?,
        transactionDate: j['transaction_date'] as String,
      );

  final String id;
  final int amount;
  final int? categoryId;
  final String? note;
  final String transactionDate;
}

class UserSettings {
  const UserSettings({
    required this.monthlyIncome,
    required this.fixedExpenses,
    required this.savingsGoal,
  });

  factory UserSettings.fromJson(Map<String, dynamic> j) => UserSettings(
    monthlyIncome: j['monthly_income'] as int,
    fixedExpenses: j['fixed_expenses'] as int,
    savingsGoal: j['savings_goal'] as int,
  );

  final int monthlyIncome;
  final int fixedExpenses;
  final int savingsGoal;

  Map<String, dynamic> toJson() => {
    'monthly_income': monthlyIncome,
    'fixed_expenses': fixedExpenses,
    'savings_goal': savingsGoal,
  };
}
