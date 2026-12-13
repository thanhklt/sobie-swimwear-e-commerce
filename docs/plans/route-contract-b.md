# API contract — chuẩn route phương án B (bản nháp)

Ngày 12/12/2026. Trạng thái: **dev đã duyệt 12/12/2026** ("Tôi chốt phương án B và các điểm giả định trong tài liệu": GD-B1 đến GD-B7 theo đề xuất). Chưa áp dụng vào code, chưa sửa `specs/`.

Sinh từ danh sách route thật của `main` (sau commit `0bd3da0` trên nhánh `refactor/code_structure`): **117 route**, trong đó **112 đổi URL**, 5 giữ nguyên; 14 route trả JSON. Chỉ đổi đường dẫn. Method, `name`, tham số, body, quyền và nội dung trả về giữ nguyên.

## Quy tắc

| # | Quy tắc |
|---|---|
| R1 | **Trang HTML** (trang đầy đủ, form POST, mảnh HTMX, file tải về): storefront là `/<tài-nguyên>`, không ghi module. Portal là `/portal/<module>/<tài-nguyên>`. |
| R2 | **JSON** (JS gọi bằng `fetch`): `/api/v1/<storefront\|portal>/<module>/<tài-nguyên>`. |
| R3 | **Máy gọi máy** (mô phỏng vận chuyển, webhook sau này): `/api/v1/internal/<module>/...`, xác thực bằng token. |
| R4 | Tài nguyên là danh từ số nhiều, `kebab-case` (`orders`, `goods-receipts`). Hành động là đoạn con sau khóa (`/{order_code}/confirm`). Form tạo là `GET/POST .../new`, form sửa là `GET/POST .../{key}/edit` (HTML form chỉ có GET/POST). |
| R4c | Trang gốc của một tầng hoặc module chỉ có một trang thì bỏ đoạn tài nguyên: `/portal`, `/portal/search`. |
| R5 | Route vừa trả HTML vừa trả JSON theo header `Accept` thì xếp theo R1 (trang). |
| R6 | **Giữ nguyên `name=` của mọi route.** 265 lời gọi `url_for` trong template tự đúng theo URL mới. |
| R7 | Tài khoản khách hàng nằm dưới `/account/...` dù thuộc module nào (`identity`, `shopping`, `ordering`). |
| R8 | `/static/...`, `/docs`, `/openapi.json` không đổi. |

## Chọn phiên trong `SessionMiddleware`

Thay danh sách prefix hiện tại (`/api/v1/identity/portal`, `/api/v1/catalog/staff`, `/api/v1/reporting/staff`, `/admin/...` và các prefix `main.py` truyền thêm) bằng một quy tắc:

| Đường dẫn | Phiên |
|---|---|
| `/portal`, `/portal/*`, `/api/v1/portal/*` | cookie `portal_session` |
| `/api/v1/internal/*` | không dùng cookie, kiểm tra token |
| còn lại | cookie `storefront_session` |

## Phạm vi sửa khi áp dụng

- Các hằng prefix: `security/session.py` (`STAFF_REPORTING_PREFIX`, danh sách `portal_prefixes`), `inventory/router.py::PREFIX`, prefix `APIRouter` của từng router, `main.py`.
- URL viết cứng phải sửa tay: 242 chỗ trong `tests/`, 51 chỗ trong Python, 14 trong template (`promotion/templates/promotions.html` 8 chỗ, `inventory/templates/inventory/content.html`, `shared/web/templates/storefront.html`, `identity/templates/admin/overview.html`), 2 file JS (`static/js/promotion-batch.js`, `static/js/wishlist-drawer.js`).
- `GOOGLE_REDIRECT_URI` trong `.env`, `.env.example` và trên Google Console.
- 15 file `specs/` có ghi đường dẫn (specs là nguồn đặc tả nên sửa trước code), sơ đồ `docs/sequence/`, README.
- `shipping_mock` **không phải sửa** vì route internal giữ nguyên.

## Câu hỏi mở `[GD]` (đã chốt theo đề xuất 12/12/2026)

