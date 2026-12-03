# Plan — Thêm nhanh vào giỏ từ thẻ sản phẩm (lượt E) — dev chốt 03/12/2026, Codex đã chạy, Claude kiểm chứng: Đạt

Yêu cầu dev 03/12/2026: rê chuột vào ảnh thẻ sản phẩm → hiện khung "Thêm nhanh vào giỏ hàng" với các nút size; bấm một size → thêm
sản phẩm size đó vào giỏ. Sản phẩm không có size → một nút duy nhất, cùng kiểu với nút size. **Mọi thẻ sản phẩm** dùng chung kiểu này.
Kiểu hover tùy biến theo giao diện trang.

## Lệch nguồn chính — dev chốt đưa vào phạm vi (E-Q1)
- BR-GIAIDOAN1 dòng 42 (Out of Scope): "thêm nhanh vào giỏ từ thẻ sản phẩm". UC-09 dòng 273, UC-10 dòng 321 cũng ghi ngoài phạm vi.
  Yêu cầu này đưa tính năng vào phạm vi → sửa BR (chuyển sang In Scope, ghi "dev đổi 03/12/2026"), bỏ hai dòng trên ở UC-09/10.

## Hiện trạng (khảo sát 03/12/2026)
- Ba loại thẻ, cùng class `home-card`:
  | Thẻ | Template | Dữ liệu | Nơi dùng |
  |---|---|---|---|
  | Thẻ trang chủ | `catalog/_partials/product_card.html` | `HomeProductCard` | Bán chạy, Khám phá thêm, trang tìm kiếm (từ D-Q9) |
  | Thẻ liên quan | `catalog/_partials/catalog_card.html` | `CatalogProductCard` | "Sản phẩm liên quan" trên trang chi tiết |
  | Thẻ yêu thích | viết thẳng trong `shopping/templates/wishlist.html` | dict của shopping | Trang Sản phẩm yêu thích |
- Thêm giỏ đã có: `POST /api/v1/shopping/cart/items` (JSON `variant_key`, `quantity`, `guest_quantity`). Khách hàng → lưu DB; khách vãng
  lai → server chỉ kiểm tra, trình duyệt lưu `localStorage` `sobie.guest-cart`. Lỗi tồn kho → 409 `message`, `available`, `in_cart`.
  Mẫu gọi ở `app/static/js/product-detail.js` `addToCart()`; sau khi thêm thì cập nhật số trên icon giỏ và phát `sobie:open-cart`.
- `storefront.html` có `.cart-drawer-root[data-is-customer]` dùng chung cho mọi trang storefront.
- Cache `catalog:products` (lượt D) có `sellable_size_keys` nhưng chưa có danh sách biến thể (mã biến thể, tên size, còn hàng).
- Size: 65 biến thể `OSFA` (phụ kiện một cỡ); thứ tự size trên trang chi tiết dùng `_SIZE_ORDER` (`catalog/repository.py` dòng ~224).

## Cách làm

### E1. Dữ liệu nút size — lấy từ cache `catalog:products`
- `cache.Product` thêm `variants: list[CardVariant]` — các biến thể **đang bán hợp lệ** (`ACTIVE`, giá > 0): `variant_key`, `size_name`,
  `in_stock` (tồn > 0, đọc qua `inventory.facade` như `out_of_stock` hiện tại). Xếp theo thứ tự size như trang chi tiết
  (`_SIZE_ORDER`, độ dài tên, tên, `variant_id`). Payload cũ trong Redis thiếu trường → validate lỗi → coi như cache miss, tự dựng lại.
- Không thêm key Redis, không đổi chỗ `DEL`: còn ↔ hết hàng của **từng biến thể** đã `DEL catalog:products` (D-Q3). Server vẫn kiểm tra
  lại tồn khi thêm giỏ (409 nếu đã hết).
- `schemas.QuickAddOption(variant_key, label, in_stock)`; `HomeProductCard` và `CatalogProductCard` thêm `quick_add: tuple[QuickAddOption, ...] = ()`.
- **Một nút** (E-Q2, dev chốt): sản phẩm không có size (`OSFA`) **hoặc** chỉ có một size — tức chỉ có **một** biến thể bán được
  (`ACTIVE`, giá > 0), bất kể tên size — hiện một nút duy nhất, `label = None`, chữ "Thêm vào giỏ hàng". Từ hai biến thể bán được
  trở lên → mỗi size một nút (size hết hàng vẫn hiện, bị khóa).
