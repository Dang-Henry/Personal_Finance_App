import 'package:dio/dio.dart';

import 'models.dart';

export 'models.dart';

/// Các API backend mà app dùng. Màn hình chỉ phụ thuộc interface này.
abstract interface class FinanceApi {
  Future<BudgetSummary> getSummary();
  Future<List<Category>> getCategories();

  /// Giao dịch tháng hiện tại (giờ VN), mới nhất trước.
  Future<List<TransactionRecord>> listTransactions();
  Future<ParseResult> parse(String rawInput, String inputMethod);
  Future<List<TransactionRecord>> confirm(
    String rawInput,
    String inputMethod,
    List<ConfirmDraft> drafts,
  );

  /// Xoá giao dịch của chính user (404 nếu không tồn tại / của user khác).
  Future<void> deleteTransaction(String id);
  Future<UserSettings> getSettings();
  Future<void> updateSettings(UserSettings settings);
}

class HttpFinanceApi implements FinanceApi {
  HttpFinanceApi(this._dio);

  final Dio _dio;

  Map<String, dynamic> _map(Response r) => r.data as Map<String, dynamic>;
  List _list(Response r) => r.data as List;

  @override
  Future<BudgetSummary> getSummary() async =>
      BudgetSummary.fromJson(_map(await _dio.get('/budget/summary')));

  @override
  Future<List<Category>> getCategories() async => [
    for (final c in _list(await _dio.get('/categories')))
      Category.fromJson(c as Map<String, dynamic>),
  ];

  @override
  Future<List<TransactionRecord>> listTransactions() async => [
    for (final t in _list(await _dio.get('/transactions')))
      TransactionRecord.fromJson(t as Map<String, dynamic>),
  ];

  @override
  Future<ParseResult> parse(String rawInput, String inputMethod) async =>
      ParseResult.fromJson(
        _map(
          await _dio.post(
            '/transactions/parse',
            data: {'raw_input': rawInput, 'input_method': inputMethod},
          ),
        ),
      );

  @override
  Future<List<TransactionRecord>> confirm(
    String rawInput,
    String inputMethod,
    List<ConfirmDraft> drafts,
  ) async {
    final resp = await _dio.post(
      '/transactions/confirm',
      data: {
        'raw_input': rawInput,
        'input_method': inputMethod,
        'transactions': [for (final d in drafts) d.toJson()],
      },
    );
    return [
      for (final t in _list(resp))
        TransactionRecord.fromJson(t as Map<String, dynamic>),
    ];
  }

  @override
  Future<void> deleteTransaction(String id) async {
    await _dio.delete('/transactions/$id');
  }

  @override
  Future<UserSettings> getSettings() async =>
      UserSettings.fromJson(_map(await _dio.get('/users/me')));

  @override
  Future<void> updateSettings(UserSettings settings) =>
      _dio.put('/users/settings', data: settings.toJson());
}

/// Thông báo lỗi dễ hiểu cho người dùng từ lỗi mạng/HTTP.
String describeError(Object error) {
  if (error is DioException) {
    final detail = error.response?.data;
    if (detail is Map && detail['detail'] is String) {
      return detail['detail'] as String;
    }
    if (detail is Map && detail['detail'] is List) {
      return _validationMessage(detail['detail'] as List);
    }
    return switch (error.type) {
      DioExceptionType.connectionError || DioExceptionType.connectionTimeout => 'Không kết nối được máy chủ. Kiểm tra backend đang chạy và địa chỉ API.',
      DioExceptionType.receiveTimeout =>
        'Máy chủ phản hồi quá lâu. Thử lại sau ít phút.',
      _ =>
        'Có lỗi khi gọi máy chủ (${error.response?.statusCode ?? 'không rõ mã'}).',
    };
  }
  return 'Có lỗi không mong muốn: $error';
}

/// FastAPI trả lỗi 422 dạng danh sách {loc, msg}; chỉ ra trường sai cho người dùng.
String _validationMessage(List errors) {
  final fields = <String>{
    for (final e in errors)
      if (e is Map && e['loc'] is List && (e['loc'] as List).isNotEmpty)
        '${(e['loc'] as List).last}',
  };
  if (fields.isEmpty) return 'Dữ liệu gửi lên không hợp lệ.';
  return 'Dữ liệu không hợp lệ ở: ${fields.join(', ')}. Kiểm tra lại rồi thử lưu lại.';
}