- **GD-B1** `[GD]`: Đăng nhập và đăng ký storefront dùng `/login`, `/register` (như bảng) hay `/account/login`, `/account/register`?
- **GD-B2** `[GD]`: Đăng nhập portal dùng `/portal/identity/login` (đúng R1, như bảng) hay rút gọn `/portal/login`?
- **GD-B3** `[GD]`: Đổi `POST /admin/promotions/create` thành `/portal/promotion/promotions/new` cho cùng mẫu R4 với các module khác? Bảng đang ghi theo đề xuất này.
- **GD-B4** `[GD]`: Đợt này chỉ đổi đường dẫn, giữ method của API giỏ hàng (`POST .../cart/remove`, `POST .../cart/set-qty`). Có muốn chuyển sang `PATCH/DELETE .../cart/items/{variant_key}` luôn không? Đề xuất: để đợt sau.
- **GD-B5** `[GD]`: Có cần redirect 301 từ URL cũ sang URL mới không? Đề xuất: không, vì chưa có người dùng thật.
- **GD-B6** `[GD]`: Trang danh mục và bộ sưu tập giữ `/portal/catalog/taxonomy/{kind}`, hay tách thành `/portal/catalog/categories` và `/portal/catalog/collections`? Đề xuất: giữ như bảng.
- **GD-B7** `[GD]`: Mảnh HTMX nằm cạnh trang của nó theo R1 (ví dụ `/portal/search/suggestions`), không đặt dưới `/api/v1`. Điểm này khác hình minh họa trước, nơi mảnh HTMX được đặt dưới `/api/v1`.

## Cột trong bảng

- **Quyền:** Khách (không cần đăng nhập), Khách hàng, Nhân viên, Admin, Token. Lấy từ dependency `require_roles` của route; route tự kiểm tra trong thân hàm (checkout, đơn hàng) cũng ghi là Khách hàng.
- **Loại:** Trang, Form (POST rồi redirect hoặc render lại), Mảnh HTMX, JSON, File, Redirect. Dùng để xếp URL theo R1–R3, không phải mô tả đầy đủ response.

## Storefront


### `catalog`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/` | _(giữ nguyên)_ | `root` | Khách | Trang | Accept không phải HTML thì trả JSON chào mừng (giữ như hiện tại) |
| GET | `/api/v1/storefront/catalog/navigation` | `/api/v1/catalog/navigation` | `storefront_navigation` | Khách | JSON |  |
| GET | `/pages/about` | `/api/v1/about` | `storefront_about` | Khách | Trang |  |
| GET | `/pages/faq` | `/api/v1/faq` | `storefront_faq` | Khách | Trang |  |
| GET | `/pages/policy` | `/api/v1/policy` | `storefront_policy` | Khách | Trang |  |
| GET | `/pages/size-guide` | `/api/v1/size-guide` | `storefront_size_guide` | Khách | Trang |  |
| GET | `/products` | `/api/v1/catalog/search` | `storefront_search` | Khách | Trang |  |
| GET | `/products/{product_id}` | _(giữ nguyên)_ | `storefront_product_detail` | Khách | Trang | Không đổi |

### `identity`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/account/password` | `/api/v1/identity/account/password` | `customer_password_form` | Khách hàng | Trang |  |
| POST | `/account/password` | `/api/v1/identity/account/password` | `customer_password_save` | Khách hàng | Form |  |
| GET | `/account/profile` | `/api/v1/identity/account/profile` | `customer_profile` | Khách hàng | Trang |  |
| POST | `/account/profile` | `/api/v1/identity/account/profile` | `save_customer_profile` | Khách hàng | Form | Có nhánh JSON khi checkout gọi với `Accept: application/json` (xếp theo R5) |
| GET | `/login` | `/api/v1/identity/login` | `storefront_login` | Khách | Trang |  |
| POST | `/login` | `/api/v1/identity/login` | `storefront_password_login` | Khách | Form |  |
| GET | `/login/google` | `/api/v1/identity/register/google` | `start_google_registration` | Khách | Redirect | Dùng cho cả đăng ký và đăng nhập Google |
| GET | `/login/google/callback` | `/api/v1/identity/register/google/callback` | `google_registration_callback` | Khách | Trang | Phải đổi `GOOGLE_REDIRECT_URI` trong `.env` và Google Console |
| POST | `/logout` | `/api/v1/identity/logout` | `storefront_logout` | Khách hàng | Form |  |
| GET | `/register` | `/api/v1/identity/register` | `registration_form` | Khách | Trang |  |
| POST | `/register/email` | `/api/v1/identity/register/email` | `request_registration_otp` | Khách | Form |  |
| POST | `/register/otp` | `/api/v1/identity/register/otp` | `verify_registration_otp` | Khách | Form |  |
| POST | `/register/otp/resend` | `/api/v1/identity/register/otp/resend` | `resend_registration_otp` | Khách | Form |  |
| POST | `/register/password` | `/api/v1/identity/register/password` | `create_registration_password` | Khách | Form |  |

