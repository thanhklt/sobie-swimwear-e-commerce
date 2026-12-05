# Plan — Gộp mọi trang danh sách vào trang tìm kiếm; trang chủ dữ liệu thật (03/12/2026) [GD]

> Trạng thái: **dev duyệt 03/12/2026** — mọi câu hỏi đã chốt (D13 sửa: lọc theo **tên**); dev yêu cầu xóa các route cũ khỏi code.
> Cache danh sách sản phẩm chuyển sang lượt D (plan riêng, làm sau C). Lượt B2 **đạt** (Claude kiểm chứng 03/12/2026).
> Lượt C: plan chi tiết ở mục "Lượt C" bên dưới; dev đã chốt C-Q1 → C-Q8 ngày 03/12/2026; lượt C **đạt** (Claude kiểm chứng 03/12/2026).
> Lượt D (cache): plan ở mục "Lượt D" (viết lại theo luồng `DEL` key + TTL 1 giờ), dev cho chạy Codex 03/12/2026.
> Yêu cầu dev: lọc danh mục và bộ sưu tập không tạo endpoint riêng, dùng query parameter của `/api/v1/catalog/search`;
> làm lại các mục lượt C theo cùng nguyên tắc.
> Plan này thay phần còn lại của [`storefront-customer-fixes.md`](storefront-customer-fixes.md): bỏ D4 (trang danh mục
> chuyển sang tìm kiếm) và `[GD]` lọc trong trang bộ sưu tập của lượt B; viết lại lượt C.

## Quyết định dev 03/12/2026

| # | Quyết định |
|---|---|
| Tiêu đề | Trang `/api/v1/catalog/search` luôn có tiêu đề cố định **"Tìm kiếm nâng cao"**, không đổi theo bộ lọc. |
| D13 | Tham số bỏ hậu tố `_key` và **lọc theo tên**: `category=<tên danh mục>`, `collection=<tên bộ sưu tập>` (không dùng UUID). Q1 áp cùng cách cho `gender=<tên>`, `size=<tên>` `[GD]`. |
| D15 | Gộp trang phụ kiện vào trang tìm kiếm. |
| D16 | Bộ sưu tập chọn nhiều giá trị (OR trong bộ sưu tập), như danh mục. |
| D7 | Bán chạy lấy qua Redis đúng BR-002 / UC-09: tác vụ 10 phút ghi top 15, đọc cache khi render, cache trống/lỗi thì tính lại từ DB. |
| D9 | Bộ sưu tập có **banner tùy chọn** do nhân viên nhập; bộ sưu tập không có banner thì không hiện trên trang chủ. Lệch BR "banner tùy chỉnh" ngoài phạm vi — dev chủ động mở, cho sửa BR (Q6). |
| Q4, Q5 | Banner nhập ngay khi nhân viên tạo bộ sưu tập (và sửa được sau); **mỗi bộ sưu tập chỉ có 1 banner**. |
| D10 | Khối mã giảm giá trang chủ do nhân viên quản lý: chọn nhiều voucher để hiển thị và đổi thứ tự hiển thị. Thứ tự lưu bằng **một thuộc tính mới trên bảng `promotion.promotion`** (Q5). |
| Q2 | Không xử lý riêng URL cũ. Mọi URL không khớp route đang hoạt động trả cùng một template lỗi 404 (`storefront_not_found.html`). |
| D11 | Khối "Khám phá thêm" lấy 8 sản phẩm mới nhất từ DB (UC-09 "Khối Hàng mới"). |
| Cache | Danh sách sản phẩm luôn được cache ở Redis; mỗi khi sản phẩm thay đổi, server cập nhật lại Redis. Làm ở **lượt D** (sau C). Lượt C các khối trang chủ (trừ Bán chạy) đọc thẳng DB. |

## Lệch với quyết định / spec cũ

- [`catalog-listing-pages.md`](catalog-listing-pages.md) chốt route riêng cho danh mục, bộ sưu tập, phụ kiện → plan này xóa cả ba.
- UC-10 E1 "Không tìm thấy danh mục" (404), 3a "Chưa có sản phẩm trong danh mục này" → khóa không tồn tại bị bỏ qua (UC-11 E3).
- UC-10, UC-11: bộ sưu tập chọn một (D3) → chọn nhiều (D16).
- UC-09 bước 3: khối bộ sưu tập "tên + 4 sản phẩm mới nhất" → banner nhân viên nhập (D9). UC-09 / BR Out of scope có "banner tùy chỉnh".
- UC-09 bước 6: "Xem tất cả" khối Bán chạy dẫn tới mọi sản phẩm → dẫn tới top bán chạy (mục 6a dev yêu cầu).
- API Contract trên Drive còn C02, route bộ sưu tập, route phụ kiện.
- BR-GIAIDOAN1 (Constraints chung — Cache, dòng 67, 114): kết quả tìm kiếm không cache. Quyết định "danh sách sản phẩm luôn cache"
  của dev (lượt D) đổi điều này vì sau B2 mọi danh sách đều là trang tìm kiếm.

---

## Lượt B2 — Một trang danh sách duy nhất `/api/v1/catalog/search`

### Query của trang tìm kiếm
| Tham số | Kiểu | Ghi chú |
|---|---|---|
| `q` | chuỗi | như hiện tại |
| `category` | tên danh mục, lặp được | thay `category_key`; OR trong danh mục. Ví dụ `?category=Bikini&category=Wetsuit%20kids` |
| `collection` | tên bộ sưu tập, lặp được | thay `collection_key`; OR trong bộ sưu tập (D16). Ví dụ `?collection=H%C3%A8%202026` |
| `group` | slug nhóm phụ kiện, tùy chọn | chuyển từ trang phụ kiện (D15); lọc tên sản phẩm theo `ACCESSORY_GROUPS` như `list_accessories` đang làm, đồng thời giới hạn trong danh mục "Phụ kiện" |
| `gender`, `size` | tên, chọn một | thay `gender_key`, `size_key` (Q1) |
| `min_price`, `max_price`, `sort`, `page`, `exclude_accessories` | | như hiện tại |
| `best_sellers` | `week`, tùy chọn | lượt C |

So khớp tên giống unique index của DB: bỏ khoảng trắng đầu cuối, gộp khoảng trắng liên tiếp, không phân biệt hoa thường
(`lower(regexp_replace(trim(name), '\s+', ' '))`). Tên không tồn tại bị bỏ qua (UC-11 E3); trên URL tên luôn được mã hóa
(`urlencode`), không tự ghép chuỗi. Giữa các tiêu chí là AND. Đổi tên danh mục / bộ sưu tập thì link cũ theo tên cũ mất tác dụng
lọc (chấp nhận, theo D13).

### Việc cần làm
1. **Xóa route riêng:** `storefront_category_products`, `storefront_collection_products`, `storefront_accessories`
   cùng các hàm service (`list_category_products`, `list_collection_products`, `list_accessories`), schema
   (`CategoryProductsParams`, `CollectionProductsParams`, `CollectionProductListQuery`, `AccessoryListQuery` nếu không còn dùng),
   template `category_products.html`, `collection_products.html`, `accessories.html`, chế độ `listing_mode`
   category / collection / accessories trong `filter-sidebar.html`, `data-category-action` / `data-collection-action` trong
   `catalog-filters.js`, nhánh tên route trong `CatalogStorefrontRoute`, các `register_validation_page` của ba route.
   URL cũ không xử lý riêng (Q2): khi route bị xóa, request trình duyệt rơi vào handler 404 chung `unmatched_page_not_found`
   (`app/error/handlers.py`) và nhận `storefront_not_found.html` — đã kiểm 03/12/2026: `/khong-ton-tai`, `/api/v1/catalog/abc`,
   `/admin/khong-co` với `Accept: text/html` đều trả template này. Không sửa handler.
