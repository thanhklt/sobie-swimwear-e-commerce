# Plan — Tab Danh mục và Bộ sưu tập trong sidebar nhân viên, sản phẩm thuộc nhiều danh mục

Ngày 06/12/2026. Trạng thái: **dev đã duyệt 06/12/2026** (duyệt mọi [GD] theo đề xuất: GD-1–GD-14; GD-15, GD-16 đã chốt riêng). Chạy **sau** `stock-into-variant.md`, khi Claude đã kiểm chứng plan đó.

## Dev yêu cầu

1. Dùng sidebar của trang Tổng quan (`reporting/_sidebar.html`) cho nhân viên. Thêm tab **Danh mục** và **Bộ sưu tập** ngay dưới **Sản phẩm**.
2. Nhân viên thêm, sửa, xóa danh mục và bộ sưu tập. Xóa **cứng** theo UC-17: chỉ xóa mục có 0 sản phẩm (dev chọn, không xóa mềm).
3. Hai tab có **tìm kiếm theo tên**.
4. **Bỏ** trang quản lý Giới tính và Size. Khi tạo sản phẩm ở tab Sản phẩm, nhân viên chọn giới tính và size; hệ thống tạo biến thể theo các size đã chọn.
5. Phiếu nhập chỉ có thông tin phiếu và biến thể, không có danh mục, bộ sưu tập. Vì vậy việc **thêm sản phẩm vào danh mục, bộ sưu tập làm tại hai tab này**.
6. Mỗi sản phẩm thuộc **nhiều danh mục** và nhiều bộ sưu tập. Không bắt buộc có danh mục.
7. Quản lý danh mục, bộ sưu tập **không phụ thuộc phiếu nhập**: sản phẩm đã nhập kho vẫn thêm/gỡ được; đổi tên danh mục không còn bị chặn.

## Mockup (đã gửi dev)

Thư mục `docs/plans/screenshots/staff-taxonomy/`:

| Ảnh | Nội dung |
|---|---|
| `v2-1-danh-muc.png` | Danh sách danh mục: form thêm, tìm theo tên, bảng tên + số SP + "Sản phẩm →", Đổi tên, Xóa (chỉ bật khi 0 SP), một dòng đang sửa báo "Tên đã tồn tại" |
| `v2-2-danh-muc-chi-tiet.png` | Chi tiết danh mục "Bikini": tìm SP trong mục, cột "Các danh mục", Gỡ từng dòng và gỡ nhiều dòng |
| `v2-3-danh-muc-them-san-pham.png` | Danh mục vừa tạo "Kính bơi" + ngăn kéo "Thêm sản phẩm": chọn nhiều, mỗi dòng ghi danh mục đang thuộc, SP đã nhập kho vẫn chọn được |
| `v2-4-bo-suu-tap.png` | Danh sách bộ sưu tập: khối trang chủ 5/5, form thêm (lỗi thiếu ảnh), tìm theo tên, bảng có "Sản phẩm →" |
| `v2-5-bo-suu-tap-chi-tiet.png` | Chi tiết bộ sưu tập "So Hot" + ngăn kéo thêm sản phẩm |

Mockup dùng đúng giá trị của `identity/css/portal.css` và `reporting/_sidebar.css`. Số liệu và mã SP-0031, 0033, 0041–0045 là minh họa.

## Đã kiểm tra