- Nguồn dữ liệu cho từng thẻ (đều lấy từ danh sách cache, tra theo `product_id`):
  - Khám phá thêm, trang tìm kiếm thường: dòng cache sẵn có.
  - Bán chạy (trang chủ và `?best_sellers=week`): trạng thái vẫn đọc DB như lượt C; nút size tra danh sách cache.
  - Sản phẩm liên quan (trang chi tiết): tra danh sách cache.
  - Trang yêu thích (module shopping): gọi `catalog.facade.quick_add_options(product_ids)` (hàm mới, trả `{product_id: tuple[QuickAddOption]}`).
    Mục không còn bán / hết hàng → không có nút.
  - Sản phẩm không có trong danh sách cache (vừa ngừng bán) → không hiện khung.

### E2. Giao diện — partial dùng chung
- `catalog/_partials/quick_add.html` (macro `quick_add(product)`), đặt trong `.home-card__media` của cả 3 thẻ:
  ```html
  <div class="quick-add" data-quick-add>
    <p class="quick-add__title">Thêm nhanh vào giỏ hàng {{ icon("plus") }}</p>
    <div class="quick-add__options">
      <button type="button" class="quick-add__option" data-variant-key="…">M</button>
      <button type="button" class="quick-add__option" data-variant-key="…" data-sold-out aria-disabled="true">L</button>
    </div>
    <p class="quick-add__status" role="status" aria-live="polite"></p>
  </div>
  ```
  Nút size hết hàng: không bấm được, gạch chéo giống `.size[data-sold-out]` trang chi tiết. Nhãn nút: tên size. Sản phẩm một biến thể:
  một nút "Thêm vào giỏ hàng" chiếm cả hàng, cùng kiểu nút size.
- Thẻ có nhãn "Hết hàng" (mọi size hết) → **không hiện khung** (E-Q5).
- Icon `plus` thêm vào `_storefront/icons.html` nếu chưa có.
- CSS trong `storefront.css` (đã nạp trên mọi trang storefront), dùng token sẵn có:
  - Khung nằm đáy ảnh, cách mép 8–10px, nền kính mờ `color-mix(in srgb, var(--store-paper) 78%, transparent)` +
    `backdrop-filter: blur(10px)`, bo 10px như `.home-card`, chữ tiêu đề 600 màu `--store-navy`.
  - Nút: nền `--store-paper`, viền `--store-line`, bo 8px, chữ 600, lưới `repeat(auto-fill, minmax(52px, 1fr))`, cao ≥ 40px.
    Hover/focus nút: nền `--store-navy`, chữ `--store-lime`. Nút "Thêm vào giỏ hàng" (một biến thể) chiếm cả hàng, cùng kiểu nút.
  - Hiện: `@media (hover: hover)` → `.home-card:hover .quick-add` và `.home-card:focus-within .quick-add` trượt lên + hiện dần
    (`opacity`, `translateY`, 180ms); `prefers-reduced-motion` thì không chuyển động. Ẩn bằng `visibility: hidden` để không bấm nhầm.
  - Màn cảm ứng `@media (hover: none)` (E-Q3): nút tròn "+" ở góc dưới phải ảnh; chạm để mở / đóng khung (`data-open`), chạm ra ngoài thì đóng.
  - Khung không che nút tim yêu thích và nhãn `-x%` / "Hết hàng" ở góc trên.
- Thẻ nhỏ (Khám phá thêm 4 cột, mobile 2 cột): khung tự xuống dòng; tiêu đề rút gọn bằng `font-size` theo `clamp`.

### E3. JavaScript — `app/static/js/quick-add.js` (mới), nạp trong `storefront.html`
- Bắt sự kiện ủy quyền trên `document` cho `[data-quick-add] button[data-variant-key]` (thẻ nạp bằng HTMX sau này vẫn chạy).
- `.cart-drawer-root` thêm `data-cart-add-url="{{ request.url_for(<tên route cart_add>).path }}"`; đọc `data-is-customer`.
- Bấm nút: gửi `POST` số lượng **1** như `product-detail.js` `addToCart()` (khách vãng lai gửi `guest_quantity` từ `sobie.guest-cart`
  rồi ghi lại localStorage khi 200). Khi đang gửi: khóa các nút của thẻ đó, `aria-busy`.
- 200: cập nhật số trên icon giỏ, phát `sobie:open-cart` để mở ngăn giỏ như trang chi tiết (E-Q4), dòng trạng thái "Đã thêm size M".
- 409: hiện `message` ở dòng trạng thái; `available === 0` → đánh dấu nút size đó hết hàng. Lỗi mạng: "Không thể cập nhật giỏ hàng.
  Vui lòng thử lại." Phiên khách hàng hết hạn (`cart_count === null` khi là khách hàng): như trang chi tiết.
