# Plan — Trang "Đặt hàng thành công" sau checkout (lượt G)

Ngày 04/12/2026. Trạng thái: **dev đã duyệt theo đề xuất (04/12/2026)**. Bước 0 (xóa DB dev) chưa chạy, chờ dev chọn người chạy.

## Dev báo

Chọn COD rồi bấm "Đặt hàng" thì trình duyệt sang `http://localhost:8000/api/v1/ordering/checkout/qr`. Dev muốn có trang báo đặt hàng thành công với 2 nút:
- "Tiếp tục mua sắm": về trang chủ.
- "Chi tiết đơn hàng": mở trang chi tiết của chính đơn vừa đặt.

## Đã kiểm tra

1. **Log máy chủ** (`localhost:8000`): chỉ có 1 lần gửi đặt hàng, là `POST /api/v1/ordering/checkout/qr` → **500**. Lỗi: `column "order_detail_net_amount" of relation "order_detail" does not exist`.
   - Code và `infra/postgres/init.sql` (dòng 412) đã có cột này. DB Docker đang chạy được khởi tạo từ bản `init.sql` cũ, nên thiếu cột.
   - Lỗi này nằm trong `_place_order`, dùng chung cho cả COD và QR. **Hiện mọi lần đặt hàng đều lỗi 500**, dù chọn phương thức nào.
2. **Tái hiện COD → QR** trên code hiện tại, tài khoản test `khachhang123@gmail.com`, có chặn bước gửi để không tạo đơn. Chọn COD rồi bấm "Đặt hàng" thì form gửi tới `/checkout/cod`, không phải `/checkout/qr`.
   - Mình **chưa tái hiện được** việc COD bị chuyển sang QR. Xem câu hỏi mở GD-1.
3. **Spec bị lệch:** UC-19 Main 7 ghi "Sau khi transaction thành công, hệ thống hiển thị trang đặt hàng thành công kèm mã đơn". Code hiện chuyển thẳng tới chi tiết đơn (`ordering/router.py` dòng 187–191), chưa có trang thành công.

## Bước 0 — Sửa DB dev (dev quyết định, không giao Codex)

Tạo lại volume PostgreSQL để Docker chạy lại `init.sql` + `seed.sql`. **Thao tác này xóa toàn bộ dữ liệu DB dev hiện tại**, kể cả đơn và tài khoản tạo thêm khi thử.

```powershell
docker compose -f infra/docker-compose.yml down -v
docker compose -f infra/docker-compose.yml up -d
```

Theo AGENTS.md §3, dữ liệu đơn hiện có chỉ là seed để thử nên được phép khởi tạo lại. Bước này dev chạy, hoặc Claude chạy khi dev đồng ý.

## Thiết kế

### 1. Route mới `GET /api/v1/ordering/orders/{order_code}/placed` (name `order_placed`)

- Chỉ phiên Khách hàng. Chưa đăng nhập thì chuyển tới đăng nhập kèm `return_url`, như `customer_order_detail`. Phiên Nhân viên/Admin trả 403 như các route đơn hàng khác.
- Tham số path dùng model `OrderCodePath` trong `ordering/schemas.py`, truyền `Annotated[OrderCodePath, Path()]`: 8 ký tự Crockford, giống quy tắc mã đơn. Mã sai dạng thì hiện trang 404 qua `register_validation_page`.
- Dữ liệu lấy qua `service.get_customer_order(...)` có sẵn, nên chỉ đọc được đơn của chính khách. Đơn không tồn tại hoặc của người khác thì hiện trang 404 giống `customer_order_detail`.
- [GD-5] Đơn không còn ở trạng thái "Chưa xử lý" (ví dụ đã hủy) thì chuyển 303 sang chi tiết đơn, không hiện "Đặt hàng thành công".
- Header `no-store`. Thêm dependencies `load_header_counts` và `load_account_summary` như trang chi tiết đơn.

### 2. Đổi chuyển hướng sau khi đặt COD thành công

- `_place_checkout_order` với `payment_method == "cod"`: trả `303` tới `order_placed` thay vì `customer_order_detail`. Dùng mẫu POST → 303 → GET, nên tải lại trang thành công không gửi đơn lần nữa.
- [GD-2] QR giữ nguyên chuyển 303 tới chi tiết đơn có VietQR, vì UC-20 Main 4 yêu cầu hiện mã QR ngay sau khi đặt.
- Lỗi đặt hàng (400/409) giữ nguyên: hiện lại trang checkout.

### 3. Template `app/modules/ordering/templates/order_placed.html`

