# Plan — Đưa tồn kho và giá vốn về bảng `catalog.variant`, bỏ `inventory.stock`

Ngày 06/12/2026. Trạng thái: **dev đã duyệt 06/12/2026** (duyệt mọi [GD] theo đề xuất: GD-S1 làm trước plan danh mục, GD-S2 7 hàm facade như bảng mục 2, GD-S5 vẽ lại `specs/diagrams/module-table-service.svg`; GD-S3, GD-S4 đã chốt). Thứ tự: plan này chạy trước, Claude kiểm chứng xong mới chạy `staff-taxonomy-nn.md`.

## Dev yêu cầu

- "Tôi không đồng ý tạo riêng bảng stock chỉ để đáp ứng system architect. Hãy bỏ giá trị số lượng vào bảng variant" (trả lời GD-15 của plan `staff-taxonomy-nn.md`).
- Dev chốt thêm qua câu hỏi:
  - **Cả số lượng và giá vốn** về `catalog.variant` (đúng ERD gốc trước 20/11/2026), xóa bảng `inventory.stock`.
  - Module khác ghi tồn kho **qua `catalog/facade.py`**; chỉ catalog đọc/ghi `catalog.variant` (giữ luật AGENTS.md §2).
  - Làm theo **plan riêng** này, không gộp vào plan danh mục.
- Trang Tồn kho (UC-39) không thêm cột Danh mục.

## Đã kiểm tra

1. **Lệch source of truth**: quyết định 20/11/2026 ("tồn kho và giá vốn chuyển sang `inventory.stock`, chỉ module inventory ghi") bị đảo. Specs đã sửa theo dev (mục "Specs đã sửa").
2. **DB** `infra/postgres/init.sql`:
   - `catalog.variant` dòng 203–211: chưa có cột tồn kho.
   - `inventory.stock` dòng 299–304: `stock_variant_key` UNIQUE, `stock_quantity ≥ 0`, `stock_cost_price ≥ 0`.
3. **Lỗi đang có**: không có code nào tạo dòng `inventory.stock` khi tạo biến thể mới (không trigger, không lời gọi). Biến thể tạo trên portal không có dòng tồn kho, nên trang Tồn kho trả 503 "Thiếu dòng tồn kho" (đã thấy khi chụp sidebar sáng nay). Đưa cột về `variant` với mặc định 0 sẽ hết lỗi này.
4. **Code đọc/ghi `inventory.stock`** (`inventory/repository.py`):
   - `find_stock_quantities` (21), `lock_stock_quantities` FOR SHARE (32), `lock_stock_for_update` (44), `restore_variant_stock` (58), `deduct_variant_stock` (72), `cost_price_for_variant` (86), `get_stocks` (280), `update_stock` (290), `get_low_stock` (312). ORM `inventory/models` có lớp `Stock`.
   - `inventory/service.py`: `_locked_stocks` (189), `confirm_receipt` (196, tính giá vốn bình quân dòng 217–220), `list_stock` (231), `get_stock` (255), `get_stock_for_cart_merge` (260), `lock_stock_for_order` (264), `restore_failed_delivery_stock` (270), `deduct_stock` (279), `get_cost_price` (284), `get_low_stock` (289).
5. **Module khác gọi tồn kho của inventory**:
   - `catalog/service.py` dòng 44–45, 222, 324, 429: `inventory.facade.get_stock`.
   - `ordering/service.py` dòng 29–30: `inventory_facade.get_stock`, `inventory_service.lock_stock_for_order`, `deduct_stock`, `get_cost_price`.
   - `ordering/cancellation_service.py:13`: `inventory_service.restore_failed_delivery_stock`.
   - `shopping/service.py` dòng 20–21: `inventory_facade.get_stock`, `get_stock_for_cart_merge`.
   - `reporting/service.py:14`: `inventory.get_low_stock` (và `get_purchase_totals`, không đổi).