2. **Bộ lọc trang tìm kiếm:** Danh mục, Bộ sưu tập là checkbox tự gửi (D5 mở rộng cho bộ sưu tập) `[GD]`; nhóm "Nhóm phụ kiện"
   (radio `group`) hiện khi danh mục đang chọn chỉ có "Phụ kiện" `[GD]`; Giới tính, Size, giá bấm "Áp dụng bộ lọc". Không còn
   nút submit có `formaction`.
3. **Tiêu đề, breadcrumb:** luôn "Tìm kiếm nâng cao"; breadcrumb `Trang chủ / Tìm kiếm nâng cao`. Bỏ tiêu đề theo giới tính
   ("Đồ bơi nữ"…) đang có. Thông báo rỗng dùng một câu chung của trang tìm kiếm.
4. **Link trỏ về trang tìm kiếm:**
   - `/api/v1/catalog/navigation`: `danh-muc` → `/api/v1/catalog/search?category=<tên>`, `bo-suu-tap` → `?collection=<tên>`.
   - Menu "Phụ kiện" (header), footer "Phụ kiện", ô "Phụ kiện" trang chủ → `?category=Phụ kiện`; mục nhóm trong mega menu →
     `?category=Phụ kiện&group=<slug>` (đều qua `urlencode`).
   - Breadcrumb danh mục trang chi tiết sản phẩm → `?category=<tên danh mục>`.
   - Ô "Đồ bơi nữ/nam/trẻ em" trang chủ → `?gender=<tên>&exclude_accessories=true`.
   - Checkbox / radio trong bộ lọc có `value` là tên.
   - Phân trang, sắp xếp, "Xóa bộ lọc" giữ đủ mọi `category`, `collection`, `group`.

### Spec, tài liệu (lượt B2)
- UC-10: trigger, bước 1–2, bước 6 (checkbox chọn sẵn → danh mục trên query), 6a/6c (danh mục và bộ sưu tập chọn nhiều, lọc ngay
  trên trang tìm kiếm), E1 (bỏ 404), 3a, AC liên quan (AC-10, AC-12, AC của E1/3a); URL = `/api/v1/catalog/search?category=<tên>`;
  duyệt theo bộ sưu tập và nhóm phụ kiện cũng qua trang tìm kiếm.
- UC-11: tham số `category`, `collection`, `group`; bộ sưu tập chọn nhiều; tiêu đề cố định "Tìm kiếm nâng cao"; Q7.
- UC-09: bước 6 (menu danh mục, ô Phụ kiện → trang tìm kiếm).
- `docs/DECISION.md`, `docs/catalog-demo.md`: route mới; ghi quyết định thay `catalog-listing-pages.md`.
- Sequence: xóa `catalog/get-category-products.md`, `get-collection-products.md`, `get-accessories.md`; sửa `get-search.md`,
  `get-navigation.md`, `get-product-detail.md`, `get-home.md`.

### Test (lượt B2)
- `tests/catalog/test_uc10_uc11_product_listing.py`, `test_uc11_multi_category.py`: đổi sang trang tìm kiếm với `category`.
- `tests/shopping/test_uc18_header_count.py`: thay URL danh mục, bộ sưu tập, phụ kiện bằng URL tìm kiếm.
- AC mới/sửa: `test_uc10_acN_category_via_search_query`, `test_uc10_acN_unknown_category_ignored`,
  `test_uc11_acN_multi_collection_filter` (2 bộ sưu tập → hợp kết quả, AND với danh mục), `test_uc10_acN_accessory_group_filter`.
- `.artifact/tests/`: URL cũ; navigation JSON; link menu Phụ kiện; breadcrumb chi tiết; tiêu đề cố định; không còn `formaction`.

### Kết quả lượt B2 (Claude kiểm chứng 03/12/2026) — **Đạt**
- Test: `tests` 78 passed, 3 skipped, 146 errors, 0 failed (146 errors đều do thiếu `UC01_TEST_DATABASE_URL`; tăng 4 so với
  baseline 142 = 4 test AC mới trong `tests/catalog/test_uc10_uc11_search_filters.py`). `.artifact/tests` 25 passed.
- File thay đổi đúng phạm vi; đã xóa 3 template, 3 sequence, 3 route cùng service/schema liên quan.
- Kiểm tay trên `localhost:8000`:
  - `/categories/…`, `/collections/…`, `/accessories` → 404 "Không tìm thấy trang | Sobie" (template chung).
  - Navigation JSON: `?category=Bikini`, `?collection=Demo`.
  - `?category=Bikini` 1 sp; `?category=%20%20biKINI%20` 1 sp (so khớp không phân biệt hoa thường, gộp khoảng trắng);
    Bikini + Wetsuit kids 4 sp; tên lạ bị bỏ qua (199 sp); Hè 2026 + Demo 2 sp; Phụ kiện 97 sp; `group=kinh-boi` 17 sp;
    `gender=Nữ&size=XS` 7 sp.
  - Tiêu đề luôn "Tìm kiếm nâng cao"; bộ lọc ở `?category=Phụ kiện` có 12 radio nhóm phụ kiện, checkbox bộ sưu tập, một nút
    "Áp dụng bộ lọc" (không còn `formaction`).
  - Breadcrumb chi tiết sản phẩm `?category=Bikini`; ô trang chủ `?gender=…&exclude_accessories=true`, `?category=Phụ+kiện`;
    menu phụ kiện header `?category=Phụ+kiện&group=…`.
- Lệch plan (Codex): "Xóa bộ lọc" chỉ giữ `q` và `exclude_accessories` (plan ghi "giữ đủ `category`, `collection`, `group`").
  Claude thấy hợp lý vì nút xóa bộ lọc phải bỏ các tiêu chí lọc — **cần dev xác nhận**.
- Ngoài phạm vi, vẫn còn: SP-0024 trang chi tiết thiếu giá khuyến mãi 20%; file tĩnh không có `Cache-Control`; ô giá hiện "0–0" khi
  trống; API Contract trên Drive chưa đồng bộ.

---

## Lượt C — Trang chủ dữ liệu thật (mục 6a, 6c, 6d, 6e, D11) — dev duyệt 03/12/2026, đạt

Hiện trạng (khảo sát 03/12/2026): `CatalogService.get_home_page()` trả `HOME_PAGE` viết cứng trong `catalog/home_sample.py`
(4 thẻ bán chạy, 4 thẻ "Khám phá thêm", banner "Resort Essentials", mã `HE2026`). `reporting` mới là khung rỗng; `ordering/jobs.py`
chỉ có docstring; chưa có thư mục migration (bản migration cũ đặt thẳng ở `infra/postgres/uc02-cart-merge.sql`).
Mọi link từ trang chủ tới danh sách sản phẩm đều là `/api/v1/catalog/search?…`. Cache Redis cho các khối (trừ Bán chạy) để lượt D.

### C1. Thẻ sản phẩm trang chủ lấy từ DB (dùng chung cho mọi khối) — UC-09 bước 3–4, AC-1 → AC-4, AC-17, AC-18, AC-23, AC-24
1. `catalog/repository.py`: hàm đọc thẻ trang chủ theo danh sách `product_key` hoặc theo "mới nhất" — chỉ sản phẩm `ACTIVE` có ít nhất
   một biến thể `ACTIVE` giá > 0 (lọc **trước** khi cắt giới hạn để bù suất, 3c); trả `product_key`, `product_id`, tên,
   `min(variant_sell_price)` của biến thể `ACTIVE` giá > 0, ảnh `gallery_order_no = 1`, danh sách `variant_key` `ACTIVE` giá > 0.
