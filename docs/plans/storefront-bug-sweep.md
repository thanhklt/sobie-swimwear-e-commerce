# Plan — Rà soát và sửa lỗi toàn bộ trang khách hàng (05/12/2026) [GD]

> Trạng thái: dev yêu cầu 05/12/2026 "rà soát toàn bộ trang khách hàng, lập plan, gọi Codex thực thi, không cần verify lại".
> Lượt A (lỗi rõ ràng, không cần dev quyết) giao Codex chạy ngay. Mục "Câu hỏi mở" chờ dev quyết, **không làm**.
> 05/12/2026: dev chốt Q1 (chặn đặt hàng), Q3 (gộp giỏ khi đăng nhập), Q10 (thêm tab/bước), Q13 (giữ nguyên), các câu còn lại
> "theo đề xuất hết" → **Lượt B**, giao Codex chạy ngay.
> Nguồn: rà soát tĩnh code 4 nhóm (catalog, shopping, ordering, identity) đối chiếu `specs/use-cases/`. Docker/DB không chạy nên
> không kiểm tra runtime.

## Baseline

`poetry run pytest -q -p no:cacheprovider tests`: **112 passed, 31 skipped, 214 errors**. Mọi error do thiếu
`UC01_TEST_DATABASE_URL` hoặc PostgreSQL không chạy (ConnectionRefused), không phải lỗi code.

## Đã kiểm, không có lỗi

IDOR đơn hàng/hóa đơn/hủy đơn (đều lọc `account_key`); giá tính lại ở server; voucher kiểm lại lúc đặt trong cùng transaction;
tồn kho khóa `FOR UPDATE`; tiền int/`Decimal` `ROUND_HALF_UP`; thời gian UTC; CSRF bằng kiểm `Origin`; `return_url` dùng danh sách
trắng (không open redirect); session cấp token mới mỗi lần đăng nhập; logout chỉ POST; Google OIDC có state/nonce/PKCE; OTP 5 phút,
khóa sau 5 lần sai; không có `|safe` trên dữ liệu người dùng; phân trang tìm kiếm giữ đủ tham số.

---

## Lượt A — Sửa ngay

### Catalog

| ID | Mức | Vị trí | Lỗi | Cách sửa | Spec |
|---|---|---|---|---|---|
| A-C1 | cao | `catalog/service.py` `get_product_detail` (~408–471), `catalog/router.py` ~91–109, `catalog/templates/product_detail.html` ~62–67, `static/js/product-detail.js` ~64–68 | Trang chi tiết không lấy khuyến mãi sản phẩm: SP-0024 (−20%) ở listing có giá gạch, vào `/products/SP-0024` chỉ hiện giá gốc, chọn size cũng giá gốc. | Gọi `promotion.product_promotions_for_products` (qua facade promotion, như `service.py:306–311`) theo `product_key`; tính giá sau giảm bằng hàm làm tròn sẵn có (`app/utils.py`, `ROUND_HALF_UP`) cho min/max và từng variant; đưa `salePrice`/`discountPercent` vào `page_data`; template + JS hiện giá gạch và nhãn "-N%" giống `product_card.html`. | UC-12 AC-7, AC-8, AC-22 |
| A-C2 | TB | `static/js/product-detail.js` ~325–332 | Listener scroll/resize trên `window` vẫn chạy sau khi HTMX thay `#main-content` → `TypeError` mỗi lần cuộn, `body.has-sticky-purchase` còn sót làm trang mới dư padding đáy. | Trong `scheduleStickyVisibility` (hoặc `htmx:beforeSwap`), nếu không còn `.controls` thì gỡ listener và `document.body.classList.remove("has-sticky-purchase")`. | UC-13 AC-1 |
| A-C3 | TB | `shared/web/templates/_storefront/footer.html` 18–20, 35 | "Đồ bơi nữ/nam/trẻ em" và "Hướng dẫn chọn size" là `href="#"`. | Dùng đúng URL của `HOME_CATEGORY_TILES` (`catalog/home_sample.py`) và `url_for('storefront_size_guide')` (kiểm tên route thật), kèm `hx-get`/`hx-push-url` như các link footer khác. | UC-09 bước 6/6d |
| A-C4 | thấp | `footer.html` 25–27 | Link chính sách mất `#doi-tra` khi đi qua HTMX (`hx-push-url` không có hash). | `hx-push-url="{{ policy_path }}#doi-tra"` + `hx-swap="innerHTML show:#doi-tra:top"`; các link footer HTMX khác thêm `show:window:top` để cuộn lên đầu. | — |
| A-C5 | thấp | `catalog/templates/_partials/catalog_card.html` 18–20, `catalog/service.py` ~1167 | Thẻ "Sobie đề xuất" ở trang chi tiết chỉ có giá gốc, thiếu giá sau giảm/nhãn %/nhãn "Hết hàng", lệch thẻ listing. | Dựng thẻ đề xuất cùng dữ liệu và partial với thẻ listing (`product_card.html`, dữ liệu như `_home_card`/`catalog:products`). | đồng bộ UI |
| A-C6 | thấp | `header.html` 74, 77, 79; `footer.html` 21; `product_detail.html` 16 | `include_query_params` không lấy `.path` → ra URL tuyệt đối (sai scheme sau proxy TLS). | Dùng `.path` + query như các link khác (giữ nguyên query). | — |