6. **Seed** `infra/postgres/seed.sql`: `INSERT INTO inventory.stock` dòng 161, 2506, 2705, 2713; `JOIN inventory.stock` dòng 2658, 2863; `UPDATE inventory.stock` dòng 2964.
7. **Test** dùng `inventory.stock`: `tests/conftest.py`, `tests/identity/test_uc02_login.py`, `tests/inventory/test_uc34_confirm_receipt.py`, `tests/ordering/test_uc22_cancellation.py`, `tests/reporting/conftest.py`, `tests/reporting/test_uc37_dashboard.py`.
8. **Sequence** nhắc tồn kho: `docs/sequence/catalog/get-home.md`, `catalog/get-product-detail.md`, `inventory-n14.md`, `ordering/customer-orders.md`, `reporting/uc-37-get-dashboard.md`, `shopping/cart-drawer.md`, `shopping/wishlist-drawer.md`.

## Specs đã sửa

18 file; `inventory.stock`, `stock_quantity`, `stock_cost_price` chỉ còn trong History và ghi chú "đã bỏ".
- **Data model:** `data_model_v2.dbml` v2.22 (thêm `variant_quantity`, `variant_cost_price` có CHECK; bỏ `inventory.stock`, Ref và TableGroup), `data_model_v2.md` (3 khối mermaid, bảng cột), `entity_diagram_v2.md` v2.6.
- **Catalog:** UC-09 v15, UC-10 v18, UC-11 v15, UC-12 v19 (nhãn "Hết hàng" đọc `variant_quantity` trong catalog, bỏ phụ thuộc inventory); UC-14 v19 (Main 5, luồng xóa, E5, E6, AC-15, 16, 32); UC-15 v20.
- **Inventory:** UC-34 v12 (khóa phiếu → sản phẩm → biến thể, AC-15), UC-35 v6 (bước 4, 4a, E2, E4, AC-10), UC-39 v6 (GD Danh mục đóng: không thêm cột).
- **Ordering / shopping:** UC-19 v19, UC-20 v18, UC-18 v19: kiểm tra, trừ tồn và đọc giá vốn qua facade catalog.
- **README** (dòng mới "Tồn kho và giá vốn", bỏ cột "màu" cũ ở dòng UC-39) và **BR-GIAIDOAN1** v51 (ràng buộc BR-005 mới).

Cần dev xem lại:
- AC viết lại vì trước đây kiểm tra trực tiếp dòng stock: UC-14 AC-15 (điểm lỗi chuyển sang service wishlist), UC-15 AC-15/16, UC-35 E4/AC-10.
- ~~[GD-S4]~~ **Dev chốt 06/12/2026: bỏ UC-35 E4 và AC-10** (`order_detail_variant_key` là khóa ngoại `ON DELETE RESTRICT`, `init.sql` dòng 413). Đã sửa UC-35 v7. Không có test nào tham chiếu AC này.
- **[GD-S5]** `specs/diagrams/module-table-service.svg` vẫn vẽ bảng `stock` và các hàm `*_stock()` dưới inventory. Agent không sửa SVG này. Cần vẽ lại cho khớp.

## Thiết kế

### 1. Dữ liệu (sửa thẳng `init.sql`, `seed.sql`, không migration)

- `catalog.variant` thêm:
  - `variant_quantity int NOT NULL DEFAULT 0 CHECK (variant_quantity >= 0)`
  - `variant_cost_price numeric(12,0) NOT NULL DEFAULT 0 CHECK (variant_cost_price >= 0)`
- Xóa bảng `inventory.stock`.
- `seed.sql`: các `INSERT INTO inventory.stock` đổi thành `UPDATE catalog.variant SET variant_quantity = …, variant_cost_price = …`; các `JOIN`/`UPDATE inventory.stock` đổi sang cột của `catalog.variant`. Giữ nguyên số liệu tồn và giá vốn hiện có.
- ORM: thêm 2 field vào `catalog/models` lớp `Variant` (kiểu `int`, `Decimal`, `server_default`, `CHECK`); xóa lớp `Stock` khỏi `inventory/models`.

