# Storefront: tổng thanh toán trong giỏ, nút tim đè mega menu, bỏ lọc Size

Dev yêu cầu và đã chốt trong chat 06/12/2026:

1. Giỏ hàng (drawer) bổ sung thông tin giảm giá → dev chốt: **chỉ thêm dòng "Tổng thanh toán"**.
2. Nút tim trên thẻ sản phẩm đè lên mega menu khi hover menu.
3. Size → dev chốt: **bỏ hẳn nhóm Size khỏi khung lọc "Tìm kiếm nâng cao"** (thay cho phương án nút chọn nhiều size S/M/L/XL/2XL ban đầu). Không đổi dữ liệu size trong DB/seed.

## Context đã đọc

- `app/shared/web/templates/storefront.html` (khung drawer giỏ hàng), `app/static/js/cart-drawer.js`, `app/static/css/storefront.css`.
- `app/modules/ordering/router.py` (`POST /api/v1/ordering/discount-preview` trả `subtotal`, `original_subtotal`, `product_discount`, `discount_amount`, `discount_label`, `shipping_fee`, `total_price`), `app/modules/ordering/service.py` (`total_price = subtotal - discount_amount + shipping_fee`), `app/modules/ordering/templates/checkout.html` (khối `co-totals`).
- `app/modules/catalog/templates/_partials/catalog_card.html`, `product_card.html` (nút `.home-card__heart`), `app/shared/web/templates/_storefront/header.html` (mega menu).
- `app/modules/catalog/templates/_partials/filter-sidebar.html`, `app/modules/catalog/service.py` (`search_products`, `_filter_products`), `app/modules/catalog/schemas.py` (`SearchQuery.size`), `app/modules/catalog/repository.py` (lọc `size_key`).
- `specs/use-cases/catalog/UC-10-browse-category.md`, `UC-11-search-products.md` (đang có thay đổi chưa commit của dev).

## Hiện trạng và việc cần làm

| # | Hiện trạng | Nguyên nhân | Việc cần làm |
|---|---|---|---|
| 1a | Drawer chỉ có Tạm tính / Giảm theo sản phẩm / Giảm giá, không có tổng cuối | Thiếu dòng | Thêm dòng "Tổng thanh toán" ngay trên nút Thanh toán |
| 1b | Dòng "Giảm giá 0₫" vẫn hiện dù JS đặt `hidden` (thấy trong ảnh chụp) | `.cart-drawer__subtotal { display: flex }` ghi đè thuộc tính `hidden` | Thêm `.cart-drawer__subtotal[hidden] { display: none; }` |
| 1c | Khi chưa nhập mã, drawer không gọi `discount-preview` (nhánh `silentEmpty` trả sớm) nên ưu đãi đơn hàng tự áp không được tính | `applyVoucher` return sớm khi mã rỗng | Luôn gọi `discount-preview` sau khi tải giỏ (kể cả mã rỗng), giữ im lặng thông báo khi mã rỗng, để Tổng thanh toán khớp trang thanh toán `[GD]` |
| 2 | Nút tim (`z-index: 3`) nổi lên trên mega menu | `.store-header` tạo stacking context `z-index: 2`, mega menu nằm trong đó nên thua nút tim ở ngữ cảnh gốc | Nâng `.store-header` lên `z-index: 30` (vẫn dưới drawer 40/41 và backdrop) |
| 3 | Khung lọc có nhóm "Size" dạng radio liệt kê mọi size (2XL, 35L, 36, … 55-60CM) | Theo spec cũ | Xóa nhóm Size khỏi `filter-sidebar.html`; vòng lặp Giới tính giữ nguyên dạng radio |

## Quyết định (đã chốt / giả định)

