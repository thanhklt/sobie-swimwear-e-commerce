# Tổ chức lại danh mục theo loại sản phẩm; danh mục quyết định size

Trạng thái: **dev đã duyệt 10/12/2026 ("Duyệt, gọi Codex") — D1–D9 duyệt theo đề xuất.**

## Goal

1. Mỗi sản phẩm thuộc **đúng 1** danh mục. Danh mục là loại sản phẩm (Set bikini, Áo bơi, Kính bơi…), không còn gộp giới tính hay dòng Swim/Water sport.
2. Mỗi danh mục có một **loại size**. Form tạo sản phẩm chọn danh mục trước, hệ thống chỉ hiện size của loại đó.
3. Bỏ khái niệm "Phụ kiện" trên storefront: menu "Phụ kiện" đổi thành menu "Danh mục".

## Context đã đọc

- `infra/postgres/init.sql` (`catalog.category`, `catalog.product_category`, `catalog.size`, `catalog.variant`), `infra/postgres/seed.sql`.
- `app/modules/catalog/{models,schemas,repository,service,router,staff_router,facade}.py`, `accessory_groups.py`, `home_sample.py`, `_hard_code_value.py`,
  `app/main.py`, `app/shared/web/templates/_storefront/header.html`, template staff và storefront của catalog.
- Specs UC-09 → UC-17; quyết định 06/12/2026 (SP thuộc 0..N danh mục, gắn từ tab Danh mục) — **bị thay thế** bởi plan này.

## Hiện trạng

- 12 danh mục gộp giới tính × dòng sản phẩm (Swim/Water sport/Wetsuit Nữ/Nam/Kids) + "Phụ kiện" (97 SP) + 3 danh mục seed cũ.
- `catalog.product_category` là bảng nối N–N; form tạo SP không chọn danh mục; form size hiện **toàn bộ** `catalog.size`.
- Storefront xác định phụ kiện bằng tên danh mục "Phụ kiện" (`ACCESSORY_CATEGORY_NAME`) và chia nhóm theo mẫu tên sản phẩm (`accessory_groups.py`):
  menu header, bộ lọc nhóm phụ kiện (`group`), tham số `exclude_accessories`, ô trang chủ, `isAccessory` / hướng dẫn size ở trang chi tiết.
- `_SIZE_ORDER` trong `repository.py` thiếu `4XL` và cỡ số giày.

## Quyết định đã chốt (dev, 10/12/2026)

- C1. Mỗi sản phẩm thuộc **đúng 1** danh mục, bắt buộc chọn khi tạo sản phẩm.
- C2. Không có danh mục cha. Danh sách danh mục phẳng.
- C3. `catalog.category` có cột loại size. Danh sách size mỗi loại **bất biến, hardcode trong code**:
  - `APPAREL`: `XS, S, M, L, XL, 2XL, 3XL, 4XL` (chung người lớn, trẻ em, chân vịt; không đổi theo giới tính)
  - `SHOES`: `36, 37, 38, 39, 40, 41, 42, 43, 44`
  - `FREE`: `Free size`
- C4. Mọi biến thể phải có size thuộc loại size của sản phẩm (= loại size của danh mục của nó).
- C5. Danh mục giày tên "Giày đi biển".
- C6. Bỏ hẳn phân loại Swim / Water sport (không chuyển thành bộ sưu tập).
- C7. SP-0199 (mút ngực 2 màu) bỏ khỏi seed.
- C8. Menu/khái niệm "Phụ kiện" trên storefront đổi thành "Danh mục".
- C9. Hướng dẫn chọn size: số đo vòng đầu của nón chống nắng chuyển vào mô tả sản phẩm (không đọc từ tên size nữa).
- C10. Làm toàn bộ trong một plan (không tách plan tổ chức lại danh mục).

## D. Quyết định cần dev xác nhận [GD]

