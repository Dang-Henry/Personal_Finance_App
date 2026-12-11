# Personal Finance App

Ứng dụng quản lý tài chính cá nhân cho thị trường Việt Nam. Triết lý: "Chi tiêu có chủ đích" — bảo vệ khoản chi mang lại hạnh phúc, cắt lãng phí, không thắt lưng buộc bụng cực đoan.

## Kiến trúc Hybrid 90/10 (mục tiêu AI < 500đ/user/tháng)
1. **Mobile (Flutter):** STT (`speech_to_text`) và OCR (`google_mlkit_text_recognition`) chạy on-device. Chỉ gửi text sạch lên backend.
2. **Backend (FastAPI + PostgreSQL):** 90% nghiệp vụ bằng code thuần: parser tiếng Việt (Regex + keyword), ngân sách, Q&A qua Intent + SQL.
3. **AI (Gemini Flash):** chỉ 2 chỗ: Fallback Parser khi `confidence_score < 0.8`, và Weekly Advisor (1 lần/tuần, < 500 token JSON).

Quy tắc: luôn ưu tiên on-device/backend trước, chỉ gọi AI khi thật cần.

## Cấu trúc
- `backend/app/models` SQLAlchemy 2.0 · `repositories` truy cập DB · `services` nghiệp vụ · `api` routers · `schemas` Pydantic
- `backend/app/services/parser/dictionaries.json` từ điển tiền tệ/keyword
- `backend/alembic` migration · `backend/tests` (parser/, services/)
- `mobile/lib/{features,data,core}`; STT/OCR ở `core/services/`

## Quy ước
- Tiền: `BIGINT` trong DB, `int` trong Python, đơn vị VND, không lẻ (không dùng float).
- Thời gian: DB lưu UTC (`timestamptz`; mọi session ép `timezone=UTC` trong `app/core/db.py`). Quy đổi sang `users.timezone` (mặc định `Asia/Ho_Chi_Minh`, UTC+7) khi truy vấn/hiển thị. Riêng `transactions.transaction_date` là kiểu `DATE` = ngày lịch theo giờ VN của user. Tuần tính Thứ 2 – Chủ nhật theo giờ VN.
- Luôn lưu `raw_input` (câu gốc từ voice/OCR/text) cùng `input_method` và `parsed_by` cho mọi giao dịch.
- Số dư cộng dồn của quỹ "Tiêu không áy náy" được tính từ `transactions`, không lưu thành cột.
- `weekly_guilt_free = (monthly_income - fixed_expenses - savings_goal) // 4` (chia nguyên). Kết quả âm thì về 0 và bật cờ `plan_exceeds_income`.
- Mọi nghiệp vụ theo ngày/tuần ("hôm nay" khi parse, lọc tháng mặc định, quỹ tuần, hạn mức AI) dùng `app/core/time.py` (`VN_TZ`, `today_vn()`, `vn_date()`), luôn giờ `Asia/Ho_Chi_Minh`, không theo `users.timezone`.
- Hạn mức AI: tối đa `AI_DAILY_LIMIT_PER_USER` (mặc định 10) lượt gọi Gemini mỗi user mỗi ngày VN, đếm trong bảng `ai_usage_daily`, tính cả lượt lỗi. Hết lượt thì trả kết quả Regex với `route="ask_user"`. Chỉ trừ chi ở danh mục không cố định (giao dịch chưa phân loại vẫn tính).
- Cộng dồn quỹ: bắt đầu từ tuần đầu tiên được cấu hình trọn vẹn sau `users.settings_updated_at` (ngày lưu cài đặt theo giờ VN phải ≤ Thứ 2 của tuần đó). Mỗi tuần `available = weekly + prev_carry`, `carry = max(0, available - spent)`, tối đa 4 tuần gần nhất. Tuần lố không trừ sang tuần sau, chỉ báo `last_week_overspent = max(0, last_week_spent - last_week_available)`. `last_week_available` là `null` (và overspent = 0) khi tuần trước chưa có ngân sách; cài đặt giữa tuần trước thì `last_week_available = weekly`. Mốc `settings_updated_at` chỉ đổi ở lần lưu đầu hoặc khi có số thay đổi (lưu lại y hệt không xoá cộng dồn); đổi số thì cộng dồn về 0 cho tới khi qua trọn một tuần.
- Ghi DB chỉ đi qua `repositories/` (router không tự `commit`).
- Test chạy trên Postgres thật (`tests/conftest.py`, rollback sau mỗi test); không mock kết quả để pass test. Được phép stub/fake duy nhất HTTP call ra external API (Gemini) trong pytest để kiểm thử luồng định tuyến mà không tốn quota; DB và logic nội bộ vẫn chạy thật 100%. Quy tắc "Postgres thật / không mock" này áp dụng cho backend `pytest`; Flutter widget test (`mobile/test/`) được dùng fake API client (`FakeFinanceApi`) để kiểm thử luồng UI, còn khớp JSON thật với backend do `mobile/test/api_contract_test.dart` và `mobile/integration_test/` (chạy với backend thật) đảm nhận.
- `happiness_score`: 1 Hối hận, 2 Bình thường, 3 Hạnh phúc, NULL chưa chấm.
- Auth MVP: ẩn danh theo thiết bị. App gửi header `X-Device-ID` (UUID lưu ở `flutter_secure_storage`). Mọi router nghiệp vụ inject `get_current_user` từ `app/api/deps.py` (tự tạo user nếu chưa có; `get_existing_user` thì trả 401). Bảng khác chỉ trỏ vào `users.id`, không trỏ `device_id`/`email`, để nâng lên Google/Apple chỉ sửa `deps.py`.
- Làm theo từng milestone, không viết toàn bộ trong một lượt. Parser tiếng Việt bắt buộc có unit test.

## Lệnh thường dùng
```bash
docker compose up -d db
cd backend && pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python -m app.services.category_seed   # seed danh mục hệ thống từ dictionaries.json (chạy lại an toàn)
uvicorn app.main:app --reload
pytest
```
