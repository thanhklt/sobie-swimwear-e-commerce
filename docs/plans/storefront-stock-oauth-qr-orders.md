# Plan — Storefront: còn hàng xếp trước, Google OAuth 404, QR hiển thị mờ, dòng đơn hàng chồng chữ, seed đa dạng (05/12/2026) [GD]

> Trạng thái: **dev đã duyệt mục 1, 3, 4, 5 (05–06/12/2026)**; mục 2 không sửa; **mục 6** (tối đa 5 banner bộ sưu tập trên trang chủ, dev thêm 06/12/2026) đã chốt H1–H8.
> **06/12/2026: dev duyệt toàn bộ plan, yêu cầu Codex thực thi** (mục 1, 3, 4, 5, 6; mục 2 không làm).
> 06/12/2026, dev chốt S1–S6 theo đề xuất, riêng S4 đổi: top bán chạy ưu tiên sản phẩm Nữ; S5 đổi: tự thêm banner, lấy từ sobie.vn.
> 05/12/2026, dev chốt:
> - Q1–Q4, Q6, Q8: đồng ý theo đề xuất (GD-1 → GD-6, GD-8 → GD-10, GD-12 đã chốt).
> - Q5: **Google OAuth không sửa** (lỗi do môi trường, xem mục 2).
> - Q7: test không gắn với AC thì đặt trong `.artifact/` (GD-11 đã chốt).
> - Q9 mở rộng thành mục 5: sửa `infra/postgres/seed.sql` cho đa dạng đơn hàng, số lượng tồn kho, khuyến mãi, bộ sưu tập.
> Nguồn: 4 lỗi dev báo 05/12/2026 kèm 3 ảnh (callback Google trả `{"detail": "Not Found"}`, checkout chỉ còn COD,
> dòng đơn `#NP1T5VYB` có "3 sản phẩm" đè lên huy hiệu "Chờ xác nhận").
> Mục 1 và mục 3 **lệch source of truth** (spec UC-09/10/11 và quyết định B-16 ngày 05/12/2026); dev đã đồng ý đổi, cập nhật
> spec trong cùng lượt.

## Context đã đọc

- Spec: UC-09 (bước 3, AC-10, AC-15, AC-24, AC-25), UC-10 (bước 4, AC-3, AC-7), UC-11 (bước 4, 5d, AC-5), UC-20, UC-21 bước 1;
  `docs/plans/storefront-bug-sweep.md` (B-16).
- Code: `catalog/{service,repository,cache,facade}.py`, `inventory/{service,facade}.py`,
  `identity/router/{__init__,registration}.py`, `identity/google_oidc.py`, `config/settings.py`, `.env`, `.env.example`,
  `ordering/router.py`, `ordering/templates/{checkout,orders}.html`, `static/css/ordering-shop.css`, `shared/web/rendering.py`.
- Sequence: `catalog/get-home.md`, `catalog/get-search.md`, `identity/get-register-google-callback.md`,
  `ordering/get-checkout.md`, `ordering/customer-orders.md`.
- Chưa đối chiếu thư mục Google Drive (source of truth thứ hai). Mốc test trên `main` (`a29283a`): 148 passed, 210 lỗi
  thiết lập do thiếu `UC01_TEST_DATABASE_URL`.

---

## Mục 1 — Sản phẩm còn hàng phải xếp trước sản phẩm hết hàng

**Nguyên nhân (đã xác minh):** không có bước sắp xếp nào xét tồn kho.

- Trang tìm kiếm/danh mục (UC-10 đi qua UC-11): `_filter_products` → `_sort_products` (`catalog/service.py:1037`) chỉ sắp theo
  `product_created_at DESC` / giá sau giảm / tên, khóa phụ `product_id ASC`. Cờ `out_of_stock` đã có sẵn trong `cache.Product`
  (cache Redis `catalog:products`) nhưng không được dùng khi sắp.
- `best_sellers=week` (`service.py` ~574–584): sắp theo hạng tuần hoặc theo giá, không xét tồn.
- Trang chủ: khối "Hàng mới" = `_sort_products(products, "newest")[:8]`; khối "Bán chạy" = `home_product_rows(db, 4, top15)`,
  cắt 4 ngay trong SQL theo hạng.
- Cache không phải nguyên nhân: `out_of_stock` được tính lại khi cache bị xóa, và cache đã được xóa khi nhập kho
  (`inventory.confirm_receipt` → `catalog.bump_catalog_version`), đặt đơn, hủy đơn, đổi khuyến mãi. TTL tối đa 3600 giây.

**Lệch spec:** UC-10 bước 4 / AC-3, UC-11 bước 4, 5d / AC-5 và UC-09 bước 3 / AC-15 quy định thứ tự chỉ theo thời gian tạo,
giá, tên hoặc hạng tuần. Yêu cầu mới phải được ghi vào spec trước khi code (xem Q1).

**"Còn hàng"** = đúng điều kiện của nhãn "Hết hàng" hiện có: có ít nhất một biến thể `ACTIVE`, giá > 0, tồn > 0. `[GD-1]`

**Cách sửa (theo đề xuất ở Q2–Q4):**
1. `_sort_products` (`catalog/service.py:1037`): sau khi sắp theo tiêu chí đang chọn, sắp ổn định thêm một lần theo
   `row.out_of_stock` (False trước). Còn hàng đứng trước; trong mỗi nhóm giữ nguyên tiêu chí đang chọn + `product_id ASC`.
   Áp cho mọi tiêu chí: Mới nhất, Giá tăng/giảm, Tên. `[GD-2]` Sắp trước khi phân trang (đang đúng, `_pagination` chạy sau).
2. Nhánh `best_sellers=week` (`search_products`): sau khi sắp theo hạng hoặc giá, `items.sort(key=lambda item: item.out_of_stock)`
   (ổn định). Tập top 10 không đổi. `[GD-3]`
3. Trang chủ "Hàng mới": nhờ bước 1, `_sort_products(products, "newest")[:8]` sẽ lấy sản phẩm còn hàng mới nhất trước, thiếu thì
   mới bù bằng sản phẩm hết hàng. `[GD-4]` (Phương án khác: giữ đúng 8 sản phẩm mới nhất, chỉ đẩy hết hàng xuống cuối khối.)
4. Trang chủ "Bán chạy" (`get_home_page`): gọi `home_product_rows(db, 15, product_ids=top15)` (thay vì 4), dựng thẻ bằng
   `_home_cards`, sắp ổn định theo `out_of_stock`, rồi lấy 4. `[GD-5]` (Phương án khác: giữ 4 sản phẩm theo hạng, chỉ đổi thứ tự.)
5. Không đổi: route, schema, cache, sản phẩm liên quan ở trang chi tiết (UC-12) `[GD-6]`.

**Spec cần cập nhật (sau khi dev chốt):** UC-10 bước 4 + AC mới, UC-11 bước 4/5d + AC mới, UC-09 bước 3 (Hàng mới, Bán chạy)
+ AC-15/AC-10/AC-25 nếu chọn GD-4/GD-5. AC mới đề xuất:
"Given A (còn hàng, tạo 01/11) và B (hết hàng, tạo 10/11) — When mở danh sách không chọn sắp xếp — Then A đứng trước B";
một AC tương tự với "Giá tăng dần".