### Shopping

| ID | Mức | Vị trí | Lỗi | Cách sửa | Spec |
|---|---|---|---|---|---|
| A-S1 | cao | `shopping/service.py` ~224–229 (merge) | Gộp giỏ bỏ dòng hết hàng/ngừng bán của khách vãng lai (chỉ ghi "unavailable", không lưu), sau đó checkout xóa localStorage → mất dòng. | Biến thể còn tồn tại nhưng không bán được hoặc tồn 0: vẫn `set_cart_quantity(old + qty)` (chặn ≤ 2^31−1), trạng thái `unavailable`. Chỉ bỏ qua khi `variant is None`. | UC-18 2c |
| A-S2 | TB | `shopping/service.py` `_count_sellable_quantities` ~78–100, ~332 | Badge giỏ đếm cả dòng hết hàng, còn ngăn giỏ (`_cart_summary` ~294) thì không → số nhảy (3 → mở giỏ còn 2 → thêm 1 thành 4). | Đếm theo cùng điều kiện với `_cart_summary` (bán được **và** tồn > 0, lấy tồn qua `inventory_facade.get_stock` / hàm stock đang dùng). Sửa câu tương ứng trong `docs/sequence/shopping/cart-drawer.md` (~113). | UC-18 AC-15 |
| A-S3 | TB | `shopping/service.py` `set_quantity` ~320–328 | Giỏ 5, tồn còn 2 → bấm "−" bị 409 "Chỉ còn 2 sản phẩm", không giảm được. | Chỉ kiểm tồn khi **tăng** (`quantity > current[variant_key]`). Kiểm `sellable` giữ nguyên (xem câu hỏi Q16). | UC-18 |
| A-S4 | thấp | `ordering/templates/checkout.html` ~352–358 | Kết quả gộp `limited`/`unavailable` bị bỏ qua, khách không biết số lượng bị cắt. | Sau khi gộp, nếu có dòng `limited`/`unavailable` thì hiện thông báo (dùng câu chữ trong UC-18 nếu spec có, không có thì `[GD]` "Một số sản phẩm đã được điều chỉnh theo tồn kho.") trước/sau khi reload. | UC-18 2c |
| A-S5 | thấp | `static/js/guest-cart.js` 8–17; thêm vào giỏ guest | `readGuestCart` không lọc dòng hỏng (UUID sai, qty ≤ 0 hoặc > 2^31−1), không giới hạn số dòng, trong khi guest-view chặn 100 dòng (`shopping/schemas.py:20`) → 422, ngăn giỏ kẹt "Không tải được giỏ hàng". | Lọc dữ liệu hỏng trong `readGuestCart`; khi thêm dòng mới mà đã đủ 100 dòng thì từ chối kèm thông báo. | — |
| A-S6 | thấp | `static/js/wishlist-drawer.js` ~179 | Bấm tim thất bại (`!res.ok`, ví dụ 404 sản phẩm ngừng bán) thì im lặng. | Hiện thông báo lỗi; 404 → "Không tìm thấy sản phẩm". | UC-38 E2 |