### `shopping`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/account/wishlist` | _(giữ nguyên)_ | `customer_wishlist` | Khách hàng | Trang | Không đổi |
| GET | `/api/v1/storefront/shopping/cart` | `/api/v1/shopping/cart` | `cart_get` | Khách hàng | JSON |  |
| POST | `/api/v1/storefront/shopping/cart/guest-view` | `/api/v1/shopping/cart/guest-view` | `cart_guest_view` | Khách | JSON |  |
| POST | `/api/v1/storefront/shopping/cart/items` | `/api/v1/shopping/cart/items` | `cart_add` | Khách | JSON | Khách chưa đăng nhập được gọi (giỏ khách) |
| POST | `/api/v1/storefront/shopping/cart/merge` | `/api/v1/shopping/cart/merge` | `cart_merge` | Khách hàng | JSON |  |
| POST | `/api/v1/storefront/shopping/cart/remove` | `/api/v1/shopping/cart/remove` | `cart_remove` | Khách hàng | JSON |  |
| POST | `/api/v1/storefront/shopping/cart/set-qty` | `/api/v1/shopping/cart/set-qty` | `cart_set_qty` | Khách hàng | JSON |  |
| GET | `/api/v1/storefront/shopping/wishlist` | `/api/v1/shopping/wishlist` | `wishlist_get` | Khách hàng | JSON |  |
| DELETE | `/api/v1/storefront/shopping/wishlist/items/{product_id}` | `/api/v1/shopping/wishlist/items/{product_id}` | `wishlist_unlike` | Khách hàng | JSON |  |
| PUT | `/api/v1/storefront/shopping/wishlist/items/{product_id}` | `/api/v1/shopping/wishlist/items/{product_id}` | `wishlist_like` | Khách hàng | JSON |  |

### `ordering`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/account/orders` | `/api/v1/ordering/orders` | `customer_orders` | Khách hàng | Trang |  |
| GET | `/account/orders/{order_code}` | `/api/v1/ordering/orders/{order_code}` | `customer_order_detail` | Khách hàng | Trang |  |
| POST | `/account/orders/{order_code}/cancel` | `/api/v1/ordering/orders/{order_code}/cancel` | `customer_cancel_order` | Khách hàng | Form |  |
| GET | `/account/orders/{order_code}/invoice` | `/api/v1/ordering/orders/{order_code}/invoice` | `customer_order_invoice` | Khách hàng | Trang |  |
| GET | `/account/orders/{order_code}/placed` | `/api/v1/ordering/orders/{order_code}/placed` | `order_placed` | Khách hàng | Trang |  |
| POST | `/api/v1/storefront/ordering/discount-preview` | `/api/v1/ordering/discount-preview` | `ordering_discount_preview` | Khách | JSON |  |
| GET | `/checkout` | `/api/v1/ordering/checkout` | `checkout` | Khách hàng | Trang | Chưa đăng nhập thì chuyển sang `/login` |
| POST | `/checkout/cod` | `/api/v1/ordering/checkout/cod` | `checkout_cod` | Khách hàng | Form |  |
| POST | `/checkout/qr` | `/api/v1/ordering/checkout/qr` | `checkout_qr` | Khách hàng | Form | QR đang tắt (chưa có SePay) |

## Portal


