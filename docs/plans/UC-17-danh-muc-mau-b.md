# UC-17 — Trang Danh mục nhân viên theo mẫu B

Dev đã duyệt 07/12/2026: dev soạn plan này (bản gốc `uc17-danh-muc-main-subform.md`) và yêu cầu Claude điều phối Codex thực thi, giao diện đúng như [ảnh mẫu B](../design/danh-muc-nhan-vien/b-loc-nhanh-thao-tac-hang-loat.png). Các điểm dev chốt thêm trong chat cùng ngày ghi ở mục "Quyết định đã chốt".

## Quyết định đã chốt (07/12/2026)

- D1. Danh sách danh mục mặc định sắp theo **số sản phẩm giảm dần**, thứ tự phụ tên A–Z rồi khóa danh mục. Ảnh mẫu B hiển thị "Tên A–Z" chỉ là một trạng thái minh họa; plan thắng ảnh ở điểm này.
- D2. Giữ thanh trên chung của portal ("PORTAL NHÂN VIÊN / Đổi mật khẩu / Đăng xuất") trong `_layouts/portal.html`. Chỉ phần nội dung trang Danh mục dựng theo ảnh.
- D3. Codex sửa `infra/postgres/init.sql` và model `ProductCategory` sang `ON DELETE CASCADE`. Claude áp DDL tại chỗ: DB test `uc01test` đã áp trước khi giao Codex (để test AC chạy đúng), DB dev `sobieDB` áp sau khi Codex xong, kiểm tra số dòng `catalog.product_category` trước/sau.
- D4. Không cập nhật hợp đồng API trên Google Drive ở lượt này. Chỉ sửa UC-17 và sơ đồ sequence trong repo.
- D5. Bộ sưu tập giữ giao diện và quy tắc xóa hiện hành (AC-13 vẫn chặn xóa khi có sản phẩm); làm ở lượt riêng.

## Phạm vi và hiện trạng

- Triển khai trang **Danh mục** cho Nhân viên theo mẫu B. Vùng trái là danh sách danh mục có bộ lọc, vùng phải là sản phẩm của danh mục đang chọn, có bộ lọc và thao tác hàng loạt riêng.
- Danh sách mặc định sắp theo **số sản phẩm giảm dần**. Cho phép **xóa danh mục kể cả khi còn sản phẩm**. Xóa danh mục dọn các dòng thành viên của danh mục đó. Sản phẩm, biến thể, tồn kho, chứng từ và tư cách thành viên trong các nhóm khác được giữ nguyên.
- Nhánh làm việc: `hotfix/sanpham` (đã có sắp xếp, bỏ lọc, popup tạo danh mục/bộ sưu tập so với `main`). Mô hình nhiều-nhiều `catalog.product_category` và luồng chọn/gỡ sản phẩm đã có. Trang danh sách (`taxonomy.html`) và chi tiết (`taxonomy_detail.html`) đang tách riêng. Khóa ngoại từ bảng thành viên đến danh mục đang dùng `RESTRICT`. UC-17 AC-12, AC-23 còn mô tả quy tắc chặn xóa cũ; yêu cầu mới thay thế quy tắc đó cho Danh mục.

## 1. Chốt hợp đồng chức năng

- [ ] Cập nhật phần Danh mục của UC-17. Thay AC-12 thành xóa thành công dù có thành viên. Thay AC-23 bằng hai kịch bản thêm thành viên và xóa danh mục đồng thời. Bổ sung AC mới (đánh số tiếp từ AC-58) cho sắp mặc định, hai bộ lọc độc lập, phân trang và chọn/gỡ nhiều. Sửa AC-43…47 nếu đang mô tả mặc định `name_asc` cho Danh mục.
- [ ] Giữ lối vào `GET /api/v1/catalog/staff/taxonomy/categories` và các endpoint ghi hiện có. Nhóm tham số bên trái `q`, `availability` (`all` / `with_products` / `empty`), `sort` và nhóm bên phải `category_key`, `product_q`, `product_status` (`all` / `active` / `inactive`), `page`. Dùng query schema có kiểu và giá trị mặc định trong `schemas.py`. Giữ URL chi tiết Danh mục cũ `GET /taxonomy/categories/{key}` bằng cách chuyển hướng (303) về giao diện hai khung với đúng khóa và bộ lọc sản phẩm tương ứng.
- [ ] Cập nhật sơ đồ sequence của các endpoint có luồng đổi: `docs/sequence/catalog/get-staff-taxonomy.md`, `get-staff-taxonomy-detail.md`, `post-staff-taxonomy-create.md`, `post-staff-taxonomy-edit.md`, `post-staff-taxonomy-delete.md`, `post-staff-taxonomy-products-add.md`, `post-staff-taxonomy-products-remove.md`. Rà UC-10/11 ở các đoạn nói về khả năng tìm thấy sản phẩm sau khi xóa nhóm.