### Ordering

| ID | Mức | Vị trí | Lỗi | Cách sửa | Spec |
|---|---|---|---|---|---|
| A-O1 | TB | `ordering/service.py` ~515 (`show_qr`) | Đơn QR quá hạn thanh toán vẫn hiện mã QR kèm "Thanh toán trước <thời điểm đã qua>". | `show_qr = QR and chưa thanh toán and status == "PENDING" and now_utc < deadline`; quá hạn thì hiện ghi chú đã hết hạn thanh toán (câu chữ theo UC-20/UC-21 nếu có, không có thì `[GD]`). | UC-20 4a/E3, UC-21 3a |
| A-O2 | TB | `ordering/cancellation_service.py` ~65–68 | Hủy đơn không xóa cache `catalog:products` (tồn từ 0 lên dương) và `catalog:home_vouchers`; giá trị trả về của `restore_failed_delivery_stock` bị bỏ. | Giữ cờ trả về; sau commit gọi hàm invalidate sẵn có (như luồng đặt đơn đang làm) qua facade catalog/promotion. | UC-22 Main 4 |
| A-O3 | thấp | `checkout.html` ~312–320 | Nút "Đặt hàng" không khóa → bấm đúp: request thứ hai trả trang "Giỏ hàng trống." 409 dù đơn đã tạo. | Disable nút khi submit (cả COD lẫn QR). | — |
| A-O4 | thấp | `ordering/service.py` ~230, 249, 252 | Thông báo lỗi chung chung: thiếu số điện thoại; dòng ngừng bán không nêu tên; E1 không có size. | Câu chữ theo đúng UC-19/UC-20 AC-7, E7, E1 (nêu tên sản phẩm + size). | UC-19/UC-20 AC-7, E1, E7 |
| A-O5 | thấp | `ordering/service.py` ~490–493 | Bước "Đã xác nhận" trên timeline bị ghi đè bằng thời điểm bàn giao (AWAITING_PICKUP). | Mỗi bước lấy đúng thời điểm của trạng thái đó. | UC-21 |
| A-O6 | thấp | `ordering/invoice_router.py:27` | Thiếu dependency `load_header_counts` → badge giỏ/yêu thích trên trang hóa đơn luôn 0. | Thêm `dependencies=[Depends(shopping_facade.load_header_counts)]` như các route khách khác. | — |
| A-O7 | thấp | `ordering/templates/orders.html` ~144–148; `ordering/router.py` ~240–257 | Tab đang lọc mà rỗng vẫn hiện "Chưa có đơn hàng. Mua sắm ngay"; trang 404 mã đơn sai render list với mọi số đếm = 0. | Tab "Tất cả" rỗng: "Bạn chưa có đơn hàng nào" (UC-21 1a); tab lọc rỗng: `[GD]` "Không có đơn hàng ở trạng thái này."; trang 404 mã đơn sai dùng số đếm thật của khách. | UC-21 1a |
| A-O8 | thấp | `orders.html` ~176–179 | Lọc 7/30/90 ngày so ngày lúc 00:00 với "bây giờ − N ngày" → đơn mới 6 ngày 23 giờ bị loại khỏi "7 ngày". | So bằng timestamp đầy đủ (`created_at >= now − N*24h`), không cắt về 00:00. | — |
| A-O9 | thấp | `ordering/router.py` ~316 | `cancel_error` trên URL được in nguyên văn trong `role=alert` → giả mạo nội dung bằng link dựng sẵn. | Truyền mã lỗi trên URL, server map mã → thông báo cố định; mã lạ thì bỏ qua. | — |

### Identity