### 2. Catalog sở hữu tồn kho, mở hàm qua facade

Thêm vào `catalog/repository.py` → `catalog/service.py` → `catalog/facade.py` (facade gọi `service.ham(...)`, không `from .service import`):

| Hàm facade | Thay cho | Ghi chú |
|---|---|---|
| `get_stock(db, variant_keys) -> dict[UUID, int]` | `inventory.facade.get_stock` | Đọc, không khóa |
| `lock_stock(db, variant_keys, *, mode)` → `{key: {"quantity", "cost_price"}}` | `lock_stock_quantities` (SHARE), `lock_stock_for_update`, `_locked_stocks` | Khóa dòng `catalog.variant` theo `variant_key ASC`; `mode="share"` cho gộp giỏ, `"update"` cho đặt hàng và xác nhận phiếu |
| `deduct_stock(db, variant_key, quantity)` | `deduct_variant_stock` | `UPDATE … WHERE variant_quantity >= :q`, không đủ thì báo lỗi như hiện tại |
| `restore_stock(db, variant_key, quantity) -> bool` | `restore_variant_stock` | Cộng lại tồn, giá vốn không đổi |
| `get_cost_price(db, variant_key)` | `cost_price_for_variant` | Ordering chốt `order_detail_cost_price` |
| `set_stock(db, variant_key, *, quantity, cost_price)` | `update_stock` | Inventory gọi sau khi tự tính giá vốn bình quân ở UC-34 |
| `get_low_stock(db, threshold) -> dict[UUID, int]` | `inventory.repository.get_low_stock` | Reporting dùng |

- `list_inventory_variants` (đã có trong catalog facade, dòng 98) trả thêm `quantity` để UC-39 không phải gọi lần hai.
- Catalog bỏ `from app.modules.inventory.facade import get_stock`: tự đọc cột của mình, bớt một phụ thuộc chéo.
- Quy tắc nghiệp vụ (tính giá vốn bình quân gia quyền khi nhập, hoàn kho UC-35, ngưỡng tồn thấp 5) **vẫn ở inventory**; catalog chỉ cung cấp đọc/ghi nguyên tử trên cột.

### 3. Inventory, ordering, shopping, reporting

- `inventory/repository.py`: xóa 9 hàm ở mục "Đã kiểm tra" 4; `inventory/service.py` gọi `catalog.facade` cho mọi thao tác tồn kho, cùng `db` session.
- UC-34 `confirm_receipt`: thứ tự khóa phiếu → sản phẩm → biến thể giữ nguyên; khóa biến thể bằng `catalog.facade.lock_stock(..., mode="update")` (thay khóa riêng dòng stock), tính giá vốn mới rồi `set_stock`.
- `inventory/facade.py`: bỏ `get_stock`; giữ `has_confirmed_receipt`, `restore_failed_delivery_stock` (logic UC-35, bên trong gọi `catalog.facade.restore_stock`).
- `ordering/service.py`, `ordering/cancellation_service.py`, `shopping/service.py`, `reporting/service.py`: đổi lời gọi tồn kho sang `catalog.facade` / `inventory.facade`, **không** import `inventory.service` cho tồn kho nữa. Việc này xóa bớt các dòng tồn đọng ở AGENTS.md §6 (`ordering/service.py → inventory.service`, `shopping/service.py → inventory.service`); cập nhật lại §6 khi xong.

### 3b. Trang biến thể (UC-15)

- `catalog/templates/staff/edit.html`: thay 2 dòng "chưa tích hợp" (145, 184) bằng cột Tồn kho chỉ xem (`variant_quantity`) và form tạo biến thể hoạt động thật.

### 4. Sequence diagram