- **D1 [GD] Cách lưu 1 danh mục/SP:** `catalog.product` thêm `product_category_key uuid NOT NULL REFERENCES catalog.category (category_key) ON DELETE RESTRICT` + index; **xóa bảng `catalog.product_category`**.
- **D2 [GD] Danh sách 17 danh mục và loại size** (theo ví dụ ban đầu của dev, tách riêng "Quần bikini"):

  | Danh mục | Loại size | Số SP seed | SP seed |
  |---|---|---|---|
  | Set bikini | APPAREL | 5 | 0002, 0022–0024, 0200 |
  | Quần bikini | APPAREL | 1 | 0026 |
  | Đồ bơi liền thân | APPAREL | 30 | 0001, 0003–0014, 0019–0021, 0029–0030, 0032–0034, 0038–0042, 0081, 0083–0084, 0097 |
  | Áo bơi | APPAREL | 21 | 0031, 0035–0037, 0055–0058, 0074, 0076–0077, 0080, 0085–0087, 0090–0093, 0098–0099 |
  | Quần bơi | APPAREL | 24 | 0027, 0043–0047, 0059–0073, 0075, 0082, 0094 |
  | Quần đi biển | APPAREL | 10 | 0028, 0051–0054, 0078–0079, 0088–0089, 0095 |
  | Chân váy đi biển | APPAREL | 2 | 0025, 0096 |
  | Wetsuit | APPAREL | 10 | 0015–0018, 0048–0050, 0100–0102 |
  | Chân vịt | APPAREL | 3 | 0131–0133 |
  | Giày đi biển | SHOES | 2 | 0108–0109 |
  | Kính bơi | FREE | 17 | 0125–0130, 0168–0173, 0180–0184 |
  | Nón bơi | FREE | 22 | 0122–0124, 0142–0147, 0160, 0185–0196 |
  | Nón chống nắng | FREE | 12 | 0110–0115, 0174–0179 |
  | Mặt nạ & ống thở | FREE | 5 | 0103–0107 |
  | Túi & balo | FREE | 16 | 0148–0159, 0164–0167 |
  | Khăn & áo choàng | FREE | 17 | 0116–0121, 0134–0141, 0161–0163 |
  | Mút ngực | FREE | 2 | 0197–0198 |

  Tổng 199 SP (SP-0001 → SP-0200 trừ SP-0199).
- **D3 [GD] Tab Danh mục (UC-17):** "Thêm sản phẩm" vào danh mục = **chuyển** SP từ danh mục cũ sang; danh sách ứng viên là SP thuộc danh mục khác. **Bỏ chức năng "Gỡ sản phẩm"** (SP không được không có danh mục).
  Chuyển bị chặn khi SP có biến thể có size không thuộc loại size của danh mục mới (C4).
- **D4 [GD] Form sửa SP (UC-14):** có ô chọn danh mục; đổi danh mục chịu cùng quy tắc C4.
- **D5 [GD] Form tạo SP (UC-14):** ô chọn danh mục bắt buộc, đặt trước khối size; đổi danh mục thì khối size tải lại bằng HTMX (route GET mới trả partial).
  Loại `FREE`: không hiện ô chọn, tự tạo đúng 1 biến thể `Free size`.
- **D6 [GD] Tạo/sửa danh mục:** chọn loại size bắt buộc khi tạo. Sửa loại size bị chặn khi danh mục có SP có biến thể có size không thuộc loại mới. Xóa danh mục giữ quy tắc cũ: chỉ khi 0 SP.
- **D7 [GD] Storefront:**
  - Menu header "Phụ kiện" → **"Danh mục"**, liệt kê mọi danh mục từ DB (sắp theo tên), mỗi mục mở `/api/v1/catalog/search?category=<tên>`; link "Tất cả" mở trang tìm kiếm không lọc; ảnh menu giữ ảnh chân vịt, link sang danh mục "Chân vịt".
  - Bỏ tham số `group` (nhóm phụ kiện) và `exclude_accessories`; xóa `accessory_groups.py`. Tham số lạ trên URL bị bỏ qua như các tham số không hỗ trợ khác.
  - Trang chủ: 3 ô "Đồ bơi nữ/nam/trẻ em" chỉ lọc giới tính; ô thứ 4 đổi thành "Danh mục" → trang tìm kiếm không lọc.
  - Trang chi tiết: biên tập và hướng dẫn size phụ kiện chọn theo mẫu tên SP như `_ACCESSORY_PROFILES` hiện có, bỏ điều kiện `category == "Phụ kiện"`; bỏ `isAccessory`. Không khớp mẫu nào → hướng dẫn size quần áo theo giới tính.
- **D8 [GD] Chuẩn hóa size seed:** `XXL` → `2XL` (SP-0042); `S (2Y)`…`XL (5Y)` → `S`…`XL` (SP-0081);
  `OSFA`, `55-60CM`, `70X140`, `35L`, `80X60`, và `S` của poncho (SP-0116–0121) → `Free size`, hậu tố SKU `FREESIZE`.
  `catalog.size` chỉ chứa đúng các size của C3. Hiển thị "Một cỡ (OSFA)" ở checkout/đơn hàng đổi thành hiển thị thẳng tên size.