**Sequence:** `catalog/get-search.md` (đoạn 11 và bước "Lọc và sắp xếp bằng Python": thêm "còn hàng trước"; nhánh
`best_sellers`), `catalog/get-home.md` (bước 54 "Lấy 8 sản phẩm mới nhất" và bước lấy khối Bán chạy).

**Test theo AC:**
- `tests/catalog/test_uc10_uc11_product_listing.py`: test AC mới với cả `newest` và `price_asc` (dạng monkeypatch giống
  `test_uc10_ac4_ac6_uc11_ac6_price_sort_and_card_use_sale_price`, không cần DB).
- `tests/catalog/test_uc09_storefront_home.py`: sửa/thêm test cho AC-15 và AC Bán chạy theo lựa chọn GD-4/GD-5 (cần DB test).
- Test cũ AC-3, AC-5, AC-31/32 phải vẫn pass (dữ liệu toàn còn hàng); test nào có sản phẩm hết hàng thì cập nhật kỳ vọng theo spec mới.

**Kiểm chứng trên trình duyệt (8001):** `/api/v1/catalog/search`, `/api/v1/catalog/search?sort=price_asc`,
`?best_sellers=week`, trang chủ: không thẻ "Hết hàng" nào đứng trước thẻ còn hàng (kiểm bằng JS trên thứ tự `.home-card__badge`),
kể cả trang 2. Seed khách đã có sản phẩm hết hàng (README).

---

## Mục 2 — Đăng nhập Google trả `{"detail": "Not Found"}` — **không sửa (dev chốt 05/12/2026)**

Giữ phần dưới để tra cứu. Không đổi code, `.env`, README hay sequence. Khi chạy thử Google ở máy dev: chạy Sobie đúng cổng
trong `GOOGLE_REDIRECT_URI` (hiện là 8000).

**Nguyên nhân (đã xác minh, không phải lỗi code):** callback được gửi về một app khác.

- Route có thật: `GET /api/v1/identity/register/google/callback` (`identity/router/registration.py:174`, prefix
  `/api/v1/identity` ở `identity/router/__init__.py:11`). Không có fallback: `google_oidc.py:86–91` lấy cứng
  `Config.GOOGLE_REDIRECT_URI`.
- `.env`: `GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/identity/register/google/callback`.
- Sobie đang chạy ở **8001**. Cổng **8000** đang bị một dự án FastAPI khác chiếm: tiến trình `fastapi dev ./src/` từ virtualenv
  `fastapi-lab`, OpenAPI tên **"Bookly"**.
- Gọi thử cùng URL callback:
  - `localhost:8000` → `404 application/json {"detail":"Not Found"}` (đúng như ảnh).
  - `localhost:8001` → `400 text/html` trang lỗi của Sobie (state không hợp lệ, đúng hành vi UC-01 E-case).
- Google chỉ chấp nhận `redirect_uri` khớp chính xác URI đã đăng ký trong Google Cloud Console, nên không thể tự "fallback" sang cổng khác.

**Cách sửa (chọn 1, Q5):**
- **A (đề xuất):** chạy Sobie ở 8000 như `.env`: dừng app Bookly, chạy cấu hình `sobie-web` trong `.claude/launch.json`.
  Không sửa code hay cấu hình.
- **B:** giữ 8001: đổi `.env` thành `GOOGLE_REDIRECT_URI=http://localhost:8001/api/v1/identity/register/google/callback`,
  dev thêm URI này vào "Authorized redirect URIs" của OAuth client trên Google Cloud Console, rồi khởi động lại server
  (`Config` đọc lúc khởi động).
- Cả hai: mở storefront bằng đúng host trong redirect URI (`localhost`, không phải `127.0.0.1`), vì cookie trình duyệt dùng để
  khớp `state` gắn theo host.
- Tùy chọn `[GD-7]`: thêm một đoạn ngắn "Đăng nhập Google ở máy dev" vào `README.md` (cổng phải khớp `GOOGLE_REDIRECT_URI`).

**Sequence / test:** không đổi endpoint, không có AC mới → không cập nhật sequence, không thêm test.

**Kiểm chứng:** `curl` URL callback ở cổng trong redirect URI phải trả HTML 400 của Sobie, không phải JSON 404. Trên trình
duyệt: Đăng nhập → "Tiếp tục với Google" → dev tự chọn tài khoản Google → quay về storefront đã đăng nhập.

---

## Mục 3 — Thanh toán QR phải hiển thị mờ, không ẩn

**Nguyên nhân (đã xác minh):** làm theo B-16 (dev chốt 05/12/2026: "ẩn thanh toán QR, checkout chỉ COD"). `checkout.html:127–135`
bọc lựa chọn QR trong `{% if qr_payment_enabled %}`, cờ `QR_PAYMENT_ENABLED: bool = False` (`config/settings.py:22`).

**Thay đổi quyết định:** dev muốn QR **hiển thị nhưng vô hiệu** thay vì ẩn. Ghi bổ sung vào B-16 trong
`docs/plans/storefront-bug-sweep.md` và memory dự án. Vẫn **không** cho đặt đơn QR khi cờ tắt.

**Cách sửa:**
1. `ordering/templates/checkout.html`: luôn render lựa chọn QR. Khi cờ tắt:
   `<label class="co-option co-option--disabled">` + `<input type="radio" name="pay_method" value="qr" disabled>`, dòng phụ
   "Sắp ra mắt" `[GD-8]`. Radio `disabled` không chọn được và không được gửi theo form. Khi cờ bật: giữ nguyên như hiện tại.
2. Form `action` và JS đổi action (khối `{% if qr_payment_enabled %}`) giữ nguyên: cờ tắt thì luôn gửi `POST /checkout/cod`.
3. `router.py:182` giữ nguyên: `POST /checkout/qr` khi cờ tắt vẫn trả lại checkout với thông báo chỉ hỗ trợ COD.
4. `static/css/ordering-shop.css` (cạnh `.co-option`, ~dòng 215–247): thêm
   `.co-option--disabled { opacity: .55; cursor: not-allowed; }` và không đổi nền khi hover. Dùng màu sẵn có. `[GD-9]` mức mờ.
5. Các câu "COD / QR" ở trang chủ, chi tiết sản phẩm, FAQ, chính sách: giữ chỉ COD như B-16. `[GD-10]`

**Spec / sequence:** `ordering/get-checkout.md` dòng 41–42: "Cờ tắt → 200 checkout, lựa chọn QR hiển thị mờ (vô hiệu), biểu mẫu
chỉ gửi POST /checkout/cod". UC-20 chưa có ghi chú tạm tắt mà B-16 yêu cầu → thêm Notes: "(05/12/2026) QR hiển thị mờ ở checkout,
không chọn được, đến khi có webhook SePay (UC-25)".

**Test:** không có AC nào về việc hiển thị QR khi tạm tắt → kiểm bằng script trong `.artifact/` (dev chốt 05/12/2026):
cờ tắt → HTML checkout có `value="qr" disabled`, form action là `/checkout/cod`; `POST /checkout/qr` vẫn trả 409.
Test UC-19/UC-20 hiện có (bật cờ bằng monkeypatch) phải vẫn pass.

