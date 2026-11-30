# Plan: Bỏ thuộc tính màu khỏi data model, BR và các UC còn lại

> Dev yêu cầu 30/11/2026 (chat): "Sửa lại điểm lệch 1 ngay lập tức. Lập kế hoạch gọi codex làm". Q20 dev xác nhận 30/11/2026: SKU mới là `<mã SP>-<SIZE>`.
> Nhánh: `docs/bo-mau-data-model` (tạo từ `origin/main` ngày 30/11/2026).
> Người thực thi: Codex. Claude kiểm chứng.

## Goal

Đồng bộ `specs/` với quyết định "bỏ thuộc tính màu" (dev chốt 29/11/2026, đã áp dụng ở `infra/postgres/init.sql`, UC-12, UC-18). Ngày 29/11 dev để phần BR-GIAIDOAN1 và data model cho PR khác; plan này là PR đó.

Sau khi xong: biến thể = sản phẩm × size; không còn bảng `catalog.color`, cột `variant_color_key`; SKU `<mã SP>-<SIZE>`, ví dụ `SP-0001-M`.

## Context đã đọc

- `infra/postgres/init.sql` (main): không có `catalog.color`; `catalog.variant` có `CONSTRAINT variant_product_size_uq UNIQUE (variant_product_key, variant_size_key)`, `variant_id` CHECK `^SP-[0-9]{4}-[A-Z0-9]+$`; không có index (product, size) riêng.
- `docs/plans/pr25-review-fixes.md`: quyết định 29/11/2026 "Bỏ màu khỏi UC-12 và UC-18. BR-GIAIDOAN1 và data model để PR khác."
- `specs/use-cases/catalog/UC-12-view-product-detail.md` (đã bỏ màu, mẫu cách ghi: AC bỏ thì giữ số, ghi "(bỏ: không còn thuộc tính màu)").

## Quyết định áp dụng

- **Q20 (dev chốt 30/11/2026):** SKU biến thể `<mã SP>-<SIZE>`, `<SIZE>` bỏ dấu, viết hoa, bỏ khoảng trắng. Ví dụ `SP-0001-M`.
- **D1 `[GD]` Giữ số AC đã bỏ.** AC chỉ nói về màu thì giữ tiêu đề, ghi "(bỏ: không còn thuộc tính màu)" giống UC-12; AC có cả màu và size thì viết lại chỉ theo size. Lý do: tên test `test_ucXX_acN_*` ổn định.
- **D2 `[GD]` Giá theo size.** Mỗi size của sản phẩm chỉ còn 1 biến thể, nên giá theo size = giá của biến thể đó. Giữ `variant_sell_price` ở `catalog.variant`. Bỏ các câu "mọi màu cùng size dùng chung giá" và "ghi cùng giá cho mọi biến thể cùng product + size"; AC nào chỉ kiểm bất biến giữa các màu thì đánh dấu bỏ theo D1.
- **D3 `[GD]` Index.** Bỏ index thường `(variant_product_key, variant_size_key)` vì UNIQUE mới đã cùng cột (khớp init.sql).
- **D4 `[GD]` Lịch sử.** Dòng History / changelog cũ giữ nguyên (đó là lịch sử). Chỉ sửa nội dung hiện hành và thêm dòng History mới.
- **D5 `[GD]` Ngoài phạm vi.** Không sửa code, `infra/`, test. Code còn dấu vết màu (ô màu trên thẻ sản phẩm trang chủ: `app/modules/catalog/schemas.py` `colors`, `home_sample.py`, `templates/_partials/product_card.html`) để PR khác.
- **D6 `[GD]` Chỉ xử lý điểm lệch 1.** Không thêm changelog cho việc bỏ quốc gia, không xử lý `cart_merge_request`, `wishlist_item_added_at`, `product_promotion_status`, `account_id_counter` (điểm lệch 2–6).

## A. Thay đổi file

### A1. `specs/entity-model/data_model_v2.dbml` (nguồn chính, sửa trước)

