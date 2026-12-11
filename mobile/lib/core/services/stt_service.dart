/// Speech-to-text on-device (package: speech_to_text), locale vi_VN.
/// Chưa triển khai: sẽ làm ở milestone mobile.
abstract class SttService {
  Future<bool> initialize();
  Future<String> listen({Duration maxDuration = const Duration(seconds: 20)});
  Future<void> stop();
}