1. **Sidebar nhân viên hiện có 5 kiểu**: Reporting (`reporting/_sidebar.html`, dùng qua `identity/_layouts/portal.html`), Catalog (`catalog/staff/layout.html`), Ordering (`ordering/employee_layout.html`), Inventory (`inventory/content.html`), Shipping (thanh ngang trong `shipping/handoff.html`).
2. **Trang taxonomy hiện tại** `catalog/templates/staff/taxonomy.html` + `staff_router.py` dòng 348–420: 4 loại `categories|collections|genders|sizes`, mỗi mục một form sửa tên, không có tìm kiếm, không có trang chi tiết.
3. **DB** `infra/postgres/init.sql` dòng 149–164: `catalog.category` chỉ có tên; sản phẩm tham chiếu 1 danh mục qua `catalog.product.product_category_key`. `catalog.product_collection` đã là bảng N–N.
4. **Code dùng `product_category_key`** (phải đổi sang bảng liên kết):
   - `catalog/models/product.py:37`, `catalog/repository.py` dòng 76, 97, 195–200, 252–253, 281–286, 321, 328–364 (đề xuất cùng danh mục), 581, 600–605 (lọc storefront, loại Phụ kiện), 692–695 (khóa tham chiếu khi tạo SP).
   - `catalog/service.py` dòng 384 (`cache.Taxon` category đơn), 455 (`ACCESSORY_CATEGORY_NAME`), 474–485, 560–575, 847–872 (tạo/sửa SP).
   - `catalog/cache.py:57` `category: Taxon`, `catalog/schemas.py` dòng 140–141, 222, 279.
   - `catalog/facade.py:98` + `inventory/service.py:231–237`, `inventory/router.py:231` (lọc tồn kho theo danh mục).
   - Test và fixture: `tests/conftest.py`, `tests/catalog/conftest.py`, `tests/catalog/test_uc10_uc11_product_listing.py`, `tests/catalog/test_uc11_product_list_cache.py`, `tests/inventory/test_uc34_confirm_receipt.py`, `tests/reporting/conftest.py`.
   - `infra/postgres/seed.sql`: sản phẩm gán danh mục bằng subquery theo tên.
5. **Sequence** liên quan trong `docs/sequence/catalog/`: `get-staff-taxonomy.md`, `post-staff-taxonomy-create.md`, `post-staff-taxonomy-edit.md`, `post-staff-taxonomy-delete.md`, `post-staff-collection-home-order.md`, `get-staff-product-new.md`, `post-staff-product-new.md`, `get-staff-product-edit.md`, `post-staff-product-edit.md`, `get-staff-products.md`.
6. **Thư mục làm việc đang có thay đổi chưa commit** của luồng khác ở `catalog/service.py`, `repository.py`, `staff_router.py`, `staff/taxonomy.html`, `cache.py`, `schemas.py`, `models/taxonomy.py`, `catalog-staff.css` (thứ tự bộ sưu tập trên trang chủ). Plan này **chỉ bắt đầu sau khi phần đó được commit**, để không đè lên nhau.

## Specs đã sửa (lệch so với bản cũ, chờ dev duyệt)

- `specs/use-cases/catalog/UC-17-manage-taxonomy.md` v14: viết lại thành "Quản lý danh mục và bộ sưu tập".
  - Bỏ Giới tính/Size: AC-7, 8, 11, 14, 16, 22, 26, 28 ghi "(bỏ)".
  - Bỏ khóa đổi tên theo phiếu nhập: E5 cũ, AC-25, 27.
  - Thêm luồng 2a tìm theo tên, 2c xem sản phẩm của mục, 2d thêm sản phẩm, 2e gỡ sản phẩm; E5 mới (mục/SP không còn tồn tại).
  - Sửa AC-4, 5, 9, 10, 12, 23; thêm AC-35–42. Giữ nguyên số AC cũ để test hiện có vẫn khớp. Status về `draft`.
- UC-14, UC-15, UC-09, UC-10, UC-11, UC-12, UC-39, data model (`data_model_v2.dbml`, `.md`, `entity_diagram_v2.md`), `specs/use-cases/README.md`, `BR-GIAIDOAN1.md`: sửa theo quyết định dev (xem mục "Kết quả sửa specs" bên dưới).
- Drive (source of truth thứ hai) **chưa cập nhật**: dev cần đồng bộ hoặc chỉ định người làm.

## Thiết kế

### 1. Dữ liệu (`init.sql`, `seed.sql`, không migration)

- Thêm bảng `catalog.product_category`:
  - `product_category_product_key uuid NOT NULL` → `catalog.product` `ON DELETE CASCADE`.
  - `product_category_category_key uuid NOT NULL` → `catalog.category` `ON DELETE RESTRICT`.
  - PK `(product_category_product_key, product_category_category_key)`, index phụ trên `product_category_category_key`.
