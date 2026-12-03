# Plan: Số trên icon giỏ hàng / yêu thích luôn đúng, wishlist hiện sản phẩm không còn bán, trang 404 dùng chung

> Lập 03/12/2026, cập nhật lần 3 cùng ngày. **Dev đã duyệt 03/12/2026** (Q1 theo ảnh mẫu dev gửi; Q2–Q6 theo đề xuất; Q7 ghi vào `AGENTS.md` §6 để làm sau).

## Quyết định dev đã chốt (03/12/2026)

- Khách vãng lai cũng thấy số trên icon giỏ hàng, lấy từ giỏ trình duyệt (`localStorage`).
- **D1** Tính số bằng dependency gắn vào từng route storefront.
- **D2** Header đếm yêu thích bằng `get_wishlist_count` (đếm mọi sản phẩm trong danh sách). Trong danh sách yêu thích, sản phẩm hết hàng hoặc ngừng bán vẫn hiện nhưng **màu xám** để báo cho người dùng.
- **D3** Khi trang được khôi phục bằng nút Back (bfcache), cập nhật lại số. Khách hàng gọi lại 2 API đang có, khách vãng lai đọc lại `localStorage`.
- **D4** Mọi URL không khớp route dùng chung **một** template 404, theo phong cách UI storefront hiện tại.
- **D5** Mọi module chỉ expose hàm qua `facade.py`. Claude đã ghi luật này vào `AGENTS.md` §2 ngày 03/12/2026.
- **D6** Bổ sung AC vào spec cho các hành vi trên, rồi viết test theo AC.

## Goal

1. **Header:** icon giỏ hàng và yêu thích hiện đúng số ngay khi tải bất kỳ trang storefront nào, kể cả trang 404 và khi bấm Back.
2. **Drawer yêu thích:** sản phẩm hết hàng hoặc ngừng bán hiện màu xám, kèm nhãn "Hết hàng" hoặc "Ngừng bán". Số trên icon khớp với số dòng trong drawer.
3. **Trang 404:** mọi trường hợp "không tìm thấy" (URL không khớp route, sản phẩm không tồn tại, tham số path sai) render cùng một template storefront.
4. **Facade:** module shopping (và inventory, phần plan này cần) có `facade.py`. Các chỗ gọi shopping từ module khác chuyển sang facade.

## Nguyên nhân lỗi gốc (đã kiểm chứng)

- `_storefront/header.html:55,59` chỉ hiện số khi context có `wishlist_count` / `cart_count`.
- Chỉ trang chi tiết sản phẩm và 3 trang ordering truyền `cart_count`. Không trang nào truyền `wishlist_count`.
- `cart-drawer.js` và `wishlist-drawer.js` chỉ cập nhật số khi mở drawer hoặc khi thao tác, không cập nhật lúc tải trang.

## Context đã đọc

- **Spec:**
  - `UC-09` Main 2: header có giỏ hàng và yêu thích.
  - `UC-12` E1 và AC-20: 404 sản phẩm. Flow 2c: sản phẩm ACTIVE nhưng mọi biến thể INACTIVE.
  - `UC-13` E1 và AC-5/6: 404 URL không tồn tại.
  - `UC-18`: AC-1…AC-14.
  - `UC-38`: 4b và AC-7 (ngừng bán vẫn ở danh sách, nhãn "Ngừng bán", không mở chi tiết, bỏ tim được), AC-1…AC-9.
- **Code:**
  - `app/shared/web/templates/{storefront.html,storefront_not_found.html,_storefront/header.html,_storefront/not_found_fragment.html}`
  - `app/error/{handlers.py,templates/error.html}`
  - `app/static/js/{cart-drawer.js,wishlist-drawer.js}`, `app/static/css/storefront.css` (style drawer)
  - `app/modules/shopping/service.py`: `get_cart_count`, `get_wishlist_count`, `get_wishlist_view`, `initialize_customer_shopping`, `get_checkout_items`, `list_cart_variant_quantities`, `remove_ordered_variants`
  - `app/modules/catalog/{facade.py,service.py,repository.py}`: `find_products_by_keys` không lọc trạng thái; `get_stock` lấy từ inventory
  - `app/modules/inventory/service.py`
