# Plan — Sửa các lỗi trang khách hàng (03/12/2026) [GD]

> Trạng thái: **dev đã duyệt 03/12/2026 lượt A (mục 1, 2; D1, D2 theo đề xuất)**. Lượt B, C chờ duyệt.
> 03/12/2026: dev đồng ý D3, D4 (chuyển sang trang tìm kiếm với `category_key` trên query), D5, D8 theo đề xuất.
> D6 (03/12/2026): hardcode số đo vào file mới `app/modules/catalog/_hard_code_value.py`, `service.py` import từ đó; chỉ 3 bảng size
> theo giới tính (Nữ, Nam, Trẻ em) dùng cho mọi sản phẩm không phải phụ kiện, áp cho cả trang bảng size lẫn trang chi tiết UC-12
> (lệch UC-12 "bảng size theo dòng sản phẩm" chốt 29/11 → cập nhật UC-12). Nội dung: `docs/plans/size-guide-preview.md`.
> Không thêm giới tính Teen: `catalog.gender` giữ Nam / Nữ / Trẻ em / Unisex. Bảng Trẻ em gộp Baby + Kids + Teen, 2XL = 132–140 cm.
> Size XS nữ chưa có số đo: giữ "Chưa có số đo tham khảo". Tab Phụ kiện trang bảng size: chỉ bảng chân vịt + giày đi biển.
> Wishlist: sản phẩm ngừng bán giữ đúng UC-38 AC-7 — không có link, trang chi tiết sản phẩm ngừng bán vẫn 404 (UC-12).
> → Lượt B (mục 3, 4, 5, 6b) đủ quyết định, chạy Codex 03/12/2026.
> Dev yêu cầu tạo sẵn dữ liệu test trong `infra/postgres/seed.sql` và ghi tài khoản test trong `README.md` gốc.
> Nguồn: danh sách lỗi dev gửi `problem_tai_trang_khach_hang.txt` (6 mục).

## Goal

Sửa 6 nhóm lỗi trên storefront: sidebar tài khoản mất thông tin, thiếu trang yêu thích, bộ lọc danh mục
trang tìm kiếm, thiếu trang bảng size, và các khối trang chủ còn hardcode.

## Context đã đọc

- Spec: UC-04, UC-09, UC-10, UC-11, UC-12, UC-13, UC-38; BR-GIAIDOAN1 (Out of scope, bảng size); `infra/postgres/init.sql`.
- Code: `identity/router/account.py`, `identity/templates/account/profile.html`, `ordering/router.py`,
  `ordering/templates/{orders,order_detail}.html`, `shopping/{router,service,facade}.py`,
  `catalog/{router,service,schemas,home_sample}.py`, `catalog/templates/{home.html,_partials/filter-sidebar.html,_partials/listing.html}`,
  `static/js/catalog-filters.js`, `_storefront/header.html`.
- Baseline `poetry run pytest -q -p no:cacheprovider tests`: **77 passed, 3 skipped, 134 errors** — mọi error do thiếu
  `UC01_TEST_DATABASE_URL` (DB PostgreSQL test riêng), không phải lỗi code.

---

## Mục 1 — Chuyển từ Hồ sơ sang "Đơn hàng của tôi" mất khối thông tin khách hàng

**Nguyên nhân:** sidebar được chép tay ở 3 template. `profile.html` có khối avatar + tên + mã tài khoản, link Đổi mật khẩu,
nút Đăng xuất, khối hỗ trợ Zalo; còn `ordering/templates/orders.html` và `order_detail.html` chỉ có 3 link menu.
Router ordering cũng không có dữ liệu tài khoản để vẽ khối đó.

**Cách sửa:**
1. `identity/facade.py`: thêm dependency `load_account_summary(request)` theo mẫu `shopping_facade.load_header_counts`:
   khi người dùng là CUSTOMER thì gán `request.state.account_summary = {display_name, initials, code, has_password}`
   (đọc qua `AccountService.get_account_details`). Router chỉ gắn dependency, không gọi repository.
2. Tạo partial dùng chung `app/shared/web/templates/_storefront/account_sidebar.html` với tham số `current`
   (`profile` | `orders` | `wishlist`): khối tài khoản, menu (Hồ sơ, Đơn hàng, Yêu thích, Đổi mật khẩu nếu `has_password`),
   Đăng xuất, khối hỗ trợ Zalo — chuyển nguyên markup từ `profile.html`.