- Bỏ cột `catalog.product.product_category_key`.
- `seed.sql`: chuyển gán danh mục sang `INSERT INTO catalog.product_category`. Giữ nguyên từng sản phẩm đúng 1 danh mục như hiện có, để dữ liệu demo không đổi. Bảng `gender`, `size` giữ nguyên làm danh sách cố định.
- ORM: lớp `ProductCategory` trong `catalog/models/` theo mẫu `ProductCollection`; bỏ field `product_category_key`.

### 2. Sidebar chung

- `reporting/_sidebar.html`: trong nhóm "Bán hàng", ngay dưới "Sản phẩm" thêm 2 mục con:
  - "Danh mục" → `staff_taxonomy(kind='categories')`, `active_nav='categories'`.
  - "Bộ sưu tập" → `staff_taxonomy(kind='collections')`, `active_nav='collections'`.
  - Mục con thụt vào bằng class mới `.portal-sub` trong `reporting/_sidebar.css` (thụt 22px, chữ 12.5px, biểu tượng ▸), như mockup.
- Trang catalog staff (Sản phẩm, sửa SP, Danh mục, Bộ sưu tập) chuyển sang `identity/_layouts/portal.html` để có sidebar này. [GD-6] Bỏ `catalog/staff/layout.html` sau khi không còn template nào dùng.
- **Gộp toàn bộ sidebar nhân viên thành một** (dev nhắc 06/12/2026, đổi GD-7): mọi trang của vai trò Nhân viên dùng `identity/_layouts/portal.html` (có `reporting/_sidebar.html`), đặt `active_nav` đúng mục:
  | Kiểu cũ | Trang | `active_nav` | Việc làm |
  |---|---|---|---|
  | `catalog/staff/layout.html` | Sản phẩm, sửa SP, Danh mục, Bộ sưu tập | `products`, `categories`, `collections` | Chuyển sang `portal.html`, xóa layout cũ khi không còn template dùng |
  | `ordering/employee_layout.html` | Đơn hàng, chi tiết đơn, Hóa đơn, chi tiết hóa đơn | `orders`, `invoices` | Chuyển sang `portal.html`, xóa layout cũ |
  | `inventory/page.html` + `inventory/content.html` | Tồn kho, Nhà cung cấp, Phiếu nhập (mọi màn) | `stock`, `suppliers`, `receipts` | Bỏ sidebar tự vẽ và menu mobile riêng; nội dung đặt trong `portal.html`; giữ CSS nội dung của inventory |
  | `shipping/handoff.html` (trang HTML đứng riêng, thanh ngang) | Bàn giao vận chuyển | `shipping` | Kế thừa `portal.html`, bỏ header/thanh điều hướng ngang; giữ phần nội dung, hộp thoại và `shipping.css` cho nội dung |
- Thanh trên cùng (`PORTAL NHÂN VIÊN`, Đổi mật khẩu, Đăng xuất) và breadcrumb của từng trang: dùng thanh của `portal.html`; breadcrumb riêng của trang (nếu có) đặt trong vùng nội dung. [GD-17]
- Trang Admin (`identity/_layouts/admin.html`) là vai trò khác, giữ nguyên.
- Sửa kèm lỗi đã thấy: hộp thoại bàn giao `#handoff-modal` hiện sẵn khi mở trang vì CSS `.modal-backdrop { display: grid }` đè thuộc tính `hidden`; thêm `.modal-backdrop[hidden] { display: none }`. [GD-18]

### 3. Tab Danh mục, Bộ sưu tập (UC-17)

- `schemas.TaxonomyKind` chỉ còn `categories | collections`. `genders`, `sizes` trả 404 (đăng ký trang lỗi bằng `register_validation_page`).
- **Danh sách** `GET /api/v1/catalog/staff/taxonomy/{kind}?q=`:
  - Form thêm; ô tìm `q` (chuẩn hóa như tên, `ILIKE` trên tên); bảng tên, số sản phẩm (đếm qua bảng liên kết), "Sản phẩm →", Đổi tên, Xóa (disabled + `title` khi > 0 SP).
  - Đổi tên làm tại dòng (form inline giữ cách hiện tại nhưng chỉ hiện khi bấm "Đổi tên"). [GD-8]
  - Bộ sưu tập giữ khối trang chủ hiện có; `q` không lọc khối này.