### `catalog`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal/catalog/products` | `/api/v1/catalog/staff/products` | `staff_products` | Nhân viên | Trang |  |
| GET | `/portal/catalog/products/new` | `/api/v1/catalog/staff/products/new` | `staff_product_new` | Nhân viên | Trang |  |
| POST | `/portal/catalog/products/new` | `/api/v1/catalog/staff/products/new` | `staff_product_create` | Nhân viên | Form |  |
| GET | `/portal/catalog/products/new/sizes` | `/api/v1/catalog/staff/products/new/sizes` | `staff_product_new_sizes` | Nhân viên | Mảnh HTMX |  |
| GET | `/portal/catalog/products/{product_key}/edit` | `/api/v1/catalog/staff/products/{product_key}/edit` | `staff_product_edit` | Nhân viên | Trang |  |
| POST | `/portal/catalog/products/{product_key}/edit` | `/api/v1/catalog/staff/products/{product_key}/edit` | `staff_product_update` | Nhân viên | Form |  |
| POST | `/portal/catalog/products/{product_key}/gallery` | `/api/v1/catalog/staff/products/{product_key}/gallery` | `staff_product_gallery` | Nhân viên | Form |  |
| POST | `/portal/catalog/products/{product_key}/status` | `/api/v1/catalog/staff/products/{product_key}/status` | `staff_product_status` | Nhân viên | Form |  |
| POST | `/portal/catalog/products/{product_key}/variants` | `/api/v1/catalog/staff/products/{product_key}/variants` | `staff_variants_create` | Nhân viên | Form |  |
| POST | `/portal/catalog/taxonomy/collections/home-order` | `/api/v1/catalog/staff/taxonomy/collections/home-order` | `staff_collection_home_order` | Nhân viên | Form |  |
| POST | `/portal/catalog/taxonomy/collections/{key}/products/remove` | `/api/v1/catalog/staff/taxonomy/collections/{key}/products/remove` | `staff_taxonomy_products_remove` | Nhân viên | Form |  |
| GET | `/portal/catalog/taxonomy/{kind}` | `/api/v1/catalog/staff/taxonomy/{kind}` | `staff_taxonomy` | Nhân viên | Trang | `kind` = categories | collections |
| POST | `/portal/catalog/taxonomy/{kind}` | `/api/v1/catalog/staff/taxonomy/{kind}` | `staff_taxonomy_create` | Nhân viên | Form |  |
| GET | `/portal/catalog/taxonomy/{kind}/{key}` | `/api/v1/catalog/staff/taxonomy/{kind}/{key}` | `staff_taxonomy_detail` | Nhân viên | Redirect | Chuyển về trang hai khung |
| GET | `/portal/catalog/taxonomy/{kind}/{key}/candidates` | `/api/v1/catalog/staff/taxonomy/{kind}/{key}/candidates` | `staff_taxonomy_candidates` | Nhân viên | Mảnh HTMX |  |
| POST | `/portal/catalog/taxonomy/{kind}/{key}/delete` | `/api/v1/catalog/staff/taxonomy/{kind}/{key}/delete` | `staff_taxonomy_delete` | Nhân viên | Form |  |
| POST | `/portal/catalog/taxonomy/{kind}/{key}/edit` | `/api/v1/catalog/staff/taxonomy/{kind}/{key}/edit` | `staff_taxonomy_edit` | Nhân viên | Form |  |
| POST | `/portal/catalog/taxonomy/{kind}/{key}/products` | `/api/v1/catalog/staff/taxonomy/{kind}/{key}/products` | `staff_taxonomy_products_add` | Nhân viên | Form |  |