3. `profile.html`, `orders.html`, `order_detail.html` (và trang yêu thích mới ở mục 2) chỉ còn `{% include %}` partial này.
   Gỡ macro `menu_link` trùng lặp.
4. Gắn dependency `load_account_summary` vào: `GET/POST /account/profile`, `GET /api/v1/ordering/orders`,
   `GET /api/v1/ordering/orders/{order_code}`, trang yêu thích mới.

## Mục 2 — Chưa có tab "Sản phẩm yêu thích" trong hồ sơ tài khoản

**Hiện trạng:** link "Sản phẩm yêu thích" đang là `#`. UC-38 Main 3–4 yêu cầu trang "Danh sách yêu thích"; hiện mới có
drawer JSON (`GET /api/v1/shopping/wishlist`), item chưa có giá.

**Cách sửa:**
1. `shopping/router.py`: route HTML mới `GET /account/wishlist` (name `customer_wishlist`) `[GD]`, chưa đăng nhập →
   chuyển tới đăng nhập kèm `return_url`. Gắn `load_header_counts` + `load_account_summary`.
2. `shopping/service.py`: `get_wishlist_page(session_factory, account_key, page)` — mới thêm nhất trước, 12 sp/trang `[GD]`.
3. `catalog` (`get_wishlist_products`): bổ sung giá bán thấp nhất theo size và giá sau khuyến mãi sản phẩm (nếu có) — đúng
   UC-38 Main 4 / AC-3.
4. Template `shopping/templates/wishlist.html` dùng partial sidebar (mục 1) + lưới thẻ: ảnh, tên, giá; sản phẩm Ngừng bán /
   Hết hàng màu xám kèm nhãn (4b, 4c), Ngừng bán không có link; nút tim bỏ thích gọi `DELETE /api/v1/shopping/wishlist/items/{id}`
   rồi gỡ thẻ; rỗng → "Bạn chưa có sản phẩm yêu thích" (4a).
5. Đổi link `#` trong sidebar thành `customer_wishlist`; drawer yêu thích thêm link "Xem tất cả".

## Mục 3 + 4 — Bộ lọc danh mục ở trang tìm kiếm

**Nguyên nhân lỗi "đổi giá thì danh mục tự về Bikini":** trong `filter-sidebar.html` mỗi danh mục là một
`<button type="submit" formaction="/categories/{key}/products">`, đứng **trước** nút "Áp dụng bộ lọc". Khi nhấn Enter ở ô giá,
trình duyệt gửi form bằng nút submit đầu tiên — tức nút danh mục đầu tiên (Bikini) — nên trang nhảy sang danh mục Bikini.
Ngoài ra danh mục chỉ là link điều hướng, `SearchQuery` không có tham số danh mục nên không lọc nhiều danh mục được.

**Cách sửa:**
1. `catalog/schemas.py`: `ProductListQuery` thêm `category_key: list[UUID] = []` (nhận nhiều giá trị `?category_key=a&category_key=b`).
2. `catalog/service.py` + `repository.search_products`: lọc `product_category_key IN (...)`; danh mục trong cùng tiêu chí là **OR**,
   giữa các tiêu chí vẫn **AND**; key không tồn tại thì bỏ qua (UC-11 E3).
3. `filter-sidebar.html`: nhóm Danh mục đổi từ nút điều hướng sang checkbox `name="category_key"`. Khi bấm checkbox, JS
   `catalog-filters.js` tự gửi form (`requestSubmit`) — bấm lại danh mục đang chọn là bỏ chọn; không còn danh mục nào thì hiện
   toàn bộ (mục 4). Bỏ hết nút submit có `formaction`, nên Enter ở ô giá luôn gửi bằng "Áp dụng bộ lọc" và giữ danh mục.
4. Trang danh mục `/categories/{key}/products`: checkbox của danh mục hiện tại được chọn sẵn; khi khách thay đổi danh mục, form
   gửi sang `/api/v1/catalog/search?category_key=...` (giữ giá, giới tính, size, bộ sưu tập, sort) `[GD]`.
5. Cập nhật sequence `get-search.md`, `get-category-products.md`.

