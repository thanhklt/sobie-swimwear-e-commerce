# Issue #72 — Tạo danh mục không gán sản phẩm, chỉ chuyển sản phẩm cùng loại size

Dev chốt 11/12/2026 (cách A, "Cách A").

## Bối cảnh

Issue #72 ("fix bug tao danh muc sản phẩm") chỉ có ảnh: popup "Thêm danh mục", tên "Test", loại size "Giày (36–44)", báo "Size của biến thể không thuộc loại size của danh mục".

Claude tái hiện trên app dev (11/12/2026):
- Tạo danh mục SHOES không tick sản phẩm → thành công.
- Tick SP-0085 (Áo bơi, APPAREL) rồi tạo danh mục SHOES → 409 đúng như ảnh. Backend đang làm theo UC-17 AC-50/AC-69 (`CatalogService._move_category_products` kiểm size biến thể).

Nguyên nhân gốc là nghiệp vụ: danh mục quyết định loại size của sản phẩm, mỗi sản phẩm có đúng 1 danh mục và được gán khi tạo sản phẩm (UC-14). Popup tạo danh mục cho tick cả sản phẩm khác loại size nên nhân viên dễ chọn nhầm (sản phẩm đã tick có thể bị cuộn khuất).

## Quyết định đã chốt (dev, 11/12/2026)

- Q1. Popup "Thêm danh mục" chỉ còn **Tên** và **Loại size**. Không còn danh sách chọn sản phẩm; tạo danh mục luôn ra danh mục rỗng.
- Q2. Vẫn cho **chuyển sản phẩm sang danh mục khác** qua ngăn "+ Chuyển sản phẩm" của danh mục đã có (UC-17 luồng 2d), nhưng chỉ với sản phẩm **cùng loại size**.
- Q3. "Cùng loại size" xác định theo **loại size của danh mục hiện tại** của sản phẩm (APPAREL→APPAREL, SHOES→SHOES, FREE→FREE), kể cả sản phẩm chưa có biến thể.
- Bộ sưu tập giữ nguyên: popup "Thêm bộ sưu tập" vẫn có danh sách chọn sản phẩm và các bộ lọc; ngăn "+ Chọn sản phẩm" giữ nguyên.

## Việc cần làm

### 1. Spec — `specs/use-cases/catalog/UC-17-manage-taxonomy.md`

- Main Flow bước 3: tách rõ popup Danh mục (ô tên + loại size, không có danh sách sản phẩm, tạo danh mục rỗng) và popup Bộ sưu tập (giữ mô tả danh sách sản phẩm, tìm theo tên/mã, lọc danh mục hiện tại, lọc bộ sưu tập, "Chưa thuộc bộ sưu tập nào"). Bỏ câu "Sản phẩm được chọn sẽ chuyển từ danh mục cũ".
- Bước 5: bỏ phần kiểm tra/chuyển sản phẩm khi tạo danh mục; giữ cho bộ sưu tập.
- Bước 6 (giữ dữ liệu khi lỗi): với danh mục giữ tên và loại size; "các sản phẩm đã chọn" chỉ áp cho bộ sưu tập.
- Luồng 2d: ngăn "+ Chuyển sản phẩm" chỉ liệt kê sản phẩm thuộc danh mục **khác** có **cùng loại size** với danh mục đích; bộ lọc danh mục trong ngăn chỉ gồm các danh mục cùng loại size (trừ danh mục đích). Trong giao dịch, kiểm tra loại size của danh mục hiện tại của mọi sản phẩm; có sản phẩm khác loại → từ chối toàn bộ (409). Giữ kiểm tra size biến thể như lớp bảo vệ.
- AC:
  - AC-48 → "Popup thêm danh mục chỉ có tên và loại size": popup có ô tên, loại size, Hủy/Escape không lưu; không có danh sách hay bộ lọc sản phẩm.
  - AC-49 → "Tạo danh mục rỗng": tạo danh mục, sau commit xóa cache, chuyển về trang hai khung với khóa danh mục mới và giữ điều kiện lọc; danh mục có 0 sản phẩm.
  - AC-50 → ghi "(bỏ: tạo danh mục không còn chọn sản phẩm, 11/12/2026)". Trường hợp rollback của bộ sưu tập đã có ở AC-56.
  - AC-51 → giữ tên và loại size khi tên trùng/trống/quá dài (bỏ phần checkbox).
  - AC-52, AC-53 → chuyển sang **popup thêm bộ sưu tập** (đổi "popup thêm danh mục" → "popup thêm bộ sưu tập", "Tạo danh mục" → "Tạo bộ sưu tập"; bỏ ý "giữ liên kết bộ sưu tập hiện có" nếu không còn hợp lý — giữ ý "không đổi danh mục/bộ sưu tập cũ" như AC-55).
  - AC-54: bỏ cụm "hoạt động như popup Danh mục", mô tả trực tiếp (tham chiếu AC-52/AC-53).
  - AC-37: Given ghi rõ các sản phẩm thuộc danh mục khác **cùng loại size**.
  - AC-69 → "Từ chối chuyển lô có sản phẩm thuộc danh mục khác loại size": lô có một sản phẩm thuộc danh mục APPAREL và một thuộc danh mục SHOES, chuyển tới danh mục SHOES → 409, không chuyển sản phẩm nào, không xóa cache.
  - Thêm **AC-70: Ngăn chuyển sản phẩm chỉ liệt kê sản phẩm cùng loại size** — Given danh mục SHOES đang chọn, có sản phẩm thuộc danh mục SHOES khác, APPAREL và FREE; When mở "+ Chuyển sản phẩm"; Then chỉ hiện sản phẩm thuộc danh mục SHOES khác, bộ lọc danh mục chỉ có danh mục SHOES khác.