**Kiểm chứng trên trình duyệt (8001):** đăng nhập khách seed, có giỏ, mở checkout: thấy 2 lựa chọn, QR mờ, bấm vào không chọn
được, COD vẫn được chọn; chụp màn hình desktop và 375px.

---

## Mục 4 — Dòng đơn hàng: "3 sản phẩm" đè lên huy hiệu trạng thái

**Nguyên nhân (đã xác minh trên 8001 bằng tài khoản khách seed):**

- `.order-card` (`ordering-shop.css:889–898`) là lưới 7 cột trên một hàng:
  `minmax(7.5rem, 9.5rem) auto minmax(0, 1.4fr) auto auto auto auto`. Cột tóm tắt ("N sản phẩm" + tên) là `minmax(0, …)`
  nên chỉ nhận phần còn lại và có thể co về 0. `.order-card__count` không có `white-space: nowrap`.
- Thẻ đơn nằm trong khung tài khoản có sidebar nên chỉ rộng tối đa **856px** ở mọi màn từ 1280px trở lên, và **625px** ở màn 1024px
  (vẫn trên mốc `@media (max-width: 960px)` nên vẫn dùng lưới 7 cột).
- Tổng bề rộng các cột còn lại đã vượt chỗ trống: mã đơn 152 + ảnh tối đa 157 (2 ảnh + ô "+1") + huy hiệu ~115 + thanh toán ~110
  + tổng tiền ~103 + nút 121 + khoảng cách ~143 ≈ 800px.
- Đo được:
  - 1280px và 1440px, đơn có 2 ảnh + "+1" (giả lập bằng DOM vì seed không có đơn như vậy): cột tóm tắt còn **4px**,
    "3 sản phẩm" bị ngắt 3 dòng và **đè lên huy hiệu**, giống ảnh dev gửi.
  - 1280px, đơn `D3M00007` (huy hiệu "Giao thất bại"): "8 sản phẩm" đã xuống 2 dòng.
  - 1024px: cột ảnh và cột tóm tắt đều về **0px**.
- Mỗi `.order-card` là một lưới riêng nên các cột không thẳng hàng giữa các đơn.
- `docs/sequence/ordering/customer-orders.md` chỉ mô tả luồng dữ liệu, không quy định bố cục. Dữ liệu đúng UC-21 bước 1.
  Lỗi chỉ nằm ở CSS.

**Cách sửa (chỉ CSS, `app/static/css/ordering-shop.css`; template giữ nguyên):**
1. Lưới desktop 5 cột, 2 hàng `[GD-12]`:
   ```css
   .order-card {
     grid-template-columns: 9.5rem 9.8rem minmax(7.5rem, 1fr) 8.25rem 7.75rem;
     grid-template-areas:
       "id thumbs summary status  total"
       "id thumbs summary payment action";
   }
   ```
   Huy hiệu nằm trên phương thức thanh toán, tổng tiền nằm trên nút "Xem chi tiết". Cột có độ rộng cố định nên các đơn thẳng hàng.
   Bề rộng tối thiểu ≈ 792px < 856px.
2. Đổi mốc chuyển sang bố cục xếp chồng (đang có ở `@media (max-width: 960px)`) từ theo viewport sang theo bề rộng danh sách:
   `.order-list { container-type: inline-size; }` + `@container (max-width: 800px)` dùng các `grid-template-areas` xếp chồng hiện có.
   Để màn 961–~1180px (thẻ 625–800px) không bị vỡ.
3. `.order-card__count { white-space: nowrap; }`, `.order-card__summary { min-width: 0; }`. Tên sản phẩm vẫn cắt 2 dòng như hiện tại.
4. Khi thực hiện, chạy ui-consistency:adjusting → verifying cho trang danh sách đơn.
5. Dữ liệu tái hiện: mục 5 thêm đơn 3 và 5 dòng hàng cho khách seed (thay GD-13).

**Sequence / test:** không đổi endpoint → không cập nhật sequence. Không đổi hành vi theo AC → không thêm test trong `tests/`;
script JS kiểm chồng chữ lưu trong `.artifact/`. Chạy lại `poetry run pytest -q tests` để chắc không hỏng gì.

**Kiểm chứng trên trình duyệt (8001):** `/api/v1/ordering/orders` ở 375, 961, 1024, 1280, 1440px. Script JS kiểm từng thẻ: chữ
`.order-card__count` không giao với `.order-badge`, "N sản phẩm" trên 1 dòng, các cột thẳng hàng giữa các thẻ, trang không cuộn
ngang. Chụp màn hình trước/sau.

---

## Mục 5 — Seed đa dạng: đơn hàng, tồn kho, khuyến mãi, bộ sưu tập

Theo AGENTS.md §3, chỉ sửa thẳng `infra/postgres/seed.sql` (không migration). `init.sql` không đổi.

### Hiện trạng (đọc `seed.sql` và đếm trên DB dev `sobieDB`, chỉ đọc)

| Nhóm | Hiện có | Hệ quả |
| --- | --- | --- |
| Tồn kho | 200 sản phẩm (SP-0001 → SP-0200), 199 đang bán. Chỉ 12 sản phẩm có tồn: SP-0001, SP-0002 (PN-0001) và 10 sản phẩm bán chạy (PN-0002, 24 cái mỗi size). | ~94% thẻ hiện "Hết hàng"; không kiểm được mục 1, tồn thấp (ngưỡng `LOW_STOCK_THRESHOLD = 5`), size hết lẻ. |
| Phiếu nhập | 2 phiếu `CONFIRMED`, 1 nhà cung cấp. | Không có phiếu `DRAFT` / `CANCELLED`, nhà cung cấp ngừng hợp tác; thu-chi chỉ có 1 năm. |
| Đơn hàng | 15 đơn `D3M00001–15`, cùng 1 khách, đều COD, mỗi đơn 1 dòng; chỉ có `DELIVERED`, `CANCELLED`, `DELIVERY_FAILED`. | Không có đơn Chờ xác nhận / Đang xử lý / Chờ lấy hàng / Đang giao, đơn nhiều dòng (lỗi mục 4), đơn QR, đơn có giảm giá. |
| Hóa đơn | Snapshot seed dùng khóa `customer_name`, `shipping_address`; `invoice_service._invoice_view` đọc `customer.name`, `customer.address`. | Hóa đơn seed hiện thiếu tên và địa chỉ khách (lỗi phát hiện thêm). |
| Khuyến mãi | 2 KM sản phẩm (SP-0024 20%, SP-0057 10%), 3 voucher (`HE2026`, `SOBIE10`, `HETHAN5`); 0 KM theo đơn; không đơn nào dùng KM. | Không kiểm được KM theo đơn, voucher sắp diễn ra / hết lượt / tắt, giá gạch trên nhiều thẻ. |
| Bộ sưu tập | `Hè 2026`, `Demo`, mỗi cái 1 sản phẩm; ảnh banner chỉ có `he-2026.jpg`, `demo.jpg`. | Lọc theo bộ sưu tập gần như rỗng. |

DB dev hiện không khớp seed (10 đơn, có đơn khách tự đặt như `NP1T5VYB`), vì seed chỉ chạy khi volume trống.