- Cập nhật 7 file ở mục "Đã kiểm tra" 8: participant `inventory` / bảng `inventory.stock` đổi thành `catalog.facade` / `catalog.variant`.
- Thêm hoặc cập nhật sequence xác nhận phiếu nhập (UC-34), hoàn kho (UC-35), đặt hàng (UC-19) nếu chưa có file riêng.

### 5. Test (chỉ theo AC)

- Sửa fixture ở 6 file test mục "Đã kiểm tra" 7: tạo/đọc tồn kho qua cột `catalog.variant`.
- Chạy lại toàn bộ test theo AC của UC-14, 15, 19, 22, 24, 34, 35, 37, 39 và cart/wishlist; không thêm test ngoài AC. Test kiểm tra kỹ thuật (biến thể mới có tồn 0, không còn 503) để trong `.artifact/`.

## Thứ tự với plan khác

1. Chờ luồng "thứ tự bộ sưu tập trang chủ" (thay đổi chưa commit ở catalog) commit xong.
2. **Làm plan này trước** `staff-taxonomy-nn.md`: plan danh mục tạo biến thể cùng sản phẩm. Khi tồn kho đã nằm ở `variant` với mặc định 0 thì bước đó không phải khởi tạo `inventory.stock`. [GD-S1]
3. Hai plan cùng sửa `catalog/repository.py`, `service.py`, `facade.py`, `seed.sql`, nên làm tuần tự, không song song.

## Các bước thực hiện (Codex)

Prompt giao Codex phải ghi rõ: **không dùng skill superpowers và gitnexus; không git commit/push**.

1. Đọc specs đã dev duyệt: data model, UC-14, 15, 34, 35, 39 và các UC ordering liên quan.
2. `init.sql`, `seed.sql`, ORM `Variant`; xóa `Stock`; tạo lại DB dev.
3. Catalog: repository → service → facade theo bảng mục 2.
4. Inventory: bỏ hàm stock, gọi catalog facade; giữ logic giá vốn bình quân và UC-35.
5. Ordering, shopping, reporting: đổi lời gọi; cập nhật AGENTS.md §6.
6. Sequence diagram mục 4.
7. Sửa fixture/test; chạy toàn bộ `pytest`.
8. Claude kiểm chứng: trang Tồn kho không còn 503, xác nhận phiếu nhập cộng tồn và đổi giá vốn đúng, đặt đơn COD trừ tồn, hủy đơn cộng lại, dashboard hiện tồn thấp. Báo dev quyết định commit.

## Câu hỏi mở (chờ dev)

- **[GD-S1]** Làm plan này trước plan danh mục `staff-taxonomy-nn.md`.
- **[GD-S2]** Hàm facade đặt tên và gom như bảng mục 2 (7 hàm). Logic tính giá vốn bình quân giữ ở inventory, catalog chỉ ghi giá trị.
- ~~[GD-S3]~~ Không còn là câu hỏi: UC-15 Main 1 (từ trước) đã yêu cầu bảng biến thể hiện tồn kho chỉ xem. Code hiện để chữ "chưa tích hợp" ở `catalog/templates/staff/edit.html` dòng 145 ("Tạo biến thể cần inventory khởi tạo tồn kho") và 184 ("Tồn kho chỉ xem"). Plan này **bổ sung**: hiện `variant_quantity` chỉ xem trong bảng biến thể và bật lại chức năng tạo biến thể (không cần khởi tạo dòng tồn kho nữa).

## Kết quả (Codex thực thi 06/12/2026, Claude kiểm chứng)

**Đã làm:** tồn kho và giá vốn nằm trên `catalog.variant`, bỏ `inventory.stock`. 7 hàm facade catalog (`get_stock`, `lock_stock`, `deduct_stock`, `restore_stock`, `get_cost_price`, `set_stock`, `get_low_stock`) cùng `invoice_variant_details`. Inventory, ordering, shopping, reporting gọi qua facade. Trang sửa sản phẩm hiện cột Tồn kho và tạo được biến thể. 15 sequence và `specs/diagrams/module-table-service.svg` đã cập nhật. AGENTS.md §6 còn 3 import chéo: `ordering → promotion.service`, `shipping → ordering.service`, `shopping → promotion.service`.