- Lịch sử phiên bản: thêm `v27 (2026-12-11)`: Issue #72 — popup thêm danh mục bỏ chọn sản phẩm; chuyển danh mục chỉ cho sản phẩm cùng loại size (theo danh mục hiện tại).
- Kiểm tra `specs/` còn chỗ nào mô tả "tạo danh mục kèm sản phẩm" (BR, entity, diagram) — nếu có, **báo lại**, không tự sửa ngoài UC-17.

### 2. Backend — `app/modules/catalog/`

| File | Thay đổi |
|---|---|
| `schemas.py` | `CategoryCreateForm` bỏ trường `product_key` (giữ lớp, kế thừa `CategoryEditForm`). Body có `product_key` thừa thì bị bỏ qua như mặc định Pydantic. |
| `service.py` `create_taxonomy` | Chỉ đọc/kiểm tra `product_key` khi `kind == "collections"`; nhánh danh mục chỉ kiểm tên trùng rồi `insert_category`. Bỏ gọi `_move_category_products` ở đây. Cập nhật comment UC nếu đổi bước. |
| `service.py` `get_taxonomy_page` | Chỉ nạp `creation_products`, `creation_collections` và memberships khi `kind == "collections"`; với danh mục đặt rỗng (không truy vấn thừa). `creation_categories` vẫn cần cho popup bộ sưu tập; danh sách `categories` cho ngăn chuyển vẫn giữ. |
| `service.py` `get_taxonomy_candidates` | Với danh mục: lấy `item` từ `_require_taxonomy_item` và truyền `size_type=item.category_size_type` xuống repository. Nếu `query.category_key` là danh mục khác loại size thì trả danh sách rỗng (điều kiện SQL tự lo). |
| `repository.py` `search_taxonomy_products` | Thêm tham số `size_type: str | None = None`; khi `candidates` và `size_type` có giá trị, thêm điều kiện `models.Category.category_size_type == size_type` (bảng `Category` đã join ở nhánh candidates — đảm bảo điều kiện nằm sau join, hoặc dùng subquery/exists). ORM `select`, không SQL thuần. |
| `repository.py` | Thêm hàm đọc loại size danh mục hiện tại của các sản phẩm, ví dụ `product_category_size_types(db, keys) -> set[str]` (join `Product` ↔ `Category`). |
| `service.py` `_move_category_products` | Trước kiểm size biến thể: lấy loại size danh mục hiện tại của `keys`; nếu có loại ≠ `size_type` đích → `CatalogError("Chỉ chuyển được sản phẩm thuộc danh mục cùng loại size", 409, errors={"product_key": ...})` `[GD-1]`. Giữ kiểm tra `variant_size_names` hiện có. Vẫn chạy trong cùng giao dịch và khóa `_lock_category_sizes` như cũ. |
| `staff_router.py` `staff_taxonomy_create` | `repeated=("product_key",)` chỉ cần cho bộ sưu tập; giữ nếu `_submit` dùng chung, miễn danh mục không vỡ. Không đổi đường dẫn/route name. |