### Thiết kế

Giữ nguyên mọi dữ liệu README và test đang nhắc tới: 3 tài khoản test, SP-0001 (2.000đ demo QR), SP-0002, SP-0200, giỏ và
wishlist khách demo, 15 đơn `D3M…` (xếp hạng bán chạy UC-09), KM-0001 → KM-0005. Các khối mới thêm **sau** khối hiện có, dùng
bảng tạm `ON COMMIT DROP` như `sobie_seed_sales_orders`. Mọi số liệu tất định (không `random()`).

**5.1 Tồn kho và phiếu nhập**
- Nhà cung cấp: thêm `NCC-0002` (đang hợp tác), `NCC-0003` (`INACTIVE`).
- Phân tầng cho sản phẩm đang bán chưa có tồn, theo số thứ tự `n` của mã `SP-xxxx` `[GD-S1]`:
  - `n % 10 ∈ {0, 1, 2}` → **hết hàng** (không nhập) — khoảng 30%.
  - `n % 10 = 3` → **còn một size**: chỉ size đầu tiên nhập 2 cái, các size khác không nhập.
  - `n % 10 = 4` → **tồn thấp**: mỗi size 2–4 cái (dưới ngưỡng 5).
  - còn lại → mỗi size `8 + (n * 7) % 33` cái (8–40).
  - Ép **hết hàng** cho SP-0003, SP-0015, SP-0043, SP-0192 để wishlist khách demo vẫn đúng chú thích "còn hàng / hết hàng / ngừng bán".
  - Biến thể `INACTIVE` hoặc giá 0 không nhập.
- Phiếu: `PN-0003` `CONFIRMED` (NCC-0002, ngày 15/03 năm trước, phần lớn hàng); `PN-0004` `CONFIRMED` (NCC-0001, khoảng 45 ngày
  trước, nhập thêm cho nhóm "còn lại" có `n` chẵn) — giá vốn bình quân gia quyền làm tròn `ROUND_HALF_UP` đúng như
  `inventory.service.confirm_receipt`; `PN-0005` `DRAFT`, `PN-0006` `CANCELLED` (không tác động tồn).
- Giá nhập = 55–65% giá bán, làm tròn nghìn đồng `[GD-S1]`.
- Tồn cuối = tổng phiếu `CONFIRMED` − số lượng của đơn ở `PENDING`, `CONFIRMED`, `AWAITING_PICKUP`, `SHIPPING`, `DELIVERED`
  (đơn `CANCELLED` và `DELIVERY_FAILED` đã hoàn tồn). Không biến thể nào âm.

**5.2 Khách hàng** `[GD-S2]`
- Thêm 3 khách: `khachhang2@example.com`, `khachhang3@example.com`, `khachhang4@example.com` (mật khẩu theo cùng cơ chế
  `sobie.seed_test_password_hash` / `crypt(...)`, ghi vào bảng tài khoản test trong README), mỗi khách có giỏ + wishlist rỗng
  (UC-01 Q39), ngày đăng ký rải trong 2 năm. Một khách `LOCKED` để màn quản lý khách hàng có đủ trạng thái.

**5.3 Đơn hàng** — thêm khoảng 30 đơn mã `S5Dxxxxx` (đúng mẫu `^[0-9A-HJKMNP-TV-Z]{8}$`)
- Hai bảng tạm: đầu đơn (mã, email khách, số giờ trước, trạng thái, COD/QR, mã voucher hoặc mã KM đơn, nguồn + ghi chú hủy) và
  dòng đơn (mã đơn, `variant_id`, số lượng).
- Khách demo `khachhang123` thêm ~12 đơn để danh sách có 3 trang (10 đơn/trang) và đủ trạng thái:
  - `PENDING` ×2 (một đơn **3 dòng** → "+1", một đơn **5 dòng** → "+3"; tái hiện lỗi mục 4), `CONFIRMED`, `AWAITING_PICKUP`,
    `SHIPPING` (3 dòng), `CANCELLED` bởi khách từ `PENDING`, `CANCELLED` bởi nhân viên từ `CONFIRMED` có ghi chú lý do.
  - `DELIVERED` dùng voucher `HE2026`; `DELIVERED` hưởng KM theo đơn; `DELIVERED` có dòng hưởng KM sản phẩm (SP-0024).
  - QR: một đơn `DELIVERED`/`PAID` kèm `payment.bank_transaction` `MATCHED`; một đơn `CANCELLED` bởi `SYSTEM` quá 24 giờ
    chưa thanh toán (UC-24). **Không** tạo đơn QR chờ thanh toán còn hạn, vì chi tiết đơn sẽ hiện mã QR tài khoản demo
    (memory QR, rủi ro khách chuyển tiền thật) `[GD-S3]`.
- 3 khách mới: ~18 đơn `DELIVERED` rải trong 3 năm (năm−2, năm−1, các quý năm nay) để trang Thống kê thu-chi 3 năm và Top 10
  theo quý có dữ liệu.
- **Bán chạy tuần ưu tiên đồ nữ** (dev chốt S4 06/12/2026): top 4 trang chủ toàn sản phẩm Nữ, top 10 có 7 Nữ, giữ 3 sản phẩm
  Nam/Trẻ em cho đa dạng; không hòa số lượng. Số lượng giao thành công trong 168 giờ:

  | Hạng | Sản phẩm | Giới tính | SL | Cách đạt |
  | --- | --- | --- | --- | --- |
  | 1 | SP-0004 Annabella | Nữ | 14 | sửa `D3M00010` 12 → 14 |
  | 2 | SP-0038 Sea Shell | Nữ | 12 | đơn mới (7 + 5, hai size) |
  | 3 | SP-0024 Hot Pearl (KM 20%) | Nữ | 11 | sửa `D3M00001` 4 → 5, `D3M00002` 5 → 6 |
  | 4 | SP-0011 LANE Open-back Red | Nữ | 10 | sửa `D3M00011` 8 → 10 |
  | 5 | SP-0029 Sea Saly | Nữ | 9 | đơn mới |
  | 6 | SP-0005 Valeria | Nữ | 8 | sửa `D3M00014` 3 → 8 |
  | 7 | SP-0019 Hot Ora | Nữ | 7 | đơn mới |
  | 8 | SP-0048 Ocean Tube | Nam | 6 | giữ |
  | 9 | SP-0057 Sea Halin (KM 10%) | Nam | 5 | giữ |
  | 10 | SP-0080 Sea Zale | Trẻ em | 4 | giữ |

  SP-0102 (3), SP-0056 (2), SP-0058 (1) vẫn trong top 15. Đơn trong 168 giờ của 3 khách mới chỉ dùng các sản phẩm trên để không
  đổi hạng. SP-0038, SP-0029, SP-0019 thuộc tầng tồn "còn lại" nên đủ hàng; mọi sản phẩm top 10 còn hàng sau khi trừ đơn.
  README đang không ghi số lượng `D3M…`; test UC-09 dùng fixture riêng.
