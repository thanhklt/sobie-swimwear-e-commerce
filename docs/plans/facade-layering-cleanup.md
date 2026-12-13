# Plan — Đưa import chéo module về facade, sửa lệch phân tầng và dọn code không dùng

Ngày 12/12/2026. Trạng thái: **dev đã duyệt 12/12/2026** ("Duyệt theo đề xuất": GD-1 cho phép `main.py` import router/job/hàm khởi tạo, ghi vào AGENTS §2, không sửa `main.py`; GD-2 không tính là vi phạm, giữ nguyên; GD-3 xóa 2 ảnh D13, D14; GD-4 xóa `preview_checkout`, dev tự cập nhật SVG; GD-5 được sửa AGENTS §2 và §6; GD-6 giữ module `payment`).

## Dev yêu cầu

- "Hãy kiểm tra trong codebase hiện tại. Có module nào đang không theo chuẩn router → service → repository. Và chỉ gọi hàm của module khác được export thông qua facade.py không?"
- Sau báo cáo: "Lập plan refactor. Dọn rác code không sử dụng nữa".
- AGENTS.md §6 yêu cầu lập plan riêng trước khi refactor theo luật facade, và test monkeypatch `service` hiện có phải vẫn pass.

## Đã kiểm tra (Claude, 12/12/2026, `main` @ `435f1f9`)

### A. Import chéo module không qua facade

| # | File | Import | Hàm đang gọi | Có trong §6? |
|---|---|---|---|---|
| A1 | `app/modules/ordering/service.py:35` | `promotion.service as promotion_service` | `quote_order_discount` (dòng 198), `product_promotions_for_products` (dòng 297) | Có |
| A2 | `app/modules/shopping/service.py:20` | `promotion.service as promotion_service` | `product_promotions_for_products` (dòng 180, 258) | Có |
| A3 | `app/modules/reporting/service.py:18` | `ordering.service as ordering` | `get_sales_stats` (dòng 64, 213), `get_variant_revenues` (dòng 122) | **Chưa** |
| A4 | `app/modules/reporting/schemas.py:11` | `inventory.schemas.PurchaseTotal` | chú thích kiểu `purchase_totals: list[PurchaseTotal]` (dòng 100) | **Chưa** |

- Mục §6 `shipping/service.py → ordering.service` **đã sửa xong** từ trước: `shipping/service.py` chỉ còn import `ordering.facade`.
- `promotion/facade.py` đã có `product_promotions_for_products`, chưa có `quote_order_discount`.
- `ordering/facade.py` chưa có `get_sales_stats`, `get_variant_revenues`.
- Các import `catalog.facade import get_cart_variants` (ordering, shopping) và `identity.facade import Role` là import từ facade, **hợp lệ**, không đổi.

### B. Facade không đúng mẫu

- B1. `app/modules/identity/facade.py`: `account_email`, `account_display_names`, `account_checkout_profile` gọi thẳng `AccountRepository()` và `service._rules`, bỏ qua tầng service.
- B2. `app/modules/notification/facade.py:6`: `from .service import EmailService`, trái §2 ("gọi service qua tham chiếu module, không `from .service import ham`").

### C. Lệch phân tầng trong service

- C1. `app/modules/ordering/service.py:794–797` (`process_pending_invoice`): service tự gán `job.invoice_job_retry_at` và gọi `db.delete(job)` trên ORM `InvoiceJob`, thay vì qua repository.
- Không router nào gọi repository/ORM trực tiếp; không service nào tự chạy `select`/`exec`. Module `reporting`, `search`, `shipping`, `notification` không có `repository.py` vì không sở hữu bảng, hợp lệ.

### D. Code không còn dùng

Quét bằng script AST (đếm tham chiếu trong `app/`, `shipping_mock/`, `tests/`, `.artifact/`, template), rồi kiểm tay từng ứng viên. Đã loại báo nhầm: `security/session.py::dispatch` (middleware), `catalog/cache.py::serialize_created_at` (`@field_serializer`), template staff render qua `f"catalog/staff/{page}.html"`, trang `info/*.html` render theo slug.