| ID | Mức | Vị trí | Lỗi | Cách sửa | Spec |
|---|---|---|---|---|---|
| A-I1 | TB | `identity/templates/auth/login.html:25`, `registration/register.html:48,50`, `identity/router/registration.py:39` | Mất `return_url` khi đi login → "Đăng ký" → Google/OTP: khách từ checkout về `/` thay vì checkout. | Truyền `return_url` (đã lọc qua `_requested_return_url`) vào link Đăng ký/Đăng nhập và nút Google của `register.html`; giữ `return_url` khi redirect "registered" về `/login`. | UC-01 1b.5, quyết định 26/11 |
| A-I2 | thấp | `app/error/handlers.py:29` | `HOME_ROUTES[STOREFRONT] = "storefront_home"` không phải tên route → trang 403 storefront không có nút "Về trang chủ". | Đổi thành `"root"`. | — |
| A-I3 | thấp | `identity/router/registration.py` ~47–56 | Lỗi Google (hủy, sai state, bị khóa) luôn render trang "TẠO TÀI KHOẢN", kể cả khi bắt đầu từ `/login`. | Lưu cờ `login` trong flow; thất bại thì render trang đăng nhập (`_login_page`) kèm lỗi, giữ `return_url`. | UC-02 E6, AC-15 |
| A-I4 | thấp | `identity/service/_rules.py:96` | Kiểm ngày sinh tương lai theo ngày UTC → 00:00–07:00 giờ VN, ngày hôm nay bị coi là tương lai. | So với `datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()` (dùng hằng múi giờ sẵn có). Cận dưới: xem Q-I. | — |
| A-I5 | thấp | `identity/service/registration.py` ~141–149 | Race Google và email OTP cùng email: IntegrityError bị nuốt → 500 "Đăng ký không thành công". | Bắt IntegrityError trùng email → trả lỗi 409 "Email đã được sử dụng" như nhánh trùng email hiện có. | UC-01 |

### Quy định chung cho Lượt A

- Sơ đồ sequence (AGENTS.md §5): endpoint đổi logic thì cập nhật file tương ứng trong `docs/sequence/<module>/`
  (A-C1 chi tiết sản phẩm, A-S1 merge, A-S2/A-S3 cart, A-O1 chi tiết đơn, A-O2 hủy đơn, A-O6 hóa đơn, A-O9 hủy đơn/chi tiết,
  A-I1/A-I3 đăng ký/Google). Chưa có file thì tạo mới cùng thư mục.
- Test: chỉ thêm/sửa test cho lỗi gắn AC cụ thể (A-C1 UC-12 AC-7/8/22, A-S2 UC-18 AC-15, A-S1 UC-18 2c nếu UC có AC tương ứng),
  theo đúng pattern file test sẵn có của UC đó. Test không ứng AC đặt trong `.artifact/`.
- Comment UC: chỉ giữ/bổ sung trên hàm router/service đã có comment UC hoặc hàm luồng chính bị sửa; không gắn vào hàm phụ trợ.

## Ngoài phạm vi lượt này (ghi nhận, không sửa)

- Shopping: `merge_key` mất khi `saveGuestCart` ghi đè (uncertain); +/− gửi số tuyệt đối có thể ghi đè thay đổi từ tab khác.
- Ordering: không khóa sản phẩm cha `FOR UPDATE` theo thứ tự `product_key` khi đặt (rủi ro thấp); tắt JS chọn QR vẫn gửi COD.
- Catalog: lỗi DB ở chi tiết sản phẩm/menu ra trang 500 chung (không có thông báo "Không tải được…").

## Lượt B — theo quyết định dev 05/12/2026