- **Hiện trạng:**
  - `render_not_found_page` (dùng cho 404 sản phẩm và tham số sai) đang render `error.html`, template trơn không theo UI storefront.
  - URL không khớp route render `storefront_not_found.html`. Đây là 2 template khác nhau cho cùng loại lỗi.
- **Vi phạm luật facade hiện có** (grep 03/12/2026):

  | Bên gọi | Đang import |
  |---|---|
  | catalog | `shopping.service`, `inventory.service` |
  | identity | `shopping.service` (2 file) |
  | ordering | `shopping.service`, `catalog.service`, `inventory.service`, `promotion.service` |
  | promotion | `catalog.service` (2 file) |
  | shipping | `ordering.service` |
  | shopping | `inventory.service`, `promotion.service` |

## Baseline (03/12/2026)

`PYTHONPATH=. poetry run pytest -q tests` → **72 passed, 3 skipped, 132 errors**. 132 errors đều do fixture PostgreSQL (`UC01_TEST_DATABASE_URL` chưa đặt).

## Thiết kế

### A. Facade

1. **`app/modules/shopping/facade.py` (mới).** Export các hàm module khác đang dùng, cộng hàm mới:
   - `initialize_customer_shopping`, `is_product_liked`, `get_checkout_items`, `list_cart_variant_quantities`, `remove_ordered_variants`
   - `load_header_counts` (mục B)

   Mỗi hàm gọi `service.<tên>(...)` qua tham chiếu module, để các test đang monkeypatch `shopping_service.*` vẫn chạy.
2. **Chuyển nơi gọi sang `shopping.facade`:**
   - `identity/service/admin.py`, `identity/service/registration.py`
   - `catalog/router.py`
   - `ordering/service.py`: `shopping_service.*` và `get_checkout_items`
   - `ordering/router.py`: xóa `_cart_count`
3. **`app/modules/inventory/facade.py` (mới).** Export `get_stock`. Chuyển `catalog/service.py:35` sang import từ facade này.
4. Các vi phạm còn lại (ordering → catalog/inventory/promotion, promotion → catalog, shipping → ordering, shopping → inventory/promotion) **không** sửa trong plan này. Làm ở một plan refactor riêng.

### B. Số trên header

5. **`shopping/service.py`:** thêm `get_header_counts(session_factory, account_key) -> {"cart_count": int, "wishlist_count": int}`.
   - Mở một session.
   - Đếm giỏ theo đúng logic `get_cart_count` (tổng số lượng của các dòng còn bán).
   - Đếm yêu thích bằng `repository.count_wishlist_items`, cùng nguồn với `get_wishlist_count` (D2).
6. **`shopping/facade.py`:** `async def load_header_counts(request: Request) -> None`.
   - Nếu `request.state` đã có `header_counts` thì bỏ qua (idempotent).
   - Mặc định gán `{"cart_count": 0, "wishlist_count": 0}`.
   - Chỉ truy vấn khi đủ cả ba điều kiện:
     - phiên là `Role.CUSTOMER`
     - `Accept` chứa `text/html`
     - `HX-Request` khác `"true"`
7. **Gắn `dependencies=[Depends(shopping_facade.load_header_counts)]`** vào các route sau:
   - `app/main.py`: `root`
   - `catalog/router.py`: `storefront_product_detail`, `storefront_category_products`, `storefront_collection_products`, `storefront_accessories`, `storefront_search`, `storefront_about`, `storefront_policy`, `storefront_faq`
   - `identity/router/account.py`: `customer_profile`, `save_customer_profile`
   - `ordering/router.py`: `checkout`, `customer_orders`, `customer_order_detail`

   **Không** gắn cho route JSON, route portal/staff, login/register.