### 3. Giao diện

- `templates/staff/_taxonomy_create.html`: khi **không** phải bộ sưu tập, popup chỉ render header, thông báo lỗi chung, ô tên, select loại size và footer (Hủy / "Tạo danh mục"). Không render tiêu đề "Chọn sản phẩm…", bộ lọc, danh sách, `category-selection-count`, lỗi `product_key`. Giữ `id="category-create-dialog"`, `id="category-create-form"`, `data-category-create-open/close`, `data-reopen` để JS và test cũ dùng được. Popup danh mục nhỏ gọn theo cùng kiểu với dialog "Sửa danh mục" (`category-action-dialog` trong `_taxonomy_workspace.html`: nhãn, ô, nút) `[GD-2]`; popup bộ sưu tập giữ nguyên giao diện hiện tại.
- `app/static/js/staff-taxonomy.js` (khối `createDialog`): không lỗi khi popup không có ô tìm/bộ lọc/danh sách (guard `null` cho `search`, `category`, `collection`, `category-product-matches`, `category-products-empty`, `category-selection-count`); mở/đóng/Escape/`data-reopen` vẫn chạy cho cả hai loại.
- `templates/staff/_taxonomy_drawer.html`: với danh mục, option bộ lọc chỉ gồm danh mục khác `key` **và** cùng `size_type` với mục đang chọn (`selected_item.size_type` hoặc truyền thêm biến vào context nếu template không có sẵn). Bộ sưu tập giữ nguyên.
- `_taxonomy_candidates.html`: không cần đổi.
- CSS (`app/static/css/…` của trang taxonomy): chỉ chỉnh nếu popup danh mục rút gọn bị vỡ bố cục (chiều cao cố định, khoảng trắng thừa). Không đổi giao diện popup bộ sưu tập.

### 4. Sequence — `docs/sequence/catalog/`

Cập nhật theo logic mới (AGENTS.md §5):
- `post-staff-taxonomy-create.md`: danh mục không còn nhánh chuyển sản phẩm.
- `get-staff-taxonomy.md`: chỉ nạp danh sách sản phẩm cho popup khi là bộ sưu tập.
- `get-staff-taxonomy-candidates.md`: danh mục lọc theo loại size của danh mục đích.
- `post-staff-taxonomy-products-add.md`: thêm bước kiểm loại size danh mục hiện tại trước khi chuyển.

### 5. Test AC — `tests/catalog/test_uc17_taxonomy.py`