| ID | Câu | Quyết định | Việc cần làm |
|---|---|---|---|
| B-1 | Q1, Q18 | Giỏ có dòng **không đặt được** thì chặn cả đơn, báo khách, không đặt. "Không đặt được" = hết hàng (tồn 0), ngừng bán, hoặc số lượng > tồn hiện tại. | Checkout (`ordering/service.py` quote ~155–165, `checkout.html`): đánh dấu từng dòng lỗi (lý do: Hết hàng / Ngừng bán / Chỉ còn N), khóa nút "Đặt hàng" (COD lẫn QR) và hiện thông báo + link "Quay lại giỏ hàng để sửa" (mở ngăn giỏ hoặc trang giỏ hiện có). Tạm tính/tổng vẫn hiển thị nhưng không cho đặt. `_place_order` (~240–255) giữ chặn ở server với thông báo nêu tên + size (đã làm ở A-O4). Ngăn giỏ: dòng có số lượng > tồn hiện cảnh báo "Chỉ còn N"; nút "Thanh toán" trong ngăn giỏ không bị khóa (khách vẫn vào checkout để thấy lý do). Áp dụng cho cả giỏ tài khoản lẫn giỏ khách vãng lai. Cập nhật UC-19/UC-20 nếu precondition/flow đang nói khác. |
| B-2 | Q3 | Gộp giỏ khách vãng lai **ngay khi đăng nhập** (mật khẩu hoặc Google, từ bất kỳ trang nào). | Chuyển logic gộp từ `checkout.html` (~323–370) sang `static/js/guest-cart.js` (hoặc file JS dùng chung đang nạp trên mọi trang storefront): khi trang nhận biết khách đã đăng nhập (`isCustomer`/dữ liệu sẵn có) và localStorage còn hàng → gọi `cart_merge_path` với `merge_key` hiện có, thành công thì xóa localStorage, cập nhật badge + ngăn giỏ, hiện thông báo A-S4 nếu có `limited`/`unavailable`. Checkout không gộp lần hai (dùng chung hàm). Cập nhật UC-02 1a (gộp sau đăng nhập ở mọi trang, không chỉ checkout), sequence `docs/sequence/shopping/post-cart-merge.md`. |
| B-3 | Q10 | Thêm tab lọc "Giao thất bại" và bước "Giao thất bại" trên timeline cho đơn `DELIVERY_FAILED`. | `ordering/service.py` (~63, ~490–500), `orders.html`, `order_detail.html`: tab "Giao thất bại" có số đếm, tổng các tab khớp "Tất cả"; timeline của đơn giao thất bại hiện các bước đã qua là done và bước cuối "Giao thất bại" (thời điểm theo trạng thái). Cập nhật UC-21 + sequence. |
| B-4 | Q5 | Theo spec UC-10 AC-19/E2: `page` < 1 hoặc không phải số nguyên hợp lệ → hiện trang 1 (không còn 400). `page > total_pages` → trang cuối (đã có). | `catalog/schemas.py` (~209, 226, 248, 401, 421): `page` không hợp lệ chuyển thành 1 thay vì lỗi; áp cho tìm kiếm/danh mục và mọi route dùng `_page_number` phía storefront (kể cả `/account/wishlist` nếu dùng chung). Sửa test cũ nếu đang assert 400; thêm test `test_uc10_ac19_...`. Ghi chú trong plan `pr23-merge-catalog.md`/`catalog-listing-pages.md` không cần sửa. |
| B-5 | Q9 | Header hiện tên khách đã đăng nhập (UC-09 bước 2). | `_storefront/header.html` (~45–55): màn hình rộng hiện tên ngắn cạnh icon (cắt "…" khi dài, `max-width` CSS); đầu menu thả xuống thêm "Xin chào, <tên>"; điện thoại chỉ icon. Tên lấy qua dependency/facade identity sẵn có (vd `load_account_summary` hoặc tương đương đã dùng cho sidebar), gắn vào các route storefront qua cơ chế chung (như `load_header_counts`), không query trong template. Tên rỗng → dùng email phần trước `@` hoặc "Tài khoản". |
| B-6 | Q2 | "Đơn hàng của tôi": 10 đơn/trang, thêm cột phương thức + trạng thái thanh toán. | `ordering/repository.py` ~351, `service.py` ~401, `router.py`, `orders.html`: query `page` (không hợp lệ → 1, vượt → trang cuối, như B-4), giữ tab lọc khi chuyển trang, phân trang theo mẫu listing storefront. Bỏ `limit=50`. Cập nhật UC-21 (bỏ `[GD]` số đơn/trang) + sequence. |
| B-7 | Q4 | `return_url` cho phép: trang chủ `/`, tìm kiếm/danh mục (`/api/v1/catalog/search` kèm query), chi tiết sản phẩm, `/account/wishlist`, checkout. | `identity/router/_web.py` (~49) danh sách trắng (giữ mọi kiểm tra chống open redirect hiện có); link đăng nhập trong `cart-drawer.js` ~112, `wishlist-drawer.js` ~92, 100, 267 kèm `return_url` = trang hiện tại (path + query). Cập nhật UC-02 bước 7, 1f. |
| B-8 | Q6 | "Xóa bộ lọc" giữ `q` và `exclude_accessories`, xóa các bộ lọc khác, về trang 1 (UC-10 6d). | `catalog/templates/_partials/filter-sidebar.html` ~97 (+ JS nếu có). Sửa UC-11 5c cho khớp. |
| B-9 | Q7 | Chữ "Từ" chỉ hiện khi các size có giá khác nhau. | Bổ sung giá max (gốc và sau giảm) vào `cache.Product`/dữ liệu thẻ; `product_card.html` ~25 và thẻ đề xuất: cùng giá → `<giá>đ`, khác giá → "Từ <giá min>". Trang chi tiết đã hiện khoảng giá: giữ. |
| B-10 | Q8 | Thêm chip "Không gồm phụ kiện ×" khi `exclude_accessories=true`. | `filter-sidebar.html` ~26 / khu vực chip: bấm × bỏ tham số, giữ tiêu chí khác, về trang 1. |
| B-11 | Q11 | Trang `/placed` của đơn QR chưa thanh toán và còn hạn hiện mã QR + hạn thanh toán. | `ordering/router.py`/`service.py` + template trang đặt hàng thành công: dùng lại điều kiện `show_qr` (A-O1) và partial QR của chi tiết đơn; quá hạn → câu A-O1. Cập nhật sequence. |
| B-12 | Q12 | "Tạm tính" = tổng giá **trước** khuyến mãi sản phẩm; có dòng "Giảm theo sản phẩm" riêng (như hóa đơn). | Chi tiết đơn (`order_detail.html` + service), checkout, ngăn giỏ, trang `/placed`: thống nhất cách trình bày; tổng thanh toán không đổi. Kiểm tra dữ liệu đơn đã lưu đủ để tính (không đủ thì báo, không đổi DB khi chưa hỏi). |
| B-13 | Q16 | Dòng ngừng bán chỉ cho Xóa (UC-18 E2). | Ngăn giỏ (tài khoản và vãng lai): dòng ngừng bán ẩn/khóa nút +/−, chỉ còn Xóa; server giữ chặn set-qty cho dòng ngừng bán. |
| B-14 | Q17 | Badge giỏ khách vãng lai: sau khi ngăn giỏ tải guest-view, cập nhật badge theo số đếm server (chỉ dòng còn bán và còn tồn). | `cart-drawer.js`, `guest-cart.js`. |
| B-15 | Q-I | Ngày sinh không trước 01/01/1900; giữ khóa OTP; sửa ghi chú CSRF cũ trong UC-04. | `identity/service/_rules.py` (thông báo theo kiểu lỗi ngày sinh hiện có); `specs/use-cases/identity/UC-04-*.md` dòng ~80: ghi đúng hiện trạng (kiểm `Origin` ở middleware, không dùng `csrf_token`). |