2. `catalog/service.py` `_home_cards(db, rows)`:
   - Giá khuyến mãi: gọi `promotion.facade.product_promotions_for_products(db, keys)` (C5 tạo facade), tính
     `min_price * (100 - %) / 100` bằng `Decimal`, `ROUND_HALF_UP` → int VND; `discount_percent` hiện trên nhãn.
   - Hết hàng: `inventory.facade.get_stock(db, variant_keys)`; "Hết hàng" khi mọi biến thể `ACTIVE` giá > 0 có tồn ≤ 0.
   - Không có ảnh → ảnh mặc định: thêm `app/static/images/products/placeholder.svg` (khung xám + chữ "Sobie") `[GD]`.
   - `colors=()` (UC-09 không yêu cầu chấm màu; hiện cũng đang rỗng).
3. Lỗi DB khi tải sản phẩm (E1, AC-7): trang chủ vẫn render header/footer/menu và hiện "Không tải được sản phẩm, vui lòng thử lại"
   ở vùng nội dung (dùng `schemas.CatalogError` của `_read_session`; `storefront_home` bắt lỗi, truyền `home_error` vào template).

### C2. Khối "Khám phá thêm" = Khối Hàng mới (D11) — UC-09 AC-15, AC-24 kịch bản 1
8 thẻ hợp lệ mới nhất theo `product_created_at` giảm dần (C1). Giữ tiêu đề "Khám phá thêm" đang có. "Xem tất cả sản phẩm" →
`/api/v1/catalog/search` (mặc định Mới nhất). Không còn sản phẩm → ẩn khối (3a).

### C3. "Bán chạy trong tuần" qua Redis (D7) — BR-002 dòng 211–216, UC-09 AC-8 → AC-14, AC-19, AC-25
1. **ordering** — `ordering/facade.py` (mới) `delivered_variant_sales(db, since)` → `ordering.service` → `ordering.repository`:
   `order_status_history.to_value = 'DELIVERED'` và `changed_time >= since` (UTC) join `order_detail`; trả theo `variant_key`
   tổng `order_detail_quantity` và `max(changed_time)`. Chỉ tính theo thời điểm chuyển sang Giao thành công (AC-9: đơn đặt 180 giờ
   trước nhưng giao 2 giờ trước vẫn tính). Đơn ở trạng thái khác không có dòng `DELIVERED` nên tự bị loại (AC-12).
2. **catalog** — `catalog/facade.py` thêm `product_ids_for_variants(db, variant_keys)` → `{variant_key: product_id}` (mọi trạng thái;
   lọc hợp lệ là việc của lúc render, không phải của phép tổng hợp — BR dòng 215).
3. **reporting** — `reporting/facade.py` (mới), `reporting/service.py`, `reporting/schemas.py` (`TopSeller(product_id, quantity)`):
   - `compute_top_sellers(db, now, limit=15)`: `since = now - 168 giờ`; gộp biến thể → sản phẩm; xếp tổng số lượng giảm dần →
     giao gần nhất trước → `product_id` tăng dần (AC-13); lấy 15.
   - `refresh_top_sellers_cache(session_factory, redis)`: tính rồi `SET reporting:top_sellers:week <JSON [{product_id, quantity}]> EX 1800`
     (chỉ mã sản phẩm + số lượng, TTL 30 phút). Tên key `[GD]`.
   - `get_top_sellers(db)`: đọc key; key trống, JSON hỏng hoặc Redis lỗi (bắt `RedisError`, `OSError`, ghi log cảnh báo) → tính lại từ DB
     qua `compute_top_sellers` (E2, AC-19). Nhánh dự phòng **không** ghi lại cache, để tác vụ là nơi duy nhất ghi `[GD]`.
   - Redis lấy từ `app.redis.engine.get_redis` (hạ tầng dùng chung, không phải module).
4. **Tác vụ 10 phút** — `reporting/jobs.py`: `start_top_sellers_job(session_factory, redis_factory)` tạo `asyncio.Task` chạy ngay khi
   khởi động rồi lặp mỗi 600 giây; lỗi một lần chạy chỉ ghi log, vòng lặp tiếp tục; `life_span` trong `app/main.py` khởi động và
   `cancel()` khi tắt. Không thêm thư viện lập lịch. Biến môi trường `TOP_SELLERS_JOB_ENABLED` (mặc định `true`) trong
   `app/config/settings.py` để test tắt tác vụ `[GD]`. Chạy nhiều worker thì mỗi worker tự chạy một vòng — ghi trùng cùng kết quả,
   chấp nhận `[GD]`.
5. **Render** — `catalog.get_home_page` gọi `reporting.facade.get_top_sellers(db)` (import trong thân hàm để tránh vòng import
   catalog ↔ reporting `[GD]`), lấy thẻ hợp lệ hiện hành từ DB (C1) theo đúng thứ tự hạng, cắt 4 (AC-10, AC-11, AC-14, AC-25).
   Không lấy ngoài top 15 (AC-25 kịch bản 2). Còn 0 → ẩn khối.
6. **"Xem tất cả" của khối Bán chạy** → `/api/v1/catalog/search?best_sellers=week` (C6).

### C4. Banner bộ sưu tập (D9, Q4, Q5) — thay "Khối sản phẩm theo bộ sưu tập"
1. **DB**: `catalog.collection` thêm `collection_banner_image_url varchar(500) NULL`, `collection_banner_description varchar(300) NULL`.
   Sửa thẳng `infra/postgres/init.sql` và `infra/postgres/seed.sql` (C-Q8, dev 03/12/2026). **Không dùng migration** — dev chốt
   03/12/2026: khi cần đổi DB thì sửa trực tiếp `init.sql` và `seed.sql`;
   DB local reset lại từ init + seed (dev đã cho phép reset local). ORM `catalog/models/` thêm 2 cột.
   Cập nhật `specs/entity-model/data_model_v2.{md,dbml}`.
   - `seed.sql`: bộ sưu tập "Hè 2026" dùng ảnh `collection-resort.jpg` hiện có, "Demo" dùng `cat-one-piece.jpg` `[GD]`, chuyển sang
     `app/static/images/collections/` (giữ 2 banner để thấy khung trượt), kèm mô tả ngắn.
2. **Nhân viên** (UC-17, `/api/v1/catalog/staff/taxonomy/collections`):
   - Ảnh banner **tải lên bằng ô chọn file của form HTML** (`<input type="file">`, form `multipart/form-data`) (C-Q7, dev 03/12/2026);
     file lưu ở `app/static/images/collections/<uuid>.<đuôi>` trên server, phục vụ qua mount `/static/images` có sẵn; ảnh banner
     được commit vào git (C-Q8). Cột `collection_banner_image_url` lưu `/static/images/collections/<uuid>.<đuôi>`. Thay hoặc xóa banner
     thì xóa file cũ sau khi DB commit thành công `[GD]`; ghi file mới trước, DB lỗi thì xóa file vừa ghi.
   - `schemas.py`: `CollectionForm(TaxonomyNameForm)` thêm `banner_description: str | None` (`max_length=300`, rỗng → `None`) và cờ
     `remove_banner: bool`; file kiểm ở service: chỉ JPEG / PNG / WebP (đọc chữ ký file, không tin đuôi tên), tối đa 5 MB `[GD]`,
     tên file do server sinh (UUID), không dùng tên người dùng gửi.
   - `staff_router.py`: route tạo và sửa dùng `CollectionForm` khi `kind == "collections"`, giữ `TaxonomyNameForm` cho loại khác.
   - `service.py`: `create_taxonomy`, `rename_taxonomy` nhận thêm 2 trường cho bộ sưu tập; "Xóa banner" = bỏ ảnh và mô tả.
     **Bộ sưu tập không có ràng buộc khi sửa thông tin** (C-Q6, dev 03/12/2026: bộ sưu tập chỉ là nhóm sản phẩm): đổi tên, banner,
     mô tả của bộ sưu tập không khóa / kiểm tra sản phẩm đang dùng. Danh mục, giới tính, size vẫn giữ UC-17 E5. Xóa bộ sưu tập vẫn
     theo E2 (đang có liên kết thì không xóa) `[GD]`.
   - `staff/taxonomy.html`: ô chọn file "Ảnh banner", ô "Xóa banner" và "Mô tả banner" ở form thêm và form sửa, chỉ trên tab Bộ sưu tập; form đổi sang
     `enctype="multipart/form-data"`; cột xem trước ảnh nhỏ trong danh sách.