8. **`header.html`:** chỉ đọc số từ `request.state.header_counts`. Không có thì coi là 0 và ẩn số. Template không được lỗi khi `request.state` chưa có thuộc tính này.
9. **Dọn nguồn cũ:**
   - Bỏ `cart_count` khỏi context của `storefront_product_detail` (giữ `liked`).
   - Bỏ `cart_count` khỏi context của 3 trang ordering.
   - Giữ `cart_count` trong JSON của `discount_preview` và các API giỏ hàng.
10. **`cart-drawer.js`:**
    - Khi script chạy, nếu `!isCustomer` thì `setBadge(tổng quantity của readGuestCart())`.
    - Thêm listener `pageshow`, khi `event.persisted`:
      - khách vãng lai: đọc lại `localStorage`
      - khách hàng: `fetch(root.dataset.cartUrl)` rồi lấy `cart_count`
11. **`wishlist-drawer.js`:** listener `pageshow` khi `persisted`. Với khách hàng: `fetch(root.dataset.wishlistUrl)` rồi lấy `wishlist_count`.

### C. Drawer yêu thích hiện sản phẩm không còn bán

12. **Trạng thái mỗi sản phẩm** (`availability`), `[GD]` theo spec:
    - `DISCONTINUED`: `product_status = INACTIVE`, **hoặc** sản phẩm ACTIVE nhưng không còn biến thể ACTIVE nào (cùng điều kiện "Sản phẩm tạm ngừng kinh doanh" của UC-12 Flow 2c).
    - `OUT_OF_STOCK`: sản phẩm ACTIVE, có biến thể ACTIVE, nhưng tổng tồn kho của các biến thể ACTIVE bằng 0.
    - `AVAILABLE`: các trường hợp còn lại.
13. **Catalog:** thêm hàm vào `catalog/facade.py`: `get_wishlist_products(db, product_keys) -> dict[UUID, row]`.
    - Mỗi row có `product_id`, `product_name`, `gallery_url`, `availability`.
    - Service catalog lấy sản phẩm và biến thể qua repository catalog (ORM), lấy tồn kho qua `inventory.facade.get_stock`.
    - Không viết `sqlalchemy.text` mới.
14. **`shopping/service.get_wishlist_view`:**
    - Dùng `get_wishlist_products` thay cho `get_products_by_keys`.
    - Mỗi item thêm `availability`.
    - Item `DISCONTINUED` có `detail_url = None` (UC-38 4b: không mở được chi tiết).
    - `wishlist_count` vẫn là `len(items)`. Khi DB nhất quán, số này bằng `count_wishlist_items` vì `find_products_by_keys` không lọc trạng thái.
15. **`wishlist-drawer.js` `render`:**
    - Item khác `AVAILABLE` thêm class `wish-drawer__line--unavailable` và một nhãn "Hết hàng" hoặc "Ngừng bán".
    - Item `DISCONTINUED` render ảnh và tên bằng thẻ không phải link.
    - Nút "Bỏ thích" luôn bấm được.
16. **`storefront.css`:** style cho `wish-drawer__line--unavailable`, theo ảnh mẫu dev gửi (Q1, chốt 03/12/2026):
    - **Ảnh:** bạc màu, tức grayscale kèm độ mờ (khoảng `opacity: .5`), để nhìn ra ngay là không mua được.
    - **Nhãn:** đặt **đè lên góc trên bên phải của ảnh**. Chữ in hoa đậm màu trắng "HẾT HÀNG" hoặc "NGỪNG BÁN", nền xám đặc, góc vuông, padding nhỏ.
    - **Tên sản phẩm:** giữ màu chữ bình thường.
    - **Nút "Bỏ thích":** giữ trạng thái bình thường, bấm được (như nút tim trong ảnh mẫu).
    - Ảnh mẫu còn có nút "Mua Hàng" bị vô hiệu với nền sọc chéo, nhưng drawer yêu thích không có nút mua nên không áp dụng.
    - Dùng biến màu đang có trong `storefront.css` (màu xám muted và màu trắng). Không thêm màu hex mới nếu đã có biến tương đương.
    - Nếu `home-card__badge` có cùng kiểu thì dùng lại.

### D. Trang 404 dùng chung