### `identity`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal` | `/api/v1/identity/portal` | `portal_home` | Nhân viên, Admin | Trang | Trang gốc của portal (R4c) |
| GET | `/portal/identity/account` | `/api/v1/identity/portal/account` | `portal_account` | Nhân viên, Admin | Trang |  |
| POST | `/portal/identity/account` | `/api/v1/identity/portal/account` | `portal_account_save` | Nhân viên, Admin | Form |  |
| GET | `/portal/identity/accounts` | `/api/v1/identity/portal/accounts` | `admin_accounts` | Admin | Trang |  |
| GET | `/portal/identity/accounts/new` | `/api/v1/identity/portal/accounts/new` | `new_account_form` | Admin | Trang |  |
| POST | `/portal/identity/accounts/new` | `/api/v1/identity/portal/accounts/new` | `create_account` | Admin | Form |  |
| GET | `/portal/identity/accounts/{account_key}/edit` | `/api/v1/identity/portal/accounts/{account_key}/edit` | `edit_account_form` | Admin | Trang |  |
| POST | `/portal/identity/accounts/{account_key}/edit` | `/api/v1/identity/portal/accounts/{account_key}/edit` | `save_account_edit` | Admin | Form |  |
| POST | `/portal/identity/accounts/{account_key}/lock` | `/api/v1/identity/portal/accounts/{account_key}/lock` | `lock_account` | Nhân viên, Admin | Form |  |
| POST | `/portal/identity/accounts/{account_key}/unlock` | `/api/v1/identity/portal/accounts/{account_key}/unlock` | `unlock_account` | Nhân viên, Admin | Form |  |
| GET | `/portal/identity/customers` | `/api/v1/identity/portal/customers` | `employee_customers` | Nhân viên | Trang |  |
| GET | `/portal/identity/customers/{account_key}` | `/api/v1/identity/portal/customers/{account_key}` | `employee_customer` | Nhân viên | Trang |  |
| GET | `/portal/identity/customers/{account_key}/edit` | `/api/v1/identity/portal/customers/{account_key}/edit` | `employee_customer_edit` | Nhân viên | Trang |  |
| POST | `/portal/identity/customers/{account_key}/edit` | `/api/v1/identity/portal/customers/{account_key}/edit` | `employee_customer_save` | Nhân viên | Form |  |
| GET | `/portal/identity/employees` | `/api/v1/identity/portal/employees` | `employee_accounts` | Nhân viên | Trang |  |
| GET | `/portal/identity/employees/{account_key}` | `/api/v1/identity/portal/employees/{account_key}` | `employee_account` | Nhân viên | Trang |  |
| GET | `/portal/identity/login` | `/api/v1/identity/portal/login` | `portal_login` | Khách | Trang |  |
| POST | `/portal/identity/login` | `/api/v1/identity/portal/login` | `portal_password_login` | Khách | Form |  |
| POST | `/portal/identity/logout` | `/api/v1/identity/portal/logout` | `portal_logout` | Nhân viên, Admin | Form |  |
| GET | `/portal/identity/password` | `/api/v1/identity/portal/password` | `portal_password_form` | Nhân viên, Admin | Trang |  |
| POST | `/portal/identity/password` | `/api/v1/identity/portal/password` | `portal_password_save` | Nhân viên, Admin | Form |  |
| GET | `/portal/identity/roles` | `/api/v1/identity/portal/roles` | `admin_roles` | Admin | Trang |  |

### `ordering`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal/ordering/invoices` | `/admin/invoices` | `staff_invoices` | Nhân viên | Trang |  |
| GET | `/portal/ordering/invoices/{invoice_id}` | `/admin/invoices/{invoice_id}` | `staff_invoice_detail` | Nhân viên | Trang |  |
| GET | `/portal/ordering/orders` | `/admin/orders` | `employee_orders` | Nhân viên | Trang |  |
| GET | `/portal/ordering/orders/{order_code}` | `/admin/orders/{order_code}` | `employee_order_detail` | Nhân viên | Trang |  |
| POST | `/portal/ordering/orders/{order_code}/cancel` | `/admin/orders/{order_code}/cancel` | `employee_cancel_order` | Nhân viên | Form |  |
| POST | `/portal/ordering/orders/{order_code}/confirm` | `/admin/orders/{order_code}/confirm` | `employee_confirm_order` | Nhân viên | Form |  |
| POST | `/portal/ordering/orders/{order_code}/handoff` | `/admin/orders/{order_code}/handoff` | `employee_handoff_order` | Nhân viên | Form |  |
| GET | `/portal/ordering/orders/{order_code}/invoice.pdf` | `/admin/orders/{order_code}/invoice.pdf` | `employee_invoice_pdf` | Nhân viên | File |  |