**Claude kiểm chứng:**

| Kiểm tra | Kết quả |
|---|---|
| `poetry run python -c "import app.main"` | OK |
| `poetry run pytest -q -p no:cacheprovider tests` | `151 passed, 31 skipped, 216 errors` — bằng baseline; 216 lỗi do thiếu DB `uc01test` |
| `.artifact/tests/test_stock_into_variant.py` (chạy với `PYTHONPATH=.`) | 3 passed |
| Không còn `inventory.stock`, `stock_quantity`, `stock_cost_price`, `models.Stock` trong `.py`, `.sql`, `.html` | 0 kết quả |
| Nạp `init.sql` + `seed.sql` vào DB tạm rồi xóa | Chạy hết không lỗi; 509 biến thể (332 còn hàng, 177 hết hàng, 61 tồn 1–5); mọi biến thể còn hàng có giá vốn > 0; không còn bảng `inventory.stock` |
| Import chéo module | Không còn import `inventory.service`, `catalog.service` từ module khác |
| `pyproject.toml`, `poetry.lock` | Không đổi |

**Lệch plan / ghi chú:**
- Sửa thêm ngoài danh sách: `infra/postgres/seed_catalog_demo.py` (seed demo còn ghi bảng cũ), `inventory/router.py`, template tồn kho, một số sequence và test promotion/shipping/shopping (mock chuyển sang facade mới).
- `lock_stock(mode="update")` khóa sản phẩm cha `FOR UPDATE` theo `product_key` rồi mới khóa biến thể, nên đặt hàng (UC-19/20) giờ cũng khóa sản phẩm cha, đúng specs UC-19.
- UC-34 vẫn xóa cache bằng `bump_catalog_version()` như trước, trong khi spec ghi `invalidate_product_list()` (lệch có sẵn, không thuộc plan này).
- [GD] UC-15 Q20 (chuẩn hóa tên size có ký tự ngoài chữ/số) vẫn mở; SKU không hợp lệ bị từ chối 409.

**Kiểm trên trình duyệt (06/12/2026, sau khi dev cho nạp lại DB dev từ `init.sql` + `seed.sql` + `inventory-support.sql`):**

| Luồng | Kết quả |
|---|---|
| UC-39 trang Tồn kho | 200, 20 dòng/trang (trước đây 503 "Thiếu dòng tồn kho") |
| UC-34 xác nhận PN-0005 | SP-0007-S 23 → 29, giá vốn 347.000 → 344.724; SP-0006-S 21 → 27, giá vốn → 344.556 (đúng bình quân gia quyền, ROUND_HALF_UP) |
| UC-19 đặt đơn COD `216T7CWD` | SP-0001-M 48 → 47, SP-0002-M 94 → 92; `order_detail_cost_price` chốt 1.000 và 150.000 |
| UC-22 khách hủy đơn | Tồn cộng lại 47 → 48, 92 → 94; đơn `CANCELLED` |
| UC-15 bảng biến thể | Có cột Tồn kho chỉ xem. SP-0001 (đã nhập kho) khóa form tạo biến thể (E7). SP-0003 Đang bán thêm size chưa giá bị chặn 409 đúng quy tắc. SP-0200 Ngừng bán tạo XS thành công, tồn 0 |
| UC-37 dashboard | "SKU tồn kho thấp" = 239 (177 hết hàng + 61 tồn 1–5 + 1 biến thể vừa tạo) |
| Log server | Không có lỗi |

**Chưa kiểm chứng:** test cần DB (`uc01test` chưa có trên máy); khóa đồng thời khi hai giao dịch cùng ghi một biến thể.