- **D9 [GD] Kiểm tra bất biến trong seed:** cuối `seed.sql` thêm khối `DO $$ … $$` báo lỗi nếu có biến thể có size ngoài loại size của danh mục, để seed và hằng số code không lệch nhau.

## Việc cần làm

### 1. CSDL (sửa thẳng, không migration)

| File | Thay đổi |
|---|---|
| `infra/postgres/init.sql` | `catalog.category` thêm `category_size_type varchar(20) NOT NULL CHECK (category_size_type IN ('APPAREL','SHOES','FREE'))`. `catalog.product` thêm `product_category_key` (D1) + index `product_category_key_idx`. Xóa bảng `catalog.product_category` và index của nó. |
| `infra/postgres/seed.sql` | Tạo 17 danh mục (D2); gán `product_category_key` cho mọi SP; bỏ SP-0199 và mọi dòng tham chiếu nó (biến thể, gallery, đơn, phiếu nhập, yêu thích, giỏ…); chuẩn hóa size và SKU (D8); sửa các câu INSERT/JOIN đang dùng `product_category` hoặc tên danh mục cũ (vd gán bộ sưu tập "Ocean" theo `'Wetsuit Nữ'`, `'Wetsuit Nam'` → danh mục `Wetsuit` + giới tính Nữ/Nam); rà mọi chỗ tham chiếu `variant_id`/tên size cũ; thêm khối kiểm tra D9. |

Áp tay DDL + nạp lại seed lên `sobieDB` và `uc01test` **do Claude làm sau khi dev đồng ý**, Codex không động DB.

### 2. Code module catalog

| File | Thay đổi |
|---|---|
| `_hard_code_value.py` | `SIZE_TYPES = ("APPAREL","SHOES","FREE")`, nhãn tiếng Việt; `SIZES_BY_TYPE` đúng thứ tự C3. |
| `models/taxonomy.py`, `models/product.py`, `models/__init__.py` | `Category.category_size_type`; `Product.product_category_key`; xóa lớp `ProductCategory`. Khớp `init.sql`. |
| `schemas.py` | `CategoryCreateForm` + form sửa danh mục thêm `size_type: Literal[...]`; `ProductBase` thêm `category_key: UUID`; `ProductCreate.size_key` cho phép rỗng khi loại `FREE` (kiểm tra ở service); bỏ `group`, `exclude_accessories` khỏi query tìm kiếm; bỏ `AccessoryEditorial` nếu không còn dùng (giữ nếu D7 giữ biên tập). |
| `repository.py` | Mọi truy vấn qua `ProductCategory` đổi sang `Product.product_category_key`; bỏ `_has_category` nếu thừa; thay `_SIZE_ORDER` bằng thứ tự từ `SIZES_BY_TYPE`; hàm lấy size theo danh sách tên; chuyển danh mục SP; đếm SP theo danh mục; bỏ truy vấn theo `ACCESSORY_CATEGORY_NAME` và `name_patterns`. |
| `service.py` | Hàm duy nhất `allowed_sizes(size_type)` và kiểm tra C4; áp ở tạo SP, sửa SP, thêm biến thể, chuyển SP vào danh mục, sửa loại size danh mục. Tạo SP + biến thể trong một transaction. Bỏ logic nhóm phụ kiện / `exclude_accessories`; trang chi tiết theo D7; `_accessory_size_guide` bỏ nhánh đọc vòng đầu từ tên size (C9). |
| `router.py` | Bỏ `isAccessory`; context menu "Danh mục". |
| `staff_router.py` | Nhận field mới; route HTMX GET trả khối size theo danh mục; bỏ route gỡ SP khỏi danh mục (chỉ danh mục; bộ sưu tập giữ nguyên). |
| `facade.py` | `inventory_categories` giữ nguyên chữ ký. |
| `home_sample.py` | Theo D7. |
| `accessory_groups.py` | Xóa. |
| `app/main.py` | Bỏ import/biến toàn cục `accessory_*`; thêm nguồn dữ liệu menu "Danh mục" theo cách module hiện cung cấp dữ liệu điều hướng (`get-navigation`). |
| Template storefront | `_storefront/header.html` (menu Danh mục), `_partials/filter-sidebar.html` (bỏ nhóm phụ kiện, `exclude_accessories`), `product_detail.html` (bỏ `is_accessory`). |
| Template staff | `_taxonomy_create.html`, `_taxonomy_workspace.html`, `_taxonomy_drawer.html`, `_taxonomy_candidates.html` (loại size; thêm = chuyển; bỏ gỡ cho danh mục), `edit.html` (ô danh mục, khối size theo loại, khối thêm biến thể). |
| `app/modules/ordering/templates/checkout.html`, `order_detail.html` | Bỏ nhãn đặc biệt "Một cỡ (OSFA)". |