## 2. Dữ liệu và thao tác xóa

- [ ] Đổi riêng khóa ngoại `catalog.product_category.product_category_category_key → catalog.category.category_key` sang `ON DELETE CASCADE` trong `infra/postgres/init.sql` và model `ProductCategory`. DDL tại chỗ do Claude áp (D3).
- [ ] Trong `CatalogService.delete_taxonomy`, nhánh Danh mục xóa bản ghi danh mục trong một transaction; PostgreSQL dọn các dòng thành viên. Tận dụng khóa danh mục hiện có ở luồng xóa và `KEY SHARE` ở luồng thêm/gỡ. Nếu thao tác thêm commit trước, dòng mới được dọn cùng danh mục. Nếu thao tác xóa commit trước, yêu cầu thêm nhận phản hồi danh mục không còn tồn tại. Nhánh Bộ sưu tập giữ nguyên quy tắc chặn. Xử lý lỗi DB theo cơ chế hiện có và làm mới cache `TAXA` / `PRODUCTS` sau commit.
- [ ] Giữ xác nhận xóa qua `ConfirmForm` và quyền Nhân viên ở các route hiện có. Hộp xác nhận nêu tên danh mục và giải thích rằng các sản phẩm trong nhóm vẫn tồn tại. Sau xóa, hiển thị thông báo và tải lại danh sách theo bộ lọc bên trái.

## 3. Truy vấn cho hai khung

- [ ] Trong `repository.py` và `service.py`, dùng bảng thành viên để đếm tổng số sản phẩm của mỗi danh mục, gồm cả đang bán và ngừng bán. Danh mục trống có số đếm 0. Hỗ trợ tìm theo tên, **Tất cả / Có sản phẩm / Danh mục trống**, và sắp xếp. Mặc định số lượng giảm dần, tên A–Z rồi khóa danh mục làm thứ tự phụ.
- [ ] Giới hạn truy vấn bên phải theo đúng khóa danh mục đang chọn trước khi tìm theo tên hoặc mã và lọc trạng thái **Tất cả / Đang bán / Ngừng bán**. Dùng cùng điều kiện cho truy vấn dữ liệu và tổng sau lọc. Tổng ở tiêu đề lấy số thành viên của nhóm. Tổng ở chân bảng lấy số kết quả sau lọc. Dùng quy tắc giá và định dạng VND của trang Sản phẩm cho cột **Giá bán**.
- [ ] Tái sử dụng `search_taxonomy_products`, luồng tải danh sách ứng viên và form chọn/gỡ hiện tại. Ứng viên là sản phẩm chưa thuộc danh mục đang chọn, kể cả sản phẩm đã thuộc danh mục khác. Khi thêm/gỡ thành công, tải lại số lượng, thứ tự mặc định và kết quả ở cả hai khung, rồi đưa số trang về một trang còn hợp lệ nếu cần.

## 4. Giao diện mẫu B

Ảnh chuẩn: `docs/design/danh-muc-nhan-vien/b-loc-nhanh-thao-tac-hang-loat.png`.

