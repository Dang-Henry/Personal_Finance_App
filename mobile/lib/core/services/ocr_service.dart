/// OCR hóa đơn offline (package: google_mlkit_text_recognition).
/// Chưa triển khai: sẽ làm ở milestone mobile.
abstract class OcrService {
  /// Trả về text thô nhận dạng được từ ảnh tại [imagePath].
  Future<String> recognizeText(String imagePath);
}