Module khác chỉ đọc danh mục qua `catalog.facade` (inventory); không truy cập bảng catalog trực tiếp.

### 3. Specs

- `specs/entity-model/data_model_v2.md` (+ `.dbml`, `entity_diagram_v2.md` nếu có): cột mới, bỏ `product_category`.
- UC-09 (ô trang chủ), UC-10 (menu Danh mục, bỏ nhóm phụ kiện và `exclude_accessories`, SP thuộc 1 danh mục, AC-34, AC-36), UC-11 (tham số), UC-12 (hướng dẫn size, D7), UC-13 nếu nhắc Phụ kiện,
  UC-14 (chọn danh mục bắt buộc, size theo loại), UC-15 (size thêm biến thể theo loại), UC-17 (loại size, chuyển SP, bỏ gỡ SP khỏi danh mục, chặn sửa loại size).
- Mỗi UC ghi dòng lịch sử phiên bản 10/12/2026 và ghi rõ thay thế quyết định 06/12/2026 về 0..N danh mục.

### 4. Sequence (`docs/sequence/catalog/`)

Sửa: `get-home.md`, `get-navigation.md`, `get-search.md`, `get-product-detail.md`, `get-staff-product-new.md`, `post-staff-product-new.md`,
`get-staff-product-edit.md`, `post-staff-product-edit.md`, `post-staff-variants.md`, `get-staff-taxonomy*.md`, `post-staff-taxonomy-create.md`,
`post-staff-taxonomy-edit.md`, `post-staff-taxonomy-products-add.md`. Xóa hoặc ghi chỉ còn cho bộ sưu tập: `post-staff-taxonomy-products-remove.md`.
Thêm: sơ đồ cho route HTMX khối size.

### 5. Test

Chỉ test theo AC (spec cập nhật ở mục 3); sửa test AC cùng lúc với code.

| AC (sau khi sửa spec) | Test |
|---|---|
| UC-17: tạo danh mục có loại size; chặn sửa loại size vi phạm C4; thêm SP = chuyển, chặn khi vi phạm C4 | `tests/catalog/test_uc17_taxonomy.py` |
| UC-14: bắt buộc danh mục; form chỉ hiện size của loại; `size_key` ngoài loại bị từ chối; loại `FREE` tạo 1 biến thể `Free size` | `tests/catalog/test_uc14_create_product.py` |
| UC-15: thêm biến thể chỉ trong loại size | test UC-15 hiện có hoặc file mới `tests/catalog/test_uc15_*.py` |
| UC-10/11: menu Danh mục; lọc theo danh mục 1–1 | `tests/catalog/test_uc10_uc11_*.py` |
| UC-12: hướng dẫn size theo D7 | `tests/catalog/test_uc12_product_detail.py` |

Sửa fixture/SQL đang dùng `product_category` hoặc danh mục "Phụ kiện": `tests/conftest.py`, `tests/catalog/conftest.py`, `test_uc11_product_list_cache.py`, `test_uc13_info_pages.py`,
`test_uc17_collection_banner.py`, `tests/inventory/test_uc39_size_only.py`, `tests/reporting/conftest.py`, `tests/shopping/test_uc18_header_count.py`. Không làm yếu assert.

Test kiểm code (không ứng AC) đặt trong `.artifact/`: mọi tên size trong `SIZES_BY_TYPE` có trong `catalog.size`.

## Baseline (10/12/2026, trước khi sửa, DB `uc01test`)

`poetry run pytest -q -p no:cacheprovider tests`: **499 passed, 31 skipped, 16 failed, 8 errors** (357 s). Lỗi có sẵn, ngoài phạm vi trừ khi plan này làm chúng đổi:

