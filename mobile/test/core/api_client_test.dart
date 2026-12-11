import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:personal_finance_app/core/api_client.dart';
import 'package:personal_finance_app/data/finance_api.dart';

/// Ghi lại request thay vì gửi qua mạng, để kiểm header dio gắn vào.
class _RecordingAdapter implements HttpClientAdapter {
  final requests = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    return ResponseBody.fromString(
      jsonEncode({'ok': true}),
      200,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  failureTests();

  test('attaches X-Device-ID to every request', () async {
    final dio = createApiClient(
      baseUrl: 'http://api.test',
      deviceId: () async => 'device-123-abc',
    );
    final adapter = _RecordingAdapter();
    dio.httpClientAdapter = adapter;

    await dio.get('/budget/summary');
    await dio.post('/transactions/parse', data: {'raw_input': 'x'});

    expect(adapter.requests, hasLength(2));
    for (final r in adapter.requests) {
      expect(r.headers['X-Device-ID'], 'device-123-abc');
      expect(r.uri.toString(), startsWith('http://api.test/'));
    }
  });
}

void failureTests() {
  // Review #5: lỗi đọc device id phải làm request lỗi, không treo mãi.
  test('a failing device id rejects the request instead of hanging', () async {
    final dio = createApiClient(
      baseUrl: 'http://api.test',
      deviceId: () async => throw StateError('keychain unavailable'),
    );
    dio.httpClientAdapter = _RecordingAdapter();

    await expectLater(
      dio.get('/budget/summary').timeout(const Duration(seconds: 2)),
      throwsA(isA<DioException>()),
    );
  });

  // Review #8: lỗi 422 dạng danh sách của FastAPI phải thành câu đọc được.
  test('describeError explains FastAPI validation errors', () {
    final error = DioException(
      requestOptions: RequestOptions(path: '/transactions/confirm'),
      response: Response(
        requestOptions: RequestOptions(path: '/transactions/confirm'),
        statusCode: 422,
        data: {
          'detail': [
            {
              'loc': ['body', 'transactions', 0, 'amount'],
              'msg': 'Input should be less than or equal to 1000000000000',
            },
          ],
        },
      ),
    );
    final message = describeError(error);
    expect(message, contains('amount'));
    expect(message, isNot(contains('(422)')));
  });
}
