# UC-17 — Danh sách Bộ sưu tập nhân viên theo mẫu A

Dev đã duyệt 07/12/2026: dev soạn plan này (bản gốc `uc17-bo-suu-tap-main-subform.md`) và yêu cầu Claude điều phối Codex thực thi, phần danh sách theo [ảnh mẫu A](../design/bo-suu-tap-nhan-vien/a-bo-cuc-giong-danh-muc.png). Lượt trước: [UC-17 Danh mục mẫu B](UC-17-danh-muc-mau-b.md) (commit `feat(UC-17): trang Danh mục hai khung…`).

## Quyết định đã chốt (07/12/2026)

- E1. **Giữ nguyên khối "Hiển thị trên trang chủ"** (`section.collection-home-order`, kéo thả, Lên/Xuống/Gỡ/Thêm, "Lưu thứ tự trang chủ") ở trên cùng trang, không sửa markup, hành vi hay endpoint của nó. Chỉ thay khối **"Danh sách bộ sưu tập"** bên dưới bằng bố cục hai khung theo ảnh. Mục [GD] "mở trình Sắp xếp Trang chủ trong hộp thoại" của bản gốc **bị bỏ**.
- E2. **Bỏ nút "Sắp xếp Trang chủ"** ở đầu trang (có trong ảnh). Đầu trang chỉ có tiêu đề, mô tả và nút "+ Thêm bộ sưu tập" (mở popup tạo hiện có).
- E3. Không cập nhật hợp đồng API trên Drive; chỉ sửa UC-17 và sơ đồ sequence trong repo.
- E4. Cho phép xóa bộ sưu tập còn sản phẩm (đã chốt trong chat của dev). FK `product_collection_collection_key` → `ON DELETE CASCADE`, thêm chỉ mục `product_collection_collection_idx` (đối xứng với `product_category_category_idx`). Claude áp DDL tại chỗ: `uc01test` trước khi giao Codex, `sobieDB` sau khi Codex xong.
- E5. Giữ thanh trên portal chung (như D2 lượt Danh mục).

## Phạm vi và hiện trạng

- Bên trái: banner thu nhỏ, tên, số sản phẩm, nhãn **Trang chủ #n**. Bên phải: bộ đang chọn, nhãn Trang chủ #n cạnh tên, sản phẩm, menu **⋯** và nút **Chọn sản phẩm**. Hai khung có bộ lọc và phân trang riêng. Mặc định **số sản phẩm giảm dần**.
- Tái sử dụng tối đa phần dùng chung đã làm cho Danh mục (`_taxonomy_category_workspace.html`, `_taxonomy_drawer.html`, CSS/JS hai khung, `_category_panels`, `_category_url`…). Ưu tiên tổng quát hóa phần dùng chung theo `kind` thay vì sao chép; không làm vỡ trang Danh mục.
- Khóa ngoại thành viên → Bộ sưu tập đang `RESTRICT`, AC-13 mô tả lỗi 409. Quy tắc mới thay thế.

## 1. Hợp đồng điều hướng và truy vấn

- [ ] Giữ lối vào `GET /api/v1/catalog/staff/taxonomy/collections`. Query schema có kiểu cho khung trái (`q`, `availability` = `all`/`with_products`/`empty`, `home` = `all`/`shown`/`hidden`, `sort`, `collection_page`) và khung phải (`collection_key`, `product_q`, `product_status`, `page`). URL chi tiết cũ `GET /taxonomy/collections/{key}` → 303 về giao diện hai khung với đúng bộ, chuyển `q` cũ sang `product_q`. Giữ các endpoint ghi hiện có, quyền Nhân viên và xác nhận thao tác.
- [ ] `repository.py`/`service.py`: dùng `list_staff_collections` và phép đếm theo `catalog.product_collection`. Khung trái có tìm tên, **Tất cả / Có sản phẩm / Bộ sưu tập trống**, lọc **Mọi vị trí / Đang hiển thị / Chưa hiển thị** và sắp xếp. Đếm toàn bộ thành viên, gồm sản phẩm ngừng bán. Sắp theo số lượng giảm dần trước khi chia trang; thứ tự phụ tên A–Z rồi khóa.
- [ ] Khung phải: tìm theo tên hoặc mã, lọc **Tất cả / Đang bán / Ngừng bán**; dữ liệu và tổng cùng điều kiện lọc. Tiêu đề hiển thị tổng số thành viên. Cột **Giá bán** dùng quy tắc giá/định dạng VND của màn Sản phẩm.
- [ ] URL là nguồn trạng thái hai khung. Tìm/lọc sản phẩm đưa khung phải về trang 1, giữ bộ lọc khung trái. Chọn bộ khác → trang 1 của bộ đó. Sau thêm/gỡ, làm mới hàng, số lượng, thứ tự, phân trang; giữ hoặc đưa lựa chọn về mục hợp lệ. Sau tạo, mở bộ mới và đưa bộ đó vào phần danh sách đang thấy (điều chỉnh bộ lọc hoặc trang trái nếu cần). Sau lưu thứ tự Trang chủ, quay về cùng trạng thái hai khung và làm mới nhãn vị trí.