- **Tạo** xong redirect 303 tới trang chi tiết mục vừa tạo (GD-1 trong UC-17).
- **Chi tiết** `GET /api/v1/catalog/staff/taxonomy/{kind}/{key}?q=&page=`:
  - Header mục (bộ sưu tập kèm banner, mô tả, vị trí trang chủ), nút Đổi tên/Sửa thông tin, "+ Thêm sản phẩm".
  - Bảng sản phẩm trong mục: ảnh, tên, mã, các danh mục, trạng thái, Gỡ; checkbox để gỡ nhiều. Phân trang 20 dòng theo mẫu `pagination` của portal.
- **Ngăn chọn sản phẩm** `GET /api/v1/catalog/staff/taxonomy/{kind}/{key}/candidates?q=&category_key=`:
  - Trả fragment HTML, nạp bằng htmx vào `<dialog>` dạng ngăn kéo bên phải. [GD-9]
  - Liệt kê SP chưa thuộc mục, có cột "Đang thuộc: …" hoặc "Chưa thuộc danh mục nào". Tối đa 50 dòng mỗi lần, tìm để thu hẹp. [GD-10]
- **Thêm** `POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/products` (form `product_key` lặp lại):
  - Một transaction: khóa mục `FOR KEY SHARE`, kiểm tra mọi SP tồn tại, `INSERT … ON CONFLICT DO NOTHING`, commit, rồi `DEL catalog:taxa catalog:products`. Redirect về chi tiết + thông báo.
- **Gỡ** `POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/products/remove` (form `product_key` lặp lại, `confirm=yes`): xóa liên kết, commit, `DEL` cache.
- **Đổi tên** danh mục: bỏ khóa sản phẩm và lời gọi `inventory` (E5 cũ). Bộ sưu tập giữ luồng banner hiện có.
- **Xóa**: giữ nguyên (khóa mục `FOR UPDATE`, FK RESTRICT); đếm SP qua bảng liên kết cho thông báo E2.

### 4. Form sản phẩm (UC-14, UC-15)

- Bỏ ô Danh mục và Bộ sưu tập khỏi form tạo/sửa sản phẩm.
- Form tạo: Giới tính (select 1, bắt buộc) và Size (checkbox nhiều, ≥ 1, từ bảng `size`). Khi lưu, cùng transaction tạo sản phẩm và 1 `catalog.variant` cho mỗi size (SKU `<mã SP>-<SIZE>`, giá NULL).
- Không khóa dòng giới tính/size khi tạo/sửa sản phẩm và tạo biến thể (dev chốt GD-16); khóa ngoại bảo đảm giá trị tồn tại.
- Trang sửa sản phẩm: hiển thị các danh mục và bộ sưu tập của SP ở dạng chỉ đọc, có link tới trang chi tiết mục. [GD-11]
- E10 (SP đã nhập kho chỉ sửa mô tả) không còn nhắc danh mục/bộ sưu tập.
- Bộ lọc "Danh mục" ở danh sách sản phẩm portal giữ nguyên, lọc theo bảng liên kết.

### 5. Storefront và tồn kho (danh mục N–N)

- Lọc `category`/`category_keys`: `EXISTS (product_category … IN (…))`.
- `exclude_accessories`: loại SP thuộc danh mục "Phụ kiện" (`NOT EXISTS`). SP vừa thuộc Phụ kiện vừa thuộc danh mục khác cũng bị loại. [GD-12]
- Trang chi tiết SP (UC-12): breadcrumb và nhánh "phụ kiện" dùng danh mục đầu tiên theo tên. [GD-13] Đề xuất "cùng danh mục" = có chung ít nhất 1 danh mục.
- Cache `catalog:products`: `category: Taxon` → `categories: list[Taxon]`.
- Tồn kho (UC-39): bộ lọc danh mục dùng bảng liên kết qua `catalog.facade`; chưa thêm cột Danh mục (GD-15).