17. **Template duy nhất:** `storefront_not_found.html` cùng `_storefront/not_found_fragment.html` cho HTMX.
    - Nhận biến `title` và `message`. Nếu thiếu thì dùng mặc định "Không tìm thấy trang" / "Kiểm tra lại địa chỉ hoặc quay về trang chủ Sobie." (giữ nguyên chữ hiện tại để AC-5/6 của UC-13 không đổi).
18. **`app/error/handlers.py`:**
    - `unmatched_page_not_found`: trước khi render trang đầy đủ, gọi `await shopping_facade.load_header_counts(request)`.
    - Request không chấp nhận HTML vẫn trả JSON 404 như hiện tại (Q4).
    - `render_not_found_page` thành `async`, render `storefront_not_found.html` với `title` và `message` (thay cho `error.html`), có gọi `load_header_counts`. Sửa 2 nơi gọi thành `await`: `catalog/router.py`, `request_validation_error`.
    - Header vẫn `no-store` và `Referrer-Policy` như cũ.
19. **Giữ nguyên** `error.html` cho trang 401/403 (`session_access_error`) và `identity/router/admin.py:114`. Đó không phải lỗi "không tìm thấy".

### E. Spec và AC (Claude sửa spec sau khi dev duyệt plan; **dev đồng bộ lên Drive**)

Mỗi spec thêm một dòng History `vN (2026-12-03)`. Nội dung AC đề xuất:

- **UC-18** (giỏ hàng):
  - **AC-15: Số trên biểu tượng giỏ hàng đúng ở mọi trang**
    - Given: Khách hàng đang đăng nhập; giỏ tài khoản có size M số lượng 2 và size L số lượng 1, đều còn bán.
    - When: Khách hàng mở trang chủ, trang danh mục, trang tìm kiếm, trang chi tiết sản phẩm, trang thông tin, trang hồ sơ, trang đơn hàng hoặc trang 404.
    - Then: biểu tượng giỏ hàng hiển thị 3 ngay khi trang tải xong, không cần mở giỏ.
  - **AC-16: Khách vãng lai chuyển trang**
    - Given: giỏ trình duyệt của khách vãng lai có tổng số lượng 2.
    - When: khách chuyển sang một trang storefront khác.
    - Then: biểu tượng giỏ hàng hiển thị 2.
  - **AC-17: Quay lại trang trước**
    - Given: khách đang ở trang danh mục với giỏ có tổng số lượng 1, mở trang chi tiết và thêm 1 sản phẩm.
    - When: khách bấm Back của trình duyệt.
    - Then: trang danh mục hiển thị số 2 trên biểu tượng giỏ hàng.
- **UC-38** (yêu thích):
  - Bổ sung **4b**:
    - Sản phẩm hết hàng vẫn ở danh sách, hiển thị màu xám kèm nhãn "Hết hàng", vẫn mở được trang chi tiết.
    - Sản phẩm ngừng bán hiển thị màu xám (thêm vào nội dung 4b hiện có).
    - Giả định `[GD]` "Sản phẩm ngừng bán…" chuyển thành quyết định đã chốt.
  - Sửa **AC-7**: thêm "And: sản phẩm A hiển thị màu xám và không mở được trang chi tiết".
  - **AC-10: Số trên biểu tượng yêu thích đúng ở mọi trang**
    - Given: danh sách yêu thích có 3 sản phẩm, trong đó 1 sản phẩm hết hàng và 1 sản phẩm ngừng bán.
    - When: Khách hàng mở bất kỳ trang storefront nào.
    - Then: biểu tượng yêu thích hiển thị 3 ngay khi trang tải xong.
  - **AC-11: Sản phẩm hết hàng trong danh sách**
    - Given: sản phẩm B đang bán nhưng mọi size còn bán đều hết tồn kho.
    - When: Khách hàng mở danh sách yêu thích.
    - Then: B hiển thị màu xám kèm nhãn "Hết hàng".
    - And: Khách hàng vẫn mở được trang chi tiết B và bỏ tim được B.