## Mục 5 — Tab "Bảng size" trên header chưa có giao diện

**Hiện trạng:** `header.html` có `<a href="#">Bảng size</a>`. BR chốt "bảng size dùng chung, nội dung cố định"; dữ liệu bảng
size đã có trong `catalog/service.py` (`_apparel_size_guide`, `_accessory_size_guide`) cho trang chi tiết.

**Cách sửa:**
1. Thêm trang `GET /api/v1/size-guide` (name `storefront_size_guide`) theo đúng mẫu trang thông tin UC-13 (HTMX fragment +
   trang đầy đủ, `InfoPageSlug` thêm `size-guide`) `[GD]`.
2. Nội dung (dev chốt 03/12/2026): chuyển toàn bộ số đo hardcode từ `catalog/service.py` sang file mới
   `app/modules/catalog/_hard_code_value.py`; `service.py` import từ file này. Chỉ còn 3 bảng theo giới tính (Nữ, Nam,
   Trẻ em) dùng cho mọi sản phẩm không phải phụ kiện, bất kể danh mục / bộ sưu tập (bỏ tách wetsuit, baby, teen);
   `_apparel_size_guide` chọn bảng chỉ theo giới tính. Phụ kiện giữ hướng dẫn riêng. Trang bảng size và trang chi tiết
   dùng chung một nguồn. Nội dung từng tab: `docs/plans/size-guide-preview.md`.
3. Header: link trỏ route mới, `hx-get` như "Giới thiệu".

## Mục 6 — Trang chủ

Toàn bộ dữ liệu trang chủ hiện lấy từ `catalog/home_sample.py` (hằng số demo), kể cả "Bán chạy", "Khám phá thêm", banner bộ sưu tập, mã giảm giá.

### 6a. "Bán chạy trong tuần" phải là dữ liệu thật, bấm vào ra trang tìm kiếm top 10

1. Tính bán chạy từ dữ liệu đơn thật theo UC-09: tổng số lượng của đơn chuyển sang `DELIVERED` trong 168 giờ gần nhất
   (`order_status_history`), hòa thì đơn giao gần nhất trước, rồi `product_id` tăng dần.
   - `ordering/facade.py` (mới): `delivered_variant_sales(db, since)` → số lượng + thời điểm giao gần nhất theo biến thể.
   - `reporting/facade.py` + `reporting/service.py`: `top_selling_products(db, since, limit)` gộp theo sản phẩm
     (map biến thể → sản phẩm qua `catalog.facade`).
   - `catalog/service.get_home_page`: khối Bán chạy lấy tối đa 4 sản phẩm hợp lệ đầu tiên trong danh sách xếp hạng (UC-09 3b, 3c).
   - Import `reporting.facade` trong hàm (lazy) để tránh vòng import catalog ↔ ordering.
2. Link tiêu đề khối "Bán chạy trong tuần" → `/api/v1/catalog/search?best_sellers=week`: trang tìm kiếm chỉ chứa top 10 sản phẩm
   hợp lệ, xếp theo hạng, tiêu đề "Bán chạy trong tuần"; bộ lọc khác vẫn áp được (AND).
3. Chưa dùng Redis/tác vụ 10 phút: tính trực tiếp từ DB mỗi lần render `[GD]` (xem D7).

### 6b. Nút "Khám phá sản phẩm" không chuyển trang

Đổi `href="#danh-muc"` thành `request.url_for('storefront_search')` (trang Tất cả sản phẩm) `[GD]`.

### 6c + 6e. Banner bộ sưu tập do nhân viên chỉnh sửa, cho phép nhiều banner

Bảng `catalog.collection` chỉ có `collection_name`, nên cần chỗ lưu mới. Đề xuất (D9):
1. Bảng mới `catalog.home_banner` trong `init.sql`: `home_banner_key`, `home_banner_eyebrow`, `home_banner_title`,
   `home_banner_description`, `home_banner_image_url`, `home_banner_button_label`, `home_banner_collection_key` (FK collection),
   `home_banner_order_no`, `home_banner_status` (`ACTIVE`/`INACTIVE`). ORM ở `catalog/models/`, schemas Base/Create/Update.
