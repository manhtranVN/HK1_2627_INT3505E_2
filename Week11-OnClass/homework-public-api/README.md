# Bài tập về nhà — Phân tích một API công khai

Đối tượng: **Stripe REST API** (tài liệu công khai: https://docs.stripe.com/api).
Yêu cầu (slide 40): liệt kê các pattern API đó dùng và chỉ ra ít nhất một anti-pattern.

## 1. Các pattern Stripe đang dùng

| Pattern (theo bài B11-12) | Biểu hiện ở Stripe | Ví dụ endpoint / tham số |
|---|---|---|
| Idempotency key (request dedup, slide 30) | Header `Idempotency-Key` cho request ghi; server lưu key + kết quả, gửi lại cùng key trả lại đúng object cũ, không tạo bản sao | `POST /v1/payment_intents` + `Idempotency-Key: ...` |
| Cursor pagination (slide 15) | List dùng con trỏ là id object, không dùng offset; `limit`, `starting_after`, `ending_before`, cờ `has_more` | `GET /v1/charges?limit=10&starting_after=ch_...` |
| Tham chiếu / nhúng có chọn lọc (slide 23) | Mặc định chỉ giữ id của tài nguyên liên quan; muốn nhúng thì dùng `expand[]` | `GET /v1/charges/ch_...?expand[]=customer` |
| Webhook + event id + chữ ký + retry (slide 28-30, 33) | Server đẩy sự kiện tới endpoint đăng ký; mỗi event có id duy nhất (`evt_...`); header chữ ký `Stripe-Signature`; retry khi receiver không trả 2xx; receiver chống trùng theo event id | `POST https://merchant/notify` với payload `payment_intent.succeeded` |
| Custom method / action (slide 11) | Hành vi nghiệp vụ không phải CRUD đặt thành action riêng trên tài nguyên | `POST /v1/payment_intents/{id}/capture`, `/cancel`, `/confirm` |
| Thao tác dài / bất đồng bộ (slide 12) | Giao dịch đi qua máy trạng thái (`requires_payment_method`, `requires_capture`, `succeeded`...); client poll hoặc nhận webhook thay vì giữ kết nối | `GET /v1/payment_intents/{id}` để poll trạng thái |
| Phương thức chuẩn cho đọc (slide 6) | `GET` để đọc một tài nguyên và liệt kê tập hợp | `GET /v1/customers/{id}`, `GET /v1/customers` |

Nhận xét: Stripe ghép nhiều mẫu đúng như slide 37 — list dùng lọc + phân trang cursor; việc ghi an toàn nhờ idempotency key; hệ thống khác phản ứng nhờ webhook.

## 2. Anti-pattern chỉ ra được

### Anti-pattern 1 — Cập nhật bằng POST thay vì PATCH/PUT
Stripe cập nhật tài nguyên bằng `POST /v1/customers/{id}` (xem https://docs.stripe.com/api/customers/update), không dùng `PATCH` hay `PUT`.
Theo ngữ nghĩa phương thức chuẩn (slide 6, 10), `POST` không idempotent mặc định và không mang nghĩa "cập nhật một phần".
Hệ quả: gọi lại request cập nhật có thể tạo tác dụng phụ trùng; Stripe phải bù đắp bằng `Idempotency-Key`.
Đúng mẫu hơn là `PATCH` (JSON Merge Patch) cho cập nhật một phần, giữ nguyên các trường không gửi.

### Anti-pattern 2 — Không có field mask / partial retrieval
`GET` của Stripe trả về toàn bộ object; không có tham số kiểu `?fields=name,email` để chiếu một tập trường (slide 9).
`expand[]` chỉ cho phép nhúng thêm tài nguyên liên quan chứ không thu gọn trường.
Hệ quả: over-fetching — client tốn băng thông và phải tự lọc trường, đúng vấn đề slide 9 nêu.

## 3. Bài học
Chọn mẫu theo yêu cầu chứ không học thuộc: Stripe chấp nhận đánh đổi (POST cho cập nhật, không field mask)
nhưng bù lại bằng idempotency key và cursor pagination để vẫn vận hành được ở quy mô lớn.
Khi tự thiết kế API, nên dùng phương thức chuẩn đúng ngữ nghĩa và thêm field mask nếu tài nguyên rộng.

## Nguồn tham khảo
- https://docs.stripe.com/api/idempotent_requests
- https://docs.stripe.com/api/pagination
- https://docs.stripe.com/api/expand
- https://docs.stripe.com/webhooks
- https://docs.stripe.com/api/customers/update