| B-16 | — | Dev chốt 05/12/2026: chưa có SePay API (webhook UC-25) nên **ẩn thanh toán QR, checkout chỉ COD**; giữ code QR để bật lại sau. | Thêm cờ `QR_PAYMENT_ENABLED: bool = False` vào `app/config/settings.py` (+ `.env.example`, comment "bật khi có webhook SePay UC-25"). Cờ tắt: `checkout.html` ẩn lựa chọn QR, form luôn gửi COD (gỡ JS đổi action sang QR); `POST /checkout/qr` không tạo đơn, render lại checkout với thông báo `[GD]` "Hiện Sobie chỉ hỗ trợ thanh toán khi nhận hàng (COD)."; câu "COD / QR", "COD / VietQR" ở `home.html` ~27, `product_detail.html` ~103, ~173, `info/faq.html` ~22, `info/policy.html` ~9 chỉ còn COD. Đơn QR đã có (seed) vẫn hiển thị bình thường ở chi tiết đơn/hóa đơn. Cờ bật: hành vi QR như hiện tại (gồm A-O1, B-11). Test QR sẵn có: bật cờ trong test (monkeypatch) để giữ nguyên ý nghĩa. Ghi chú trong UC-20: "(2026-12-05) tạm tắt đến khi có webhook SePay (UC-25), theo quyết định dev". Cập nhật sequence checkout. |