### 6. Sequence diagram (`docs/sequence/catalog/`)

- Cập nhật: `get-staff-taxonomy.md` (chỉ 2 loại, `q`, đếm SP), `post-staff-taxonomy-create.md` (redirect chi tiết), `post-staff-taxonomy-edit.md` (bỏ khóa SP và inventory), `post-staff-taxonomy-delete.md`, `get-staff-product-new.md`, `post-staff-product-new.md` (giới tính + size → biến thể), `get-staff-product-edit.md`, `post-staff-product-edit.md`, `get-staff-products.md`; sequence storefront có lọc danh mục.
- Thêm mới: `get-staff-taxonomy-detail.md`, `get-staff-taxonomy-candidates.md`, `post-staff-taxonomy-products-add.md`, `post-staff-taxonomy-products-remove.md`.

### 7. Test (chỉ theo AC)

- UC-17: sửa test hiện có theo AC-4, 5, 9, 10, 12, 23; thêm test AC-35–42; xóa test của AC đã bỏ (7, 8, 11, 14, 16, 22, 25–28).
- UC-14/UC-15: test AC mới về tạo SP kèm size → biến thể, form không còn danh mục.
- UC-10/11/39: test lọc danh mục với SP thuộc nhiều danh mục và SP không có danh mục.
- Fixture dùng `product_category_key` chuyển sang bảng liên kết.

## Các bước thực hiện (Codex)

Prompt giao Codex phải ghi rõ: **không dùng skill superpowers và gitnexus; không git commit/push**.

1. Chờ luồng "thứ tự bộ sưu tập trang chủ" commit xong. Đọc lại specs UC-14, UC-15, UC-17 đã được dev duyệt.
2. Dữ liệu: `init.sql`, `seed.sql`, ORM `ProductCategory`; tạo lại DB dev.
3. Repository/service catalog: đổi mọi truy vấn danh mục sang bảng liên kết (mục 5), cache `categories`, facade cho inventory.
4. UC-17: schema `TaxonomyKind`, route danh sách có `q`, chi tiết, candidates, thêm, gỡ; bỏ kiểm tra inventory khi đổi tên.
5. Template: gộp sidebar cho mọi trang nhân viên theo bảng ở mục 2 (catalog, ordering, inventory, shipping), cập nhật sequence nếu đổi template trả về; sửa `reporting/_sidebar.html` + CSS; viết `taxonomy.html` (danh sách), `taxonomy_detail.html`, fragment candidates + `<dialog>`.
6. UC-14/15: form tạo SP với giới tính + size, tạo biến thể trong cùng transaction; bỏ ô danh mục/bộ sưu tập.
7. Sequence diagram theo mục 6.
8. Test theo mục 7; chạy toàn bộ `pytest`.
9. Claude kiểm chứng giao diện bằng trình duyệt với tài khoản seed nhân viên, so với mockup; báo dev quyết định commit.

## Câu hỏi mở (chờ dev)

- **[GD-1]–[GD-5]**: xem mục "Giả định [GD]" trong UC-17 v14 (chuyển tới trang chi tiết sau khi tạo; cách tìm theo tên; ô tìm không lọc khối trang chủ; thêm/gỡ nhiều là một transaction; ngăn chọn liệt kê cả SP Ngừng bán).
- **[GD-6]** Trang Sản phẩm và sửa sản phẩm cũng chuyển sang sidebar chung, bỏ layout catalog cũ?
- ~~[GD-7]~~ **Dev chốt 06/12/2026: gộp toàn bộ** — mọi trang nhân viên (catalog, Đơn hàng, Hóa đơn, Kho, Bàn giao) dùng một sidebar chung, xem mục 2.
- **[GD-17]** Dùng thanh trên cùng của `portal.html` cho mọi trang; breadcrumb riêng đưa vào vùng nội dung.
- **[GD-18]** Sửa luôn lỗi hộp thoại bàn giao hiện sẵn khi mở trang (CSS đè `hidden`).
- **[GD-8]** Đổi tên ngay tại dòng của bảng, không mở trang riêng.
- **[GD-9]** Ngăn kéo chọn sản phẩm làm bằng `<dialog>` + htmx (không thêm thư viện JS).
- **[GD-10]** Ngăn chọn hiện tối đa 50 sản phẩm mỗi lần, tìm để thu hẹp; không phân trang trong ngăn.
- **[GD-11]** Trang sửa sản phẩm hiển thị danh mục/bộ sưu tập dạng chỉ đọc kèm link.
- **[GD-12]** Ô "Đồ bơi" trang chủ (`exclude_accessories`) loại mọi SP có thuộc danh mục "Phụ kiện", kể cả khi SP thuộc thêm danh mục khác.
- **[GD-13]** Breadcrumb trang chi tiết SP dùng danh mục đầu tiên theo tên khi SP thuộc nhiều danh mục; SP không có danh mục thì breadcrumb chỉ có "Trang chủ / Tên SP".
- **[GD-14]** Giới tính và Size là danh sách cố định theo seed; thêm giá trị mới chỉ qua seed.
- Drive: ai cập nhật bản UC trên Drive cho khớp specs mới?