## 2. Giao diện theo mẫu A (phần dưới khối Trang chủ)

Ảnh chuẩn: `docs/design/bo-suu-tap-nhan-vien/a-bo-cuc-giong-danh-muc.png` (trừ nút "Sắp xếp Trang chủ" — E2, và khối Trang chủ giữ ở trên — E1).

- [ ] Khung trái: tiêu đề "Danh sách bộ sưu tập" + "N bộ sưu tập", ô tìm, chip **Tất cả / Có sản phẩm / Bộ sưu tập trống**, hai select **Sắp xếp** và **Trang chủ** (Mọi vị trí / Đang hiển thị / Chưa hiển thị) cạnh nhau, bảng **TÊN BỘ SƯU TẬP / SỐ SP** với banner thu nhỏ trước tên và nhãn "⌂ Trang chủ #n" dưới tên, dòng đang chọn tô nền + vạch trái + ›. Chân khung trái: "1–7 trong N bộ sưu tập" và phân trang số.
- [ ] Khung phải: nhãn "Sản phẩm trong bộ sưu tập", tên + nhãn "⌂ Trang chủ #n" (nếu có), "N sản phẩm", menu **⋯** (**Sửa bộ sưu tập**, **Xóa bộ sưu tập**), nút vàng **+ Chọn sản phẩm**, ô tìm, chip Tất cả/Đang bán/Ngừng bán, thanh "Đã chọn N sản phẩm · Bỏ chọn · **Gỡ khỏi bộ sưu tập**", bảng ☐/MÃ SẢN PHẨM/TÊN SẢN PHẨM/GIÁ BÁN/TRẠNG THÁI/THAO TÁC với **Chi tiết →**, chân "1–N trong M sản phẩm" + phân trang. Checkbox đầu bảng chỉ chọn trang đang xem; xóa dấu chọn khi chuyển trang, đổi bộ hoặc đổi bộ lọc sản phẩm.
- [ ] Tái sử dụng ngăn **Chọn sản phẩm**, danh sách ứng viên (sản phẩm chưa thuộc bộ đang chọn, kể cả đã thuộc bộ khác), gỡ có xác nhận, thông báo kết quả. Trạng thái riêng: không tìm thấy bộ, bộ trống, bộ có sản phẩm nhưng bộ lọc không ra kết quả, danh sách trái rỗng.
- [ ] **Sửa bộ sưu tập** (menu ⋯): tái sử dụng form multipart hiện có — đổi tên (chuẩn hóa, chặn trùng), thay ảnh JPEG/PNG/WebP ≤ 5 MB, mô tả ≤ 300 ký tự, giữ banner cũ khi không có tệp mới. **Thêm bộ sưu tập**: popup tạo hiện có, ảnh banner bắt buộc.
- [ ] Màn hình hẹp: khung trái phía trên bảng sản phẩm. Chọn bộ, menu, form, xác nhận dùng được bằng bàn phím.

## 3. Xóa Bộ sưu tập và lược đồ

- [ ] `ProductCollection` và `infra/postgres/init.sql`: FK collection → `ON DELETE CASCADE`; thêm `CREATE INDEX product_collection_collection_idx ON catalog.product_collection (product_collection_collection_key);`. DDL tại chỗ do Claude áp (E4).
- [ ] `CatalogService.delete_taxonomy`: nhánh Bộ sưu tập xóa trong một transaction qua Repository, PostgreSQL dọn thành viên (bỏ nhánh bắt 23503 → 409). Hộp xác nhận ghi rõ tên bộ và việc sản phẩm vẫn tồn tại. Biến thể, tồn kho, chứng từ, liên kết danh mục/bộ khác giữ nguyên.
- [ ] Giữ thứ tự khóa hiện có giữa xóa, thêm/gỡ và lưu thứ tự Trang chủ. Thêm commit trước → liên kết mới bị dọn cùng bộ. Xóa commit trước → thêm báo bộ không còn tồn tại (404). Xóa bộ đang lên Trang chủ → vị trí được giải phóng, số vị trí đã dùng giảm; các bộ còn lại giữ giá trị thứ tự đang lưu.
- [ ] Sau commit, xóa cache `TAXA`/`PRODUCTS` như hiện có; dọn banner qua `_remove_unused_banner` (chỉ ảnh app quản lý, hết tham chiếu). Quay về bộ hợp lệ và hiển thị kết quả xóa.