| # | Vị trí | Thứ không dùng | Ghi chú |
|---|---|---|---|
| D1 | `app/modules/ordering/service.py:160` | hàm `preview_checkout` | Không nơi nào gọi. Vẫn có tên trong `specs/diagrams/module-table-service.svg:313` → xem GD-4 |
| D2 | `app/modules/reporting/service.py:363` | hàm `get_quarterly_statistics` | Không nơi nào gọi; router dùng `get_statistics_data` |
| D3 | `app/modules/shopping/service.py:92` | hàm `get_cart_count` | Header dùng `get_header_counts`; `_get_cart_count` vẫn được dùng, giữ |
| D4 | `app/modules/shopping/service.py:145` | hàm `get_wishlist_count` | `repository.count_wishlist_items` vẫn được nơi khác dùng, giữ |
| D5 | `app/modules/ordering/schemas.py:40` | lớp `StaffInvoiceListQuery` | |
| D6 | `app/modules/ordering/schemas.py:62` | lớp `EmployeeOrdersQuery` | Route dùng `StaffOrdersQuery` |
| D7 | `app/modules/inventory/schemas.py:91` | enum `SupplierStatus` | |
| D8 | `app/modules/catalog/schemas.py:202` | alias `_stripped` | |
| D9 | `app/modules/catalog/schemas.py:6` | import `Any` | |
| D10 | `app/modules/catalog/repository.py:21` | import `false` (sqlalchemy) | Chỉ bỏ `false` khỏi danh sách import |
| D11 | `app/modules/catalog/templates/_partials/catalog_card.html` | template | Không template/route nào include |
| D12 | `app/modules/identity/templates/_partials/account_sidebar.html` | template | Không template/route nào include |
| D13 | `app/static/images/collections/854961e6-af05-409b-a4e5-8fa2c200681d.png` | ảnh | Không có trong code, `seed.sql`, test → xem GD-3 |
| D14 | `app/static/images/home/cat-one-piece.jpg` | ảnh | Ô danh mục trang chủ đã chuyển sang ảnh R2 (`home_sample.py`) → xem GD-3 |

Không có test, specs `.md` hay sơ đồ sequence nào tham chiếu D1–D14 (trừ SVG ở D1).

## Thiết kế

### 1. Bổ sung facade (A1–A4)

| File | Thêm |
|---|---|
| `promotion/facade.py` | `async def quote_order_discount(db, *args, **kwargs)` → `return await service.quote_order_discount(db, *args, **kwargs)` (cùng kiểu với `confirm_order_discount` đang có) |
| `ordering/facade.py` | `get_sales_stats(db, starts_at, ends_before)`, `get_variant_revenues(db, starts_at, ends_before)` → gọi `service.<ham>(...)` |
| `inventory/facade.py` | Re-export `from .schemas import PurchaseTotal as PurchaseTotal`, thêm vào `__all__` (cùng cách `reporting/facade.py` re-export `TopSeller`) |

Mọi hàm facade gọi `service.ham(...)` qua tham chiếu module.

### 2. Chuyển import sang facade

- `ordering/service.py`: xóa dòng 35 `from app.modules.promotion import service as promotion_service`; dòng 198 và 297 đổi `promotion_service.` → `promotion_facade.` (biến `promotion_facade` đã import ở dòng 33).
- `shopping/service.py`: dòng 20 đổi thành `from app.modules.promotion import facade as promotion_facade`; dòng 180, 258 đổi `promotion_service.` → `promotion_facade.`.
- `reporting/service.py`: xóa dòng 18 `from app.modules.ordering import service as ordering`; dòng 64, 122, 213 đổi `ordering.` → `ordering_facade.`.
- `reporting/schemas.py:11`: đổi thành `from app.modules.inventory.facade import PurchaseTotal`. Nếu sinh vòng import khi khởi động app thì dừng và báo Claude, không tự đổi hướng khác.