2. Trang staff "Banner trang chủ" trong portal catalog (mẫu `staff/taxonomy.html`): danh sách, thêm, sửa, bật/tắt, xóa, đổi thứ tự.
   Ảnh nhập bằng URL như gallery sản phẩm.
3. Trang chủ hiển thị mọi banner `ACTIVE` theo thứ tự; nút dẫn tới trang bộ sưu tập. Nhiều banner → carousel CSS scroll-snap
   có nút trước/sau (không thêm thư viện) `[GD]`.
4. **Cần chạy migration trên DB đang dùng** (dev chạy tay, Codex chỉ sửa `init.sql` + file migration SQL riêng `[GD]`).

### 6d + 6e. Mã giảm giá trên trang chủ do nhân viên nhập, cho phép nhiều mã

Đề xuất (D10): không tạo bảng mới — lấy từ voucher nhân viên đã tạo ở UC-30. Trang chủ hiện mọi voucher `CODE` đang bật,
trong thời hạn và còn lượt, dạng "`<MÃ>` · Giảm X% cho đơn từ Y₫", tối đa 3 mã `[GD]`. Thêm hàm
`promotion/facade.py` (mới) `active_vouchers_for_home(db, now, limit)`; `catalog.get_home_page` gọi qua facade.

---

## Quyết định cần dev xác nhận

| # | Vấn đề | Đề xuất |
|---|---|---|
| D1 | Sidebar tài khoản: partial dùng chung + dependency `identity.facade.load_account_summary` | Đồng ý như mục 1 |
| D2 | URL trang yêu thích; phân trang | `/account/wishlist`, 12 sp/trang, mới thêm trước |
| D3 | **Lệch spec:** UC-11 Q7 và UC-10 6a chốt "mỗi tiêu chí chọn duy nhất một giá trị". Chọn nhiều áp cho tiêu chí nào? | Chỉ **Danh mục** chọn nhiều (OR); giới tính/size/bộ sưu tập giữ chọn một. Cập nhật UC-10 6a/6c, UC-11 Q7 + thêm AC |
| D4 | Đang ở trang danh mục mà đổi danh mục trong bộ lọc | Chuyển sang trang tìm kiếm với `category_key` nhiều giá trị (thay UC-10 6c) |
| D5 | Bấm checkbox danh mục có tự lọc ngay không | Có, tự gửi form; các tiêu chí khác vẫn bấm "Áp dụng" |
| D6 | Trang bảng size: URL, nội dung, spec | `/api/v1/size-guide`, gom bảng từ trang chi tiết; thêm vào UC-13 thành trang thứ 4 |
| D7 | **Lệch spec:** UC-09 dùng top 15 cache Redis bởi tác vụ 10 phút của `reporting`; UC-11 chốt "Bán chạy nhất" disabled, không tạo xếp hạng | Tính trực tiếp từ DB qua `ordering.facade` → `reporting.facade` (chưa cache); trang top 10 qua `?best_sellers=week`; trang chủ lấy 4 sản phẩm hợp lệ đầu trong top 15. Giữ option sort "Bán chạy nhất" disabled |
| D8 | Nút "Khám phá sản phẩm" trỏ đi đâu | Trang Tất cả sản phẩm (`/api/v1/catalog/search`) |
| D9 | **Lệch BR:** BR Out of scope có "banner tùy chỉnh"; UC-09 định nghĩa khối Bộ sưu tập là "tên BST + 4 sản phẩm mới nhất", không phải banner. Cần bảng DB mới + migration | Bảng `catalog.home_banner` + trang staff như 6c; dev xác nhận cho đổi `init.sql` và chạy migration |
| D10 | Mã giảm giá trang chủ: lấy từ voucher UC-30 hay nhân viên nhập text riêng | Lấy tự động từ voucher UC-30 đang hiệu lực, tối đa 3 mã |
| D11 | Khối "Khám phá thêm" (hàng mới) cũng đang hardcode — dev không nêu | Ngoài phạm vi lần này; ghi lại làm việc sau |
| D12 | Chia lượt Codex | 3 lượt tuần tự: A (mục 1, 2), B (mục 3, 4, 5, 6b), C (mục 6a, 6c–e) — mỗi lượt kiểm chứng xong mới chạy lượt sau |

## Bảng file → thay đổi