- Không trùng logic: tách phần đọc / ghi giỏ local và cập nhật số trên icon nếu dùng chung được với `product-detail.js`; nếu tách làm
  rủi ro trang chi tiết thì giữ riêng `[GD]`.

## Spec, tài liệu
- BR-GIAIDOAN1 dòng 42: bỏ "thêm nhanh vào giỏ từ thẻ sản phẩm" khỏi Out of Scope, thêm vào phạm vi trang bán hàng; changelog.
- UC-18: Main Flow thêm luồng **1a. Thêm nhanh từ thẻ sản phẩm** (số lượng 1, cùng kiểm tra tồn và trạng thái bán, cùng giỏ vãng
  lai), AC mới (bên dưới). UC-09 (bỏ dòng 273 Out of Scope, Notes thẻ), UC-10 (bỏ dòng 321), UC-11, UC-12 (thẻ liên quan),
  UC-38 (thẻ yêu thích) — Notes "thẻ có khung thêm nhanh theo UC-18 1a". Lịch sử phiên bản 03/12/2026.
- `docs/DECISION.md`: quyết định E-Q1..E-Q6.
- Sequence: `shopping/post-cart-items.md` (nguồn gọi mới: khung thêm nhanh, số lượng 1); `catalog/get-search.md`, `get-home.md`,
  `get-product-detail` (file hiện có của trang chi tiết), `shopping/get-account-wishlist.md` (nút size đọc từ `catalog:products`).
  Không có endpoint mới → API Contract chỉ ghi chú trong DECISION.

## Test
| AC | Test (`tests/`) | Assert |
|---|---|---|
| UC-18 AC mới: khung hiện các size đang bán theo thứ tự, size hết hàng bị khóa | `test_uc18_acN_card_quick_add_lists_sizes` | HTML trang tìm kiếm (cache giả) có `data-quick-add`, đúng thứ tự, nút hết hàng `aria-disabled` |
| UC-18 AC mới: sản phẩm không có size (`OSFA`) hoặc chỉ một size có một nút "Thêm vào giỏ hàng" | `test_uc18_acN_single_variant_single_button` | một nút, không nhãn size, cho cả `OSFA` và một size khác (vd `35L`) |
| UC-18 AC mới: thẻ hết hàng không có khung | `test_uc18_acN_sold_out_card_hides_quick_add` | không có `data-quick-add` |
| UC-18 AC mới: thẻ yêu thích và thẻ liên quan cùng khung | `test_uc18_acN_quick_add_on_wishlist_and_related` | có `data-quick-add` |

`.artifact/tests/test_quick_add_luot_e.py`: payload cache có `variants` đúng thứ tự `_SIZE_ORDER`; payload cũ thiếu `variants` → coi
là miss; `quick_add_options` trả đúng theo `product_id`; quy tắc một nút khi chỉ một biến thể bán được (kể cả khi sản phẩm còn biến thể
`INACTIVE` hoặc giá 0).

Claude kiểm tay trên trình duyệt (pytest không chạy JS): hover hiện khung; bấm size → 200, số giỏ tăng, ngăn giỏ mở, đúng size; khách
vãng lai lưu localStorage; size hết → 409 hiện thông báo; màn hình 375px chạm "+" mở khung; bàn phím Tab vào thẻ thấy khung.

## File
| File | Thay đổi |
|---|---|
| `catalog/cache.py` | `CardVariant`, `Product.variants` |
| `catalog/repository.py` | đọc biến thể bán được kèm tên size theo thứ tự `_SIZE_ORDER` |
| `catalog/service.py`, `catalog/schemas.py`, `catalog/facade.py` | `QuickAddOption`, `quick_add` trên thẻ, `quick_add_options` |
| `shopping/service.py` | thẻ yêu thích nhận `quick_add` qua `catalog.facade` |
| `catalog/templates/_partials/{quick_add(mới),product_card,catalog_card}.html`, `shopping/templates/wishlist.html`, `_storefront/icons.html` | khung |
| `app/shared/web/templates/storefront.html` | nạp `quick-add.js`, `data-cart-add-url` |
| `app/static/js/quick-add.js` (mới), `app/static/css/storefront.css` | hành vi, kiểu |
| spec, sequence, `DECISION.md`, test | như trên |

## Ràng buộc cho Codex
Không commit / push; không dùng skill superpowers và gitnexus (kể cả MCP gitnexus); không reset DB, không đụng Docker, không
migration, không sửa `pyproject.toml` / `poetry.lock`, không thêm thư viện; không đổi endpoint giỏ hàng; module khác chỉ qua `facade.py`;
giữ nguyên phần không liên quan của working tree. Baseline: `tests` 82 passed / 3 skipped / 177 errors (thiếu DB test) / 0 failed,
`.artifact/tests` 89 passed.

