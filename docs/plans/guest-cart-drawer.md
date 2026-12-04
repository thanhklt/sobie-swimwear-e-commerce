# Plan — Ngăn giỏ hiển thị đầy đủ cho khách vãng lai (lượt F)

Ngày 04/12/2026. Trạng thái: **dev đã duyệt GD-1 đến GD-6 (sửa GD-3, GD-5); sẵn sàng thực thi**.

## Vấn đề

Khách vãng lai thêm vào giỏ thì localStorage `sobie.guest-cart` và số trên biểu tượng giỏ cập nhật đúng, ngăn giỏ có mở ra. Nhưng ngăn giỏ chỉ in câu "Bạn đang mua với tư cách khách. Đăng nhập để xem chi tiết và thanh toán." và để tạm tính là "—" (`app/static/js/cart-drawer.js` dòng 85–102, có từ commit `386f498`).

Nguyên nhân: localStorage chỉ giữ `variant_key` và `quantity`. Còn `GET /api/v1/shopping/cart` chỉ đọc giỏ trong DB và bắt buộc phiên Khách hàng. Không có route nào trả tên, ảnh, size, giá hiện tại và trạng thái bán cho giỏ trong trình duyệt. Xem trước mã giảm giá (`POST /api/v1/ordering/discount-preview`) cũng bắt buộc phiên.

Spec bị lệch:
- UC-18 2a: khách vãng lai "thêm, sửa, xóa được như Khách hàng".
- UC-18 Main 4: hiển thị từng dòng với ảnh, tên, size, đơn giá hiện tại, số lượng, thành tiền và tạm tính.
- UC-18 4a, Q26: giỏ không lưu giá, luôn hiển thị giá hiện tại.

## Quyết định của dev (04/12/2026)

- Giỏ phải hiển thị thông tin chính xác, nên giá và trạng thái luôn lấy từ server, không cache giá ở trình duyệt.
- **GD-1 (duyệt):** áp AC-7 "Hết hàng" cho ngăn giỏ của cả Khách hàng và khách vãng lai.
- **GD-2 (duyệt):** mỗi request tối đa 100 dòng.
- **GD-3 (sửa):** `variant_key` trùng trong request thì **cộng dồn** số lượng, không trả 422.
- **GD-4 (duyệt):** route xem giỏ khách vãng lai chỉ đọc dữ liệu công khai, phiên nào gọi cũng được.
- **GD-5 (sửa):** khách vãng lai dùng ngăn giỏ **giống hệt** Khách hàng, kể cả ô mã giảm giá và dòng giảm giá. Không có ghi chú "mua với tư cách khách". Chỉ khi bấm "Thanh toán" mới yêu cầu đăng nhập hoặc tạo tài khoản.
- **GD-6 (duyệt):** báo giá (`build_checkout_quote`, dùng cho ngăn giỏ và trang checkout) chỉ cộng dòng `sellable and in_stock` vào tạm tính và tính giảm giá trên tạm tính đó.

## Thiết kế

### 1. Shopping — dựng dòng giỏ dùng chung

- Tách thân `get_checkout_items` trong `shopping/service.py` thành `_cart_lines(db, quantities: dict[UUID, int])`. Hàm đọc biến thể qua `catalog.facade`, khuyến mãi sản phẩm, và tồn hiện hành qua `get_stock_for_cart_merge` (GD-1). Mỗi dòng giữ các trường hiện có và thêm `in_stock: bool`.
- `get_checkout_items(db, account_key)` gọi `_cart_lines` với số lượng trong DB.
- Hàm tổng hợp chung `_cart_summary(lines)` trả `{"items", "cart_count", "subtotal"}`. `cart_count` và `subtotal` chỉ tính dòng `sellable and in_stock`. `get_cart_view` (Khách hàng) và `get_guest_cart_view` (khách vãng lai) đều dùng hàm này.
- `shopping/facade.py` thêm `get_guest_cart_items(db, quantities)` (gọi `service._cart_lines`) cho ordering dùng ở mục 3.
- Hàm chuẩn hóa giỏ khách: `normalize_guest_quantities(items) -> dict[UUID, int]` cộng dồn khóa trùng (GD-3). Tổng sau cộng dồn mỗi khóa chặn ở `2_147_483_647`. Hàm này dùng chung cho mục 2 và mục 3.
- Lệnh import `promotion.service` và `inventory.service` có sẵn trong file thuộc việc tồn đọng §6, lượt này giữ nguyên.