3. **Trang chủ**: lấy mọi bộ sưu tập có ảnh banner, **không ràng buộc số sản phẩm** (C-Q2, dev 03/12/2026), xếp theo tên. Mỗi slide giữ bố cục banner hiện tại (ảnh trái, nhãn "Bộ sưu tập", tên, mô tả nếu có, nút
   "Khám phá bộ sưu tập" → `/api/v1/catalog/search?collection=<tên>` qua `urlencode`). Từ 2 banner trở lên → khung trượt có nút
   trước/sau và chấm chỉ vị trí, JS mới `app/static/js/home-carousel.js` (không thư viện, dùng được bàn phím, không tự chạy `[GD]`).
   Không có banner nào → ẩn khối. Bỏ banner "Resort Essentials" viết cứng.

### C5. Mã giảm giá trang chủ (D10, Q5)
1. **DB**: `promotion.promotion` thêm `promotion_home_order_no int NULL`,
   `CHECK (promotion_home_order_no IS NULL OR (promotion_type = 'CODE' AND promotion_home_order_no > 0))` `[GD]`. Sửa `init.sql`;
   `seed.sql` đặt voucher `HE2026` (KM-0003) thứ tự 1. ORM `promotion/models.py`.
2. **Nhân viên** (UC-30, `/admin/promotions`):
   - Form tạo voucher: ô "Thứ tự trên trang chủ" (số nguyên > 0, để trống = không hiện), hiện trong popup xác nhận.
   - Voucher đã tạo: thao tác riêng "Thứ tự trang chủ" trên dòng voucher, route mới `POST /admin/promotions/{promotion_id}/home-order`
     (name `promotion_home_order`, form `home_order_no`, trống = gỡ khỏi trang chủ). **Chỉ đổi thuộc tính hiển thị**, không sửa mã, %,
     ngưỡng, lượt, ngày — xem câu hỏi C-Q1 vì UC-30 AC-6 ghi "không có thao tác sửa".
   - Danh sách voucher thêm cột "Trang chủ" (số thứ tự hoặc "—").
3. **facade**: `promotion/facade.py` (mới) chỉ gồm hàm lượt C cần: `product_promotions_for_products(db, keys)` và
   `home_vouchers(db, now)`; gọi `service.ham(...)` qua tham chiếu module. Không chuyển các import chéo cũ (việc tồn đọng §6 AGENTS.md).
4. **Trang chủ**: voucher có thứ tự, `ENABLED`, `start <= now < end`, `used < quantity` `[GD]`; xếp thứ tự tăng dần, hòa → `promotion_id`
   `[GD]`. Mỗi mã một dòng "`<MÃ>` · Giảm X% cho đơn từ Y₫" (`X` bỏ số 0 thừa: `15.00` → `15`, `12.50` → `12,5`); không còn mã → ẩn khối.
   `HomeCoupon.discount_percent` đổi sang `Decimal`; `HomePage.coupon` → `coupons: tuple[HomeCoupon, ...]`.

### C6. `best_sellers=week` trên trang tìm kiếm — UC-11
- `SearchQuery.best_sellers: Literal["week"] | None = None`; `sort` mặc định `None` (= Mới nhất như hiện tại, = theo hạng khi có
  `best_sellers`).
- Service: lấy top 15 qua `reporting.facade.get_top_sellers`, giữ sản phẩm hợp lệ, **cắt 10 theo hạng trước**, rồi mới áp bộ lọc khác
  theo AND `[GD]`; khách chọn sắp xếp khác thì sắp lại trong nhóm đó.
- Bộ lọc giữ `best_sellers` (input ẩn, phân trang, sắp xếp); hiện chip "Bán chạy trong tuần" có nút bỏ; "Xóa bộ lọc" bỏ luôn. Tiêu đề
  trang vẫn "Tìm kiếm nâng cao". Tùy chọn sắp xếp "Bán chạy nhất" của UC-11 vẫn disabled.

### C8. "Xóa bộ lọc" → toàn bộ sản phẩm (dev 03/12/2026, thay câu hỏi B2)
Link "Xóa bộ lọc" trong `_partials/filter-sidebar.html` trỏ `/api/v1/catalog/search` **không kèm tham số nào** (bỏ cả `q`,
`exclude_accessories`, `best_sellers`), tức hiện toàn bộ sản phẩm. Bỏ `clear_params` trong service nếu không còn dùng. Sửa UC-11 và
sequence `get-search.md` tương ứng.

### C7. Dọn dữ liệu demo
`home_sample.py` chỉ còn 4 ô giới tính / phụ kiện (ảnh, nhãn); bỏ `best_sellers`, `new_arrivals`, `collection`, `coupon` viết cứng.

### Spec, tài liệu (lượt C)
- **UC-09**: bước 3 (Khối Bộ sưu tập → banner D9; thêm khối Mã giảm giá D10), bước 6 + 6e (link Bán chạy → `best_sellers=week`),
  3a, AC-6, AC-16, AC-24 kịch bản 2 (viết lại theo banner); AC mới cho banner, voucher, link Bán chạy; Out of scope bỏ "banner tùy chỉnh".
- **UC-11**: tham số `best_sellers=week`, AC mới. **UC-17**: banner (tải ảnh) khi tạo / sửa bộ sưu tập, AC mới; E5 không áp cho
  bộ sưu tập (C-Q6). **UC-30**: ô thứ tự khi tạo,
  thao tác "Thứ tự trang chủ", AC mới, làm rõ AC-6 (theo C-Q1).
- **BR-GIAIDOAN1**: dòng 26 "khối 5 sản phẩm bán chạy" → "tối đa 4" (C-Q5, tránh vỡ bố cục); bỏ "banner tùy chỉnh" khỏi Out of scope (dòng 46), ghi "dev mở banner bộ sưu tập 03/12/2026" (Q6); thêm voucher
  trang chủ do nhân viên chọn; changelog.
- `specs/entity-model/data_model_v2.{md,dbml}`: 3 cột mới. `docs/DECISION.md`: quyết định + bảng API.
- **Sequence**: sửa `catalog/get-home.md`, `catalog/get-search.md`, `catalog/get-staff-taxonomy.md`,
  `catalog/post-staff-taxonomy-create.md`, `catalog/post-staff-taxonomy-edit.md`, `UC29-30-create-order-promotion-or-voucher.md`,
  `UC28-list-promotions.md`; mới `UC30-set-voucher-home-order.md`, `reporting/refresh-top-sellers.md`.