## 4. Đặc tả và nghiệm thu

- [ ] UC-17: cập nhật AC-13 (xóa thành công dù có thành viên), phần Bộ sưu tập của AC-23 (hai thứ tự commit), luồng xóa liên quan; thêm AC mới từ AC-62 cho hai khung Bộ sưu tập (mặc định số lượng giảm dần, lọc Trang chủ, lọc hai khung độc lập, phân trang 7/10, URL chi tiết cũ, chọn/gỡ nhiều, bộ đang chọn sau khi ghi, xóa bộ đang lên Trang chủ). Cập nhật sơ đồ sequence các endpoint đổi luồng/tham số trong `docs/sequence/catalog/` (get-staff-taxonomy, get-staff-taxonomy-detail, post-staff-taxonomy-create/edit/delete/products-add/products-remove, và sơ đồ home-order nếu redirect đổi).
- [ ] Test trong `tests/catalog/test_uc17_taxonomy.py` và/hoặc `tests/catalog/test_uc17_collection_banner.py` cho mọi AC mới/đổi. Kiểm tra banner (thêm/sửa, thiếu ảnh, thay, giữ, ảnh còn tham chiếu sau khi xóa một bộ), lưu thứ tự Trang chủ khi khung trái đang lọc, 0–5 bộ, hoán đổi khi đủ 5, khóa trùng/đã xóa.
- [ ] Kiểm thử xóa bộ trống, bộ có sản phẩm, bộ đang lên Trang chủ. Sản phẩm thuộc hai bộ, có danh mục, biến thể, phiếu nhập (test tự tạo phiếu nhập). Hai thứ tự commit thêm/xóa đồng thời, không còn liên kết mồ côi. Storefront: bộ đã xóa biến mất khỏi Trang chủ, sản phẩm vẫn ở nhóm khác, tìm kiếm chung vẫn trả sản phẩm đủ điều kiện.
- [ ] Hồi quy Catalog (gồm toàn bộ test Danh mục lượt trước). Claude kiểm tra giao diện desktop theo PNG, màn hình hẹp, trạng thái trống, bàn phím.

## Mặc định [GD]

- [GD] **7 bộ sưu tập mỗi trang** bên trái như mẫu A, **10 sản phẩm mỗi trang** bên phải. Mở trang chưa chọn bộ → bộ đầu tiên của trang trái hiện tại. Bộ đang chọn bị loại khỏi kết quả lọc hoặc bị xóa → mục đầu tiên còn khả dụng.

## Quy ước comment UC

Giữ/cập nhật comment UC ngay trên các hàm router `staff_taxonomy`, `staff_taxonomy_create`, `staff_collection_home_order`, `staff_taxonomy_edit`, `staff_taxonomy_delete`, `staff_taxonomy_detail`, `staff_taxonomy_products_add`, `staff_taxonomy_products_remove`; service `get_taxonomy_page`, `get_taxonomy_detail`, `create_taxonomy`, `rename_taxonomy`, `set_collection_home_order`, `delete_taxonomy`, `add_taxonomy_products`, `remove_taxonomy_products`. Không gắn vào hàm phụ trợ.

## Kiểm chứng

Baseline 07/12/2026 sau commit Danh mục (`UC01_TEST_DATABASE_URL` → `uc01test`): `poetry run pytest -q -p no:cacheprovider tests` → 424 passed, 31 skipped, 6 errors (6 ca `tests/identity/test_uc03_logout.py`, lỗi môi trường).

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog/test_uc17_taxonomy.py tests/catalog/test_uc17_collection_banner.py
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: test UC-17 pass, `tests/` không có lỗi mới so với baseline, phần danh sách khớp ảnh mẫu A (trừ E1, E2), khối Trang chủ không đổi.

Commit đề xuất: `feat(UC-17): danh sách Bộ sưu tập hai khung, cho xóa bộ còn sản phẩm`

## Kết quả