| Vị trí | Thay đổi |
|---|---|
| Header "Mã tự nhiên" | `Biến thể : <mã SP>-<SIZE> (không có bộ đếm)`; dòng chuẩn hóa còn `<HỌ TÊN>, <SIZE>` |
| Header "Module" catalog | Bỏ `color` khỏi danh sách |
| `Table catalog.color` | Xóa bảng |
| `Table catalog.variant` | Xóa cột `variant_color_key`; note `variant_id`: `<mã SP>-<SIZE>`, ví dụ `SP-0001-M` (Q20, chốt lại 30/11/2026); note `variant_sell_price`: bỏ "ghi cùng giá cho mọi biến thể cùng product + size", ghi "giá bán của size này (UC-16)"; index UNIQUE còn `(variant_product_key, variant_size_key)` với note "mỗi size 1 biến thể"; xóa index thường `(variant_product_key, variant_size_key)` (D3); Note bảng thêm "[BO] variant_color_key, bảng catalog.color (bỏ thuộc tính màu, chốt 29/11/2026)" |
| `Ref` variant → color | Xóa |
| Bảng giá trị trạng thái | `variant.variant_status` INACTIVE: "Ngừng bán riêng biến thể (size) này" |
| `catalog.gallery` note | Giữ "Ảnh gắn theo sản phẩm" (bỏ vế "không theo màu" hoặc giữ, tùy câu còn nghĩa) |
| `ordering.invoice.invoice_snapshot_json` note | Bỏ "màu" khỏi danh sách trường chụp |
| `TableGroup catalog` | Bỏ `catalog.color` |
| CHANGELOG | Thêm `v2.19 — Bỏ thuộc tính màu (đã chốt 29/11/2026; Q20 chốt lại 30/11/2026)`, đánh số tiếp từ 102: xóa `catalog.color`; xóa `variant_color_key` và Ref; UNIQUE (product, size, color) → (product, size); bỏ index thường (product, size); SKU `<mã SP>-<SIZE>`; bỏ "màu" khỏi `invoice_snapshot_json`; TableGroup catalog |
| OPEN QUESTIONS Q20 | `[ĐÃ CHỐT, chốt lại 30/11/2026] SKU biến thể <mã SP>-<SIZE> (thay <mã SP>-<MÀU>-<SIZE> do bỏ thuộc tính màu).` |

### A2. `specs/entity-model/data_model_v2.md` (bản vẽ Mermaid, khớp DBML)

- Dòng đầu: "cập nhật ngày 30/11/2026".
- Khối quy ước: giống header DBML (SKU, chuẩn hóa, danh sách bảng catalog).
- Sơ đồ toàn hệ thống và sơ đồ catalog: xóa entity `COLOR`, cột `variant_color_key`, quan hệ `COLOR ||--o{ VARIANT`.
- Mục `### catalog.color`: xóa.
- Mục `### catalog.variant`: bảng cột và "Index / ràng buộc nhiều cột" khớp A1.
- `catalog.gallery`, `ordering.invoice`: khớp A1.
- Mọi câu khác trong file còn nói màu → sửa theo A1.

### A3. `specs/entity-model/entity_diagram_v2.md`

- Thuộc tính phân loại: bỏ "màu" và `catalog.color`.
- Variant: "một size của sản phẩm"; SKU `<mã SP>-<SIZE>`, ví dụ `SP-0001-M`; "Mỗi size chỉ 1 biến thể trong một sản phẩm"; giá bán: "giá theo size = giá của biến thể size đó; trống = size chưa có giá".
- Gallery: "ảnh gắn theo sản phẩm".
- Invoice snapshot: bỏ "màu".
- Mọi chỗ khác còn nói màu / color (kể cả sơ đồ nếu có).

### A4. `specs/business-requirements/BR-GIAIDOAN1.md`

Sửa các dòng: 27 (biến thể theo size), 67 (thuộc tính: giới tính, size, bộ sưu tập), 181, 185 (theo từng size), 199 (giá theo size; bỏ vế "cùng size khác màu" và câu "ERD hiện để giá ở biến thể ... cần điều chỉnh" vì mỗi size 1 biến thể), 204 ("vô hiệu hóa size/số lượng/thêm giỏ"), 205 ("ảnh gắn theo sản phẩm"), 222 (câu hỏi đã trả lời: giữ câu trả lời cũ, thêm "→ Bỏ màu (đã chốt 29/11/2026)"), 454 (giá vốn theo biến thể = size). Thêm ghi chú quyết định "Bỏ thuộc tính màu: biến thể = sản phẩm × size (đã chốt 29/11/2026)" ở phần quyết định đã chốt của BR-002. Thêm dòng History nếu file có mục History.

### A5. Use case