- **UC-13** (trang thông tin, phần 404):
  - E1 ghi rõ: mọi URL không khớp route dùng chung một trang 404 theo giao diện storefront.
  - **AC-10: Trang 404 dùng chung**
    - Given: Khách hàng đang đăng nhập, giỏ có tổng số lượng 2.
    - When: mở `/khong-ton-tai`, `/admin/khong-ton-tai` hoặc `/products/<mã không tồn tại>`.
    - Then: cả ba trả HTTP 404 với cùng bố cục trang "Không tìm thấy" của storefront.
    - And: biểu tượng giỏ hàng hiển thị 2.
- **UC-12**: E1 thêm câu "dùng chung trang 404 storefront của UC-13 E1". AC-20 giữ nguyên.

### F. Sequence (AGENTS.md §5)

- Thêm bước `Route → shopping.facade.load_header_counts → shopping.service.get_header_counts → DB` (chỉ khi là khách hàng) vào:
  - `catalog/`: `get-home.md`, `get-product-detail.md`, `get-category-products.md`, `get-collection-products.md`, `get-accessories.md`, `get-search.md`, `get-info-page.md`
  - `identity/`: `get-account-profile.md`, `post-account-profile.md`
  - `ordering/`: `get-checkout.md`, `customer-orders.md`
- `shopping/wishlist-drawer.md`: thêm `catalog.facade.get_wishlist_products → inventory.facade.get_stock` và trường `availability`.
- `catalog/get-product-detail.md`: nhánh 404 dùng `storefront_not_found.html`.
- `catalog/get-info-page.md`: nhánh 404 URL không khớp route.

## File → thay đổi

| File | Thay đổi |
|---|---|
| `app/modules/shopping/facade.py` (mới) | Mục 1, 6 |
| `app/modules/shopping/service.py` | `get_header_counts`; `get_wishlist_view` thêm `availability` |
| `app/modules/inventory/facade.py` (mới) | `get_stock` |
| `app/modules/catalog/facade.py`, `service.py`, `repository.py` | `get_wishlist_products`; `service.py` import `get_stock` qua inventory facade |
| `app/modules/catalog/router.py` | Gắn dependency 8 route; import shopping qua facade; bỏ `cart_count`; `await render_not_found_page` |
| `app/modules/identity/router/account.py` | Gắn dependency 2 route |
| `app/modules/identity/service/admin.py`, `registration.py` | Import `initialize_customer_shopping` qua facade |
| `app/modules/ordering/router.py` | Gắn dependency 3 route; bỏ `cart_count`; xóa `_cart_count` |
| `app/modules/ordering/service.py` | Gọi shopping qua facade |
| `app/main.py` | `root` gắn dependency |
| `app/error/handlers.py` | Mục 18 |
| `app/shared/web/templates/_storefront/header.html` | Mục 8 |
| `app/shared/web/templates/storefront_not_found.html`, `_storefront/not_found_fragment.html` | Nhận `title`, `message` |
| `app/static/js/cart-drawer.js`, `wishlist-drawer.js` | Mục 10, 11, 15 |
| `app/static/css/storefront.css` | Mục 16 |
| `specs/use-cases/shopping/UC-18-manage-cart.md`, `UC-38-manage-wishlist.md`, `specs/use-cases/catalog/UC-13-view-info-pages.md`, `UC-12-view-product-detail.md` | Mục E (**Claude sửa trước khi giao Codex**) |
| 15 file `docs/sequence/...` ở mục F | Cập nhật sơ đồ |
| `tests/shopping/test_uc18_header_count.py` (mới) | UC-18 AC-15, AC-16, AC-17 |
| `tests/shopping/test_uc38_wishlist.py` | Sửa test AC-7; thêm AC-10, AC-11 |
| `tests/catalog/test_uc13_info_pages.py` | Thêm AC-10 |

## Test ↔ AC