| Lượt | File | Thay đổi |
|---|---|---|
| A | `app/modules/identity/facade.py` | `load_account_summary` |
| A | `app/shared/web/templates/_storefront/account_sidebar.html` (mới) | Partial sidebar |
| A | `identity/templates/account/profile.html`, `identity/router/account.py` | Dùng partial + dependency |
| A | `ordering/templates/{orders,order_detail}.html`, `ordering/router.py` | Dùng partial + dependency |
| A | `shopping/{router,service}.py`, `shopping/templates/wishlist.html` (mới), `static/css/*`, `static/js/wishlist-drawer.js` | Trang yêu thích |
| A | `catalog/service.py` (`get_wishlist_products`), `catalog/facade.py` | Giá cho wishlist |
| B | `catalog/schemas.py`, `catalog/service.py`, `catalog/repository.py` | `category_key` nhiều giá trị, slug `size-guide`, chọn bảng size theo giới tính |
| B | `catalog/_hard_code_value.py` (mới) | Số đo 3 bảng Nữ / Nam / Trẻ em + phụ kiện, chuyển từ `service.py` |
| B | `catalog/templates/_partials/filter-sidebar.html`, `static/js/catalog-filters.js` | Checkbox danh mục, tự gửi form |
| B | `catalog/router.py`, `catalog/templates/info/size_guide.html` (mới), `_storefront/header.html` | Trang bảng size |
| B | `catalog/templates/home.html` | Nút "Khám phá sản phẩm" |
| C | `ordering/facade.py` (mới), `reporting/{facade,service}.py`, `catalog/service.py`, `catalog/schemas.py` | Bán chạy thật, `best_sellers=week` |
| C | `promotion/facade.py` (mới), `promotion/service.py` | Voucher cho trang chủ |
| C | `infra/postgres/init.sql`, `infra/postgres/migrations/<ngày>-home-banner.sql` (mới) `[GD]`, `catalog/models/`, `catalog/schemas.py`, `catalog/repository.py`, `catalog/staff_router.py`, `catalog/templates/staff/home_banners.html` (mới) | Banner trang chủ |
| C | `catalog/home_sample.py`, `catalog/templates/home.html`, `static/css/storefront.css` | Bỏ dữ liệu demo cho bán chạy/banner/mã; carousel |
| A–C | `docs/sequence/...` | Sequence cho mọi endpoint mới/đổi (dưới) |
| A–C | `specs/use-cases/...` | Chỉ sửa sau khi dev chốt D3, D4, D6, D7, D9 |

## Sơ đồ sequence

- Sửa: `identity/get-account-profile.md`, `identity/post-account-profile.md`, `ordering/customer-orders.md`,
  `catalog/get-search.md`, `catalog/get-category-products.md`, `catalog/get-home.md`.
- Mới: `shopping/get-account-wishlist.md`, `catalog/get-size-guide.md`, `catalog/staff-home-banners.md` (list/create/edit/status/delete).

## Test ↔ AC

Chỉ sinh test ứng AC (AGENTS §4); test kiểm code khác đặt trong `.artifact/`.

| Lượt | AC | Test | Assert |
|---|---|---|---|
| A | UC-38 AC-3 | `test_uc38_ac3_wishlist_page_lists_newest_first` | B trước A, có ảnh, tên, giá |
| A | UC-38 AC-6 | `test_uc38_ac6_wishlist_page_empty` | có "Bạn chưa có sản phẩm yêu thích" |
| A | UC-38 AC-7, AC-11 | `test_uc38_ac7_wishlist_page_discontinued_grey`, `test_uc38_ac11_wishlist_page_out_of_stock_grey` | nhãn + class xám; Ngừng bán không có link |
| A | UC-38 AC-8 | `test_uc38_ac8_wishlist_page_scoped` | Y không thấy A |
| B | UC-11 AC mới (sau D3) | `test_uc11_acN_multi_category_filter` | 2 danh mục → hợp kết quả, AND với giới tính |
| B | UC-11 AC mới | `test_uc11_acN_uncheck_all_categories_shows_all` | không `category_key` → toàn bộ |
| C | UC-09 AC-8, AC-12, AC-13, AC-14, AC-25 | `test_uc09_ac8_...` … | xếp hạng đúng 168 giờ, chỉ `DELIVERED`, tie-breaker, 1–3 sp, lọc sp không hợp lệ |
| `.artifact/` | — | sidebar có tên + mã tài khoản ở trang đơn hàng; Enter ở ô giá không đổi danh mục; trang bảng size 200; banner staff CRUD | |