### Test (lượt C) — chỉ AC; test kiểm code để ở `.artifact/tests/`
| AC | Test (`tests/…`) | Assert |
|---|---|---|
| UC-09 AC-8, 9, 10, 12, 13 | `test_uc09_ac8_…`, `ac9`, `ac10`, `ac12`, `ac13_tie_breaker` | xếp theo số lượng; chỉ `DELIVERED` trong 168 giờ theo thời điểm giao; tối đa 4; hòa → giao gần nhất → `product_id` |
| UC-09 AC-11, AC-14, AC-25 | `test_uc09_ac11_…`, `ac14_…`, `ac25_…` | lọc hợp lệ lúc render, bù từ top 15, không lấy hạng 16 |
| UC-09 AC-19 | `test_uc09_ac19_fallback_when_cache_empty` | Redis trống / lỗi → tính từ DB, không 500 |
| UC-09 AC-1 → 4, 15, 17, 18, 23, 24 | theo số AC | thẻ thật: giá thấp nhất, giá KM, Hết hàng, ảnh mặc định, 8 mới nhất, bù suất |
| UC-09 AC-7 | `test_uc09_ac7_home_shows_error_when_db_fails` | khung trang + thông báo lỗi |
| UC-09 AC mới (D9) | `test_uc09_acN_collection_banner_optional` | có ảnh + có sản phẩm hợp lệ thì hiện, link `collection=<tên>`; không thì ẩn |
| UC-09 AC mới (D10) | `test_uc09_acN_home_vouchers_selected_order` | đúng mã chọn, đúng thứ tự, bỏ mã hết hạn / hết lượt / đã ngừng |
| UC-11 AC mới | `test_uc11_acN_best_sellers_week_top10` | tối đa 10, đúng hạng, AND với bộ lọc khác |
| UC-17 AC mới | `test_uc17_acN_collection_banner_create_edit` | tải lên, thay, xóa banner; file sai định dạng / quá lớn bị chặn |
| UC-17 AC mới | `test_uc17_acN_rename_collection_without_constraint` | đổi tên bộ sưu tập có sản phẩm đã có biến thể vẫn lưu được |
| UC-30 AC mới | `test_uc30_acN_voucher_home_order` | đặt / gỡ thứ tự; loại khuyến mãi khác bị chặn |

Các test cần DB sẽ báo lỗi setup ở máy hiện tại (thiếu `UC01_TEST_DATABASE_URL`) như baseline. Logic xếp hạng, dự phòng Redis, khung
trượt kiểm thêm bằng test dùng fake trong `.artifact/tests/test_storefront_home_luot_c.py`.

### Thứ tự chạy Codex
Một lượt, theo thứ tự C1 → C2 → C3 → C6 → C8 → C4 → C5 → C7 → spec / sequence / test. Trước khi kiểm tay, reset DB local từ `init.sql` +
`seed.sql` (dev đã cho phép).

### Câu hỏi mở lượt C (chờ dev)
| # | Câu hỏi | Đề xuất |
|---|---|---|
| C-Q1 | UC-30 AC-6 "Voucher đã tạo không thể sửa" vs D10 đổi thứ tự sau khi tạo | **Chốt:** cho phép thao tác riêng chỉ đổi `promotion_home_order_no`; ghi vào UC-30 |
| C-Q2 | Bộ sưu tập có banner nhưng không còn sản phẩm hợp lệ thì có hiện banner? | **Chốt:** hệ thống không ràng buộc — có ảnh banner là hiện |
| C-Q3 | `?best_sellers=week`: cắt top 10 trước hay lọc trước | **Chốt:** cắt 10 theo hạng trước, rồi áp bộ lọc khác |
| C-Q4 | Tác vụ 10 phút chạy bằng `asyncio` trong `life_span` + biến `TOP_SELLERS_JOB_ENABLED` | **Chốt:** đồng ý |
| C-Q5 | BR-GIAIDOAN1 dòng 26 ghi "5 sản phẩm bán chạy", UC-09 ghi tối đa 4 | **Chốt:** tối đa 4 để không vỡ bố cục; sửa BR dòng 26 thành "tối đa 4" kèm lý do |
| C-Q6 | Ràng buộc khi sửa bộ sưu tập | **Chốt:** bộ sưu tập không có ràng buộc khi thay đổi thông tin (cả đổi tên); sửa UC-17 E5 |
| C-Q7 | Cách nhập ảnh banner | **Chốt:** tải ảnh lên bằng form HTML (ô chọn file) |
| C-Q8 | Lưu file ảnh tải lên ở đâu | **Chốt:** local `app/static/images/collections/`, commit cả ảnh banner; sửa `init.sql` + `seed.sql` |
| B2 | "Xóa bộ lọc" giữ gì | **Chốt:** không giữ gì — về toàn bộ sản phẩm (C8) |

### Kết quả lượt C (Claude kiểm chứng 03/12/2026) — **Đạt**
- Test: `tests` 79 passed, 3 skipped, 171 errors, 0 failed (171 errors đều do thiếu `UC01_TEST_DATABASE_URL`: 102 `KeyError`,
  69 "must point to the dedicated uc01test database"; tăng 25 so với B2 = test AC mới cần PostgreSQL). `.artifact/tests` 41 passed.
- File thay đổi đúng phạm vi bảng file; không xóa file nào; không có file migration.
- DB local reset từ `init.sql` + `seed.sql` (không lỗi): 2 bộ sưu tập có banner, voucher `HE2026` thứ tự 1, 6 đơn giao trong 168 giờ.
- Kiểm tay trên `localhost:8000`:
  - Tác vụ ghi Redis `reporting:top_sellers:week` khi khởi động (SP-0024 9, SP-0048 6, SP-0102 3, SP-0056 2; TTL ~1800 giây).
  - Trang chủ: Bán chạy 4 thẻ đúng hạng, SP-0024 hiện giá KM 376.000₫ / 470.000₫ (20%); "Xem tất cả" → `?best_sellers=week`;
    "Khám phá thêm" 8 thẻ mới nhất, "Xem tất cả" → `/api/v1/catalog/search`; khung trượt 2 banner (Demo, Hè 2026 — theo tên), nút
    trước/sau + chấm, link `?collection=<tên>`; khối mã giảm giá "HE2026 · Giảm 15% cho đơn từ 300.000₫".
  - `?best_sellers=week`: 4 sản phẩm theo hạng, sắp xếp "Hạng trong tuần"; thêm `gender=Nam` → 2 sản phẩm (AND); chip bỏ lọc giữ
    `gender=Nam`; "Xóa bộ lọc" → `/api/v1/catalog/search` không tham số.
  - Nhân viên (`nhanvien123`): tạo bộ sưu tập kèm ảnh PNG → lưu `/static/images/collections/<uuid>.png`; file giả PNG → 400
    "Ảnh banner phải là JPEG, PNG hoặc WebP"; đổi tên "Hè 2026" (đang có sản phẩm) rồi đổi lại → lưu được, banner giữ nguyên;
    "Xóa banner" → xóa cột và file; đã xóa bộ sưu tập thử.
  - Voucher: cột "Trang chủ", ô "Thứ tự trên trang chủ" ở form tạo; đặt SOBIE10 = 2 → trang chủ hiện 2 mã đúng thứ tự; HETHAN5 (hết hạn)
    = 1 → không hiện; khuyến mãi sản phẩm KM-0001 → "Không tìm thấy voucher."; đã gỡ lại thứ tự thử.
  - Spec: BR dòng 26 "tối đa 4… để tránh vỡ bố cục", bỏ "banner tùy chỉnh" khỏi Out of scope; UC-17 v11 (E5 chỉ Danh mục, Giới tính,
    Size); UC-11 5c (chip, "Xóa bộ lọc").