| AC | Cách test |
|---|---|
| UC-18 AC-15 | `TestClient` + monkeypatch `shopping.service.get_header_counts` trả 3. Gọi từng trang trong AC, kiểm tra `id="cart-count"` có số 3 và không `hidden`. Thêm: request HTMX, `/api/v1/catalog/navigation`, nhân viên xem trang storefront → service **không** được gọi. |
| UC-18 AC-16, AC-17 | Playwright theo mẫu `tests/catalog/test_uc13_info_pages_browser.py`. AC-16 đặt `localStorage` rồi chuyển trang. AC-17: khách vãng lai sửa `localStorage` ở trang thứ hai, `page.go_back()`, kiểm tra số. Nếu môi trường không chạy được trình duyệt thì skip giống file mẫu, và Claude kiểm thủ công. |
| UC-38 AC-7, AC-10, AC-11 | `availability` và `detail_url` trong JSON `GET /wishlist`: dùng fixture `pr25` (PostgreSQL) như các test UC-38 hiện có. Số trên header: dùng mock như AC-15. |
| UC-13 AC-10 | `TestClient` + mock counts: 3 URL trả 404, cùng template (kiểm tra chuỗi tiêu đề trang), số giỏ là 2. |

Comment test theo mẫu đang có, ví dụ `# UC-38 AC-10: ...`.

## Kiểm chứng

```bash
PYTHONPATH=. poetry run pytest -q tests/shopping tests/catalog tests/ordering tests/identity
PYTHONPATH=. poetry run pytest -q tests
```

**Đạt khi:**

- Mọi test mới không phụ thuộc DB đều pass.
- Test dùng `pr25` lỗi ở fixture giống baseline nếu thiếu DB. Khi đó Claude phải chạy lại với PostgreSQL test trước khi báo xong.
- `tests/` không có lỗi mới so với baseline.

Claude tự đọc diff, rồi mở trình duyệt kiểm thủ công:

- Khách vãng lai và khách hàng: thêm giỏ → chuyển sang trang Phụ kiện → Back.
- Drawer yêu thích có sản phẩm hết hàng và ngừng bán.
- Trang 404 ở `/abc`, `/admin/abc` và `/products/xxx`.

Message commit đề xuất: `fix(shopping): số giỏ hàng và yêu thích đúng trên mọi trang, wishlist hiện sản phẩm không còn bán, 404 dùng chung; thêm facade shopping/inventory`

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước (đặc biệt §2 luật facade mới). **Không dùng skill superpowers và gitnexus.**
- Không commit, không push; không động DB, Docker, `infra/`, seed; không đổi `pyproject.toml` / `poetry.lock`.
- **Không sửa `specs/`** (Claude đã sửa trước). Chỉ sửa file trong bảng trên. Phải sửa file khác thì dừng lại và báo lý do.
- Code mới gọi module khác chỉ qua `facade.py`. Hàm facade gọi `service.<tên>` qua tham chiếu module.
- Route không gọi repository. Truy vấn mới dùng ORM `sqlmodel`, không dùng `sqlalchemy.text`.
- Không đổi hình dạng API JSON hiện có, chỉ được **thêm** trường `availability` vào item của `GET /wishlist`.
- CSS dùng biến và kiểu đang có trong `storefront.css`, không thêm màu hex mới.
- Không thêm comment UC vào hàm, trừ comment test theo AC.
- Không sửa 132 lỗi fixture PostgreSQL có sẵn.

## Ngoài phạm vi

- Refactor các vi phạm facade còn lại (mục A.4). Cần một plan riêng.
- Trang 401/403 (`error.html`).
- Đồng bộ số giữa nhiều tab (sự kiện `storage`).
- Trang "Danh sách yêu thích" riêng có phân trang (UC-38 Main 4). Hiện chỉ có drawer.

## Câu hỏi đã chốt (03/12/2026)

- **Q1** Style xám theo ảnh mẫu của dev (mục 16).
- **Q2** Sản phẩm ACTIVE nhưng không còn biến thể ACTIVE nào → "Ngừng bán".
- **Q3** Sản phẩm hết hàng vẫn mở được trang chi tiết.
- **Q4** Request không chấp nhận HTML vẫn nhận JSON 404.
- **Q5** URL không khớp route trong `/admin/...` cũng dùng trang 404 storefront.
- **Q6** Dev tự đồng bộ spec lên Drive sau khi Claude sửa trong repo.
- **Q7** Không làm trong plan này. Đã ghi vào `AGENTS.md` §6 để làm sau.