- Tính tiền đúng như code đặt hàng:
  - Đơn giá dòng = giá bán lúc seed; giá sau KM sản phẩm = `round(giá × (100 − %) / 100)` (`numeric` của PostgreSQL làm tròn
    như `ROUND_HALF_UP` với số dương); `order_detail_product_promotion_key` gắn KM.
  - Giảm cấp đơn theo đúng cách tính của `promotion_service.confirm_order_discount` (đối chiếu khi viết), tiền hàng phải đạt
    ngưỡng; một đơn chỉ một KM đơn **hoặc** một voucher.
  - `order_detail_net_amount` phân bổ giảm cấp đơn như `_allocate_net_amounts` (phần nguyên trước, phần dư bù 1đ theo phần dư
    lớn nhất, hòa thì theo `variant_key`), viết bằng window function.
  - `order_total_price = tiền hàng sau KM sản phẩm − giảm cấp đơn + 12.000`; `order_detail_cost_price` = giá vốn của biến thể.
  - `promotion_used_amount` = số đơn dùng KM đó và không `CANCELLED` (`cancellation_service` chỉ trả lượt khi hủy).
- `order_status_history` đúng đường đi của từng trạng thái (nguồn `CUSTOMER` / `EMPLOYEE` / `SYSTEM` / `SHIPPING_SIMULATOR`),
  `order_updated_date` = thời điểm chuyển cuối; `DELIVERED` COD → `PAID`.
- Hóa đơn: mọi đơn `DELIVERED` (cả 15 đơn cũ) dùng đúng dạng snapshot của `ordering/service.py` ~663 (`items[]` có
  `discounted_unit_price`, `discount_amount`; `subtotal`, `product_discount`, `order_discount`, `shipping_fee`,
  `total_payment`, `customer{name, phone, address, email}`, `payment_method`) — sửa luôn lỗi thiếu tên/địa chỉ ở hóa đơn seed.
- Giỏ khách demo giữ nguyên, số lượng không vượt tồn mới.

**5.4 Khuyến mãi** — thêm KM-0006 → khoảng KM-0020
- Theo sản phẩm (~8): 15%, 25%, 30%, 50%; gồm sản phẩm còn hàng, hết hàng, tồn thấp, một phụ kiện; một KM `DISABLED` cũ trên
  sản phẩm đã có KM khác đang bật (đúng chỉ mục "tối đa một KM bật mỗi sản phẩm").
- Theo đơn (`ORDER`): đang chạy 5% từ 1.000.000đ và 8% từ 2.000.000đ (để kiểm chọn mức có lợi nhất), sắp diễn ra, đã hết hạn,
  `DISABLED`, hết lượt (`used = quantity`).
- Voucher (`CODE`): sắp diễn ra, hết lượt, `DISABLED`, và một mã có chữ thường `Sobie15` (memory: giữ nguyên hoa/thường).
  Trang chủ hiển thị 3 voucher: `promotion_home_order_no` 1–3.
- Giữ KM-0001 → KM-0005 như README.

**5.5 Bộ sưu tập**
Dev chốt S5 (06/12/2026): tự thêm ảnh banner, lấy từ sobie.vn. Tên bộ sưu tập theo bộ sưu tập thật trên sobie.vn và khớp tên
sản phẩm đã import (ví dụ "Hot Ora", "Sea Shell", "LANE", "Ocean Rica", "Warmy").

Đã rà sobie.vn ngày 06/12/2026: trang bộ sưu tập không có banner riêng; trang chủ chỉ có 2 ảnh ngang (Chubby, kính lặn). Ảnh dùng
được lấy từ trang chủ, blog của Sobie và ảnh dev gửi. Lưu vào `app/static/images/collections/`:

| Bộ sưu tập (mới) | File lưu | Nguồn | Kích thước | Gán sản phẩm |
| --- | --- | --- | --- | --- |
| `Seaside Holidays` | `seaside-holidays.webp` | Ảnh dev gửi 06/12/2026 (bản lưu: thư mục ghi chú chung `seaside-holidays-banner.webp`) | 2000×1125, 375 KB | Tên có " Sea " của Nữ và Nam (không gồm Trẻ em) |
| `So Hot` | `so-hot.jpg` | `cdn.hstatic.net/files/1000040071/article/p-khi-di-resort-nghi-duong-va-dep_…_master.jpg` (blog "đồ bơi resort") | 1200×675, 104 KB | Tên có "Hot" |
| `LANE` | `lane.jpg` | `cdn.hstatic.net/files/1000040071/article/o-nguoi-moi-bat-dau-hoc-boi-chuan_…_master.jpg` (blog học bơi) | 1200×675, 86 KB | Tên có "LANE" |
| `Ocean` | `ocean.jpg` | `cdn.hstatic.net/files/1000040071/article/-giu-nhiet-ben-dep-khong-mat-dang_…_master.jpg` (blog wetsuit giữ nhiệt) | 1200×675, 79 KB | Tên có "Ocean" (wetsuit Nam/Nữ) |
| `Sibling` | `sibling.png` | `cdn.hstatic.net/1000040071/file/sibling_…_master.png` (trang chủ) | 1500×844, 980 KB | Danh mục `Water sport Kids`, `Wetsuit kids` (gồm Warmy) |
| `Chubby` | `chubby.png` | `cdn.hstatic.net/1000040071/file/1.cover_web_chub_…_2048x2048.png` (hero trang chủ) | 1500×844, 857 KB | **Không gán** — có ảnh nhưng chưa có sản phẩm |
| `Phụ kiện đi biển` | `phu-kien-di-bien.png` | `cdn.hstatic.net/1000040071/file/kinh_lan_sobie_…_master.png` (trang chủ, kính lặn) | 2048×1158, 568 KB | Danh mục Phụ kiện có tên nón/kính/túi (ảnh bắt buộc theo mục 6) |

- URL đầy đủ:
  - `https://cdn.hstatic.net/files/1000040071/article/p-khi-di-resort-nghi-duong-va-dep_925f67aa56334a3aa67e8592b7b45949_06f686a922df487e83bf7016db9b03c2_master.jpg`
  - `https://cdn.hstatic.net/files/1000040071/article/o-nguoi-moi-bat-dau-hoc-boi-chuan_8cbd8c4ca8a3475c85b73f0baf5d4949_9e26fa2401bf4487ba13111490f77856_master.jpg`
  - `https://cdn.hstatic.net/files/1000040071/article/-giu-nhiet-ben-dep-khong-mat-dang_fb6a8a7587724ac68f9820db22151a20_7a87277607894c66945988cbcc9d4145_master.jpg`
  - `https://cdn.hstatic.net/1000040071/file/sibling_80e0cd18694042038b21ec56aee90681_master.png`
  - `https://cdn.hstatic.net/1000040071/file/1.cover_web_chub_5c34e9c125e3410988e873d5f136f390_2048x2048.png`
  - `https://cdn.hstatic.net/1000040071/file/kinh_lan_sobie_fdccf9c7e14241ac8600073234a1535d_master.png`
- Tải bằng `curl` vào đúng tên file trên, kiểm đúng loại ảnh (JPEG/PNG/WebP) trước khi dùng; không chạy gì từ file tải về. Ba file PNG
  (0,6–1 MB) chuyển sang JPEG chất lượng 85 nếu máy có công cụ sẵn; không có thì giữ PNG (dưới giới hạn 5 MB của banner).