Test cần DB thật (`UC01_TEST_DATABASE_URL`) — nếu dev không cấp, test DB sẽ ở trạng thái error như baseline.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. **Không dùng skill superpowers, gitnexus.**
- Không commit/push; không động Docker/seed; không đổi `pyproject.toml`/`poetry.lock`.
- `init.sql` + file migration chỉ sửa ở lượt C và chỉ khi D9 được duyệt; không tự chạy migration.
- Giữ 3 tầng, chỉ gọi module khác qua `facade.py`; tiền int VND/`Decimal`; thời gian UTC.
- Comment UC trên các hàm router/service thuộc luồng UC (UC-38, UC-11, UC-09); không gắn vào hàm phụ trợ.
- Không sửa test fail sẵn ngoài phạm vi.

## Lệnh kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: test mới pass (hoặc error do thiếu DB test như baseline), không lỗi mới so với baseline 77 passed / 3 skipped / 134 errors.
Kiểm thủ công bằng preview `sobie-web`: 6 mục trong danh sách lỗi.

## Câu hỏi mở [GD]

D1–D12 ở bảng trên, cùng: URL `/account/wishlist`, URL `/api/v1/size-guide`, vị trí file migration, carousel CSS,
tối đa 3 voucher, chưa cache Redis cho bán chạy.

## Kết quả

### Lượt A (mục 1, 2) — Codex thực thi 03/12/2026, Claude kiểm chứng

File tạo/sửa: `app/main.py` (đăng ký templates shopping), `identity/{facade.py,router/account.py,router/_web.py,templates/account/profile.html}`,
`ordering/{router.py,templates/orders.html,templates/order_detail.html}`, `catalog/{service.py,repository.py}` (giá cho wishlist),
`shopping/{router.py,service.py,repository.py,schemas.py,templates/wishlist.html}`, `shopping/models/` (thay `models.py`, ORM `Wishlist`, `WishlistItem`),
`_storefront/account_sidebar.html`, `static/css/wishlist.css`, `static/js/wishlist-drawer.js`, sequence `identity/{get-account-profile,post-account-profile,get-login,post-login,get-register-google}.md`,
`ordering/customer-orders.md`, `shopping/{get-account-wishlist,wishlist-drawer}.md`, `tests/shopping/test_uc38_wishlist_page.py`, `.artifact/tests/test_account_wishlist_routes.py`.

Ngoài bảng file ban đầu: `_web.py` thêm `/account/wishlist` vào đích `return_url` hợp lệ; gói ORM `shopping/models/`.

| Lệnh | Kết quả |
|---|---|
| `poetry run pytest -q -p no:cacheprovider tests` | 77 passed, 3 skipped, 139 errors (134 baseline + 5 test AC mới), 0 failed — mọi error do thiếu `UC01_TEST_DATABASE_URL` |
| `PYTHONPATH=. poetry run pytest -q .artifact/tests/test_account_wishlist_routes.py` | 8 passed |
| Trình duyệt: khách vãng lai mở `/account/wishlist` | 303 → đăng nhập kèm `return_url=/account/wishlist` |

| AC | Test | Kết quả |
|---|---|---|
| UC-38 AC-3 | `test_uc38_ac3_wishlist_page_lists_newest_first` | Chưa chạy được (thiếu DB test) |
| UC-38 AC-6 | `test_uc38_ac6_wishlist_page_empty` | Chưa chạy được (thiếu DB test) |
| UC-38 AC-7 | `test_uc38_ac7_wishlist_page_discontinued_grey` | Chưa chạy được (thiếu DB test) |
| UC-38 AC-8 | `test_uc38_ac8_wishlist_page_scoped` | Chưa chạy được (thiếu DB test) |
| UC-38 AC-11 | `test_uc38_ac11_wishlist_page_out_of_stock_grey` | Chưa chạy được (thiếu DB test) |

Giới hạn: chưa kiểm giao diện khi đã đăng nhập (dev chọn bỏ qua). Câu hỏi mở: cập nhật API Contract trên Drive cho `/account/wishlist`.