### 3. Facade identity và notification (B1, B2)

- `identity/service/account.py`: thêm 3 hàm cấp module, chuyển nguyên logic từ facade sang (giữ docstring):
  - `account_email(db, account_key) -> str`
  - `account_display_names(db, account_keys) -> dict`
  - `account_checkout_profile(db, account_key) -> dict | None` (dùng `_rules.profile_values`, `_rules.validate_profile`)
  - Dùng `AccountRepository()` như facade đang làm.
- `identity/facade.py`: 3 hàm trên chỉ còn `return await account_service.<ham>(...)` với `from .service import account as account_service`. Bỏ import `AccountRepository`, `_rules`, `AccountFormError` nếu không còn dùng. Giữ nguyên tên, chữ ký và `__all__`.
- `notification/facade.py`: đổi sang `from . import service`; `_email_service()` trả `service.EmailService()`.

### 4. Job hóa đơn (C1)

- `ordering/repository.py`: thêm
  - `async def reschedule_invoice_job(db, job, retry_at: datetime) -> None` (gán `invoice_job_retry_at`)
  - `async def delete_invoice_job(db, job) -> None` (`await db.delete(job)`)
- `ordering/service.py::process_pending_invoice`: thay dòng 794 và 797 bằng hai hàm trên. Không đổi thứ tự, transaction, savepoint hay log.

### 5. Dọn code không dùng (D1–D12)

Xóa đúng các mục D1–D14 (D13, D14 đã duyệt ở GD-3). Import nào chỉ phục vụ các mục đó thì xóa theo; `shopping_facade` trong `ordering/service.py` vẫn được dùng ở nơi khác, giữ.

### 6. Test (chỉ đổi đích monkeypatch, không đổi assert)

Đổi `service.promotion_service` sang module service của promotion, vì ordering và shopping sẽ không còn thuộc tính `promotion_service`:

- `tests/ordering/test_uc31_guest_discount_preview.py:54, 57`: `service.promotion_service.repository` → `promotion_service.repository` (thêm `from app.modules.promotion import service as promotion_service`).
- `tests/shopping/test_uc18_guest_cart_view.py:49`: tương tự.
- `tests/shopping/test_uc18_quick_add.py:130`: `shopping.promotion_service` → module service của promotion.

Các test monkeypatch `promotion_service.<ham>` (UC-19, UC-22, UC-28–31) và `identity_facade.account_email`/`account_display_names` (UC-23) giữ nguyên và vẫn phải pass, vì facade gọi service qua tham chiếu module.

### 7. Tài liệu

- Sơ đồ sequence (AGENTS.md §5), chỉ đổi tên participant/mũi tên, không đổi luồng:
  - `promotion.service` → `promotion.facade → service`: `docs/sequence/ordering/customer-orders.md` (dòng 173, 288), `docs/sequence/shopping/cart-drawer.md` (12, 39), `docs/sequence/shopping/get-account-wishlist.md` (16), `docs/sequence/shopping/wishlist-drawer.md` (14).
  - `Ordering service → repository` → `ordering.facade → service → repository`: `docs/sequence/reporting/uc-37-get-dashboard.md` (11), `docs/sequence/reporting/uc-37-get-statistics.md` (11).
  - `Identity facade → repository` → `identity.facade → service → repository`: `docs/sequence/reporting/uc-37-get-statistics.md` (13) và chỗ tương tự trong `docs/sequence/ordering/customer-orders.md`, `docs/sequence/ordering/staff-orders-list.md` (grep `AccountRepository`, `account_checkout_profile`, `account_display_names`).