- Sửa sau kiểm chứng (Claude, dev yêu cầu 03/12/2026): bỏ ô "Xóa banner" khỏi form **tạo** bộ sưu tập (form sửa giữ, xóa banner chạy
  đúng); khung trượt chồng các slide vào cùng một ô lưới (`.home-carousel-track`) nên luôn cao bằng slide cao nhất — trước đó ở màn
  hình 375px phần bên dưới dịch 19px khi chuyển slide, nay đứng yên ở cả 375px và 1024px; thêm `.sr-only` cho dòng trạng thái khung
  trượt (trước đó tên slide hiện lộ cạnh nút mũi tên). Test vẫn 79 passed / 0 failed, `.artifact` 41 passed.
- Ghi chú: route `home-order` chỉ nhận form urlencoded như các route khuyến mãi sẵn có (form HTML thật gửi đúng kiểu này).
- Chưa kiểm tay: E1 lỗi DB trên trang chủ và Redis lỗi (chỉ có test fake trong `.artifact/tests`).

---

## Lượt D — Cache danh sách sản phẩm ở Redis — dev duyệt 03/12/2026, Codex đã chạy, Claude kiểm chứng: Đạt

### Quyết định dev 03/12/2026
- Redis lưu **danh sách sản phẩm** (dữ liệu để lọc và hiện thẻ), không lưu kết quả của từng lượt tìm kiếm. Trang tìm kiếm lấy danh sách
  từ Redis rồi tự lọc, sắp xếp, phân trang thay vì truy vấn DB.
- **Không lưu chi tiết sản phẩm** (D-Q2): trang chi tiết vẫn đọc DB.
- Luồng làm mới (cache-aside + xóa key khi ghi): **cập nhật DB thành công → `DEL` key trong Redis → lần đọc sau bị cache miss thì
  truy vấn DB và `SET` lại vào Redis kèm TTL, trả cho user chính dữ liệu vừa query (không `GET` lại Redis).**
- **Mọi sản phẩm trong danh sách có TTL 1 giờ** (cả danh sách nằm trong một key `catalog:products`, `EX 3600`).
- Luồng và lý do ghi tại `docs/DECISION.md`, mục "Cache danh sách sản phẩm (lượt D)".
- Thay cho cách "số phiên bản catalog" (`catalog_version`) trong BR dòng 67–70 — phải sửa BR và các UC nhắc `catalog_version`.

### Hiện trạng (khảo sát 03/12/2026)
- Redis chỉ có `reporting:top_sellers:week` (lượt C). `search_products` và `get_home_page` truy vấn DB mỗi request (đã kiểm bằng
  `redis-cli MONITOR`: trang tìm kiếm không gửi lệnh nào tới Redis).
- Seed có 200 sản phẩm (199 đang bán) → cả danh sách chỉ vài trăm KB JSON.
- Tìm theo `q` dùng `unaccent(...) ILIKE` của PostgreSQL trên tên sản phẩm và một cột phụ (`catalog/repository.py` `search_products`).

### Key Redis
| Key | Nội dung | TTL | Bị `DEL` khi |
|---|---|---|---|
| `catalog:products` | JSON mảng mọi sản phẩm **đang bán hợp lệ** (`ACTIVE`, có biến thể `ACTIVE` giá > 0): mã, tên, ảnh `gallery_order_no = 1`, `product_key`, `product_created_at`, mã + tên danh mục, mã + tên các bộ sưu tập, giới tính, các size của biến thể `ACTIVE` giá > 0, giá thấp nhất, % khuyến mãi theo sản phẩm, còn / hết hàng | 3600 giây | mọi thay đổi ở bảng "Chỗ phải `DEL`" |
| `catalog:taxa` | Danh mục, bộ sưu tập (kèm banner), giới tính, size — cho bộ lọc, menu `navigation`, banner trang chủ | 3600 giây | thêm / sửa / xóa danh mục, bộ sưu tập, banner, giới tính, size |
| `catalog:home_vouchers` | Voucher trang chủ đang hiệu lực, đã xếp thứ tự | min(3600, số giây tới mốc bắt đầu / kết thúc gần nhất của voucher có thứ tự) | tạo / kết thúc voucher, đổi thứ tự trang chủ, đặt hàng làm voucher hết lượt |

**Cách đặt TTL** (redis-py `redis.asyncio`): `await redis.set("catalog:products", json_text, ex=3600)` — tương đương lệnh
`SET catalog:products <json> EX 3600`; key tự mất sau 3600 giây. Kiểm tra còn bao lâu: `TTL catalog:products`.

### Luồng đọc
1. `GET catalog:products`. Có → giải JSON → dùng.
2. Không có (cache miss) → truy vấn DB (một lần cho cả danh sách) → `SET … EX 3600` → trả cho user chính dữ liệu vừa query
   (không `GET` lại Redis; `SET` lỗi vẫn trả dữ liệu).
3. Redis lỗi (đọc hoặc ghi) → log cảnh báo, dùng dữ liệu đọc thẳng từ DB, không trả 500 (UC-09 E2, AC-19).
Không khóa chống nhiều request cùng miss (cache stampede) `[GD]`: dựng lại 200 sản phẩm chỉ vài truy vấn, quy mô demo.

### Dùng danh sách cache ở đâu
- **Trang tìm kiếm** (`search_products`): lọc bằng Python trên `catalog:products` + `catalog:taxa`: `q`, `category` (OR),
  `collection` (OR), `group`, `gender`, `size`, `exclude_accessories`, `min_price` / `max_price`, `sort`, phân trang. Kết quả phải
  **giống hệt** truy vấn DB hiện tại. `q`: bỏ dấu tiếng Việt bằng `unicodedata` (NFD, bỏ dấu, `đ` → `d`), không phân biệt hoa thường,
  khớp chuỗi con — như `unaccent ILIKE`. Sắp xếp giữ tie-breaker `product_id`.
- **Trang chủ**: "Khám phá thêm" = 8 sản phẩm mới nhất trong danh sách; banner từ `catalog:taxa`; voucher từ `catalog:home_vouchers`.
- **Không dùng cache** `[GD]`: khối Bán chạy và `?best_sellers=week` vẫn đọc trạng thái sản phẩm thẳng từ DB (BR dòng 215, UC-09 AC-25);
  trang chi tiết sản phẩm; mọi trang nhân viên.

### Chỗ phải `DEL` (chỉ sau khi DB commit thành công)
| Module | Thao tác | Key |
|---|---|---|
| catalog | Tạo / sửa / đổi trạng thái / xóa sản phẩm; thay gallery; tạo / xóa biến thể; lưu giá theo size | `catalog:products` |
| catalog | Thêm / sửa / xóa danh mục, bộ sưu tập (gồm banner), giới tính, size | `catalog:taxa`, `catalog:products` |
| promotion | Tạo / kết thúc khuyến mãi theo sản phẩm | `catalog:products` |
| promotion | Tạo / kết thúc voucher; đặt / gỡ thứ tự trang chủ | `catalog:home_vouchers` |
| ordering | Đặt hàng làm một biến thể từ còn hàng thành hết hàng (D-Q3) | `catalog:products` |
| ordering | Đặt hàng làm voucher hết lượt | `catalog:home_vouchers` |
| ordering | Giao không thành công cộng lại tồn từ 0 lên > 0 | `catalog:products` |
| inventory | Xác nhận phiếu nhập (UC-34), cộng tồn (UC-35) | `catalog:products` — chưa có code, chỉ ghi spec |

Hủy đơn (UC-22, UC-24) chưa có code → ghi spec. DB rollback → không `DEL`. `DEL` lỗi → log cảnh báo, vẫn báo thao tác thành công,
không rollback; dữ liệu cũ tối đa tới hết TTL (BR dòng 70, sửa "5 phút" thành theo TTL).