| File | Thay đổi |
|---|---|
| `catalog/UC-15-manage-variants.md` | Đổi tên "Quản lý biến thể theo size". Main Flow: chọn một hoặc nhiều size (bỏ danh sách màu); SKU `<mã SP>-<SIZE>`, ví dụ `SP-0001-M`. Alternative/Exception: bỏ điều kiện "chưa chọn màu"; trùng SKU sau chuẩn hóa tên size và vượt 60 ký tự vẫn giữ. AC theo D1: viết lại theo size (ví dụ "chọn size S, M" thay "màu Đỏ, Xanh và size S, M"), AC chỉ về màu thì đánh dấu bỏ. Storefront: "size ngừng bán hiển thị nhưng bị vô hiệu hóa". Cập nhật Quyết định đã chốt, History. |
| `catalog/UC-17-manage-taxonomy.md` | Bỏ quản lý màu (tác nhân, Main Flow, flow, AC, ghi chú); AC chỉ về màu đánh dấu bỏ theo D1. History. |
| `catalog/UC-16-manage-size-prices.md` | Theo D2: dòng 45, AC-2 (đánh dấu bỏ hoặc viết lại thành "giá lưu ở biến thể của size"), 159–160, 171 (tên UC-15), 190. Giữ dòng History v2 (D4). Thêm History. |
| `catalog/UC-14-manage-products.md` | Dòng 48, 441: "biến thể theo size"; dòng 267: "vô hiệu hóa size/số lượng/thêm giỏ". History. |
| `catalog/UC-10-browse-category.md` | Dòng 260: tên UC-15. History. |
| `inventory/UC-33-create-goods-receipt.md` | Dòng 22: "chọn biến thể (sản phẩm × size)". History. |
| `inventory/UC-39-view-stock.md` | Dòng 21, 23, 46, 160, 166: bỏ "màu" khỏi cột hiển thị. History. |
| `ordering/UC-19-place-order-cod.md`, `ordering/UC-20-place-order-qr.md` | Tên UC-15 trong Upstream UC. History. |
| `ordering/UC-21-track-order.md` | Dòng 21: "các dòng hàng (tên, size, số lượng, đơn giá)". History. |

Định dạng History: thêm một dòng `- vN (2026-11-30): bỏ thuộc tính màu, biến thể theo size.` theo đúng mẫu version kế tiếp của từng file.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. Không dùng skill superpowers và gitnexus.
- Chỉ sửa file trong mục A và mục "Kết quả" không được đụng. Không sửa code `app/`, `infra/`, `tests/`, `docs/sequence/`, `seed.sql` (tên sản phẩm có chữ "màu" là dữ liệu thật, giữ).
- Không commit, không push, không tạo nhánh.
- Giữ comment, cấu trúc, thứ tự mục không liên quan. Không viết lại câu không nói về màu.
- Gặp chỗ màu mà bỏ đi làm đổi nghiệp vụ ngoài D1–D4: không tự quyết, gắn `[GD]` tại chỗ và liệt kê trong báo cáo.

## Kiểm chứng

```bash
git grep -nE "màu|MÀU|[Cc]olor" -- specs ':!specs/diagrams/*.svg' ':!specs/diagrams/*.png'
git diff --stat
```

Đạt khi: mọi kết quả còn lại của lệnh grep chỉ nằm trong dòng History / CHANGELOG cũ, dòng ghi "(bỏ: không còn thuộc tính màu)", hoặc câu ghi quyết định bỏ màu; DBML, md, entity diagram khớp nhau và khớp `catalog.variant` trong `init.sql`; chỉ file mục A bị sửa (cộng file plan này).

Commit message đề xuất: `docs(specs): bỏ thuộc tính màu khỏi data model, BR và UC; SKU theo size`

## Câu hỏi mở [GD]

- D1–D6 ở trên.

## Kết quả

Codex thực thi 30/11/2026, Claude kiểm chứng cùng ngày.

- File đã sửa (14): BR-GIAIDOAN1, data_model_v2.dbml, data_model_v2.md, entity_diagram_v2.md, UC-10, UC-14, UC-15, UC-16, UC-17, UC-33, UC-39, UC-19, UC-20, UC-21. Không đụng `app/`, `infra/`, `tests/`.
- `git grep` màu/color trong `specs/`: 43 dòng còn lại, tất cả là History/CHANGELOG cũ, AC đánh dấu "(bỏ: không còn thuộc tính màu)", ghi chú `[BO]` hoặc câu ghi quyết định bỏ màu.
- `catalog.variant` trong DBML, md và init.sql khớp nhau: không còn `variant_color_key`, UNIQUE `(variant_product_key, variant_size_key)`, SKU `<mã SP>-<SIZE>`. Không còn bảng `catalog.color`.
- `git diff --check`: sạch.
- AC đánh dấu bỏ theo D1: UC-15 AC-3, AC-20; UC-16 AC-2; UC-17 AC-6, AC-15.
- Codex sửa thêm ngoài bảng A4/A5 nhưng trong file mục A: BR dòng 26 (phạm vi storefront), UC-10 AC-9 (dữ liệu theo màu).

### Câu hỏi mở [GD] mới

- UC-15 E4: tên size có ký tự ngoài `[A-Z0-9]` sau chuẩn hóa (ví dụ "2-XL") xử lý thế nào, vì CHECK của init.sql chỉ nhận `[A-Z0-9]+`.
- UC-15 E5: trước đây biến thể mới kế thừa giá của size đã có; nay mỗi size 1 biến thể nên size mới luôn chưa có giá, tức sản phẩm ACTIVE không thêm được size mới. Có cần luồng thêm size kèm giá khi sản phẩm đang bán không.
- UC-15 AC-17: dữ liệu kiểm nhánh SKU vượt 60 ký tự.
- Code còn ô màu trên thẻ sản phẩm trang chủ (D5), để PR khác.