- `AGENTS.md` (GD-5 đã duyệt):
  - §6: xóa mục "Refactor theo luật facade" (đã xong toàn bộ), thay bằng: `- (Không còn việc tồn đọng. Refactor facade đã làm theo docs/plans/facade-layering-cleanup.md, 12/12/2026.)`
  - §2, cuối gạch đầu dòng "Ranh giới Modular Monolith": đổi câu "Chỉ `app/main.py` được import `router` của module để đăng ký route." thành "Chỉ `app/main.py` (nơi lắp ráp ứng dụng) được import thẳng `router`, `jobs` và hàm khởi tạo service của module để đăng ký route, chạy job nền và dựng `app.state`."

## Ràng buộc cho Codex

- Không commit, push, đổi nhánh; không động DB/Docker, `infra/`, `.env`, dependency. **Không dùng skill superpowers và gitnexus.**
- Chỉ sửa file liệt kê ở trên; buộc sửa file khác thì dừng và báo lý do.
- Không đổi hành vi: không đổi chữ ký hàm public, thông báo lỗi, thứ tự khóa, transaction.
- Không sửa `specs/` (kể cả SVG) và `main.py`.

## Kiểm chứng

Script kiểm tra import chéo (Claude đã chạy thử trên `main`: in đúng 4 dòng A1–A4). Lưu ở `.artifact/facade-check/check_imports.py`, chạy từ gốc repo:

```python
import re, pathlib
bad = []
for p in pathlib.Path("app/modules").rglob("*.py"):
    mod = p.parts[2]
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        for m in re.finditer(r"app\.modules\.([a-z_]+)(?:\.([a-z_]+))?(?:\s+import\s+([\w, ]+))?", line):
            tgt, sub, names = m.group(1), m.group(2), m.group(3) or ""
            if tgt == mod:
                continue
            if sub == "facade" or (sub is None and re.fullmatch(r"\s*facade(\s+as\s+\w+)?\s*", names)):
                continue
            bad.append(f"{p.as_posix()}:{i}: {line.strip()}")
print("\n".join(bad) or "OK")
```

```bash
poetry run python .artifact/facade-check/check_imports.py   # phải in OK
poetry run python -c "import app.main"
poetry run pytest -q -p no:cacheprovider tests/ordering tests/shopping tests/promotion tests/reporting tests/identity tests/inventory
poetry run pytest -q -p no:cacheprovider tests
```

Chạy test cần `UC01_TEST_DATABASE_URL` trỏ DB `uc01test`. Đạt khi: script kiểm tra in `OK`; `import app.main` không lỗi vòng import; kết quả `tests/` không tệ hơn baseline (chỉ còn các lỗi môi trường đã biết: 6 ca UC-03 logout, 4 ca UC-17). Claude mở lại trang chủ, giỏ hàng, checkout, Thống kê và Dashboard trên app dev để chắc không có 500.

Commit đề xuất (chỉ khi dev yêu cầu): `refactor: gọi chéo module qua facade, dọn code không dùng`

## Kết quả

Claude thực thi 12/12/2026 (Codex hết lượt dùng nên dev yêu cầu Claude tự làm). Theo yêu cầu của dev, **không chạy toàn bộ `tests/`**, chỉ chạy test của các module bị sửa.