| B-17 | Q4, Q6 | Đồng bộ spec còn sót sau lượt B. | UC-11 AC-26 và Notes còn mô tả "Xóa bộ lọc" xóa mọi tham số → sửa theo B-8; UC-02 AC-24 còn phạm vi `return_url` cũ → sửa theo B-7. Thêm dòng changelog. |
| B-18 | Q2 | Sau khi phân trang (B-6), ô tìm theo mã đơn/tên sản phẩm và lọc 7/30/90 ngày ở "Đơn hàng của tôi" chỉ lọc trên 10 đơn của trang đang xem → bỏ sót đơn ở trang khác. | Chuyển tìm kiếm + lọc thời gian sang query server (`q`, khoảng ngày) trong `ordering/schemas.py`/`router.py`/`service.py`/`repository.py`, áp trước khi phân trang và đếm tab; giữ tham số khi chuyển trang/tab; mốc thời gian so bằng timestamp UTC (`now − N*24h`, như A-O8); không hợp lệ → bỏ qua. Template gửi form GET thay cho lọc JS. Cập nhật sequence. |

Không làm trong lượt B: Q13 (giữ nguyên), Q14, Q15 (để sau), đồng bộ giao diện trang đổi mật khẩu (để sau).

Test lượt B: thêm/sửa test cho AC liên quan (UC-10 AC-19; UC-09 header tên khách nếu UC-09 có AC; UC-18 AC-6 gộp khi đăng nhập; UC-19/UC-20 AC chặn dòng hết hàng; UC-21 nếu có AC phân trang/tab) theo pattern file test sẵn có. Test kiểm code khác đặt trong `.artifact/`.

## Câu hỏi mở [GD] — đã chốt 05/12/2026 (giữ để tra cứu)

- **Q1** Giỏ có dòng hết hàng/ngừng bán khi bấm Đặt hàng: hiện quote chỉ tính dòng còn hàng nhưng `_place_order` chặn cả đơn
  (409 mãi, checkout không có nút xóa dòng). Đặt phần còn hàng (gợi ý theo precondition UC-19) hay chặn và dẫn về giỏ?
- **Q2** "Đơn hàng của tôi" chỉ lấy 50 đơn mới nhất, không phân trang (UC-21 Main 1 `[GD]`). Bao nhiêu đơn/trang? Có thêm cột
  phương thức/trạng thái thanh toán không?
- **Q3** Gộp giỏ khách vãng lai ngay khi đăng nhập (UC-18 2b/AC-6) hay chỉ khi vào checkout (UC-02 1a, code hiện tại)?
- **Q4** `return_url` cho trang danh sách/trang chủ (link đăng nhập trong ngăn giỏ/yêu thích, tim trên thẻ): mở rộng danh sách trắng
  không? UC-02 1f chỉ cho checkout + chi tiết sản phẩm, code đã thêm `/account/wishlist` → cập nhật spec?
- **Q5** `page=0/-3/abc` ở tìm kiếm: UC-10 AC-19/E2 nói về trang 1, code + plan `pr23`/`catalog-listing-pages` chốt 400.
- **Q6** "Xóa bộ lọc": UC-10 6d giữ `q` + `exclude_accessories`, UC-11 5c xóa hết. Hai UC mâu thuẫn, code đang xóa hết.
- **Q7** Tiền tố "Từ": UC-10 bước 7 không in "Từ" khi mọi size cùng giá; code luôn in, cache không có giá max.
- **Q8** `exclude_accessories=true` ẩn, không có chip: tick "Phụ kiện" ra 0 kết quả không rõ lý do. Thêm chip bỏ lọc?
- **Q9** UC-09 bước 2: header hiện tên tài khoản; code chỉ hiện icon + "Tài khoản".
- **Q10** Đơn DELIVERY_FAILED: không có tab lọc, timeline không có bước nào, tổng tab khác "Tất cả". Thêm tab/bước riêng?
- **Q11** UC-23/UC-24 chưa làm (job tự hủy QR quá hạn chỉ là docstring). Trang `/placed` cho đơn QR PENDING hiện "thành công" không
  có mã QR — chủ ý?