### 2. Route mới `POST /api/v1/shopping/cart/guest-view` (name `cart_guest_view`)

- Không cần đăng nhập, phiên nào cũng gọi được (GD-4). Chỉ đọc, không ghi DB. `Cache-Control: no-store`. Middleware `Origin` áp dụng như mọi POST.
- Body JSON, schema `GuestCartViewBody` trong `shopping/schemas.py`: `{"items": [{"variant_key": UUID, "quantity": StrictInt > 0, ≤ 2_147_483_647}]}`. `items` tối đa 100 phần tử (GD-2). Khóa trùng được cộng dồn (GD-3).
- Trả 200 `{"items": [...], "cart_count": int, "subtotal": int}`, cùng dạng `GET /cart`. `variant_key` không còn trong catalog thì không có trong `items`. Body sai trả 422.

### 3. Ordering — `POST /api/v1/ordering/discount-preview` nhận giỏ khách vãng lai (GD-5)

- Có phiên Khách hàng: giữ nguyên, đọc giỏ trong DB.
- Phiên Nhân viên/Admin: giữ `403` như hiện tại.
- **Không có phiên:** thay vì `401`, đọc giỏ khách từ form `application/x-www-form-urlencoded`. Dùng các cặp trường lặp `variant_key` và `quantity` theo đúng thứ tự (như form gộp giỏ `POST /cart/merge`), cùng `voucher_code`/`voucher` như hiện tại. Áp các ràng buộc GD-2/GD-3: tối đa 100 cặp, cộng dồn khóa trùng. Dữ liệu sai trả `400` JSON `{"message": ...}`.
- `build_checkout_quote(session_factory, account_key, *, voucher_code, guest_quantities=None)`:
  - `account_key is None` thì lấy dòng qua `shopping_facade.get_guest_cart_items`, không đọc hồ sơ (`profile = None`).
  - Tính khuyến mãi cấp đơn bằng đúng `promotion_service.quote_order_discount` như Khách hàng, nên hai bên ra cùng kết quả.
- JSON trả về giữ nguyên dạng hiện tại cho cả hai trường hợp.
- GD-6: Tạm tính của báo giá (`build_checkout_quote`) chỉ cộng dòng `sellable and in_stock`, để khớp ngăn giỏ sau GD-1. Hiện ngăn giỏ ghi đè tạm tính bằng số của `discount-preview`; nếu báo giá vẫn cộng dòng hết hàng thì tạm tính sẽ nhảy khi áp mã. Hệ quả: trang checkout cũng không cộng dòng hết hàng vào tạm tính. Đặt hàng vẫn chặn như cũ vì `_place_order` tự kiểm tồn trong transaction.

### 4. Ngăn giỏ (`cart-drawer.js`, `guest-cart.js`)

Khách vãng lai đi đúng luồng của Khách hàng, chỉ khác nguồn dữ liệu.

- `loadCart()`:
  - Khách vãng lai có giỏ local: gọi `cart/guest-view` với `readGuestCart()`, rồi `renderCart(data)`, rồi `applyVoucher(readVoucher(), {silentEmpty: true})`. Không còn câu "mua với tư cách khách".
  - Giỏ local trống: hiện "Giỏ hàng trống." giống Khách hàng.
  - Lỗi mạng: "Không tải được giỏ hàng.", localStorage giữ nguyên.