Sửa test cùng lúc với code, test theo AC mới, không làm yếu assert ngoài phạm vi thay đổi:
- AC-48: popup danh mục có ô tên + select `size_type`; **không** có `id="category-product-search"`, `id="category-product-filter"`, `id="category-collection-filter"`, và không có `name="product_key"` trong `category-create-form`.
- AC-49: bỏ tham số `with_products`; tạo danh mục rỗng, giữ các assert về redirect, `created=1`, `category_key`, giữ filter, cache `DEL` một lần. Sản phẩm không bị đổi danh mục kể cả khi body gửi kèm `product_key` (1 assert, vì đây là hệ quả trực tiếp của AC-49 mới).
- AC-50: xóa test (AC đã bỏ).
- AC-51: bỏ gửi/assert checkbox; assert giữ tên và loại size đã chọn (`selected`) cùng lỗi theo trường.
- AC-52, AC-53: đổi sang trang/popup bộ sưu tập (`COLLECTIONS`), giữ logic assert memberships, option "Chưa thuộc bộ sưu tập nào", `data-categories`/`data-collections`. Kiểm tra id phần tử trong popup bộ sưu tập (cùng template nên có thể giữ id `category-…`).
- AC-37: bảo đảm sản phẩm nguồn và danh mục đích cùng loại size (fixture mặc định APPAREL).
- AC-69: dựng lô một sản phẩm thuộc danh mục APPAREL + một thuộc danh mục SHOES (tạo danh mục SHOES bằng `taxonomy.create(..., size_type="SHOES")` và biến thể size 36 hợp lệ), chuyển tới danh mục SHOES mới → 409, thông báo mới, không chuyển, không `DEL`.
- AC-70 (mới): danh mục SHOES đích; sản phẩm ở danh mục SHOES khác, APPAREL, FREE; gọi endpoint candidates (`staff_taxonomy_candidates`) → chỉ sản phẩm SHOES xuất hiện; trang danh mục đích render option lọc chỉ gồm danh mục SHOES khác.
- Các test AC-23, AC-38, AC-41, AC-42 (kind categories) phải vẫn pass; nếu vỡ vì dữ liệu khác loại size thì sửa dữ liệu test cho cùng loại, không đổi ý AC.
- Test kiểm code ngoài AC (nếu cần) đặt trong `.artifact/`, không đặt trong `tests/`.

## Câu hỏi mở `[GD]`

- `[GD-1]` Câu báo lỗi khi chuyển lô có sản phẩm khác loại size: "Chỉ chuyển được sản phẩm thuộc danh mục cùng loại size" (không liệt kê mã SP, vì ngăn đã lọc sẵn).
- `[GD-2]` Popup "Thêm danh mục" rút gọn theo kiểu dialog "Sửa danh mục" (nhỏ, chỉ hai ô).
- `[GD-3]` Body tạo danh mục gửi kèm `product_key` (client cũ) bị bỏ qua im lặng, không báo lỗi.

## Ràng buộc cho Codex

- Đọc `AGENTS.md`, `specs/use-cases/catalog/UC-17-manage-taxonomy.md` trước khi sửa.
- **Không dùng skill superpowers và gitnexus.**
- Không commit, push, đổi nhánh. Không động DB/Docker, `infra/`, `.env`, dependency.
- Giữ 3 tầng Route → Service → Repository; không import chéo module ngoài `facade.py`. ORM `sqlmodel`, không `sqlalchemy.text`.
- Chỉ sửa file liệt kê ở trên; buộc sửa file khác thì ghi lý do trong báo cáo. Giữ comment/docstring không liên quan.
- Working tree đang có nhiều thay đổi chưa commit của dev ở các module khác (ordering, reporting, shipping…): **không đụng, không revert**.
- Gặp điểm mơ hồ hoặc mâu thuẫn spec: ghi `[GD]` trong báo cáo, chọn phương án ít thay đổi nhất.

## Kiểm chứng

Cần `UC01_TEST_DATABASE_URL` trỏ DB `uc01test` (lấy `DATABASE_URL` trong `.env`, đổi `postgresql+asyncpg://` → `postgresql://`, `/sobieDB` → `/uc01test`).

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog/test_uc17_taxonomy.py tests/catalog/test_uc17_collection_banner.py
poetry run pytest -q -p no:cacheprovider tests/catalog
```

Đạt khi: test UC-17 pass (trừ lỗi môi trường đã biết: ca UC-17 cần phiếu nhập CONFIRMED trên `uc01test`); `tests/catalog` không có lỗi mới so với trước khi sửa. Claude kiểm lại trên app dev: popup "Thêm danh mục" chỉ còn tên + loại size; ngăn "+ Chuyển sản phẩm" của danh mục Giày chỉ hiện sản phẩm danh mục giày; chuyển thành công giữa hai danh mục cùng loại.

Commit đề xuất (chờ dev quyết định): `fix(catalog): bỏ chọn sản phẩm khi tạo danh mục, chỉ chuyển sản phẩm cùng loại size (#72)`