- **Q12** "Tạm tính" ở chi tiết đơn là sau khuyến mãi sản phẩm, ở hóa đơn là trước khuyến mãi. Thống nhất định nghĩa nào?
- **Q13** Số điện thoại không chuẩn hóa: `0901234567` và `+84901234567` lưu được cho 2 tài khoản. Chuẩn hóa về một dạng?
- **Q14** Đổi mật khẩu không giới hạn số lần thử mật khẩu hiện tại. Thêm giới hạn?
- **Q15** Giới hạn 5 lần đăng nhập/phút dùng `request.client.host`; sau reverse proxy mọi khách chung bộ đếm. Có deploy sau proxy?
- **Q16** Dòng ngừng bán: chỉ cho Xóa (UC-18 E2) hay cho giảm số lượng như giỏ khách vãng lai?
- **Q17** Badge giỏ khách vãng lai đếm mọi dòng localStorage (kể cả hết hàng); spec dòng 180 "các dòng còn bán" vs AC-16 "tổng số lượng".
- **Q18** Dòng có số lượng > tồn hiện tại vẫn tính vào tạm tính không cảnh báo; giỏ chỉ toàn dòng không đặt được vẫn hiện "Thanh toán" 0₫.
- **Q-I** Cận dưới ngày sinh (đang nhập được 01/01/0001)? Bị khóa OTP thì ẩn "Bắt đầu lại" 5 phút — chủ ý? Trang đổi mật khẩu vẫn
  layout auth cũ — có đồng bộ storefront? Ghi chú CSRF trong UC-04 "Hiện trạng triển khai" đã cũ — cập nhật spec?

## Lệnh kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: không có failure mới so với baseline (112 passed, 31 skipped, 214 errors do thiếu DB test).

## Commit đề xuất

`fix(storefront): sửa lỗi rà soát trang khách hàng (giá KM chi tiết, gộp giỏ, badge, QR quá hạn, return_url...)`

## Kết quả

05/12/2026: Codex thực thi đủ 26 mục Lượt A (theo báo cáo của Codex, Claude chưa kiểm chứng lại theo yêu cầu của dev).
`pytest tests`: 113 passed, 31 skipped, 0 failed, 216 errors (2 error mới là test UC-12 AC-7/AC-8 mới thêm, cần DB test).
Câu chữ [GD] Codex tự đặt: A-S4, A-S5, A-O1, A-O4, A-O7 (xem báo cáo). Câu hỏi mở Q1–Q18, Q-I chưa làm.
Codex tạo thêm `uv.lock` (untracked, ngoài phạm vi).

05/12/2026 Lượt B (B-1..B-15) rồi B-16..B-18: Codex báo đã làm đủ 18 mục (Claude chưa kiểm chứng lại theo yêu cầu dev).
`pytest tests`: 141 passed, 31 skipped, 0 failed, 210 errors (toàn bộ do thiếu `UC01_TEST_DATABASE_URL`).
Spec đã sửa: UC-02, UC-04, UC-11, UC-19, UC-20, UC-21. API Contract v2.5 trên Drive chưa cập nhật theo quyết định 05/12
(vẫn có QR ở checkout, danh sách đơn chỉ nhận `page`, phạm vi `return_url` cũ).
Câu chữ [GD] mới: "Giỏ hàng có sản phẩm không thể đặt.", "Hiện Sobie chỉ hỗ trợ thanh toán khi nhận hàng (COD).",
nút "Áp dụng" + nhãn trợ năng bộ lọc đơn hàng, "Bỏ lọc Không gồm phụ kiện". Query `days`, POST QR khi cờ tắt trả 409.