**Vị trí code**: `app/modules/catalog/cache.py` (mới) — đọc / ghi / `DEL` key, chuyển JSON. `catalog/facade.py` thêm
`invalidate_product_list()` và `invalidate_home_vouchers()`; promotion, ordering, inventory gọi qua facade sau commit (D-Q4). Redis lấy
từ `app.redis.engine.get_redis`.

**Khe hở đã biết** `[GD]`: request A đọc DB (dữ liệu cũ) ngay trước khi nhân viên commit, nhân viên `DEL`, rồi A mới `SET` bản cũ vào
Redis → bản cũ nằm tới hết TTL (tối đa 1 giờ). Khả năng rất thấp (A phải chen đúng vài mili giây). Chấp nhận ở lượt này; nếu cần có thể
`DEL` lần 2 sau ~1 giây (delayed double delete).

### Spec, tài liệu
- BR-GIAIDOAN1: dòng 67–70 (thay "số phiên bản catalog, TTL 5 phút" bằng luồng `DEL` + TTL 1 giờ), dòng 73, 114, 193 (danh sách sản phẩm
  được cache, trang tìm kiếm lọc trên danh sách cache); ghi dev đổi 03/12/2026. Changelog.
- UC-11 Notes + **AC-14**; UC-10 AC-23; UC-09 Notes, AC-19; UC-14, UC-15, UC-16, UC-17 (bước tăng `catalog_version` → `DEL` key);
  UC-28, UC-29, UC-30; UC-34 AC-12/AC-14, UC-35 AC-11/AC-14 (đổi chữ, chưa code).
- `docs/DECISION.md`; sequence: `catalog/get-search.md`, `get-home.md`, `get-navigation.md`, các sequence staff catalog, khuyến mãi,
  đặt hàng, giao thất bại có bước `DEL`.

### Test
| AC | Test | Assert |
|---|---|---|
| UC-11 AC-14 (sửa) | `test_uc11_ac14_search_reads_product_list_from_cache` | có key thì không truy vấn DB danh sách; header vẫn `private, no-cache` |
| UC-11 AC mới | `test_uc11_acN_staff_change_deletes_cache` | nhân viên đổi tên / giá → key bị xóa → lần tải sau thấy dữ liệu mới, key được ghi lại có TTL |
| UC-11 AC mới, UC-09 AC-19 | `test_uc11_acN_redis_down_falls_back_to_db` | Redis lỗi → vẫn 200, đúng dữ liệu |
| UC-14 / UC-17 AC hiện có về cache | theo AC | `DEL` chỉ sau commit; `DEL` lỗi vẫn báo thành công |

`.artifact/tests/test_catalog_cache_luot_d.py`: **lọc trên cache cho cùng kết quả với truy vấn DB** cho bộ query mẫu (có dấu / không dấu,
`đ`, nhiều danh mục, nhóm phụ kiện, giá, mọi kiểu sắp xếp); TTL voucher theo mốc gần nhất; rollback không `DEL`; đặt hàng chỉ `DEL` khi
còn → hết hàng.

### Câu hỏi
| # | Câu hỏi | Trạng thái |
|---|---|---|
| D-Q1 | Cách làm mới | **Chốt**: cập nhật DB → `DEL` key → cache miss thì đọc DB và `SET` lại kèm TTL |
| D-Q2 | Phạm vi | **Chốt**: lưu danh sách, không lưu chi tiết sản phẩm |
| D-Q3 | Đặt hàng có `DEL` mọi đơn? | Theo đề xuất (dev cho chạy): chỉ khi một biến thể còn ↔ hết hàng, hoặc voucher hết lượt |
| D-Q4 | Module khác gọi `DEL` qua `catalog.facade` | Theo đề xuất (dev cho chạy) |
| D-Q5 | `Cache-Control` cho file tĩnh | Theo đề xuất (dev cho chạy): lượt riêng, không làm ở D |
| D-Q6 | Giới hạn bộ nhớ Redis | Theo đề xuất (dev cho chạy): không đặt |
| D-Q7 | TTL | **Chốt**: mọi sản phẩm trong danh sách TTL 1 giờ; `taxa` 1 giờ; voucher theo mốc gần nhất, tối đa 1 giờ |

### Kết quả lượt D (Claude kiểm chứng 03/12/2026) — **Đạt**
- Code: `catalog/cache.py` (mới, 3 key, bắt lỗi Redis → coi như cache miss), `catalog/{service,repository,facade}.py`,
  `promotion/{service,repository,facade}.py`, `ordering/service.py`, `inventory/{repository,service}.py`. Codex thêm ORM
  `inventory/models/stock.py` (thay file `inventory/models.py` rỗng) để `restore_variant_stock` dùng `UPDATE … RETURNING` bằng ORM và
  biết tồn chuyển 0 → > 0. Không đổi `init.sql` / `seed.sql`, `pyproject.toml`.
- Test: `tests` 81 passed, 3 skipped, 0 failed, 177 errors (đều do thiếu `UC01_TEST_DATABASE_URL`; +6 ca AC mới cần DB);
  `.artifact/tests` 89 passed; `import app.main` OK.
- **Lọc trên cache == SQL**: script so `_filter_products` (danh sách dựng từ DB thật, 199 sản phẩm) với `repository.search_products`
  trên 430 bộ query (từ khóa có dấu / không dấu / `Đ` / `%` / `_`, nhiều danh mục, bộ sưu tập, giới tính, size, loại phụ kiện,
  nhóm phụ kiện, cả 5 kiểu sắp xếp): **0 lệch** thứ tự.
- Redis thật (localhost:8000): sau khi tải trang có `catalog:products` (~180 KB, TTL 3599), `catalog:taxa`, `catalog:home_vouchers`.
  `MONITOR` khi tìm kiếm: chỉ `GET catalog:products`, `GET catalog:taxa`, không `SET`. Header vẫn `private, no-cache`.
  Nhân viên thêm bộ sưu tập → `catalog:products`, `catalog:taxa` bị xóa (voucher giữ nguyên) → lần tìm sau dựng lại TTL 3600, có bộ
  sưu tập mới; xóa bộ sưu tập → key bị xóa lại. Dữ liệu thử đã dọn.
- Redis tắt (`docker stop redis`): trang chủ và trang tìm kiếm vẫn 200, đúng 12 sản phẩm, không 500. **Nhưng chậm**: tìm kiếm ~12,5 giây,
  trang chủ ~25 giây — mỗi lệnh Redis chờ kết nối thất bại vài giây (`socket_connect_timeout=5`), một request gửi 4–7 lệnh → D-Q8.
- Chưa kiểm tay: `DEL` khi đặt hàng làm hết tồn / voucher hết lượt, giao thất bại cộng tồn 0 → > 0 (chỉ test fake ở `.artifact`).
- Codex ghi thêm vào `docs/DECISION.md` (mục "Đối chiếu khi thực thi Lượt D"): xóa cả `catalog:taxa` khi sản phẩm đổi danh mục /
  bộ sưu tập / trạng thái / bị xóa (menu chỉ hiện nhóm có sản phẩm `ACTIVE`) `[GD]`; sắp theo giá vẫn dùng giá gốc như SQL cũ;
  UC-22/24 hủy đơn hoàn lượt voucher → xóa `catalog:home_vouchers` `[GD]`; API Contract trên Drive chưa đồng bộ.