- D1 (dev chốt): Drawer chỉ thêm dòng "Tổng thanh toán", không thêm dòng Phí vận chuyển, không thêm nhãn -X% theo sản phẩm.
- D2 (dev chốt 06/12/2026: giữ, không cộng phí ship): Giá trị "Tổng thanh toán" trong drawer = `subtotal − discount_amount` (đã trừ giảm theo sản phẩm và giảm giá đơn hàng/voucher, **chưa gồm phí vận chuyển**), kèm dòng chú thích nhỏ "Phí vận chuyển tính ở bước thanh toán". Lý do: drawer không có dòng Phí vận chuyển, nếu cộng ship vào tổng thì các dòng không cộng khớp. Trang thanh toán vẫn giữ "Tổng thanh toán" gồm phí ship như hiện tại.
- D3 `[GD]`: Khi `discount-preview` lỗi mạng, Tổng thanh toán hiển thị `subtotal − 0` từ dữ liệu giỏ (tức `data.subtotal`), không chặn nút Thanh toán.
- D4 (dev chốt): Bỏ nhóm Size khỏi giao diện lọc. Dữ liệu `catalog.size`, seed, biến thể phụ kiện giữ nguyên.
- D5 `[GD]`: Backend vẫn nhận tham số `size` trên URL (`SearchQuery.size`, `_filter_products`, repository) để không phá link cũ và AC-9 của UC-10; chỉ bỏ phần giao diện. Nếu muốn gỡ cả backend thì làm plan riêng.
- D6 `[GD]`: URL đang có `size=M` vẫn lọc nhưng không còn ô hiển thị trên khung lọc; nút "Áp dụng bộ lọc" sẽ submit form không còn `size` nên tiêu chí size tự rơi. Chấp nhận hành vi này.

## File → thay đổi

| File | Thay đổi |
|---|---|
| `app/shared/web/templates/storefront.html` | Trong `#cart-drawer-foot`, sau dòng `#cart-drawer-discount-row`: thêm `<div class="cart-drawer__subtotal cart-drawer__total"><span>Tổng thanh toán</span><strong id="cart-drawer-total">0₫</strong></div>` và `<p class="cart-drawer__note">Phí vận chuyển tính ở bước thanh toán.</p>`. Đổi `?v=20261205` của `storefront.css` thành `?v=20261206`. |
| `app/static/js/cart-drawer.js` | Lấy `#cart-drawer-total`; hàm `renderTotal(subtotal, discount)` ghi `formatPrice(max(0, subtotal - discount))`. `renderSubtotal(data)` gọi `renderTotal(data.subtotal ?? 0, 0)`. Sau khi `applyVoucher` nhận dữ liệu: `renderTotal(data.subtotal, amount)`. Bỏ nhánh trả sớm khi mã rỗng + `silentEmpty`: vẫn gọi API với mã rỗng, nhưng giữ thông báo ẩn khi mã rỗng và không có `discount_notice`/`discount_label` có giảm (ưu đãi đơn hàng tự áp có `discount_amount > 0` thì hiện `discount_label` như checkout). Không đổi luồng khác. |
| `app/static/css/storefront.css` | `.store-header { z-index: 30; }` (thay 2). Thêm `.cart-drawer__subtotal[hidden] { display: none; }`, `.cart-drawer__total { font-size: 1.05rem; padding-top: .5rem; border-top: 1px solid #eeeee9; }` (theo biến/màu sẵn có trong file), `.cart-drawer__note { margin: 0; color: var(--store-muted); font-size: .8rem; }`. |
| `app/modules/catalog/templates/_partials/filter-sidebar.html` | Vòng lặp `[('gender', 'genders', 'Giới tính'), ('size', 'sizes', 'Size')]` chỉ còn Giới tính. |
| `specs/use-cases/catalog/UC-10-browse-category.md` | Bước 6 Main Flow, luồng 6a: bỏ "Size" khỏi danh sách tiêu chí hiển thị trên khung lọc; thêm ghi chú quyết định "06/12/2026: bỏ nhóm Size khỏi khung lọc Tìm kiếm nâng cao; tham số `size` trên URL vẫn được hỗ trợ (luồng 6b)". Chỉ sửa đúng dòng liên quan, giữ nguyên thay đổi chưa commit của dev. |
| `specs/use-cases/catalog/UC-11-search-products.md` | Tương tự: mục mô tả khung lọc bỏ Size, thêm dòng quyết định 06/12/2026. |

