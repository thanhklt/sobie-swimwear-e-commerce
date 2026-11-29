# Plan: Giao diện trang chi tiết sản phẩm theo mockup

> Dev yêu cầu 29/11/2026 (chat): lập plan, giao Codex thực thi, Claude kiểm chứng và lặp cho tới khi đạt. Dev không duyệt từng bước; mọi giả định gắn `[GD]` và báo lại sau.
> Nhánh: `feature/product_detail` (PR #25), worktree `D:/Workspace/sobie-pr25`.
> Mockup: desktop 1440px `docs/design/product-detail-desktop.webp`, điện thoại ~333px `docs/design/product-detail-mobile.webp` (Claude chép vào trước khi gọi Codex).

## Goal

Trang `GET /products/{product_id}` hiển thị theo mockup trên desktop và điện thoại, dùng theme và các mảnh dùng chung của storefront. Không đổi hành vi đã có (chọn size, giới hạn số lượng, thêm giỏ, nút tim, bảng size, khung mua hàng nổi) và giữ các test hiện có.

## Nguồn thiết kế và cách đọc

- Thiết kế là hai ảnh mockup dev gửi. Mockup chỉ vẽ trạng thái bình thường của một sản phẩm wetsuit nam có giảm giá; không vẽ: phụ kiện, sản phẩm không có ảnh, hết hàng, tạm ngừng kinh doanh, lỗi thêm giỏ, khung mua hàng nổi. Các trạng thái đó giữ như hiện tại, chỉ đổi theo bố cục mới.
- Header và footer là phần dùng chung của mọi trang storefront (`_storefront/header.html`, `footer.html`), không sửa trong plan này `[GD]`. Mockup điện thoại vẽ header khác (ô tìm kiếm thành icon); để PR khác.
- Giá trị trong mockup đi qua theme storefront, không viết literal.

## Cây vai trò (mockup) và cách project viết

```
storefront.html (header, footer dùng chung)            — giữ nguyên
main #chi-tiet
  trail                    nav aria-label="Đường dẫn"  Trang chủ › <danh mục> › <tên sản phẩm in đậm>
  product                  article
    gallery
      thumbs               desktop: cột dọc bên TRÁI ảnh chính; điện thoại: hàng ngang DƯỚI ảnh chính
      photo                figure, nền trắng bo góc; nút ‹ › hai bên (button, aria-label); bộ đếm "1 / N" góc dưới TRÁI
    details
      title                h1#title, font display, in hoa bằng CSS, nội dung giữ đúng tên sản phẩm
      subtitle             p, đặc điểm đọc từ tên (vd "Kiểu liền thân"); ẩn khi không có [GD]
      price                p#price, cỡ lớn; dòng giá gốc gạch + nhãn "-N%" chỉ khi có khuyến mãi (hiện chưa có dữ liệu → không hiện) [GD]
      divider
      size head            "Kích cỡ" + link "Bảng size chung →" (mở tab Bảng size chung và cuộn tới)
      sizes                div#sizes role=group, ô vuông viền
      quantity label       "Số lượng"
      purchase row         stepper | nút lime "Thêm vào giỏ hàng" có icon bag | nút tim vuông viền (button#wishlist-button)
      notice               p#notice role=status; chưa chọn size: "Chọn size để xem tồn kho." [GD: chữ mới]
      divider
      service row          icon truck "Giao hàng <store.shipping_fee>" · icon card "Thanh toán COD / VietQR"
  tabs                     tablist: Mô tả sản phẩm | Bảng size chung | Giao hàng & đổi trả
    panel mô tả            h2 "Mô tả sản phẩm" (in hoa bằng CSS) + mô tả; aside thẻ nền cream "Bảng size chung / Đối chiếu số đo cơ thể trước khi chọn size. / Xem hướng dẫn →"
                           bên dưới: câu chuyện, đặc điểm nổi bật, đối tượng (nội dung đang có), phụ kiện thêm phần bảo quản
    panel bảng size        nội dung #huong-dan-size đang có (bảng, cách đo, ghi chú)
    panel giao hàng        phí giao hàng, COD / VietQR, đổi trả [GD: chữ mới]
  related                  section nền cream full width: h2 "Sobie đề xuất cho bạn" + link viền "Xem thêm →" + 4 thẻ
  sticky purchase          giữ như hiện tại
```

Điện thoại (theo mockup): breadcrumb → tiêu đề, phụ đề → ảnh chính → hàng thumbnail → giá → kích cỡ → số lượng và nút thêm giỏ, nút tim → dòng giao hàng → tabs (cuộn ngang nếu thiếu chỗ) → mô tả → thẻ bảng size → đề xuất 2 cột → footer.

## Quyết định (Claude chốt theo thứ tự ưu tiên; `[GD]` chờ dev xem lại)

- **D1 Theme.** Trang dùng token `--store-*` của `storefront.css` (`--store-navy`, `--store-lime`, `--store-cream`, `--store-red`, `--store-ink`, `--store-muted`, `--store-paper`, `--store-display`, `--store-body`, `--store-gutter`). Bỏ bảng màu riêng (`--navy`, `--lime`, `--sand`, `--paper`, `--muted`, `--blue`) và phần reset `body` (font Segoe UI) ở đầu `product-detail.css`; hai trang storefront còn lại (`home.html`, `product_group.html`) chỉ dùng `storefront.css` (2 / 2). Khung trang dùng `.store-wrap` thay `.wrap`.
- **D2 `[GD]` Màu đường viền.** Theme chưa có token cho đường viền; storefront viết literal khác nhau (`#e5e4de`, `#d8d9d4`, `#b1bcc7`, mỗi giá trị 1 file). Đề xuất thêm `--store-line: #e5e4de` vào `:root` của `storefront.css` và trang dùng token này. Không sửa chỗ khác của `storefront.css`.
- **D3 Mảnh dùng chung.** Icon qua macro `icon()` (`heart`, `bag`, `truck`, `card`, `arrow`); nút lime theo `.store-button` (cùng màu, bo 5px, chữ đậm); tiêu đề khu "Sobie đề xuất cho bạn" và link theo `.home-products__heading`; lưới thẻ theo `.home-product-grid` 4 cột (điện thoại 2 cột như trang chủ).
- **D4 `[GD]` Thẻ sản phẩm đề xuất.** Mockup vẽ thẻ không có tim, không badge: giống thẻ của `product_group.html` (ảnh, tên, giá, "Xem chi tiết →") hơn `_partials/product_card.html` của trang chủ. Tách đoạn thẻ của `product_group.html` thành `catalog/_partials/catalog_card.html` và dùng ở cả hai trang (hai trang cùng viết một đoạn). Giữ chữ "Từ" trước giá như thẻ hiện có, vì giá là giá thấp nhất trong các size (mockup không có chữ này).
- **D5 `[GD]` Nguồn dữ liệu đề xuất.** UC-12 không có khối đề xuất; làm theo mockup. Lấy tối đa 4 sản phẩm Đang bán cùng danh mục, khác sản phẩm đang xem, theo `product_id`. "Xem thêm" mở trang nhóm danh mục. Không có sản phẩm nào thì ẩn cả khối.
- **D6 `[GD]` Phụ đề.** Lấy các đặc điểm đọc từ tên đồ bơi (danh sách `_APPAREL_FEATURES` đang có), nối bằng " · "; phụ kiện hoặc không có đặc điểm thì không hiện dòng này.
- **D7 `[GD]` Khuyến mãi.** Module promotion chưa có; không render dòng giá gốc và nhãn giảm giá. Để chỗ sẵn trong template chỉ khi có dữ liệu, không thêm trường giả.
- **D8 Tabs.** Mảnh mới, dev đã chỉ rõ vị trí trong mockup. Viết bằng `button role="tab"` trong `div role="tablist"`, panel `role="tabpanel"`, `aria-selected`, `aria-controls`, phím mũi tên trái/phải; mặc định mở "Mô tả sản phẩm". Không JS thì cả ba panel vẫn hiện (thêm `hidden` bằng JS khi khởi tạo). Link "Bảng size chung →" và "Xem hướng dẫn →" chọn tab Bảng size chung rồi cuộn tới.
- **D9 Nội dung đang có không bỏ.** Câu chuyện sản phẩm, đặc điểm nổi bật, đối tượng, bảng size theo dòng sản phẩm, bảo quản của phụ kiện, bộ chọn phụ kiện, khung mua hàng nổi: giữ, chỉ chuyển vào tab tương ứng hoặc giữ vị trí. Nhóm không có bảng size (kính bơi, nón chống nắng, mặt nạ, túi khô, balo) thì ẩn tab Bảng size chung, link "Bảng size chung →" và thẻ "Xem hướng dẫn".
- **D10 Nút tim** chuyển từ cạnh tiêu đề xuống hàng mua hàng, bên phải nút thêm giỏ, theo mockup. Giữ `id="wishlist-button"`, `aria-pressed`, `aria-label` và JS hiện có.

## Ràng buộc với test hiện có

Giữ nguyên những gì `tests/catalog/test_uc12_product_detail.py` và `tests/shopping/*` đọc:

- `<h1 id="title">{tên sản phẩm}</h1>` đúng chuỗi, không thêm thẻ con, in hoa bằng CSS.
- `<img id="hero" src="{ảnh 1}"`.
- `<p class="price" id="price">` rỗng khi không có giá.
- `<div ... id="sizes" ...>` không có `aria-pressed="true"` khi mới mở.
- `<button ... id="wishlist-button" ... aria-pressed="true|false">`.
- `<script type="application/json" id="product-data">` và các khóa của `page_data`.

## File → thay đổi

| File | Thay đổi |
|---|---|
| `app/modules/catalog/templates/product_detail.html` | Bố cục mới theo cây trên. |
| `app/static/css/product-detail.css` | Viết lại theo D1–D3; bỏ bảng màu và reset riêng; responsive desktop / tablet / điện thoại. |
| `app/static/js/product-detail.js` | Thumbnail bên trái / dưới, nút ‹ ›, bộ đếm, tabs (D8), link mở tab bảng size, chữ "Chọn size để xem tồn kho.". Không đổi logic mua hàng, tim, bảng size. |
| `app/static/css/storefront.css` | Chỉ thêm `--store-line` (D2). |
| `app/modules/catalog/templates/_partials/catalog_card.html` | Mới, tách từ `product_group.html` (D4). |
| `app/modules/catalog/templates/product_group.html` | Dùng partial mới, HTML ra như cũ. |
| `app/modules/catalog/schemas.py` | `ProductDetail` thêm `traits: tuple[str, ...]` và `related: tuple[CatalogProductCard, ...]`. |
| `app/modules/catalog/service.py` | `get_product_detail` điền `traits` (D6) và `related` (D5). |
| `app/modules/catalog/repository.py` | `list_related_products(db, category_key, exclude_product_key, limit=4)` dùng `_product_cards_query`, theo quy ước ORM trong `AGENTS.md`. |
| `app/modules/catalog/router.py` | Không đổi trừ khi cần URL "Xem thêm". |
| `docs/sequence/catalog/get-product-detail.md` | Thêm bước đọc sản phẩm đề xuất. |

## Kiểm chứng (Claude)

- `tests/catalog tests/shopping` 24 passed; toàn bộ `tests` 126 passed, 6 failed (`test_uc03_*`, lỗi môi trường), 1 skipped.
- `node --check app/static/js/product-detail.js`.
- Mở `http://localhost:8025/products/SP-0050` ở 1440px và 375px, so với mockup: thứ tự vùng, vị trí thumbnail, nút ‹ ›, bộ đếm góc trái, tiêu đề in hoa display, hàng mua hàng (stepper | nút lime | tim), dòng giao hàng, tabs, thẻ bảng size, khối đề xuất nền cream 4 / 2 cột.
- Kiểm thêm: một phụ kiện có bảng size (chân vịt), một phụ kiện không bảng size (kính bơi), chọn size, thêm giỏ, chuyển tab bằng chuột và phím, không tràn ngang ở 375px.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. Không dùng skill superpowers và gitnexus.
- Không commit, không push, không động DB/Docker/`infra/`/seed, không đổi dependency.
- Giữ 3 tầng và quy ước `models/` / `schemas.py` trong `AGENTS.md`.
- Không sửa header, footer dùng chung; trong `storefront.css` chỉ thêm `--store-line`.
- Không viết giá trị màu, font từ mockup thành literal; dùng token.

## Câu hỏi mở

- `[GD]` D2, D4, D5, D6, D7, chữ mới ("Chọn size để xem tồn kho.", nội dung tab Giao hàng & đổi trả), header điện thoại để PR khác.

## Kết quả

_Chưa thực thi._

---

# Vòng 2 (29/11/2026)

## Kết quả kiểm tra vòng 1 (Claude, trình duyệt 1440px và 375px, `SP-0050`, `SP-0125`)

Đạt: thứ tự vùng, thumbnail trái / dưới, nút ‹ ›, bộ đếm góc trái, tiêu đề display in hoa, hàng mua hàng (stepper | nút lime | tim), dòng giao hàng, tabs (ARIA, ẩn tab Bảng size với kính bơi), thẻ "Bảng size chung", khối đề xuất nền cream, không tràn ngang ở 375px. Test 24 passed; toàn bộ 126 passed, 6 failed (UC-03), 1 skipped.

Chưa đạt:
1. Tab "Mô tả sản phẩm" chỉ có tiêu đề rỗng (199 sản phẩm thì 197 không có `product_description`), bên dưới là khối "CÂU CHUYỆN SẢN PHẨM" to như một mục riêng, có nút thu gọn và ảnh lặp lại ảnh gallery. Mockup chỉ có tiêu đề, mô tả và thẻ "Bảng size chung".
2. Phụ kiện: khối bảo quản lặp tiêu đề ("BẢO QUẢN & TUỔI THỌ" rồi lại "Bảo quản & tuổi thọ").
3. Điện thoại: breadcrumb xuống 3 dòng vì tên sản phẩm dài; mockup một dòng.
4. Điện thoại: ô size giãn rộng khi có nhãn "Tạm hết hàng", 3 ô / hàng và XL xuống dòng; mockup 4 ô vuông một hàng.

## Yêu cầu mới của dev (29/11/2026)

- **R1 Khối đề xuất.** Ưu tiên sản phẩm cùng bộ sưu tập với sản phẩm đang xem; sản phẩm không thuộc bộ sưu tập nào thì lấy sản phẩm cùng giới tính và cùng danh mục.
- **R2 Đủ 4 sản phẩm.** Cùng bộ sưu tập chưa đủ 4 thì bù bằng sản phẩm cùng giới tính, cùng danh mục, không trùng (dev chọn).
- **R3 Nút "Xem thêm"** mở trang tìm kiếm có sẵn bộ lọc. Trang tìm kiếm (UC-11) chưa có, nên **ẩn nút cho tới khi làm UC-11** (dev chọn). Bỏ nút "Xem thêm" đang trỏ tới trang danh mục.
- **R4 Mô tả lấy từ DB.** Tab "Mô tả sản phẩm" chỉ hiện `product_description`. Bỏ câu chuyện và đặc điểm quảng bá sinh ngẫu nhiên (`product_stories.py`). Cập nhật `infra/postgres/seed.sql` để mọi sản phẩm có mô tả (dev chọn).

## Thay đổi vòng 2

| File | Thay đổi |
|---|---|
| `app/modules/catalog/repository.py` | Thay `list_related_products` bằng truy vấn theo R1, R2: (1) sản phẩm ACTIVE thuộc bất kỳ bộ sưu tập nào của sản phẩm đang xem, theo `product_id`; (2) bù bằng sản phẩm ACTIVE cùng `product_gender_key` và `product_category_key`; loại sản phẩm đang xem và sản phẩm đã chọn; tối đa 4. Chỉ lấy sản phẩm có ít nhất một biến thể ACTIVE có giá (`minimum_price` khác `NULL`), như quy tắc thẻ của UC-09, UC-10 `[GD]`. Theo quy ước ORM trong `AGENTS.md`. |
| `app/modules/catalog/service.py` | `get_product_detail` dùng truy vấn mới; bỏ `make_product_story`, `make_product_highlights`; `features` / `traits` chỉ còn đặc điểm đọc từ tên (danh sách `_APPAREL_FEATURES`, không ngẫu nhiên). |
| `app/modules/catalog/product_stories.py` | Xóa (không còn nơi dùng). |
| `app/modules/catalog/schemas.py` | Bỏ `ProductDetail.story` và mọi trường chỉ phục vụ nội dung sinh ra. |
| `app/modules/catalog/templates/product_detail.html` | Tab mô tả: `h2` "Mô tả sản phẩm" + `product_description`; không có mô tả thì hiện "Sản phẩm chưa có mô tả." `[GD: chữ mới]`; thẻ "Bảng size chung" bên phải như mockup. Bỏ khối câu chuyện, đặc điểm quảng bá, ảnh lặp. Giữ dòng "Đối tượng" nếu có chỗ hợp lý dưới mô tả, hoặc bỏ nếu phá bố cục mockup `[GD]`. Phụ kiện: khối bảo quản một tiêu đề duy nhất. Khối đề xuất: bỏ nút "Xem thêm" (R3). |
| `app/static/js/product-detail.js` | Bỏ `lead`, `material` và mọi chỗ chèn chữ vào khối câu chuyện đã bỏ; giữ nội dung bảo quản và bảng size. |
| `app/static/css/product-detail.css` | Bỏ CSS của khối câu chuyện; breadcrumb điện thoại một dòng, tên sản phẩm cắt bằng dấu "…"; ô size điện thoại 4 ô một hàng như mockup, nhãn "Tạm hết hàng" nhỏ để không giãn ô. |
| `infra/postgres/seed.sql` | Thêm mô tả cho mọi sản phẩm chưa có (R4): một khối `UPDATE catalog.product ... FROM (VALUES ...)` theo `product_id`, đặt sau lệnh `INSERT` sản phẩm. Mỗi mô tả 1–2 câu tiếng Việt, chỉ dựa vào tên, danh mục, giới tính có sẵn trong seed (kiểu dáng, độ dày, khóa kéo... nếu tên có ghi); không tự thêm thông số, chất liệu, chứng nhận không có trong tên `[GD]`. Không đổi dữ liệu khác của seed. |
| `docs/sequence/catalog/get-product-detail.md` | Bỏ đoạn về câu chuyện hư cấu và đặc điểm quảng bá; mô tả quy tắc đề xuất R1, R2. |
| `specs/use-cases/catalog/UC-12-view-product-detail.md` | Main 2 thêm: mô tả lấy từ `product_description`; khối "Sobie đề xuất cho bạn" theo R1, R2, ẩn khi không có sản phẩm; nút "Xem thêm" chờ UC-11. Thêm History v13. |

## Áp dữ liệu mô tả vào DB `[GD]`

`seed.sql` chỉ chạy khi khởi tạo DB. Để thấy mô tả trên `sobieDB` (DB dev) và `uc01test` cần chạy khối `UPDATE` vừa thêm. Claude hỏi dev trước khi chạy trên hai DB này; Codex không chạy.

## Kiểm chứng vòng 2

- Test: `tests/catalog tests/shopping` 24 passed; toàn bộ 126 passed, 6 failed (UC-03), 1 skipped.
- `grep -rn "product_stories\|make_product_story\|make_product_highlights" app` không còn kết quả.
- `seed.sql`: mọi sản phẩm có `product_description`; chạy thử khối `UPDATE` trên một DB tạm do Claude dựng (không đụng `sobieDB`).
- Trình duyệt 1440px và 375px: 4 điểm chưa đạt ở trên đã sửa; khối đề xuất đúng R1, R2, không có nút "Xem thêm"; sản phẩm thuộc bộ sưu tập (`SP-0002`) và không thuộc (`SP-0050`).

## Câu hỏi mở vòng 2

- `[GD]` Chỉ đề xuất sản phẩm có biến thể ACTIVE có giá.
- `[GD]` Nội dung mô tả trong seed do Codex viết từ tên sản phẩm; dev cần đọc lại.
- `[GD]` Chạy khối `UPDATE` mô tả trên `sobieDB` và `uc01test`.
- `[GD]` Chữ "Sản phẩm chưa có mô tả.".

## Kết quả

Claude kiểm chứng sau vòng 2 (29/11/2026), ảnh chụp ở `.playwright-mcp/ui-round2/` của thư mục làm việc chính (`desktop-SP-0050.png`, `mobile-SP-0050.png`, `desktop-SP-0125-kinh-boi.png`).

- Test toàn bộ: **126 passed, 6 failed, 1 skipped**, khớp baseline (6 ca `test_uc03_*` do `sobieDB` thiếu cột). `node --check` và `git diff --check` đạt; không còn `product_stories` trong `app/`.
- Desktop 1440px: bố cục khớp mockup (breadcrumb, thumbnail trái, nút ‹ ›, bộ đếm, tiêu đề display in hoa, giá, ô size, hàng mua hàng, dòng giao hàng, tabs, thẻ "Bảng size chung", khối đề xuất nền cream). Không có nút "Xem thêm" (R3).
- Điện thoại 375px: breadcrumb một dòng, 4 ô size một hàng, tabs, đề xuất 2 cột; không tràn ngang (`scrollWidth = 375`).
- Kính bơi (`SP-0125`): không có tab và link bảng size, khối bảo quản một tiêu đề, bộ chọn phụ kiện còn, đề xuất đủ 4 sản phẩm cùng danh mục và giới tính.
- Khối đề xuất: `SP-0050` có 2 sản phẩm (danh mục Wetsuit Nam chỉ có 3 sản phẩm); `SP-0002` thuộc bộ sưu tập nhưng không có sản phẩm cùng bộ sưu tập hay cùng danh mục nên khối ẩn, đúng R1, R2. Dữ liệu hiện chưa có bộ sưu tập nào nhiều hơn 1 sản phẩm nên nhánh "cùng bộ sưu tập" mới kiểm qua đọc code truy vấn.
- Tab mô tả hiện "Sản phẩm chưa có mô tả." vì khối `UPDATE` mô tả trong `seed.sql` chưa chạy trên `sobieDB` (chờ dev cho phép).
- Khác mockup do dữ liệu, không phải lỗi giao diện: tên sản phẩm dài nên tiêu đề 3 dòng; không có phụ đề vì tên không có đặc điểm như "liền thân"; không có giá gốc và nhãn giảm giá vì chưa có khuyến mãi; ô size rộng hơn vì đang hiện nhãn "Tạm hết hàng".

---

# Vòng 3 (29/11/2026)

## Yêu cầu của dev

- **R5 Thứ tự đề xuất 3 mức.** (1) cùng bộ sưu tập → (2) cùng giới tính và cùng danh mục → (3) cùng giới tính (danh mục khác). Mức sau chỉ dùng để bù cho đủ 4. Vẫn loại sản phẩm đang xem, không trùng, chỉ lấy sản phẩm ACTIVE có biến thể ACTIVE có giá. Trong mỗi mức sắp theo `product_id`. Ví dụ `SP-0050` (Wetsuit Nam, không thuộc bộ sưu tập): 2 sản phẩm Wetsuit Nam rồi 2 sản phẩm Nam ở danh mục khác.
- **R6 Ô size hết hàng** theo mẫu `docs/design/product-detail-size-sold-out.png`: ô vuông như ô size thường, chữ size ở giữa, một đường chéo mảnh từ góc dưới trái lên góc trên phải; **không còn chữ "Tạm hết hàng" trong ô**. Áp dụng cho cả hàng size chính và hàng size trên khung mua hàng nổi.
  - Ô vẫn bấm chọn được như hiện tại (chọn xong hiện "Tạm hết hàng" ở dòng thông báo và nút thêm giỏ, theo UC-12 5a).
  - Giữ `aria-label="Size M · Tạm hết hàng"` và `title` để người dùng trình đọc màn hình và di chuột vẫn biết.
  - Màu đường chéo và chữ dùng token `--store-*` / `--store-line` (`[GD]`: chữ `--store-muted`, đường chéo `--store-muted`), không literal. Ô đang chọn vẫn có viền đậm như ô thường.
  - Size chưa có giá (`price = null`) vẫn bị vô hiệu hóa như hiện tại, không dùng kiểu đường chéo này.

## Thay đổi vòng 3

| File | Thay đổi |
|---|---|
| `app/modules/catalog/repository.py` | `list_related_products` thêm mức (3) cùng giới tính; thứ tự `case` 0 / 1 / 2 theo R5, rồi `product_id`; `limit(4)`. Theo quy ước ORM trong `AGENTS.md`. |
| `app/modules/catalog/service.py` | Truyền tham số nếu chữ ký truy vấn đổi. |
| `app/static/js/product-detail.js` | `renderSizes`: ô hết hàng không chèn `<small>Tạm hết hàng</small>`; giữ `data-sold-out`, `aria-label`, `title`. |
| `app/static/css/product-detail.css` | Kiểu ô `[data-sold-out]` theo R6 (đường chéo bằng nền gradient hoặc `::after`), cả `.size` và `.sticky-size`; ô size điện thoại vẫn 4 ô một hàng. |
| `docs/sequence/catalog/get-product-detail.md` | Ghi quy tắc đề xuất 3 mức. |
| `specs/use-cases/catalog/UC-12-view-product-detail.md` | Sửa quy tắc khối đề xuất thành 3 mức R5; ghi kiểu ô size hết hàng (R6) ở 5a nếu cần; thêm History v14. |

## Kiểm chứng vòng 3

- Test toàn bộ: 126 passed, 6 failed (`test_uc03_*`), 1 skipped.
- `SP-0050`: khối đề xuất đủ 4 sản phẩm, 2 thẻ đầu là Wetsuit Nam.
- Ô size hết hàng ở 1440px và 375px giống mẫu: chữ giữa, đường chéo, không có chữ "Tạm hết hàng"; chọn được; khung mua hàng nổi cùng kiểu.
- Chụp ảnh giao diện gửi dev.

## Kết quả vòng 3

Claude kiểm chứng 29/11/2026, ảnh chụp ở `.playwright-mcp/ui-round3/` của thư mục làm việc chính.

- Test toàn bộ: **126 passed, 6 failed, 1 skipped**, khớp baseline (6 ca `test_uc03_*` do `sobieDB` thiếu cột).
- R5: `SP-0050` hiện đủ 4 thẻ: 2 Wetsuit Nam (Ocean Tube, Ocean Swell) rồi 2 sản phẩm Nam ở danh mục khác (Quần Boxer bơi Aqua Daniel, Aqua William).
- R6: ô size hết hàng ở 1440px và 375px có chữ size xám ở giữa và đường chéo, không còn chữ "Tạm hết hàng" trong ô; điện thoại vẫn 4 ô một hàng. Dòng thông báo và nút thêm giỏ vẫn hiện "Tạm hết hàng".
- `[GD]` Màu chữ và đường chéo dùng `--store-muted`, chờ dev xác nhận.