- `extends "storefront.html"`. Dùng lại lớp CSS sẵn có trong `ordering-shop.css` (`co-page`, `co-card`, `co-empty`, `co-btn co-btn--primary`, `co-btn co-btn--ghost`) và icon `order_icon('check')`, theo mẫu khối "Chưa có đơn hàng" ở `orders.html` (dòng 145–148). Không thêm CSS mới, trừ khoảng cách giữa 2 nút nếu cần.
- Nội dung:
  - Tiêu đề "Đặt hàng thành công".
  - "Mã đơn hàng: **XXXXXXXX**".
  - Phương thức "Thanh toán khi nhận hàng (COD)" và tổng thanh toán.
- 2 nút, theo thứ tự dev nêu:
  - "Tiếp tục mua sắm" → `request.url_for('root')` (trang chủ), kiểu `co-btn--ghost`.
  - "Chi tiết đơn hàng" → `request.url_for('customer_order_detail', order_code=...)`, kiểu `co-btn--primary`. [GD-3] Mở ngay trong tab hiện tại.
- Title trang: "Đặt hàng thành công · Sobie".

### 4. Tài liệu

- Sequence `docs/sequence/ordering/customer-orders.md`: bước POST COD trả `303 order_placed`; thêm sequence cho `GET /orders/{order_code}/placed`.
- UC-19: thêm dòng History về route trang thành công.
- `docs/DECISION.md`: ghi các GD đã chốt.
- API Contract: thêm route mới và đổi `Location` của COD. Codex soạn `api_contract_v2.5.md` từ bản v2.4, Claude kiểm rồi tải lên Drive thành file mới.

## Test

- **UC-19 AC-1 / Main 7** (`tests/ordering/`):
  - `POST /checkout/cod` thành công trả `303` với `Location` là `/api/v1/ordering/orders/{mã}/placed`.
  - `GET` trang đó trả 200 và có "Đặt hàng thành công", mã đơn, link về `/` và link tới chi tiết đơn.
- **UC-20 AC-1**: `POST /checkout/qr` vẫn trả 303 tới chi tiết đơn (hồi quy).
- **Test kiểm code** (`.artifact/tests/`): chưa đăng nhập thì chuyển đăng nhập; đơn của người khác hoặc mã sai dạng trả 404; đơn đã hủy thì chuyển sang chi tiết.
- **Kiểm tay** (sau bước 0): đặt một đơn COD thật trên trình duyệt, kiểm trang thành công và 2 nút.

## Ràng buộc cho Codex

- Không dùng skill superpowers và gitnexus (kể cả MCP gitnexus). Không commit, push hay đổi nhánh.
- Không reset DB/Docker. Không sửa `pyproject.toml`/`poetry.lock`, không thêm thư viện.
- Giữ 3 tầng Route → Service → Repository và luật facade. Template giữ kiểu xuống dòng hiện có.

## Quyết định của dev (04/12/2026)

- GD-2: QR giữ chuyển thẳng tới chi tiết đơn có VietQR.
- GD-3: "Chi tiết đơn hàng" mở trong tab hiện tại.
- GD-5: đơn không còn "Chưa xử lý" thì trang thành công chuyển 303 sang chi tiết đơn.
- GD-1 và GD-4 còn mở (xem dưới). Không chặn việc Codex làm phần code.

## Câu hỏi mở

- [GD-1] Mình chưa tái hiện được việc chọn COD mà lại sang `/checkout/qr`. Log chỉ có 1 lần gửi, tới `/qr`, và lỗi 500. Có thể lúc đó ô "Thanh toán online" đang được chọn. Nếu bạn chắc đã chọn COD, cho mình xin các bước bạn làm: có áp voucher không, có bấm "Sử dụng thông tin hồ sơ" không, có tải lại trang không. Sau bước 0, bạn thử lại; nếu vẫn sang `/qr` thì mình điều tra tiếp trước khi giao Codex.
- [GD-2] Đơn QR vẫn chuyển thẳng tới chi tiết đơn có mã QR như hiện tại (đề xuất), hay cũng qua trang thành công có thêm khối QR?
- [GD-3] "Chuyển qua tab chi tiết đơn hàng" là mở trang chi tiết đơn ngay trong tab hiện tại (đề xuất), hay mở tab trình duyệt mới?
- [GD-4] Bước 0 xóa dữ liệu DB dev. Bạn tự chạy, hay cho mình chạy?
- [GD-5] Mở lại link trang thành công khi đơn đã hủy hoặc đã xác nhận thì chuyển sang chi tiết đơn (đề xuất)?