## Kết quả sửa specs

- **UC-14** v17: điều kiện trước không còn bắt buộc danh mục; form tạo bỏ Danh mục/Bộ sưu tập, giới tính bắt buộc, size chọn ≥ 1; Main 5 tạo biến thể + `inventory.stock` cho từng size trong cùng transaction; E10 bỏ danh mục/bộ sưu tập; E1 bỏ "Vui lòng chọn danh mục", thêm "Vui lòng chọn ít nhất một size"; sửa AC-1, 2, 5, 7, 16, 21, 25, 27, 28; AC-31 bỏ; thêm AC-32 (tạo SP + biến thể nguyên tử).
- **UC-15** v18: size lấy từ danh sách cố định; biến thể ban đầu tạo ở UC-14; thông báo E4/AC-17 đổi thành "Vui lòng kiểm tra lại danh sách size".
- **UC-10** v17 (thêm AC-36), **UC-11** v14, **UC-12** v18: lọc danh mục = thuộc ít nhất một danh mục đã chọn; SP 0 danh mục không có ở trang danh mục nào; "cùng danh mục" = có chung ít nhất một danh mục.
- **UC-39** v5: lọc tồn kho theo bảng liên kết. Không thêm cột Danh mục vì quyết định 22/11/2026 (dòng 166) chỉ hiện tên SP, size, số lượng.
- **Data model** (`data_model_v2.dbml` v2.21, `data_model_v2.md`, `entity_diagram_v2.md` v2.5): bỏ `product_category_key`, thêm `catalog.product_category`; giới tính/size là danh sách cố định.
- **README** và **BR-GIAIDOAN1** v49: các dòng "1 danh mục", "trường bắt buộc", "khóa sau nhập kho", "thứ tự khóa" cập nhật theo quyết định mới.

Điểm còn mở từ lần rà specs:
- ~~[GD-15]~~ **Dev chốt 06/12/2026:** không thêm cột Danh mục ở trang Tồn kho. Đồng thời dev quyết định bỏ bảng `inventory.stock`, đưa tồn kho và giá vốn về `catalog.variant` — làm theo plan riêng `docs/plans/stock-into-variant.md`, **trước** plan này. Biến thể tạo cùng sản phẩm (mục 4) chỉ cần INSERT `catalog.variant`, tồn và giá vốn mặc định 0.
- ~~[GD-16]~~ **Dev chốt 06/12/2026: bỏ khóa** `FOR KEY SHARE` trên Giới tính/Size khi tạo/sửa sản phẩm và tạo biến thể. Đã sửa UC-14 v18, UC-15 v19, BR-GIAIDOAN1 v50, README. Code: bỏ `lock_references` cho giới tính/size (`catalog/repository.py` dòng 692–695, `service.py` dòng 847); chỉ dựa vào khóa ngoại.
- Sơ đồ activity tạo sản phẩm: `docs/plans/screenshots/staff-taxonomy/activity-tao-san-pham.svg`.

## Kết quả (Codex thực thi 06/12/2026, Claude kiểm chứng)