- [ ] Dựng biến thể Danh mục trong template nhân viên với sidebar, màu và kiểu nút SOBIE hiện có. Đầu trang: tiêu đề "Danh mục", mô tả, nút vàng **+ Thêm danh mục** bên phải. Khung trái: tiêu đề "Danh mục" + "N danh mục", ô tìm có icon, 3 chip lọc, "Sắp xếp" + select, bảng **TÊN DANH MỤC / SỐ SP**, dòng đang chọn tô nền + vạch trái + chữ đậm + mũi tên ›. Nút **Thêm danh mục** mở popup tạo hiện có và chọn danh mục mới sau khi lưu.
- [ ] Khung phải: nhãn nhỏ "Sản phẩm trong danh mục", tên danh mục, "N sản phẩm trong danh mục", menu **⋯** chứa **Đổi tên** và **Xóa danh mục**, nút vàng **+ Chọn sản phẩm**, ô tìm "Tìm tên hoặc mã sản phẩm...", 3 chip **Tất cả / Đang bán / Ngừng bán**, bảng cột **☐ / MÃ SẢN PHẨM / TÊN SẢN PHẨM / GIÁ BÁN / TRẠNG THÁI / THAO TÁC** (không còn cột Ảnh, Các danh mục), mã SP in đậm màu nhấn, giá dạng `590.000 ₫`, badge trạng thái, liên kết **Chi tiết →** tới trang sửa sản phẩm nhân viên. Chân bảng: "1–10 trong N sản phẩm" bên trái, phân trang ‹ 1 2 3 4 › bên phải. Tái sử dụng ngăn chọn sản phẩm và xử lý phản hồi hiện có trong `taxonomy_detail.html` / `staff-taxonomy.js`.
- [ ] Checkbox đầu bảng chọn các sản phẩm trên trang đang xem (trạng thái một phần hiển thị dấu −). Dòng được chọn tô nền nhạt. Khi có lựa chọn, hiện thanh "Đã chọn N sản phẩm", **Bỏ chọn** và **Gỡ khỏi danh mục** (viền đỏ) kèm xác nhận. Đổi danh mục, bộ lọc sản phẩm hoặc trang sẽ xóa các dấu chọn cũ. Đổi bộ lọc bên phải giữ tìm kiếm, tình trạng và thứ tự bên trái.
- [ ] Thể hiện ba trạng thái riêng khi danh sách danh mục rỗng, danh mục đang chọn chưa có thành viên, hoặc bộ lọc sản phẩm không có kết quả. Menu, bộ lọc và hộp xác nhận dùng được bằng bàn phím. Trên màn hình hẹp, xếp danh mục phía trên bảng sản phẩm.

## 5. Kiểm thử và nghiệm thu

- [ ] Sửa các test AC-12/23 trong `tests/catalog/test_uc17_taxonomy.py`. Dùng sản phẩm thuộc hai danh mục, có biến thể và phiếu nhập (test tự tạo phiếu nhập, không dựa vào dữ liệu có sẵn — `uc01test` hiện không có phiếu nhập). Sau khi xác nhận xóa một danh mục, kiểm tra danh mục cùng các dòng thành viên của nó đã biến mất, còn đầy đủ sản phẩm, biến thể, phiếu nhập và thành viên ở danh mục kia. Kiểm tra cả hai thứ tự commit khi thêm đồng thời với xóa.
- [ ] Kiểm tra mở trang với dữ liệu có danh mục 97, 31, 26 và 0 sản phẩm, thêm trường hợp bằng số lượng. Kiểm tra tìm và lọc từng khung, nút chọn tất cả trên một trang, gỡ đúng sản phẩm đã chọn, phân trang khi gỡ hết dòng cuối trang, và điều hướng khi danh mục đang mở vừa bị xóa.
- [ ] Chạy bộ kiểm thử UC-17 và hồi quy Catalog liên quan đến danh sách/tìm kiếm storefront. Sản phẩm còn danh mục khác tiếp tục xuất hiện trong nhóm đó. Sản phẩm đang bán vừa mất danh mục cuối vẫn tìm thấy trong luồng tìm kiếm chung. Kiểm tra liên kết danh mục đã xóa, làm mới cache sau commit và hồi quy xóa Bộ sưu tập theo quy tắc hiện hành.
- [ ] Kiểm tra thủ công giao diện desktop và màn hình hẹp (Claude). Xác nhận kịch bản xóa chạy được trên DB đã nâng cấp tại chỗ.

## Điểm mặc định đề xuất [GD]

- [GD] Khi mở trang lần đầu hoặc danh mục đang chọn không còn trong kết quả lọc, chọn mục đầu tiên trong danh sách hiện tại. Nếu danh sách rỗng, để khung phải ở trạng thái hướng dẫn chọn danh mục.
- [GD] Khung sản phẩm mở với trạng thái **Tất cả** và **10 sản phẩm mỗi trang** theo mật độ mẫu B. Trang quay về 1 khi đổi danh mục hoặc bộ lọc sản phẩm.

## Quy ước comment UC

Giữ/cập nhật comment UC ngay trên các hàm: router `staff_taxonomy`, `staff_taxonomy_create`, `staff_taxonomy_edit`, `staff_taxonomy_delete`, `staff_taxonomy_detail`, `staff_taxonomy_products_add`, `staff_taxonomy_products_remove`; service `get_taxonomy_page`, `get_taxonomy_detail`, `create_taxonomy`, `rename_taxonomy`, `delete_taxonomy`, `add_taxonomy_products`, `remove_taxonomy_products`. Không gắn comment UC vào hàm phụ trợ.

## Kiểm chứng