## Câu hỏi — dev chốt 03/12/2026
| # | Câu hỏi | Quyết định |
|---|---|---|
| E-Q1 | BR đang ghi thêm nhanh từ thẻ là Out of Scope | **Đưa vào phạm vi**; sửa BR / UC-09 / UC-10, ghi dev đổi 03/12/2026 |
| E-Q2 | "Không có size" là gì | **Sản phẩm không có size và sản phẩm chỉ có 1 size** (một biến thể bán được) → một nút "Thêm vào giỏ hàng" |
| E-Q3 | Điện thoại không có hover | **Đồng ý**: nút tròn "+" ở góc dưới phải ảnh, chạm để mở khung |
| E-Q4 | Sau khi thêm | **Đồng ý**: mở ngăn giỏ hàng như trang chi tiết, kèm dòng "Đã thêm size …" (một nút: "Đã thêm vào giỏ hàng") |
| E-Q5 | Thẻ hết hàng toàn bộ size | **Đồng ý**: không hiện khung; size hết lẻ thì nút bị khóa, gạch chéo |
| E-Q6 | Dữ liệu nút size | **Đồng ý**: lấy từ cache `catalog:products` (thêm danh sách biến thể), không thêm request khi hover |

## Kết quả lượt E (Claude kiểm chứng 03/12/2026) — **Đạt**
- Code mới: `catalog/_partials/quick_add.html`, `app/static/js/quick-add.js`; sửa `catalog/{cache,repository,schemas,service,facade}.py`,
  `shopping/service.py`, `product_card.html`, `catalog_card.html`, `wishlist.html`, `storefront.html`, `_storefront/icons.html`,
  `storefront.css`, `wishlist.css` (Codex sửa thêm để giữ vùng bấm mở chi tiết trên thẻ yêu thích). Không đổi endpoint giỏ, DB, thư viện.
- Spec / tài liệu: BR-GIAIDOAN1, UC-09/10/11/12/18/38, `docs/DECISION.md`, sequence `get-home`, `get-search`, `get-product-detail`,
  `get-account-wishlist`, `post-cart-items`.
- Test: `tests` 87 passed, 3 skipped, 0 failed, 177 errors (đều thiếu `UC01_TEST_DATABASE_URL`, bằng trước); `.artifact/tests` 92 passed;
  `node --check quick-add.js` OK.
- Kiểm tay (server thật localhost:8000, Redis thật):
  - Rê chuột thẻ SP-0001 → khung "Thêm nhanh vào giỏ hàng" với S / M / L / XL; khách vãng lai bấm M → `sobie.guest-cart` có đúng biến thể
    SP-0001 size M (đối chiếu DB), số giỏ 1, ngăn giỏ mở, dòng "Đã thêm size M".
  - Tạm chỉnh tồn trong DB local (đã trả lại): SP-0103 (một biến thể `OSFA`) → một nút "Thêm vào giỏ hàng" chiếm cả hàng; tồn 2 → bấm
    2 lần thành công, lần 3 báo "Chỉ còn 2 sản phẩm" (409). SP-0002 size L hết hàng → nút bị khóa, gạch chéo.
  - 189/199 thẻ "Hết hàng" không có khung; 10 thẻ còn hàng đều có khung.
  - Màn 375px cảm ứng: nút "+" góc dưới phải ảnh, chạm mở khung, chạm M → thêm đúng. Bàn phím: Tab từ nút tim → S → M → (bỏ qua L hết
    hàng) → Xem chi tiết; Enter trên M thêm vào giỏ.
  - Khách hàng đăng nhập (tài khoản seed): bấm S → giỏ DB thêm dòng, số giỏ 3 → 4, ngăn giỏ mở có dòng "Size S"; trang yêu thích: thẻ còn
    bán có khung, thẻ "Ngừng bán" / "Hết hàng" không có; trang chi tiết SP-0001: thẻ liên quan còn hàng có khung. Dữ liệu thử đã xóa.
- Câu hỏi mở từ Codex `[GD]`: phần đọc / ghi giỏ vãng lai và cập nhật số giỏ đang lặp ở `quick-add.js` và `product-detail.js` (giữ riêng
  để không đổi hành vi trang chi tiết) — tách hàm dùng chung ở lượt riêng hay giữ nguyên. API Contract trên Drive chưa đồng bộ (đã ghi
  trong DECISION).