### `inventory`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal/inventory/goods-receipts` | `/api/v1/inventory/staff/goods-receipts` | `inventory_receipts` | Nhân viên | Trang |  |
| GET | `/portal/inventory/goods-receipts/new` | `/api/v1/inventory/staff/goods-receipts/new` | `inventory_receipt_new` | Nhân viên | Trang |  |
| POST | `/portal/inventory/goods-receipts/new` | `/api/v1/inventory/staff/goods-receipts/new` | `inventory_receipt_create` | Nhân viên | Form |  |
| GET | `/portal/inventory/goods-receipts/{receipt_key}` | `/api/v1/inventory/staff/goods-receipts/{receipt_key}` | `inventory_receipt_detail` | Nhân viên | Trang |  |
| POST | `/portal/inventory/goods-receipts/{receipt_key}/cancel` | `/api/v1/inventory/staff/goods-receipts/{receipt_key}/cancel` | `inventory_receipt_cancel` | Nhân viên | Form |  |
| POST | `/portal/inventory/goods-receipts/{receipt_key}/confirm` | `/api/v1/inventory/staff/goods-receipts/{receipt_key}/confirm` | `inventory_receipt_confirm` | Nhân viên | Form |  |
| POST | `/portal/inventory/goods-receipts/{receipt_key}/edit` | `/api/v1/inventory/staff/goods-receipts/{receipt_key}/edit` | `inventory_receipt_update` | Nhân viên | Form |  |
| GET | `/portal/inventory/stock` | `/api/v1/inventory/staff/stock` | `inventory_stock` | Nhân viên | Trang | Có nhánh JSON theo `Accept` (xếp theo R5) |
| GET | `/portal/inventory/suppliers` | `/api/v1/inventory/staff/suppliers` | `inventory_suppliers` | Nhân viên | Trang |  |
| GET | `/portal/inventory/suppliers/new` | `/api/v1/inventory/staff/suppliers/new` | `inventory_supplier_new` | Nhân viên | Trang |  |
| POST | `/portal/inventory/suppliers/new` | `/api/v1/inventory/staff/suppliers/new` | `inventory_supplier_create` | Nhân viên | Form |  |
| POST | `/portal/inventory/suppliers/{supplier_key}/deactivate` | `/api/v1/inventory/staff/suppliers/{supplier_key}/deactivate` | `inventory_supplier_deactivate` | Nhân viên | Form |  |
| POST | `/portal/inventory/suppliers/{supplier_key}/delete` | `/api/v1/inventory/staff/suppliers/{supplier_key}/delete` | `inventory_supplier_delete` | Nhân viên | Form |  |
| GET | `/portal/inventory/suppliers/{supplier_key}/edit` | `/api/v1/inventory/staff/suppliers/{supplier_key}/edit` | `inventory_supplier_edit` | Nhân viên | Trang |  |
| POST | `/portal/inventory/suppliers/{supplier_key}/edit` | `/api/v1/inventory/staff/suppliers/{supplier_key}/edit` | `inventory_supplier_update` | Nhân viên | Form |  |

### `promotion`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| POST | `/api/v1/portal/promotion/promotions/validate` | `/admin/promotions/validate` | `promotion_validate` | Nhân viên | JSON |  |
| GET | `/portal/promotion/promotions` | `/admin/promotions` | `promotion_admin` | Nhân viên | Trang | Có nhánh JSON theo `Accept` (xếp theo R5) |
| POST | `/portal/promotion/promotions/home-order` | `/admin/promotions/home-order` | `promotion_home_order_batch` | Nhân viên | Form |  |
| POST | `/portal/promotion/promotions/new` | `/admin/promotions/create` | `promotion_create` | Nhân viên | Form | Đổi `/create` → `/new` cho cùng mẫu các module khác (GD-B3) |
| POST | `/portal/promotion/promotions/{promotion_id}/end` | `/admin/promotions/{promotion_id}/end` | `promotion_end` | Nhân viên | Form |  |
| POST | `/portal/promotion/promotions/{promotion_id}/home-order` | `/admin/promotions/{promotion_id}/home-order` | `promotion_home_order` | Nhân viên | Form |  |

### `reporting`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal/reporting/dashboard` | `/api/v1/reporting/staff/dashboard` | `reporting_dashboard` | Nhân viên | Trang |  |
| GET | `/portal/reporting/statistics` | `/api/v1/reporting/staff/statistics` | `reporting_statistics` | Nhân viên | Trang |  |
| GET | `/portal/reporting/statistics/export` | `/api/v1/reporting/staff/statistics/export` | `reporting_statistics_export` | Nhân viên | File | Tệp Excel |

### `search`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/portal/search` | `/admin/search` | `portal_search` | Nhân viên, Admin | Trang | Module chỉ có một trang (R4c) |
| GET | `/portal/search/suggestions` | `/admin/search/suggest` | `portal_search_suggest` | Nhân viên, Admin | Mảnh HTMX |  |

## Internal (máy gọi máy)


### `shipping`

| Method | URL mới | URL hiện tại | `name` | Quyền | Loại | Ghi chú |
|---|---|---|---|---|---|---|
| GET | `/api/v1/internal/shipping/orders` | _(giữ nguyên)_ | `simulator_orders` | Token | JSON | Không đổi, `shipping_mock` không phải sửa |
| POST | `/api/v1/internal/shipping/status` | _(giữ nguyên)_ | `simulator_update` | Token | JSON | Không đổi |