Codex thực thi 07/12/2026, Claude kiểm chứng lại cùng ngày.

**File đã sửa:** `app/modules/catalog/{staff_router.py,service.py,repository.py,schemas.py,models/product.py}`; template `taxonomy.html`, `_taxonomy_category_workspace.html` đổi thành `_taxonomy_workspace.html` dùng chung cho hai loại, xóa `taxonomy_detail.html` (URL chi tiết cũ của cả hai loại nay trả 303); `app/static/css/catalog-staff.css`, `app/static/js/staff-taxonomy.js`; `infra/postgres/init.sql` (FK CASCADE + `product_collection_collection_idx`); `specs/use-cases/catalog/UC-17-manage-taxonomy.md`; 8 sơ đồ sequence trong `docs/sequence/catalog/` (thêm `post-staff-collection-home-order.md`); `tests/catalog/test_uc17_taxonomy.py`, `tests/catalog/test_uc17_collection_banner.py`. Thêm `docs/design/bo-suu-tap-nhan-vien/a-bo-cuc-giong-danh-muc.png` và plan này.

**DDL tại chỗ (Claude):** `uc01test` và `sobieDB` đã đổi `product_collection_product_collection_collection_key_fkey` sang `ON DELETE CASCADE` và tạo `product_collection_collection_idx` trong một transaction; số dòng `catalog.product_collection` trước/sau không đổi (161/161 ở cả hai DB).

**Kiểm thử (`UC01_TEST_DATABASE_URL` → `uc01test`):**

| Lệnh | Kết quả |
|---|---|
| `pytest tests/catalog/test_uc17_taxonomy.py tests/catalog/test_uc17_collection_banner.py` (Codex) | 78 passed |
| `pytest tests` (Claude chạy lại) | 437 passed, 31 skipped, 6 errors — đều là 6 ca UC-03 môi trường của baseline |

| AC | Test (`test_uc17_…`) |
|---|---|
| 13 | `ac13_deletes_only_collection_and_its_links` |
| 17, 29 | `ac17_ac29_deletes_empty_collection_and_keeps_shared_banner_until_last_reference` |
| 23 | `ac23_concurrent_add_and_delete` (hai loại mục × hai thứ tự commit) |
| 31–34 | `ac31_…`, `ac32_…`, `ac33_…`, `ac34_…` (banner bắt buộc, thứ tự Trang chủ) |
| 36, 40, 42 | `ac36_…`, `ac40_…`, `ac42_missing_collection_returns_404_with_valid_selection` |
| 62 | `ac62_sorts_collection_counts_before_paging_and_filters_home` |
| 63 | `ac63_collection_paginates_seven_collections_and_ten_products` |
| 64 | `ac64_legacy_collection_detail_redirects_to_selected_collection` |
| 65 | `ac65_selects_current_collection_product_page_and_removes_only_checked` |
| 66 | `ac66_opens_new_collection_on_its_left_page`, `ac66_collection_membership_writes_update_sort_and_clamp_right_page` |
| 67 | `ac67_preserves_panel_state_after_home_order_and_frees_deleted_slot` |

**Giao diện:** Claude mở trang thật trên app dev (`sobieDB`) ở 1600 px và 390 px. Khối "Hiển thị trên trang chủ" giữ nguyên markup và hành vi; form lưu thứ tự chỉ gắn thêm tham số trạng thái hai khung vào URL (E1). Đầu trang không còn nút "Sắp xếp Trang chủ" (E2). Danh sách hai khung khớp ảnh mẫu A: banner thu nhỏ, nhãn Trang chủ #n, hai select Sắp xếp/Trang chủ, "1–7 trong 9 bộ sưu tập" + phân trang; LANE ở trang 2 hiện "Trang chủ #2", 6 sản phẩm; menu ⋯ có Sửa/Xóa bộ sưu tập. Claude sửa thêm một lỗi CSS dùng chung: trên màn hình ≤ 635 px menu ⋯ tràn mép trái, nay căn trái theo nút (`.category-menu-actions { right: auto; left: 0; }`), áp dụng cho cả trang Danh mục.

**Giới hạn còn lại:** hợp đồng API v2.5 trên Drive vẫn ghi 409 khi xóa bộ đang dùng (E3). Chưa xóa/gỡ thật trên `sobieDB` (chỉ chạy trên `uc01test`).

**Câu hỏi mở [GD] còn lại:** mặc định 7 bộ/trang, 10 SP/trang và cách chọn bộ khi mở trang (ghi trong UC-17 là `[GD-8]`).