| # | Câu hỏi | Đề xuất |
|---|---|---|
| D-Q8 | Redis sập làm trang chậm 12–25 giây (vẫn đúng dữ liệu). Có thêm "ngắt mạch"? | **Dev chốt**: Redis tắt → coi như không có dữ liệu (cache miss), đọc DB; không thêm cơ chế thử lại sau một khoảng thời gian. Giữ nguyên code |
| D-Q9 | Sắp theo giá dùng giá gốc thấp nhất (như SQL cũ), UC-10/11 ghi giá sau giảm | **Dev chốt**: sắp theo giá sau giảm; dev chọn sửa cả lọc khoảng giá và thẻ theo spec. Claude đã sửa (mục dưới) |

### Sửa D-Q9 (Claude, 03/12/2026)
- `catalog/service.py` `search_products`: kết quả là thẻ `HomeProductCard` (giá gốc, giá sau giảm, % giảm, hết hàng). Cache: dựng thẻ từ
  `catalog:products`; `best_sellers=week`: thẻ qua `_home_cards` (đọc DB như trước), giá sắp lại bằng Python. Lọc khoảng giá, miền thanh
  giá, sắp "Giá tăng/giảm dần" theo giá sau giảm (`_card_price`, `_effective_price`), khóa phụ `product_id ASC`.
- `_partials/listing.html` dùng `product_card.html` (thẻ trang chủ) thay `catalog_card.html` → hiện giá gạch, `-x%`, "Hết hàng".
- Spec: bỏ câu "Demo chưa tích hợp promotion" ở UC-10/11 (mục Lọc khoảng giá); sequence `catalog/get-search.md`; `docs/DECISION.md`.
- Test AC mới `test_uc10_ac4_ac6_uc11_ac6_price_sort_and_card_use_sale_price` (không cần DB). `tests` 82 passed, 3 skipped, 0 failed,
  177 errors (thiếu DB test); `.artifact/tests` 89 passed.
- So với DB thật (430 bộ query, 2 sản phẩm có khuyến mãi SP-0024 −20%, SP-0057 −10%): 0 lệch. Trang thật `?sort=price_asc`: 199 thẻ xếp
  đúng theo giá đang hiện; SP-0057 hiện `Từ 356.400₫`, gạch `396.000₫`, nằm giữa nhóm 350.000₫ và 360.000₫; lọc 356.000–357.000 chỉ ra SP-0057.

---

## Bảng file → thay đổi

| Lượt | File | Thay đổi |
|---|---|---|
| B2 | `catalog/{router,service,schemas,repository}.py`, `catalog/accessory_groups.py` | Xóa 3 route; query `category`/`collection`/`group`; navigation JSON |
| B2 | `catalog/templates/{category_products,collection_products,accessories}.html` | Xóa |
| B2 | `catalog/templates/_partials/{filter-sidebar,listing}.html`, `catalog/templates/{search,product_detail}.html`, `static/js/catalog-filters.js` | Bộ lọc, tiêu đề, breadcrumb |
| B2 | `_storefront/{header,footer}.html`, `catalog/home_sample.py`, `app/main.py` (nếu menu phụ kiện lấy dữ liệu ở đây) | Link phụ kiện |
| C | `ordering/{facade(mới),service,repository}.py`, `reporting/{facade(mới),service,schemas,jobs(mới)}.py`, `app/main.py`, `app/config/settings.py` | Bán chạy + tác vụ 10 phút |
| C | `catalog/{facade,service,repository,schemas,router,staff_router}.py`, `catalog/models/`, `catalog/templates/{home.html,staff/taxonomy.html,search.html,_partials/filter-sidebar.html}` | Thẻ thật, khối hàng mới, banner, `best_sellers` |
| C | `promotion/{facade(mới),service,repository,router}.py`, `promotion/models.py`, `promotion/templates/promotions.html` | Voucher trang chủ, route `home-order` |
| C | `infra/postgres/init.sql`, `infra/postgres/seed.sql`, `app/static/images/collections/` (mới) | 2 cột banner trên `catalog.collection`, cột `promotion_home_order_no` trên `promotion.promotion` |
| C | `static/js/home-carousel.js` (mới), `static/images/products/placeholder.svg` (mới), `static/css/storefront.css` | Khung trượt banner, ảnh mặc định |
| C | `catalog/home_sample.py` | Chỉ còn 4 ô giới tính / phụ kiện |
| C | `specs/business-requirements/BR-GIAIDOAN1.md`, `specs/entity-model/data_model_v2.{md,dbml}` | Out of scope (Q6), voucher trang chủ, 3 cột mới |
| D | `catalog/{cache(mới),facade,service,repository}.py`, `promotion/service.py`, `ordering/service.py` | Cache danh sách sản phẩm; `DEL` key sau commit |
| D | `specs/business-requirements/BR-GIAIDOAN1.md`, UC-09/10/11/14/15/16/17/28/29/30/34/35, sequence | Danh sách sản phẩm cache ở Redis, luồng `DEL` + TTL 1 giờ |
| B2, C | `specs/use-cases/...`, `docs/DECISION.md`, `docs/catalog-demo.md`, `docs/sequence/...` | Như các mục trên |

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. **Không dùng skill superpowers, gitnexus.**
- Không commit/push; không động Docker; không đổi `pyproject.toml`/`poetry.lock`. Lượt C được sửa `init.sql` + `seed.sql`;
  không tự reset DB (Claude reset DB local khi kiểm chứng).
- 3 tầng; gọi module khác chỉ qua `facade.py` (hàm facade gọi `service.ham(...)` qua tham chiếu module); ORM sqlmodel.
- Tiền int VND/`Decimal` `ROUND_HALF_UP`; thời gian UTC.
- Hai lượt chạy tuần tự: B2 xong, Claude kiểm chứng, rồi mới chạy C (B2 đạt 03/12/2026; C chờ dev duyệt).

## Lệnh kiểm chứng

```bash
poetry run python -c "import app.main"
poetry run pytest -q -p no:cacheprovider tests
PYTHONPATH=. poetry run pytest -q -p no:cacheprovider .artifact/tests
```
Baseline: 78 passed, 3 skipped, 142 errors (error do thiếu `UC01_TEST_DATABASE_URL`). Không được có failed mới.
Lượt C cần reset DB local từ `init.sql` + `seed.sql` trước khi kiểm thủ công (dev cho phép).

## Câu hỏi đã chốt

| # | Câu hỏi | Chốt | Nguồn |
|---|---|---|---|
| Q1 | Bỏ `_key` cho cả `gender_key`, `size_key` (→ `gender`, `size`)? | Bỏ luôn, lọc theo tên như D13 | Dev đồng ý đề xuất; lọc theo tên `[GD]` |
| Q2 | URL cũ `/categories/…`, `/collections/…`, `/accessories` | Không xử lý riêng; mọi URL không có route trả cùng template lỗi 404 | Dev |
| Q3 | Checkbox Bộ sưu tập tự lọc ngay khi bấm như Danh mục? | Có | Dev đồng ý |
| Q4 | Banner nhập ở đâu | Khi nhân viên tạo bộ sưu tập (sửa được sau); lưu bằng cột trên `catalog.collection` | Dev (cách lưu: đề xuất `[GD]`) |
| Q5 | Số banner; lưu thứ tự voucher | 1 banner / bộ sưu tập; thứ tự voucher là thuộc tính mới trên `promotion.promotion` | Dev |
| Q5b | Nhiều bộ sưu tập có banner thì hiển thị thế nào | Khung trượt có nút trước/sau, xếp theo tên bộ sưu tập | Đề xuất `[GD]` |
| Q6 | Sửa BR-GIAIDOAN1 bỏ "banner tùy chỉnh" khỏi Out of scope | Đồng ý, ghi ngày và lý do | Dev |