Không có endpoint mới hay đổi logic endpoint → không cần sửa `docs/sequence/`. Không đổi router/service/repository/schemas.

## Test

- Không có AC mới; không sinh test AC. Kiểm thử hiển thị bằng trình duyệt (Claude làm sau khi Codex xong): drawer có dòng Tổng thanh toán đúng số, ẩn dòng giảm giá 0₫; hover mega menu Phụ kiện trên trang danh mục không còn nút tim nổi; khung lọc không còn nhóm Size.
- Nếu test hiện có assert nhóm Size trong khung lọc thì báo lại, không tự sửa test.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. Không dùng skill superpowers và gitnexus.
- Không commit, không push, không động DB/Docker/`infra/`/seed, không đổi dependency/`poetry.lock`.
- Chỉ sửa 6 file trong bảng. Working tree đang có nhiều thay đổi chưa commit của dev (kể cả hai file spec): không revert, không format lại phần khác.
- Không sửa mục "Kết quả" của plan.

## Lệnh kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: không có lỗi mới so với baseline; kiểm tra trình duyệt đạt 3 điểm ở mục Test.

## Ngoài phạm vi

- Nhãn -X% từng sản phẩm, dòng phí vận chuyển trong drawer.
- Gỡ tham số `size` ở backend; dọn size phụ kiện trong seed.
- Đổi nhóm Giới tính sang nút chọn nhiều.

## Message commit đề xuất

`fix(storefront): thêm tổng thanh toán trong giỏ, sửa nút tim đè mega menu, bỏ lọc size`

## Câu hỏi mở

- `[GD]` D3: Lỗi gọi `discount-preview` thì tổng lấy `subtotal` của giỏ.
- `[GD]` D5/D6: Giữ tham số `size` ở backend.
- `[GD]` 1c: Drawer luôn gọi `discount-preview` kể cả khi chưa nhập mã.

## Kết quả

Codex thực thi 06/12/2026, Claude kiểm chứng.

- File đã sửa (đúng 6 file trong plan): `app/shared/web/templates/storefront.html`, `app/static/js/cart-drawer.js`, `app/static/css/storefront.css`, `app/modules/catalog/templates/_partials/filter-sidebar.html`, `specs/use-cases/catalog/UC-10-browse-category.md`, `specs/use-cases/catalog/UC-11-search-products.md`.
- `poetry run pytest -q -p no:cacheprovider tests`: 151 passed, 31 skipped, 216 errors, giống baseline trước khi sửa (216 errors là lỗi setup do thiếu `UC01_TEST_DATABASE_URL`). Một lần chạy song song lúc dev server khởi động có 1 failed; chạy lại hai lần không còn.
- Trình duyệt (localhost, giỏ khách, SP-0024 size L): drawer hiện Tạm tính 470.000₫, Giảm theo sản phẩm −94.000₫, không còn dòng "Giảm giá 0₫", Tổng thanh toán 376.000₫ kèm chú thích phí vận chuyển. Mega menu Phụ kiện trên trang Tìm kiếm nâng cao che 4 nút tim (`elementFromPoint` tại tâm nút tim trả về mega menu). Khung lọc còn Giá, Danh mục, Bộ sưu tập, Nhóm phụ kiện, Giới tính; không còn input `size`.
- Chưa kiểm trên trình duyệt: trường hợp khách đăng nhập và ưu đãi đơn hàng tự áp (`discount_amount > 0` khi chưa nhập mã).
- Câu hỏi mở còn lại: D3, D5/D6, 1c (D2 đã chốt: tổng trong giỏ không gồm phí ship).