- Mô tả banner (dev duyệt 06/12/2026, viết mới, không chép sobie.vn):
  - Hè 2026: "Đồ bơi cho kỳ nghỉ hè và những ngày bên làn nước." (giữ)
  - Demo: "Khám phá các thiết kế đồ bơi Sobie." (giữ)
  - Seaside Holidays: "Đồ bơi kín đáo, chống nắng cho những ngày nghỉ dưỡng bên biển."
  - So Hot: "Bikini và monokini họa tiết caro rực rỡ cho mùa hè sôi động."
  - LANE: "Đồ bơi tập luyện chuyên nghiệp, ôm gọn và bền màu trong hồ bơi."
  - Ocean: "Wetsuit giữ nhiệt cho lặn biển và chèo SUP ngày gió lạnh."
  - Sibling: "Đồ bơi cho bé và cả nhà cùng vui đùa dưới nước."
  - Chubby: "Thiết kế tôn dáng, thoải mái cho mọi vóc người."
  - Phụ kiện đi biển: "Kính bơi, nón bơi và phụ kiện cần có cho mỗi chuyến đi biển."
- Có sản phẩm thuộc nhiều bộ (ví dụ "Sea Hot" thuộc cả Seaside Holidays và So Hot); trộn còn hàng / hết hàng / có KM.
  `Hè 2026`, `Demo` bổ sung thêm sản phẩm (Hè 2026: bikini + monokini Nữ; Demo: giữ SP-0001 và thêm vài sản phẩm Nam).