Baseline 07/12/2026 (trước khi sửa, `UC01_TEST_DATABASE_URL` trỏ `uc01test`): `poetry run pytest -q -p no:cacheprovider tests` → 413 passed, 31 skipped, 10 errors. 10 lỗi do môi trường: 6 ca `tests/identity/test_uc03_logout.py` đòi `DATABASE_URL` của app trỏ `uc01test`; 4 ca UC-17 (`ac9`, `ac38`, `ac49[False/True]`) do fixture `received_product` cần phiếu nhập CONFIRMED mà `uc01test` không có.

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog/test_uc17_taxonomy.py tests/catalog/test_uc17_collection_banner.py
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: test UC-17 pass (trừ lỗi môi trường đã ghi, nếu chưa được khắc phục), toàn bộ `tests/` không có lỗi mới so với baseline, giao diện khớp ảnh mẫu B (trừ thanh trên portal theo D2).

Commit đề xuất: `feat(UC-17): trang Danh mục hai khung, cho xóa danh mục còn sản phẩm`

## Kết quả

Codex thực thi 07/12/2026, Claude kiểm chứng lại cùng ngày.

**File đã sửa:** `app/modules/catalog/{staff_router.py,service.py,repository.py,schemas.py,models/product.py}`; template `taxonomy.html`, `taxonomy_detail.html`, `_taxonomy_create.html`, mới `_taxonomy_category_workspace.html`, `_taxonomy_drawer.html`; `app/static/css/catalog-staff.css`, `app/static/js/staff-taxonomy.js`; `infra/postgres/init.sql` (chỉ FK CASCADE); spec UC-17, UC-10, UC-11; 7 sơ đồ sequence ở mục 1; `tests/catalog/test_uc17_taxonomy.py`. Thêm `docs/design/danh-muc-nhan-vien/b-loc-nhanh-thao-tac-hang-loat.png` và plan này.

**DDL tại chỗ (Claude):** `uc01test` và `sobieDB` đã đổi `product_category_product_category_category_key_fkey` sang `ON DELETE CASCADE` trong một transaction; số dòng `catalog.product_category` trước/sau không đổi (200/200 và 203/203).

**Kiểm thử (Claude chạy lại, `UC01_TEST_DATABASE_URL` → `uc01test`):**

| Lệnh | Kết quả |
|---|---|
| `pytest tests/catalog/test_uc17_taxonomy.py tests/catalog/test_uc17_collection_banner.py` (Codex) | 65 passed |
| `pytest tests` | 424 passed, 31 skipped, 6 errors — đều là 6 ca UC-03 môi trường của baseline; 4 lỗi UC-17 baseline đã hết nhờ fixture `received_product` tự tạo phiếu nhập |

| AC | Test |
|---|---|
| 12 | `test_uc17_ac12_deletes_only_category_and_its_links` |
| 13 | `test_uc17_ac13_restricts_collection_delete_with_products` |
| 23 | `test_uc17_ac23_concurrent_add_and_delete[add/delete]` |
| 42–49 | các test `test_uc17_ac42…ac49` cập nhật theo URL hai khung và mặc định `count_desc` |
| 58 | `test_uc17_ac58_categories_default_to_descending_counts` |
| 59 | `test_uc17_ac59_filters_each_category_pane_independently` |
| 60 | `test_uc17_ac60_lists_ten_products_and_clamps_after_removal` |
| 61 | `test_uc17_ac61_selects_page_and_removes_only_checked_products` |

**Giao diện:** Claude mở trang thật trên app dev (`sobieDB`, tài khoản nhân viên seed) ở 1600 px và 390 px: bố cục hai khung khớp ảnh mẫu B, mặc định Phụ kiện (97) đứng đầu, chọn danh mục, chip Đang bán, menu ⋯ (Đổi tên / Xóa danh mục), thanh "Đã chọn N sản phẩm · Bỏ chọn · Gỡ khỏi danh mục", ô đầu bảng trạng thái một phần, phân trang số đều chạy; màn hình hẹp xếp danh mục lên trên. Thanh trên portal giữ nguyên theo D2.

**Giới hạn còn lại:** hợp đồng API v2.5 trên Drive vẫn ghi quy tắc chặn xóa cũ (D4). Sản phẩm trong khung phải sắp theo tên (như trước), ảnh mẫu sắp theo mã — plan không quy định. Chưa có thao tác xóa/gỡ thật trên `sobieDB` (chỉ chạy trên `uc01test`).

**Câu hỏi mở [GD] còn lại:** hai mặc định ở mục "Điểm mặc định đề xuất" (đã ghi vào UC-17 là `[GD-6]`, `[GD-7]`).
