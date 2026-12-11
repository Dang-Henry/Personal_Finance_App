import 'package:dio/dio.dart';

/// Dio dùng chung: tự gắn header X-Device-ID cho mọi request.
Dio createApiClient({
  required String baseUrl,
  required Future<String> Function() deviceId,
}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: baseUrl,
      connectTimeout: const Duration(seconds: 5),
      // /transactions/parse có thể chờ Gemini (timeout phía server tối thiểu 10 giây).
      receiveTimeout: const Duration(seconds: 20),
      contentType: Headers.jsonContentType,
    ),
  );
  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) async {
        try {
          options.headers['X-Device-ID'] = await deviceId();
        } catch (e, st) {
          // Không đọc/ghi được device id: trả lỗi ngay để màn hình hiện thông báo, không treo.
          handler.reject(
            DioException(requestOptions: options, error: e, stackTrace: st),
          );
          return;
        }
        handler.next(options);
      },
    ),
  );
  return dio;
}