- Cả 9 bộ sưu tập đều có ảnh (mục 6), nhưng trang chủ chỉ hiện 5 bộ có vị trí `[GD-H5]`: 1 `Seaside Holidays`, 2 `So Hot`,
  3 `LANE`, 4 `Ocean`, 5 `Sibling`. `Hè 2026`, `Demo`, `Chubby`, `Phụ kiện đi biển` có ảnh nhưng không có vị trí (để kiểm "có ảnh nhưng không lên
  trang chủ" và để nhân viên thử hoán đổi).

**5.6 README** — cập nhật đoạn "Khách hàng test có sẵn…": thêm 3 tài khoản khách, tóm tắt tồn kho / đơn / KM / bộ sưu tập mới.

### Kiểm chứng seed (không đụng DB dev)
1. Trên container `postgres`: tạo DB tạm `sobie_seed_check`, chạy `init.sql` rồi `seed.sql` bằng `psql -v ON_ERROR_STOP=1`,
   sau đó `DROP DATABASE`. Không xóa volume, không reset `sobieDB`.
2. Script SQL trong `.artifact/` kiểm bất biến:
   tồn = phiếu `CONFIRMED` − đơn chưa hủy/thất bại; tổng đơn = Σ net + phí ship; Σ net = tiền hàng sau KM sản phẩm − giảm cấp đơn;
   `used_amount` khớp số đơn; trạng thái cuối trong lịch sử = `order_status`; mỗi đơn `DELIVERED` có đúng 1 hóa đơn;
   tỉ lệ sản phẩm hết hàng ~30%; mỗi bộ sưu tập (trừ `Sắp ra mắt`) ≥ 8 sản phẩm; mã đơn đúng mẫu.
3. `poetry run pytest -q tests` vẫn đạt mốc (test dùng fixture riêng; `tests/promotion/test_uc28_29_30_31_promotion.py`
   nhắc `HE2026` qua fixture, không đọc seed).
4. Nạp seed vào DB dev (dev đã đồng ý, S6; báo một dòng ngay trước khi chạy): `docker compose -f infra/docker-compose.yml down -v` rồi `up -d` sẽ **xóa toàn bộ
   dữ liệu dev hiện tại** (kể cả đơn khách tự đặt như `NP1T5VYB`). Sau đó kiểm trên trình duyệt 8001: trang tìm kiếm có cả
   còn hàng/hết hàng (mục 1), đơn 3 và 5 dòng ở "Đơn hàng của tôi" (mục 4), hóa đơn seed có tên/địa chỉ, trang chủ 3 voucher, 8 banner bộ sưu tập, top 4 bán chạy toàn đồ Nữ,
   lọc bộ sưu tập, portal: tồn thấp, phiếu nháp/hủy, thống kê 3 năm.

**Sequence / test:** chỉ đổi dữ liệu mẫu → không cập nhật sequence, không thêm test trong `tests/`.

---

## Mục 6 — Trang chủ tối đa 5 banner bộ sưu tập, nhân viên chọn và sắp thứ tự

Dev yêu cầu 06/12/2026: trang chủ chỉ hiện tối đa 5 banner bộ sưu tập. Ở tab Bộ sưu tập của nhân viên, nhân viên chọn bộ sưu
tập nào lên trang chủ (không quá 5) và sắp thứ tự hiển thị.

**Hiện trạng (đã đọc code):**
- Trang chủ hiện **mọi** bộ sưu tập có ảnh banner, xếp theo tên (`get_home_page`: `taxa.collections if item.banner_image`;
  `list_staff_collections` sắp theo `collection_name`). Không giới hạn số lượng, nhân viên không chọn được.
- Bảng `catalog.collection` chỉ có tên, ảnh, mô tả banner. Tab Bộ sưu tập (`staff/taxonomy.html`) có form thêm/sửa tên + banner.
- Mẫu tương tự đã có: voucher có `promotion_home_order_no` + form "Thứ tự trên trang chủ" (UC-30,
  `docs/sequence/UC30-set-voucher-home-order.md`), nhưng voucher **không** giới hạn số lượng và cho trùng thứ tự.

**Lệch spec (dev đã yêu cầu đổi):** UC-09 bước 3 "Khối Bộ sưu tập: banner của mọi bộ sưu tập có ảnh, theo tên tăng dần" và
Notes C-Q2 (03/12/2026), AC-16, AC-26; UC-17 chưa có chức năng chọn bộ sưu tập lên trang chủ. Cập nhật spec trong lượt này.

**Dev chốt 06/12/2026:** H1 kéo-thả; H2 hoán đổi; H3 **mọi bộ sưu tập bắt buộc có ảnh banner** (thêm ràng buộc); H4 theo yêu
cầu (chỉ bộ được chọn mới lên trang chủ); H5 seed 5 bộ mới.

**Thiết kế:**
1. **DB** (`infra/postgres/init.sql`, không migration):
   - `collection_banner_image_url varchar(500) NOT NULL` (H3). Mô tả banner (`collection_banner_description`, ô "Mô tả banner"
     tối đa 300 ký tự ở tab Bộ sưu tập; hiện thành đoạn chữ dưới tên bộ sưu tập trên banner trang chủ, `home.html:93`) vẫn tùy chọn (dev chốt GD-H6 06/12/2026).
   - Thêm `collection_home_order_no smallint NULL CHECK (collection_home_order_no BETWEEN 1 AND 5)` và chỉ mục duy nhất một phần
     `ON catalog.collection (collection_home_order_no) WHERE collection_home_order_no IS NOT NULL` ⇒ DB tự chặn quá 5 và trùng vị trí.
   - ORM `models/taxonomy.py` khai báo đủ (NOT NULL, CHECK, chỉ mục).
2. **Ảnh bắt buộc (UC-17):**
   - Thêm bộ sưu tập: phải chọn tệp ảnh; thiếu → lỗi "Vui lòng chọn ảnh banner" tại ô ảnh, giữ tên đã nhập (dev chốt GD-H7 06/12/2026).
   - Sửa: không chọn tệp thì giữ ảnh cũ; chọn tệp thì thay ảnh (dọn ảnh cũ sau commit như hiện tại).
   - **Bỏ** checkbox "Xóa banner" và nhánh `remove_banner` (schema `CollectionForm`, `service.create_taxonomy` / `rename_taxonomy`,
     macro `banner_fields` trong template).
3. **Giao diện kéo-thả** (`staff/taxonomy.html`, chỉ tab Bộ sưu tập; JS theo cách các trang staff đang làm, không thêm thư viện):
   - Khối "Hiển thị trên trang chủ (n/5)" đầu trang gồm 2 cột:
     - **Trang chủ**: danh sách có thứ tự (tối đa 5), mỗi mục có ảnh nhỏ, tên, tay nắm kéo, nút "Lên", "Xuống", "Gỡ".
     - **Bộ sưu tập khác**: các bộ chưa lên trang chủ, mỗi mục có nút "Thêm".
   - Kéo trong cột Trang chủ để đổi thứ tự. Kéo một bộ từ "Bộ sưu tập khác" thả vào danh sách: chưa đủ 5 thì chèn vào vị trí thả;
     đủ 5 thì thả **lên** một mục để **hoán đổi** — mục đó trở về "Bộ sưu tập khác" (H2). Nút "Thêm" khóa khi đã đủ 5, kèm gợi ý
     "Kéo thả lên một bộ đang hiển thị để thay thế".
   - Nút "Lên/Xuống/Gỡ/Thêm" để thao tác bằng bàn phím (kéo-thả HTML5 không dùng được bằng bàn phím).
   - Nút "Lưu thứ tự trang chủ" gửi **toàn bộ** danh sách một lần; có thay đổi chưa lưu thì hiện nhắc. Không xử lý trường hợp trình duyệt
     tắt JavaScript (dev chốt GD-H8 06/12/2026): khi đó khối kéo-thả không hoạt động, không làm giao diện dự phòng.
4. **Route** (`staff_router.py`): `POST /api/v1/catalog/staff/taxonomy/collections/home-order`
   (name `staff_collection_home_order`), body: `collection_key` lặp lại theo thứ tự (0–5 giá trị). Schema `CollectionHomeOrderForm`
   trong `schemas.py`: `list[UUID]`, tối đa 5, không trùng. Route → `catalog.service` → `repository`; trả 303 về tab Bộ sưu tập
   (lỗi thì kèm thông báo) như các form staff hiện có.
5. **Service** `set_collection_home_order(keys)` trong một transaction: khóa các dòng `catalog.collection` liên quan (`FOR UPDATE`),
   kiểm mọi key tồn tại, đặt `NULL` cho mọi bộ đang có vị trí rồi gán 1…n theo danh sách (hai bước để không vướng chỉ mục duy nhất).
   Sai dữ liệu (quá 5, trùng, key không tồn tại) → lỗi, rollback. Sau commit xóa `catalog:taxa`. Xóa bộ sưu tập (khi không có
   sản phẩm) tự giải phóng vị trí.
6. **Trang chủ** (`get_home_page`): chỉ lấy bộ có `home_order_no`, xếp 1 → 5. `cache.Collection` thêm `home_order_no: int | None`,
   `banner_image` thành bắt buộc; `list_staff_collections` trả thêm cột. Bộ không có vị trí không hiện ở trang chủ nhưng vẫn lọc/tìm
   kiếm bình thường. Không bộ nào được chọn → ẩn khối Bộ sưu tập (UC-09 3a).
7. **Seed:** mọi bộ sưu tập có ảnh (xem 5.5); vị trí 1 Seaside Holidays, 2 So Hot, 3 LANE, 4 Ocean, 5 Sibling.

**Spec:**
- UC-17: bước 2 (khối Trang chủ n/5), bước 3 thêm "ảnh banner bắt buộc khi thêm", bỏ "Xóa banner" ở Alternative 3; thêm luồng
  "Sắp xếp bộ sưu tập trên trang chủ" + AC: lưu thứ tự, tối đa 5, hoán đổi khi đủ 5, thêm bộ thiếu ảnh bị chặn; sửa AC-29 (bỏ phần xóa banner).
- UC-09: bước 3 Khối Bộ sưu tập "tối đa 5 bộ do nhân viên chọn, theo thứ tự đã sắp" (thay C-Q2 03/12/2026), 3a, AC-16; AC-26
  (banner tùy chọn) viết lại thành "bộ không được chọn không hiển thị".
- Kiểm chéo UC-14 (chọn bộ sưu tập khi tạo sản phẩm) không bị ảnh hưởng.

**Sequence (AGENTS.md §5):** thêm `docs/sequence/catalog/post-staff-collection-home-order.md`; cập nhật `catalog/get-home.md`
(lọc + sắp theo vị trí), `catalog/get-staff-taxonomy.md` (khối kéo-thả), `catalog/post-staff-taxonomy-create.md` (ảnh bắt buộc),
`catalog/post-staff-taxonomy-edit.md` (bỏ xóa banner).

**Test theo AC:**
- `tests/catalog/test_uc17_collection_banner.py`: sửa AC-29 (bỏ xóa banner); thêm: thêm bộ sưu tập thiếu ảnh bị chặn; lưu thứ tự;
  quá 5 / trùng / key lạ bị chặn và rollback; xóa `catalog:taxa` sau commit.
- `tests/catalog/test_uc09_storefront_home.py`: chỉ hiện bộ có vị trí, đúng thứ tự, tối đa 5; sửa AC-16, AC-26.
- Fixture tạo bộ sưu tập (`tests/catalog/conftest.py` → `taxonomy_key("collection", …)`, `test_uc09_storefront_home.py:315`) phải
  truyền đường dẫn ảnh vì cột thành NOT NULL.
- Kéo-thả phía trình duyệt (không gắn AC) kiểm bằng script trong `.artifact/`.

**Kiểm chứng trên trình duyệt (8001):** nhân viên `nhanvien123` mở tab Bộ sưu tập: khối 5/5; kéo đổi thứ tự rồi lưu; kéo một bộ
khác thả lên bộ đang hiển thị → hoán đổi; dùng nút Lên/Xuống/Gỡ/Thêm bằng bàn phím; thêm bộ sưu tập không có ảnh → báo lỗi. Trang chủ: đúng 5 banner theo thứ tự đã chọn; bộ không có vị trí không hiện. Chụp màn hình cả hai trang.
Khi thực hiện, chạy ui-consistency:adjusting → verifying cho tab Bộ sưu tập (dùng lại nút, panel, thông báo sẵn có của portal staff).

---

## Bảng file → thay đổi

| File | Mục | Thay đổi |
| --- | --- | --- |
| `app/modules/catalog/service.py` | 1 | `_sort_products` còn hàng trước; nhánh `best_sellers`; khối Bán chạy trang chủ lấy 15 rồi chọn 4 |
| `docs/sequence/catalog/get-search.md`, `get-home.md` | 1 | Bổ sung bước sắp còn hàng trước |
| `specs/use-cases/catalog/UC-09…`, `UC-10…`, `UC-11…` | 1 | Quy tắc sắp + AC mới (sau khi dev chốt) |
| `tests/catalog/test_uc10_uc11_product_listing.py`, `test_uc09_storefront_home.py` | 1 | Test AC mới |
| — | 2 | Không sửa (dev chốt) |
| `app/modules/ordering/templates/checkout.html` | 3 | QR luôn hiện, `disabled` khi cờ tắt |
| `app/static/css/ordering-shop.css` | 3, 4 | `.co-option--disabled`; lưới `.order-card` mới + container query |
| `docs/sequence/ordering/get-checkout.md`, `specs/use-cases/ordering/UC-20…`, `docs/plans/storefront-bug-sweep.md` (B-16) | 3 | Ghi nhận QR hiển thị mờ |
| `infra/postgres/seed.sql` | 5 | Tồn kho phân tầng, phiếu nhập, 3 khách, ~30 đơn, KM, bộ sưu tập, sửa snapshot hóa đơn |
| `README.md` | 5 | Tài khoản khách mới, tóm tắt dữ liệu mẫu |
| `app/static/images/collections/` | 5 | 6 ảnh banner mới (Seaside Holidays, So Hot, LANE, Ocean, Sibling, Chubby) |
| `infra/postgres/init.sql` | 6 | Ảnh banner NOT NULL; cột `collection_home_order_no` (1–5) + chỉ mục duy nhất |
| `app/modules/catalog/{models/taxonomy.py, schemas.py, repository.py, service.py, cache.py, staff_router.py, facade.py nếu cần}` | 6 | Đặt/hoán đổi vị trí, trang chủ lọc + sắp theo vị trí |
| `app/modules/catalog/templates/staff/taxonomy.html` (+ CSS/JS staff) | 6 | Khối kéo-thả "Hiển thị trên trang chủ (n/5)", ảnh bắt buộc, bỏ "Xóa banner" |
| `specs/use-cases/catalog/UC-17…`, `UC-09…`; `docs/sequence/catalog/{post-staff-collection-home-order (mới), get-home, get-staff-taxonomy, post-staff-taxonomy-edit}.md` | 6 | Spec + sequence |
| `tests/catalog/test_uc17_collection_banner.py`, `test_uc09_storefront_home.py` | 6 | Test AC mới |
| `.artifact/` | 3, 4, 5 | Script kiểm QR mờ, kiểm chồng chữ, kiểm bất biến seed |

## Thứ tự thực hiện đề xuất

1. Mục 6 phần DB (`init.sql`) rồi mục 5 (seed) — seed cần cột vị trí; kiểm trên DB tạm vì mục 1, 4, 6 cần dữ liệu này để kiểm trên trình duyệt.
2. Mục 1 (spec → code → test AC → sequence), mục 3, mục 4 (độc lập, sửa file khác nhau; mục 3 và 4 cùng sửa `ordering-shop.css`
   nên làm tuần tự).
3. Dev quyết định nạp seed mới vào DB dev (S6), rồi kiểm toàn bộ trên trình duyệt 8001.

## Ràng buộc cho người thực hiện (Codex hoặc Claude)

- Không dùng skill superpowers và gitnexus (kể cả MCP gitnexus). Không commit, push hay đổi nhánh.
- Không reset DB/Docker, không xóa volume, không ghi vào `sobieDB`; kiểm seed trên DB tạm rồi xóa DB tạm. Không thêm thư viện.
  Đi đúng Route → Service → Repository; gọi module khác qua `facade.py`.
- Không ghi mật khẩu thật nào vào seed; tài khoản mới dùng cùng cơ chế hash như tài khoản test hiện có.
- Dùng lại biến CSS và lớp sẵn có; không đổi màu/font trang khác; giữ kiểu xuống dòng của từng file.

## Lệnh kiểm chứng

```powershell
poetry run pytest -q -p no:cacheprovider tests
```

Kỳ vọng: không ít hơn mốc 148 passed; 210 lỗi thiết lập (thiếu `UC01_TEST_DATABASE_URL`) giữ nguyên.

## Câu hỏi mở [GD]

- Chưa có. Mọi giả định đã chốt.

## Câu hỏi đã chốt 05–06/12/2026 (giữ để tra cứu)

- Q1–Q4: đổi spec UC-09/10/11 "còn hàng trước, rồi tiêu chí đang chọn"; áp cho mọi tiêu chí và `best_sellers=week`; "Hàng mới"
  lấy 8 sản phẩm còn hàng mới nhất (bù hết hàng nếu thiếu); "Bán chạy" chọn 4 trong top 15 ưu tiên còn hàng.
- Q5: Google OAuth không sửa.
- Q6: QR mờ ghi "Sắp ra mắt", độ mờ .55; câu "COD / QR" trang khác giữ chỉ COD.
- Q7: test không gắn AC đặt trong `.artifact/`.
- Q8: lưới dòng đơn 5 cột × 2 hàng, xếp chồng khi danh sách hẹp hơn 800px.
- Q9: thay bằng mục 5 (seed đa dạng).
- S1: phân tầng tồn kho ~30% hết hàng / 10% còn một size / 10% tồn thấp / còn lại 8–40; giá nhập 55–65% giá bán.
- S2: thêm 3 khách `khachhang2/3/4@example.com` (một khách bị khóa), mật khẩu test ghi trong README.
- S3: không tạo đơn QR chờ thanh toán còn hạn.
- S4 (đổi): top bán chạy tuần ưu tiên sản phẩm Nữ — bảng xếp hạng ở mục 5.3.
- S5 (đổi): tự thêm banner bộ sưu tập, lấy từ sobie.vn và ảnh dev gửi — bảng ở mục 5.5.
- S6: đồng ý nạp lại DB dev sau khi seed qua kiểm tra trên DB tạm. Lệnh `docker compose -f infra/docker-compose.yml down -v` xóa
  toàn bộ dữ liệu dev; người thực hiện báo lại một dòng ngay trước khi chạy. Docker Desktop đang tắt (06/12/2026), cần bật trước.
- H1: sắp bộ sưu tập trên trang chủ bằng danh sách kéo-thả (kèm nút Lên/Xuống/Gỡ/Thêm cho bàn phím).
- H2: đủ 5 bộ thì kéo bộ mới thả lên bộ đang hiển thị để hoán đổi.
- H3 (đổi): mọi bộ sưu tập bắt buộc có ảnh banner; bỏ "Xóa banner".
- H4: chỉ bộ được chọn (tối đa 5) hiện ở trang chủ.
- H5: seed 5 vị trí: Seaside Holidays, So Hot, LANE, Ocean, Sibling.
- GD-H7: thêm bộ sưu tập thiếu ảnh báo "Vui lòng chọn ảnh banner" tại ô ảnh, giữ tên đã nhập.
- GD-H8: không xử lý trường hợp trình duyệt tắt JavaScript ở khối kéo-thả.
- GD-H6: mô tả banner vẫn tùy chọn; seed điền mô tả cho cả 9 bộ sưu tập (danh sách ở mục 5.5).