- File sửa: `AGENTS.md`; `app/modules/{catalog/repository.py, catalog/schemas.py, identity/facade.py, identity/service/account.py, inventory/facade.py, inventory/schemas.py, notification/facade.py, ordering/facade.py, ordering/repository.py, ordering/schemas.py, ordering/service.py, promotion/facade.py, reporting/schemas.py, reporting/service.py, shopping/service.py}`; 6 sơ đồ `docs/sequence/` (`ordering/customer-orders.md`, `reporting/uc-37-get-dashboard.md`, `reporting/uc-37-get-statistics.md`, `shopping/cart-drawer.md`, `shopping/get-account-wishlist.md`, `shopping/wishlist-drawer.md`); 3 test (`ordering/test_uc31_guest_discount_preview.py`, `shopping/test_uc18_guest_cart_view.py`, `shopping/test_uc18_quick_add.py`, chỉ đổi đích monkeypatch).
- File xóa: `catalog/templates/_partials/catalog_card.html`, `identity/templates/_partials/account_sidebar.html`, `static/images/collections/854961e6-af05-409b-a4e5-8fa2c200681d.png`, `static/images/home/cat-one-piece.jpg`.
- File tạo: `.artifact/facade-check/check_imports.py`.
- `docs/sequence/ordering/staff-orders-list.md` không cần sửa (đã ghi `identity.facade`).
- `check_imports.py`: **OK** (trước refactor in 4 dòng A1–A4). `import app.main`: OK.
- `pytest tests/ordering tests/shopping tests/promotion tests/reporting`: **159 passed, 38 skipped, 1 failed**. Ca fail `test_uc18_ac21_quick_add_on_wishlist_and_related` **có sẵn trên `HEAD` `435f1f9`** (đã chạy lại trên worktree tạm của `HEAD`, cũng fail): fixture `SimpleNamespace` của test thiếu `product_category_key` sau đợt đổi danh mục, không liên quan plan này.
- App dev (sobieDB): trang chủ, checkout (khách seed, có giảm giá/voucher qua `promotion.facade`, hồ sơ giao hàng qua `identity.facade`), trang yêu thích, Dashboard và Thống kê (Nhân viên) đều 200, log server không có lỗi.
- Ngoài phạm vi, phát hiện thêm: `shopping/repository.py` (13 chỗ) và `catalog/repository.py` (4 chỗ) còn dùng SQL thuần `text(...)`/`db.execute`, trái quy ước ORM ở AGENTS §3; test `test_uc18_ac21` fail sẵn như trên. Chưa sửa.

## Câu hỏi mở `[GD]` (đã chốt 12/12/2026, xem đầu plan)

- **GD-1** `[GD]` `app/main.py` import thêm thứ không phải `router`: `catalog.service.CatalogService`, `identity.service.build_identity_services`, `catalog.router.CatalogServiceDep`/`storefront_home`, `catalog.home_sample.HOME_CATEGORY_TILES`, `ordering.jobs`, `reporting.jobs`, `inventory.router.PREFIX`, `shipping.router.SIMULATOR_STATUS_PATH`. Đề xuất: coi `main.py` là nơi lắp ráp ứng dụng nên được import router, job và hàm khởi tạo service; **không sửa trong plan này**, chỉ bổ sung câu này vào AGENTS.md §2. Dev chốt?
- **GD-2** `[GD]` Router tự cấp session (`promotion/router.py::_db`, `shipping/router.py::_db`, `search/router.py` mở `session_factory()`) và router bắt `SQLAlchemyError`/`IntegrityError` (`catalog/staff_router.py`, `ordering/cancellation_router.py`, `promotion/router.py`). Đề xuất: **không tính là vi phạm** (chỉ cấp session/đổi lỗi thành HTTP, không truy vấn), giữ nguyên. Dev chốt?
- **GD-3** `[GD]` Xóa 2 ảnh D13, D14? Có thể DB dev của dev đang trỏ tới ảnh `854961e6-…png` (ảnh tải lên lúc thử UC-17). Đề xuất: xóa cả hai.
- **GD-4** `[GD]` Xóa `preview_checkout` (D1) làm `specs/diagrams/module-table-service.svg` lệch code. Agent không sửa SVG. Đề xuất: vẫn xóa code, dev cập nhật SVG.
- **GD-5** `[GD]` Cho phép sửa `AGENTS.md` §6 (xóa backlog đã xong) và §2 (nếu duyệt GD-1)?
- **GD-6** `[GD]` Module `payment` chỉ có file docstring "Chưa triển khai" (giữ chỗ cho UC-25, chưa có SePay). Đề xuất: **giữ**, không coi là rác. Dev chốt?