## Kết quả (03/12/2026)

Codex thực thi mục A–D và F. Sau đó Claude kiểm chứng và sửa thêm:

- **`app/error/handlers.py`:** Codex thêm nhánh trả JSON vào `render_not_found_page`, lệch mục 18 và làm hỏng UC-12 AC-20. Claude bỏ nhánh này, nên trang 404 của route storefront luôn trả HTML.
- **`specs/use-cases/catalog/UC-13-view-info-pages.md` E1.4:** câu trả JSON 404 bị viết rộng quá phạm vi Q4. Claude thu hẹp lại chỉ cho URL không khớp route, và chỉnh `test_uc13_ac10` theo.
- **`tests/ordering/test_uc19_place_order_cod.py`, `tests/promotion/test_uc28_29_30_31_promotion.py`:** hai test này lấy `ordering_service.shopping_service`, thuộc tính đã bị thay bằng facade. Claude đổi sang patch `shopping.service` trực tiếp. Đây là 8 errors UC-19 và 1 fail UC-31 mới phát sinh.
- **`app/static/css/storefront.css`:** nhãn "NGỪNG BÁN" bị xuống 2 dòng trên ảnh 56px. Claude thêm `white-space: nowrap` và giảm cỡ chữ.

Điểm Codex làm thêm, Claude giữ lại: với URL không khớp route trong `/admin`, handler xác thực lại cookie storefront trước khi đếm số, để header hiện số giỏ của khách hàng đúng như UC-13 AC-10.

**Test:**

| Lệnh | Kết quả |
|---|---|
| `PYTHONPATH=. poetry run pytest -q tests` | 77 passed, 3 skipped, 134 errors. Toàn bộ errors thuộc các test cần PostgreSQL test (`UC01_TEST_DATABASE_URL`): 132 của baseline cộng 2 test UC-38 mới cần DB. Không còn lỗi khác. |

| AC | Test | Kết quả |
|---|---|---|
| UC-18 AC-15 | `test_uc18_ac15_customer_cart_badge_on_storefront_pages` | Pass |
| UC-18 AC-16 | `test_uc18_ac16_guest_cart_badge_after_navigation` | Pass (Edge) |
| UC-18 AC-17 | `test_uc18_ac17_guest_cart_badge_after_back` | Pass (Edge) |
| UC-38 AC-7 | `test_uc38_ac7_discontinued_product_stays_listed_and_can_be_unliked` (2 biến thể) | Chưa chạy được, cần DB test |
| UC-38 AC-10 | `test_uc38_ac10_wishlist_badge_includes_unavailable_products` | Pass |
| UC-38 AC-11 | `test_uc38_ac11_out_of_stock_product_can_be_opened_and_unliked` | Chưa chạy được, cần DB test |
| UC-13 AC-10 | `test_uc13_ac10_shared_storefront_404_shows_cart_badge` | Pass |

**Kiểm thủ công trên trình duyệt** (uvicorn với DB dev):

- Khách vãng lai đặt giỏ 2 → trang tìm kiếm hiện 2.
- Sửa giỏ thành 5 rồi bấm Back → trang khôi phục hiện 5.
- `/admin/khong-ton-tai` và `/products/SP-KHONGCO` đều trả 404, cùng template storefront, header hiện số giỏ.
- Drawer yêu thích: dựng dòng mẫu cho cả ba trạng thái, style khớp ảnh mẫu.

**Chưa kiểm:**

- Luồng khách hàng đã đăng nhập trên trình duyệt: DB dev không có tài khoản khách hàng mẫu. Luồng này mới được test bằng mock (AC-15, AC-10).
- AC-7, AC-11 của UC-38 cần bật PostgreSQL test `uc01test`.

Message commit đề xuất: `fix(shopping): số giỏ hàng và yêu thích đúng trên mọi trang, wishlist hiện sản phẩm không còn bán, 404 dùng chung; thêm facade shopping/inventory`