- 6 error UC-03 logout (môi trường, đã biết); 2 error `test_uc14_gallery_upload.py::test_uc14_ac35_bad_image_rejects_whole_batch` (`ValueError: the environment variable is longer than 32767 characters`, Windows).
- 3 failed UC-14 (`test_uc14_ac21_creates_initial_variants`, `test_uc14_ac32_rolls_back_product_and_variants`, `test_uc14_gallery_upload.py::test_uc14_ac33_uploads_product_images_on_create`): trả 409 thay vì 303.
- 13 failed inventory (`test_uc32_ac3_…` và 12 ca trong `test_uc34_confirm_receipt.py`): trả 503/409 thay vì 303.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. Không commit, push, đổi nhánh. Không dùng skill superpowers/gitnexus.
- Không động DB/Docker, không đổi dependency/`poetry.lock`. Được sửa `infra/postgres/init.sql` và `seed.sql` theo plan.
- Route → Service → Repository; ORM `sqlmodel`; module khác chỉ qua `facade.py`.
- Chỉ sửa file trong plan; buộc sửa file khác thì báo lý do.

## Kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog tests/inventory tests/reporting tests/shopping tests/ordering
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: test AC mới pass; không lỗi mới so với baseline; seed nạp sạch (khối D9 không báo lỗi). Claude mở app dev kiểm tra:
tạo SP "Giày đi biển" chỉ thấy 36–44; SP quần áo chỉ thấy XS–4XL; SP Free size tự có 1 biến thể; menu header "Danh mục" đủ 17 mục.

Commit đề xuất: `feat(catalog): danh mục theo loại sản phẩm, mỗi SP một danh mục, size theo loại size`

## Ngoài phạm vi

- Trang quản lý size; thêm loại size mới.
- Refactor facade tồn đọng ở AGENTS.md §6.

## Câu hỏi mở

D1–D9 ở trên.

## Kết quả

Thực thi 10/12/2026: Codex làm theo plan, Claude kiểm chứng và sửa nhỏ.

- **DB:** dev đồng ý dựng lại; `sobieDB` và `uc01test` đã tạo lại từ `init.sql` + `seed.sql` + `inventory-support.sql` (khối kiểm tra D9 không báo lỗi). Seed: 17 danh mục, 199 SP, 18 size.
- **Lệch so với plan (Codex):** sửa thêm `app/static/js/staff-taxonomy.js` và `staff/taxonomy.html` (nút "Chuyển"); sơ đồ route GET `/products/new/sizes` đặt trong `get-staff-product-new.md` (file mới trong `docs/` bị ignore); cập nhật thêm sơ đồ `get-info-page`, `get-size-guide`, `get-staff-products`, `post-staff-taxonomy-delete`.
- **Claude sửa sau khi Codex xong:** dòng trống thiếu giữa 2 class trong `models/product.py`; 6 test còn giả định 1 SP thuộc nhiều danh mục hoặc thiếu field mới:
  `test_uc10_ac34` (thiếu header `Accept: text/html`), `test_uc11_ac27` (thiếu `category_key`), `test_uc17_ac24` (thiếu `size_type`),
  `test_uc17_ac9` (trả SP về danh mục gốc trước khi dọn danh mục tạm), `test_uc17_ac44` và `test_uc17_ac46` (mỗi danh mục nhận nhóm SP riêng).
- **Test (theo yêu cầu dev, chỉ nhóm liên quan):** `tests/catalog tests/inventory/test_uc39_size_only.py tests/reporting tests/shopping/test_uc18_header_count.py tests/ordering/test_uc19_place_order_cod.py tests/ordering/test_uc21_track_order.py`
  → **237 passed, 28 skipped, 2 errors**. 2 error là `test_uc14_ac35_bad_image_rejects_whole_batch` (giới hạn biến môi trường Windows, có sẵn từ baseline). 3 ca UC-14 trả 409 ở baseline nay pass. `.artifact/test_category_size_seed.py`: 4 passed.
- **App dev (localhost:8000):** menu header "Danh mục" đủ 17 mục; ô trang chủ Nữ/Nam/Trẻ em chỉ lọc giới tính, ô 4 "Danh mục"; form tạo SP: "Giày đi biển" → 36–44, "Áo bơi" → XS–4XL, "Kính bơi" → "Size: Free size" không cần chọn. Không lỗi console, không lỗi server.
- **Chưa chạy:** toàn bộ `tests/` (dev chỉ yêu cầu nhóm liên quan); chưa thử tạo SP thật trên `sobieDB`.