- `applyVoucher()`: bỏ điều kiện `!isCustomer`. Với khách vãng lai, form gửi kèm các cặp `variant_key`/`quantity` từ `readGuestCart()`. Mã đã nhập lưu ở `sobie.voucher` như hiện tại, và nút "Thanh toán" mang `?voucher=` để sau khi đăng nhập checkout dùng lại mã.
- Dọn dữ liệu: khóa có trong localStorage mà không có trong `items` (biến thể đã bị xóa khỏi catalog) thì xóa khỏi localStorage.
- Số trên biểu tượng giỏ: sau khi tải, đặt bằng `data.cart_count` (chỉ đếm dòng còn bán và còn hàng).
- Nút trên dòng của khách vãng lai:
  - **+**: gọi `POST /cart/items` với `{variant_key, quantity: 1, guest_quantity: hiện tại}` để server kiểm tồn (E1). Thành công thì `storeGuestQuantity`. 409 thì hiện `message` (AC-3, số lượng giữ nguyên). Sau đó tải lại ngăn giỏ.
  - **−**: giảm 1 trong localStorage; về 0 thì xóa dòng. Tải lại ngăn giỏ.
  - **Xóa**: xóa dòng khỏi localStorage (AC-4). Tải lại ngăn giỏ.
- Nhãn dòng: "Ngừng bán" (`sellable=false`) như hiện tại, thêm "Hết hàng" khi `in_stock=false` (GD-1, AC-7). Áp dụng cho cả Khách hàng.
- `guest-cart.js` (`window.SobieCart`) thêm `setGuestQuantity(key, quantity)` (0 = xóa) và `removeGuestItems(keys)`.
- Nút "Thanh toán": giữ nguyên. Checkout chuyển khách chưa đăng nhập tới trang đăng nhập (có link tạo tài khoản) kèm `return_url`. Sau đăng nhập, giỏ local được gộp theo 2b.

### 5. Tài liệu

- Sequence:
  - `docs/sequence/shopping/cart-drawer.md`: thêm `POST /cart/guest-view` và luồng +/−/Xóa của khách vãng lai. Cập nhật GET cart (kiểm tồn, GD-1).
  - Sequence của `discount-preview` (trong `docs/sequence/ordering/`): thêm nhánh không có phiên.
- UC-18: thêm một dòng History về route mới và nhãn "Hết hàng" trong ngăn giỏ. UC-31: ghi khách vãng lai xem trước được giảm giá trong ngăn giỏ, chỉ đặt hàng mới cần đăng nhập.
- `docs/DECISION.md`: ghi GD-1 đến GD-6.
- API Contract: Codex soạn bản v2.4 local, gồm route mới, nhánh khách vãng lai của `discount-preview` và trường `in_stock`. Claude kiểm rồi tải lên Drive thành `api_contract_v2.4.md` (cách làm như v2.3).

## Test (chỉ theo AC, `tests/shopping/`, `tests/ordering/`)

- UC-18 AC-5 / Main 4 / 4a: khách vãng lai gửi giỏ 2 dòng, nhận đúng tên, size, giá sau khuyến mãi, thành tiền và tạm tính hiện hành. Đổi khuyến mãi rồi gọi lại thì giá đổi theo.
- UC-18 AC-7: dòng tồn 0 có `in_stock=false`, không tính vào `subtotal`/`cart_count`, cho cả giỏ Khách hàng và khách vãng lai.
- UC-18 E7 / AC-12 / AC-14: biến thể hoặc sản phẩm cha ngừng bán có `sellable=false`, không tính tiền.
- GD-3: gửi trùng khóa thì số lượng được cộng dồn.
- UC-31: khách vãng lai gửi giỏ và voucher hợp lệ tới `discount-preview`, nhận cùng mức giảm và tổng tiền như Khách hàng có cùng giỏ. Voucher sai thì nhận thông báo.
- Test kiểm code (không gắn AC, như route không ghi DB, chặn 100 dòng, cách dọn khóa lạ) đặt trong `.artifact/tests/`.

## Ràng buộc cho Codex

- Không dùng skill superpowers và gitnexus (kể cả MCP gitnexus). Không commit, push hay đổi nhánh.
- Không reset DB/Docker. Không sửa `pyproject.toml`/`poetry.lock`, không thêm thư viện.
- Giữ 3 tầng Route → Service → Repository và luật facade (ordering gọi shopping qua `shopping.facade`). JS giữ CRLF.

## Câu hỏi mở

- Chưa có. Điểm nào Codex phải giả định thì gắn [GD] trong báo cáo.