**Đã làm:** bảng `catalog.product_category` (sản phẩm thuộc 0..N danh mục), bỏ `product_category_key`; tab Danh mục / Bộ sưu tập có tìm theo tên, trang chi tiết, ngăn kéo chọn sản phẩm (`<dialog>` + htmx), thêm/gỡ (gỡ nhiều có xác nhận); `genders`, `sizes` trả 404; form tạo sản phẩm chọn giới tính + size, sinh biến thể cùng transaction, bỏ ô danh mục/bộ sưu tập, bỏ khóa giới tính/size; storefront lọc/đề xuất/breadcrumb theo bảng liên kết; **mọi trang nhân viên dùng chung sidebar** (xóa `catalog/staff/layout.html`, `ordering/employee_layout.html`; bỏ sidebar riêng của kho và thanh ngang của bàn giao); sửa hộp thoại bàn giao hiện sẵn; 4 sequence mới + cập nhật sequence liên quan; test `tests/catalog/test_uc17_taxonomy.py`, `tests/catalog/test_uc14_create_product.py`.

**Claude kiểm chứng:**

| Kiểm tra | Kết quả |
|---|---|
| `import app.main` | OK |
| `pytest tests` | `152 passed, 31 skipped, 232 errors` — 0 failed; errors đều do thiếu DB `uc01test` (tăng 16 ca DB mới) |
| `grep product_category_key`, `grep` 2 layout cũ, raw SQL mới, import chéo mới | 0 |
| Nạp `init.sql` + `seed.sql` + `inventory-support.sql` vào DB tạm `taxonomy_check_tmp`, chạy app ở cổng 8010 | OK; 200 dòng `product_category` |
| 11 trang nhân viên (Tổng quan, Sản phẩm, Danh mục, Bộ sưu tập, Đơn hàng, Hóa đơn, Tồn kho, Nhà cung cấp, Phiếu nhập, Bàn giao, Khuyến mãi) | Đều 200, đúng 1 sidebar chung, tô đúng mục; không còn sidebar cũ; hộp thoại bàn giao ẩn khi mở trang |
| Tạo danh mục "  Kính   bơi  " | Lưu "Kính bơi", chuyển tới trang chi tiết |
| Ngăn kéo: tìm "balo" → thêm 2 sản phẩm | 2 sản phẩm thuộc cả "Kính bơi, Phụ kiện" |
| Gỡ 1 sản phẩm | Còn 1 sản phẩm; sản phẩm bị gỡ vẫn thuộc Phụ kiện |
| Tạo sản phẩm, giới tính Nam, size S/M/L | SP-0202 có 3 biến thể, chưa có giá, tồn 0 |
| Storefront: trang chủ, lọc Bikini, `exclude_accessories`, chi tiết sản phẩm, trang thông tin | 200; breadcrumb lấy danh mục |
| Log server | Không lỗi |

**Claude sửa thêm:** trang sửa sản phẩm dùng chung tham số `created` cho "vừa tạo sản phẩm" và "số biến thể vừa tạo", nên tạo sản phẩm có 2 size lại báo "Đã tạo thành công 1 biến thể mới". Đổi redirect tạo sản phẩm sang `?product_created=1` (`staff_router.py`, `staff/edit.html`, sequence `post-staff-product-new.md`).

**Lệch plan / ghi chú:**
- Lưu thứ tự bộ sưu tập trang chủ giờ xóa cả `catalog:taxa` và `catalog:products` (spec 2b chỉ ghi `catalog:taxa`); thừa một lần xóa cache, không sai dữ liệu.
- Codex báo lỗi UC-09, UC-13, tạo nhà cung cấp/phiếu nhập khi chạy trên DB tạm của nó: do DB đó thiếu `inventory-support.sql` (2 sequence). Trên DB tạm đủ 3 script, các trang này đều 200.

**Chưa kiểm chứng / còn lại:**
- Test cần DB (`uc01test` chưa có).
- DB dev `sobieDB` vẫn schema cũ (còn `inventory.stock`, chưa có `variant_quantity`, `product_category`): phải nạp lại từ `infra/` trước khi chạy app ở cổng 8000.
- Specs trên Drive chưa đồng bộ.