### Lượt B (mục 3, 4, 5, 6b) — Codex thực thi 03/12/2026, Claude kiểm chứng

File sửa: `catalog/{schemas.py,service.py,repository.py,router.py}`, `catalog/templates/{_partials/filter-sidebar.html,product_detail.html,home.html}`,
`_storefront/header.html`, `static/css/{catalog-listing.css,info-pages.css}`, `static/js/catalog-filters.js`,
spec `UC-10`, `UC-11`, `UC-12`, `UC-13`, sequence `catalog/{get-search,get-category-products,get-collection-products,get-product-detail,get-info-page,get-home}.md`,
test `tests/catalog/{test_uc12_product_detail.py,test_uc13_info_pages.py}`.
File mới: `catalog/_hard_code_value.py`, `catalog/templates/_partials/size-guide-table.html`, `catalog/templates/info/size_guide.html`,
`static/js/size-guide.js`, `docs/sequence/catalog/get-size-guide.md`, `tests/catalog/{conftest.py,test_uc11_multi_category.py}`,
`.artifact/tests/test_storefront_customer_fixes_luot_b.py`. Không file nào ngoài phạm vi lượt B bị đổi.

| Lệnh | Kết quả |
|---|---|
| `poetry run pytest -q -p no:cacheprovider tests` | 78 passed, 3 skipped, 142 errors, 0 failed — error đều do thiếu `UC01_TEST_DATABASE_URL` (139 trước đó + 3 test AC mới cần DB) |
| `PYTHONPATH=. poetry run pytest -q -p no:cacheprovider .artifact/tests` | 18 passed |

Kiểm trên preview (DB seed):
- Tìm kiếm: chọn Bikini → 1 sp; thêm Wetsuit kids → 4 sp (OR), URL có 2 `category_key`; nhập giá 400000 + Enter → giữ 2 danh mục, 3 sp; bỏ chọn hết → 199 sp.
- Trang danh mục Water sport Kids: checkbox của danh mục được chọn sẵn (26 sp); chọn thêm Wetsuit kids → chuyển `/api/v1/catalog/search`, 29 sp.
- `/api/v1/size-guide`: tab Nữ · Nam · Trẻ em · Phụ kiện; bảng Trẻ em 11 hàng (2XL 132–140); Phụ kiện chỉ chân vịt + giày; không có phần nón. Header "Bảng size" có `href` + `hx-get`.
- Chi tiết SP-0073, SP-0081, SP-0087, SP-0100 dùng cùng bảng FIT-KIDS, không hàng nào báo thiếu; SP-0002 FIT-WOMAN; SP-0009 có XS → "Chưa có số đo tham khảo".
- Trang chủ: "Khám phá sản phẩm" → `/api/v1/catalog/search`.

| AC | Test | Kết quả |
|---|---|---|
| UC-11 AC mới (nhiều danh mục) | `test_uc11_multi_category.py` | Chưa chạy được (thiếu DB test) |
| UC-12 AC-2 (bảng theo giới tính) | `test_uc12_product_detail.py` | Xem bảng lệnh |
| UC-13 AC mới (trang bảng size) | `test_uc13_info_pages.py` | Xem bảng lệnh |

`[GD]` của Codex: trang bộ sưu tập — checkbox danh mục lọc trong bộ sưu tập hiện tại (không chuyển sang tìm kiếm), bấm bộ sưu tập vẫn
điều hướng sang bộ sưu tập đó; tiêu đề bảng ở trang chi tiết thống nhất "Bảng size".
Ghi nhận ngoài phạm vi: file tĩnh `/static/...` không có `Cache-Control`, trình duyệt giữ bản JS cũ sau khi đổi code (phải tải lại cứng).
Câu hỏi mở: cập nhật API Contract trên Drive (tìm kiếm nhiều `category_key`, `/api/v1/size-guide`).

03/12/2026: dev đồng ý tiêu đề "Bảng size". Quyết định và thay đổi API chưa có trên Drive ghi tại [`docs/DECISION.md`](../DECISION.md).
Hành vi lọc danh mục ở trang bộ sưu tập: đã gửi minh họa `docs/plans/screenshots/bst-*.jpg`, chờ dev xác nhận.

### Lượt C

_Chưa thực thi — chờ dev chốt D7, D9, D10, D11._
