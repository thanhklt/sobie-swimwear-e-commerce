# Plan thực thi — tái cấu trúc module, route phương án B, rule schemas và repository

Ngày 12/12/2026. Trạng thái: **dev đã duyệt 12/12/2026** ("Theo đề xuất": GD-R1 đến GD-R6, GD-E1 đến GD-E6 theo đề xuất).

Căn cứ đã duyệt:
- `docs/plans/route-contract-b.md`: route phương án B, GD-B1 đến GD-B7.
- `docs/plans/module-structure-sample.md`: cấu trúc module, GD-S1 đến GD-S6, GD-A, GD-B.
- Ba rule dev thêm ngày 12/12/2026 (R-SCHEMA, R-SCHEMA-OUT, R-REPO bên dưới).

Nền: nhánh `refactor/code_structure` @ `0bd3da0`.

## Rule mới (sẽ ghi vào AGENTS.md ở giai đoạn 1)

### R-SCHEMA — mọi đầu vào request đi qua Pydantic model trong `schemas.py`

- Path, query, form và JSON body đều khai báo bằng một model trong `schemas.py` của module, truyền vào route bằng `Annotated[Model, Path()]`, `Query()`, `Form()` hoặc body.
- Router không đọc `request.form()`, `request.json()`, `request.query_params`, và không nhận tham số trần (`q: str`, `receipt_key: str`, …).
- **Giữ nguyên hành vi hiện tại khi đầu vào sai.** Chỗ nào đang tự về giá trị mặc định (ví dụ bộ lọc ngày của reporting) thì model dùng `BeforeValidator` để về mặc định, không trả 422. Trang HTML cần báo lỗi bằng trang 404 thì đăng ký `register_validation_page` (AGENTS §3).
- Hiện có khoảng **40 route** vi phạm, nhiều nhất ở identity, ordering, inventory và reporting.

### R-SCHEMA-OUT — JSON trả về cũng đi qua Pydantic model trong `schemas.py`

- Mọi route trả JSON khai báo model đầu ra trong `schemas.py` và trả dữ liệu đã qua model đó. Áp dụng cả cho nhánh JSON của route trả HTML theo `Accept` (promotion, inventory stock, hồ sơ khách khi checkout).
- FastAPI **không** kiểm tra `response_model` khi route trả thẳng `JSONResponse`. Vì vậy có hai cách được phép:
  - Trả về instance của model và khai báo kiểu trả về hoặc `response_model`. Header và status đặt qua tham số `Response`.
  - Khi cần `JSONResponse` (status hoặc header riêng): `JSONResponse(Model.model_validate(data).model_dump(mode="json"), ...)`.
- Body lỗi dạng `{"message": "..."}` dùng một model chung (GD-R6).
- Mẫu đã đúng: `shipping/router.py` (`-> ShippingOrderList`, `-> ShippingStatusUpdateResult`).
- Hiện có **35 chỗ** `JSONResponse(...)` trả dict thô: shopping 15, promotion 14, identity 2, ordering 2, catalog 1, `main.py` 1.

### R-REPO — tên hàm repository

- Bắt đầu bằng một trong 5 động từ: `create_`, `read_`, `update_`, `delete_`, `soft_delete_`.
- Hàm **trả về một bản ghi** thì `<động-từ>_a_<thực-thể>`. Hàm **trả về nhiều bản ghi** thì `<động-từ>_<thực-thể>s`. Áp dụng cho cả 5 động từ.
- `<thực-thể>` là tên bảng số ít, bỏ schema: `order`, `order_detail`, `invoice_job`, `product`, `variant`.
- Được thêm hậu tố mô tả sau thực thể: `read_a_order_for_update`, `read_orders_for_account`.
- Ví dụ: `get_order_by_code` → `read_a_order_by_code`; `list_staff_orders` → `read_staff_orders`; `insert_variants` → `create_variants`.
- Hiện có **193 hàm repository**, mới **4 hàm** đúng mẫu. Các trường hợp chưa rõ (hàm không trả bản ghi, hàm trả số đếm, khóa advisory, kho Redis) nằm ở GD-R1 đến GD-R4.

## Chiến lược chạy song song

Mỗi module là một khối việc độc lập: code, test, sơ đồ sequence và specs của module đó. Chỉ một số file dùng chung mới phải làm tuần tự. Vì vậy chia 5 giai đoạn:

| Giai đoạn | Ai làm | Song song? |
|---|---|---|
| 1. Nền móng dùng chung | Claude (phiên này) | Không |
| 2. Module mẫu `ordering` | Claude | Không, dùng để chốt khuôn cho brief của sub-agent |
| 3. 7 module còn lại | 7 sub-agent, mỗi agent một worktree | **Có** |
| 4. Tích hợp | Claude | Không |
| 5. Đổi service của catalog và identity sang hàm cấp module (GD-A) | Claude | Không |

### Giai đoạn 1 — nền móng (Claude)

Làm trước vì mọi module đều phụ thuộc:

1. **`app/shared/`:**
   - `money.py` (từ `app/utils.py`).
   - `formatting.py`: gom 7 hàm định dạng tiền, giữ đủ 3 kiểu "₫", " đ", "đ".
   - `web/templates/layouts/`: `base`, `storefront`, `portal`, `auth`; chuyển từ `identity/_layouts/` và `shared/web/templates/`.
   - `web/templates/components/`: một bộ icon, `logout`, `pagination`, header, footer, sidebar.
   - Sửa mọi `extends`/`include` trỏ tới các file trên, kể cả trong template của module.
2. **Template:** đăng ký mọi module ở thư mục `templates/` gốc (tự quét `app/modules/*/templates`).
   - Inventory: chuyển `templates/inventory/*` lên một cấp. Tên template không đổi.
   - Reporting: chuyển `templates/reporting/*` lên một cấp và sửa 9 tên trong router (`reporting/reporting/x` → `reporting/x`).
3. **Router:** mỗi module có `routers/__init__.py` xuất một `router`. Ở giai đoạn này nó chỉ gom các file router hiện có. `main.py` include đúng một router cho mỗi module, nên các sub-agent không phải sửa `main.py`.
4. **`SessionMiddleware` chuyển tiếp:** nhận quy tắc mới (`/portal`, `/api/v1/portal`, `/api/v1/internal`) **song song** với danh sách prefix cũ, để từng module đổi URL độc lập. Giai đoạn 4 mới bỏ prefix cũ.
5. **Script kiểm tra** `.artifact/structure-check/check_structure.py`, gồm:
   - import chéo ngoài facade (đã có);
   - template được render hoặc include phải tồn tại;
   - include template module khác chỉ từ `_public/`;
   - router không đọc request thủ công (R-SCHEMA);
   - router không trả `JSONResponse` với dict thô (R-SCHEMA-OUT);
   - tên hàm repository (R-REPO).

   Script in số vi phạm theo từng module, để sub-agent tự đo tiến độ.
6. **AGENTS.md:** ghi các rule cấu trúc module, route B, `app/shared`, `_public`, R-SCHEMA, R-SCHEMA-OUT và R-REPO. Tạo `app/shared/web/schemas.py` với `ErrorMessage` (GD-R6).
7. **Gỡ vòng import identity ↔ shopping** (có sẵn trên `main`): `identity/service/admin.py` và `registration.py` import `shopping.facade` lúc gọi hàm thay vì ở đầu file.
8. Chạy test của mọi module để lấy **baseline** trước khi giai đoạn 3 tách nhánh.

### Giai đoạn 2 — module mẫu `ordering` (Claude)

Làm đúng `module-structure-sample.md`, cộng thêm R-SCHEMA, R-SCHEMA-OUT và R-REPO:
- Tách router, service, repository và template theo bảng ánh xạ.
- Đổi URL của ordering theo contract B.
- Sửa test, sơ đồ sequence, và đường dẫn trong `specs/use-cases/ordering/` (chỉ phần URL).

Kết quả của giai đoạn này là mẫu thật để viết brief cho sub-agent ở giai đoạn 3.

### Giai đoạn 3 — 7 sub-agent song song

| Agent | Module | Test | Sequence | Specs có URL |
|---|---|---|---|---|
| A1 | `catalog` (giữ class `CatalogService`, xem GD-E5) | `tests/catalog` (15 file) | `docs/sequence/catalog` (25) | UC-09, 10, 11, 13, 14, 17 |
| A2 | `identity` (giữ class service, xem GD-E5) | `tests/identity` (10 file) | `docs/sequence/identity` (37) | UC-02, 03, 04, 07 |
| A3 | `inventory` | `tests/inventory` | `docs/sequence/inventory-n*.md` | — |
| A4 | `promotion` | `tests/promotion` | `docs/sequence/UC28*`, `UC29*`, `UC30*` | — |
| A5 | `reporting` (gồm `presenters/`) | `tests/reporting` | `docs/sequence/reporting` | UC-37 |
| A6 | `shopping` | `tests/shopping` | `docs/sequence/shopping` | UC-18 |
| A7 | `search`, `shipping`, `notification` | `tests/search`, `tests/shipping` | `docs/sequence/search`, `UC36*` | — |

Quy tắc cho mọi sub-agent:
- **Chỉ sửa file của module mình:** `app/modules/<m>/**`, `tests/<m>/**`, sơ đồ sequence và specs của module (specs chỉ sửa đường dẫn URL).
- **Không sửa:** `main.py`, `app/shared`, `app/security`, `tests/conftest.py`, module khác. Chỗ nào cần sửa ngoài phạm vi (ví dụ test của shopping gọi URL của catalog) thì ghi vào mục "Việc cho tích hợp" trong báo cáo.
- **Không đổi hành vi:** giữ `name=` route, chữ ký hàm facade, thông báo lỗi, status code, transaction, thứ tự khóa. Không làm yếu assert.
- Không commit lên nhánh chung, không push, không động `infra/`, `.env`, dependency. **Không dùng skill superpowers và gitnexus.**
- Chạy test bằng DB riêng của agent (GD-E2).
- **Báo cáo cuối gồm:** file đã đổi, kết quả `check_structure.py` của module, kết quả test (so với baseline), điểm lệch plan, việc cho tích hợp.

### Giai đoạn 4 — tích hợp (Claude)

1. Gộp nhánh của 7 agent (GD-E1). Xử lý xung đột, chủ yếu ở các file chung.
2. Sửa URL chéo module còn lại: khoảng 45 chỗ trong test; `identity/templates/admin/overview.html` (link khuyến mãi); `shared/web/templates/storefront.html` (wishlist); `static/js/promotion-batch.js`, `wishlist-drawer.js`.
3. Bỏ prefix cũ trong `SessionMiddleware`, `STAFF_REPORTING_PREFIX`, `inventory.PREFIX` và các file router cũ còn sót.
4. `check_structure.py` phải in 0 vi phạm. `import app.main` không lỗi.
5. Chạy test toàn bộ một lần (GD-E4), so với baseline.
6. Mở app dev kiểm tra các trang chính của cả storefront và portal.
7. Cập nhật README (bảng URL) và điền mục "Kết quả".

### Giai đoạn 5 — catalog và identity sang hàm cấp module (Claude, GD-A)

`CatalogService` và các service class của identity đang được test của 5 module khác tạo hoặc thay thế qua `app.state` (`tests/conftest.py`, shopping, ordering, reporting). Nếu đổi trong giai đoạn 3, hai agent A1 và A2 sẽ phải sửa test của module khác và đụng nhau. Vì vậy làm riêng sau khi tích hợp xong, có plan con riêng.

## Ràng buộc chung

- Không migration, không đổi bảng, không động `infra/`, `.env`, dependency.
- Mỗi endpoint đổi URL thì cập nhật sơ đồ sequence (AGENTS §5).
- Không commit hoặc push lên nhánh chung khi dev chưa yêu cầu.

## Kiểm chứng

```bash
poetry run python .artifact/structure-check/check_structure.py      # 0 vi phạm sau giai đoạn 4
poetry run python -c "import app.main"
poetry run pytest -q -p no:cacheprovider tests/<module>             # từng giai đoạn
poetry run pytest -q -p no:cacheprovider tests                      # một lần ở giai đoạn 4
```

**Đạt khi:**
- Mọi route đúng contract B.
- Script kiểm tra không còn vi phạm.
- Không có test fail mới so với baseline.
- Các trang chính chạy được trên app dev.

## Câu hỏi mở `[GD]` (đã chốt theo đề xuất 12/12/2026)

**R-REPO:**
- **GD-R1** `[GD]`: Hàm không trả bản ghi nào (trả `None`, ví dụ `delete_invoice_job`, `add_status_history`) đặt số ít/số nhiều theo gì? Đề xuất: theo số bản ghi hàm tác động (`delete_a_invoice_job`, `create_a_order_status_history`).
- **GD-R2** `[GD]`: Hàm trả giá trị vô hướng (đếm, có tồn tại không, mã kế tiếp) như `count_staff_orders`, `order_code_exists`, `next_product_code`? Đề xuất: coi là một kết quả, đặt `read_a_<thực-thể>_<giá-trị>`: `read_a_staff_order_count`, `read_a_order_code_exists`, `read_a_next_product_code`. Hàm thống kê trả nhiều dòng thì số nhiều: `read_sales_stats`, `read_variant_revenues`.
- **GD-R3** `[GD]`: Khóa advisory không đọc bản ghi (`acquire_promotion_lock`)? Đề xuất: `create_a_promotion_lock`.
- **GD-R4** `[GD]`: Kho xác minh OTP trên Redis (`identity/repository/challenge.py`, các hàm `ttl`, `compare`, `exhaust`) có áp R-REPO không? Đề xuất: có (`read_a_challenge_ttl`, `update_a_challenge_attempts`, …).
- **GD-R6** `[GD]`: Body lỗi JSON `{"message": "..."}` đang lặp ở shopping, promotion và ordering. Đặt một model chung `ErrorMessage` ở `app/shared/web/schemas.py`? Model này không mang nghiệp vụ nên hợp với loại 2 trong mục dùng chung. Đề xuất: có.
- **GD-R5** `[GD]`: Luôn viết `_a_`, kể cả trước nguyên âm (`read_a_order`, `read_a_invoice`), không dùng `_an_`? Đề xuất: luôn `_a_` cho dễ tìm và dễ kiểm tra tự động.

**Thực thi:**
- **GD-E1** `[GD]`: Mỗi sub-agent làm trong một git worktree riêng và commit **cục bộ** lên nhánh tạm của nó (không push), để Claude gộp ở giai đoạn 4. Kết quả cuối vẫn chỉ commit lên nhánh chung khi dev yêu cầu. Đồng ý cho các commit cục bộ này?
- **GD-E2** `[GD]`: Test của 7 agent chạy cùng lúc trên một DB `uc01test` sẽ dọn dữ liệu của nhau. Đề xuất: tạo 7 DB tạm bằng `CREATE DATABASE uc01test_<module> TEMPLATE uc01test` trên container Postgres dev, và xóa sau giai đoạn 4. Đồng ý cho thao tác này?
- **GD-E3** `[GD]`: Nhánh và PR. Đề xuất: làm tiếp trên `refactor/code_structure` (chứa luôn commit facade trước đó), mỗi giai đoạn một commit, mở **một PR** sau giai đoạn 4 và một PR riêng cho giai đoạn 5. Hay bạn muốn merge PR facade vào `main` trước?
- **GD-E4** `[GD]`: Giai đoạn 4 chạy toàn bộ `tests/` một lần, vì gộp 8 module mà chỉ chạy test riêng lẻ thì không bắt được lỗi chéo module. Đồng ý?
- **GD-E5** `[GD]`: Đưa việc đổi service class của catalog và identity sang giai đoạn 5 như trên (thay vì làm trong giai đoạn 3)?
- **GD-E6** `[GD]`: Sub-agent được sửa specs, **chỉ đường dẫn URL**, trong 15 file UC liệt kê ở bảng giai đoạn 3?

## Kết quả

### Giai đoạn 1 (Claude, 12/12/2026) — xong, commit `f8dd9d4` và `b42186f` trên `refactor/code_structure`
- Baseline trên HEAD `0bd3da0`: 593 passed, 40 skipped, 1 failed (UC-18 AC-21, fixture thiếu `product_category_key`), 8 errors (6 UC-03 môi trường, 2 UC-14 AC-35 upload ảnh).
- Sau giai đoạn 1: kết quả y hệt baseline. Mở app dev: mọi trang storefront (khách và khách hàng) và portal (Nhân viên) trả 200, log không lỗi.
- Lệch plan: định dạng tiền có 4 kiểu chứ không phải 3 (thêm "1.000 ₫" của báo cáo), giữ đủ 4. Chưa gộp 2 bộ icon (`components/icons.html` và `components/auth_icons.html`) vì SVG khác nhau, gộp sẽ đổi giao diện. Layout admin chuyển về `shared` nhưng vẫn chứa hộp thoại tạo tài khoản và link `identity_css /admin.css` (giao agent identity đề xuất tách).
- Đã tạo 8 DB test `uc01test_<module>` (GD-E2).

### Giai đoạn 2 — module mẫu `ordering` (sub-agent, 12/12/2026) — xong, chưa gộp
- Nhánh worktree `worktree-agent-aacc8433ae432ff77`, commit cục bộ `5eacefa` (trên `f8dd9d4`). 76 file, chỉ trong `app/modules/ordering`, `tests/ordering`, `docs/sequence/ordering`, `specs/use-cases/ordering`.
- Claude kiểm chứng lại: `check_structure.py` 0 vi phạm cho ordering (trước 74); `import app.main` OK; `pytest tests/ordering` 85 passed (bằng baseline).
- Test module khác sẽ lỗi cho tới khi tích hợp (import `ordering.service`, URL cũ): shipping, promotion, reporting, shopping, search, catalog, identity, README, specs UC-02 — danh sách chi tiết trong báo cáo agent, xử lý ở giai đoạn 4.
- Phát hiện cần xử lý trước giai đoạn 3:
  - Worktree của sub-agent được tạo từ `main`, không phải từ `refactor/code_structure`; agent phải tự `reset` về nhánh nền. Brief giai đoạn 3 phải ghi rõ nhánh nền.
  - `tests/conftest.py:48` và `tests/identity/conftest.py:32` bắt DB test phải tên đúng `uc01test`, nên 8 DB nhân bản chưa dùng được nếu không sửa conftest hoặc dùng plugin tạm của agent.
- Quyết định agent tự đưa ra, cần dev xem (`[GD]`): file phụ `_storefront.py`, `_portal.py`, `_staff_listing.py`, `_search.py`; `ORDER_STATUS_LABELS` đặt trong `errors.py`; tham số lạ trên URL `next` không còn được giữ nguyên; ô form không phải chuỗi coi như không gửi; không đổi URL trong dòng changelog lịch sử của UC-19, UC-27.

**Tạm dừng theo yêu cầu dev sau khi ordering xong (12/12/2026).**

### Đổi cách thực thi giai đoạn 3 (dev yêu cầu 12/12/2026)
- Không dùng sub-agent Claude, không để Codex tự gọi sub-agent: gọi `codex exec` **lần lượt từng job** với `-m gpt-6.3-astra -c model_reasoning_effort="low" -c service_tier="priority"` ("astra 6.3 light fastmodel"). Đã chạy thử: CLI nhận đúng model, effort low.
- Chạy tuần tự nên làm thẳng trên `refactor/code_structure` với DB `uc01test`; bỏ worktree và 8 DB nhân bản (GD-E1, GD-E2 không còn cần). Hai vấn đề môi trường ở trên tự hết.
- Commit ordering của sub-agent đã cherry-pick vào nhánh: `d851460`.
- Mỗi job được sửa luôn tham chiếu tới module của mình ở module khác (URL, import, đích monkeypatch), vì chạy tuần tự không còn xung đột; giai đoạn 4 chỉ còn dọn phần chung.
- Từ job 3, dev đổi model sang `-m gpt-6.2-sol -c model_reasoning_effort="high" -c service_tier="priority"` ("sol 6.2 high fast mode"). Job 0–2 chạy bằng `gpt-6.3-astra` effort `low`.
- Thứ tự job: 0 tham chiếu chéo của ordering → 1 catalog → 2 identity → 3 inventory → 4 promotion → 5 reporting → 6 shopping → 7 search, shipping, notification. Sau mỗi job Claude chạy lại kiểm chứng (script, import, **chỉ test của các module có file bị đổi** — dev yêu cầu, không chạy toàn bộ) rồi commit.

### Giai đoạn 3 — 7 module (12/12/2026) — xong
| Job | Module | Thực thi | Commit trên `refactor/code_structure` |
|---|---|---|---|
| 0 | tham chiếu chéo ordering | Codex `gpt-6.3-astra` low | `20a2282` |
| 1 | catalog | Codex `gpt-6.3-astra` low | `b80469d` |
| 2 | identity | Codex `gpt-6.3-astra` low | `53e1cdb` |
| 3 | inventory | Codex `gpt-6.2-sol` high | `3a5f6b1` |
| 4 | promotion | sub-agent Claude, worktree, `uc01test_promotion` | `6d3bab5` (cherry-pick `00b9e25`) |
| 5 | reporting | Codex `gpt-6.3-astra` low (dev chọn) | `353e5cc` |
| 6 | shopping | sub-agent Claude (phiên tách), worktree | `7f5fa2a` (cherry-pick `c3d5c52`) |
| 7 | search, shipping, notification | sub-agent Claude (phiên tách), worktree | `409cf33` (cherry-pick `a3accb1`) |

- Mỗi job Claude kiểm chứng lại ngoài sandbox: script cấu trúc, `import app.main`, test các module có file đổi (so baseline), soát assert (mọi dòng assert đổi chỉ là URL hoặc tên module).
- Gộp job 4, 6, 7: 6 file test xung đột, đều ở khối import (giữ cả hai phía).
- Sau khi gộp: `check_structure.py` toàn dự án **0 vi phạm** (đầu giai đoạn 1: 328); test promotion, shopping, ordering, search, shipping, identity, catalog: 535 passed, chỉ còn lỗi baseline.
- Lần đầu chạy được 37 test reporting (trước luôn skip): tạo DB trống `uc37_test`, đặt `REPORTING_TEST_DATABASE_URL`; 37/37 pass.

### Giai đoạn 4 — tích hợp (12/12/2026)
- `SessionMiddleware` chỉ còn quy tắc contract B: `/portal`, `/api/v1/portal` dùng cookie portal; bỏ `STAFF_REPORTING_PREFIX`, prefix identity/catalog cũ và `LEGACY_PORTAL_PREFIXES` trong `main.py`.
- Tài liệu: `docs/catalog-demo.md`, `docs/api_contract_identity_v1.md` đổi URL theo bảng contract; UC-02 1f đổi `/api/v1/catalog/search` → `/products` (code đã kiểm theo `name=`); 21 participant `shopping.service`/`shopping.repository`/`inventory.service` trong sequence của module khác đổi theo cấu trúc mới. `docs/DECISION.md` và changelog trong specs giữ nguyên (lịch sử).
- Test identity, catalog, ordering, inventory, promotion, search, reporting sau khi gọn middleware (Claude chạy): 581 passed, 2 skipped, 8 errors baseline (6 UC-03, 2 UC-14 AC-35).
- App dev: 39 URL công khai, khách hàng và portal (Nhân viên) theo URL mới đều 200; URL cũ trả 404; 467 link trên 9 trang không còn URL cũ; log server không lỗi.

### Việc còn lại và câu hỏi mở `[GD]`
- **Giai đoạn 5** (chưa làm): `CatalogService`, `CatalogRepository` và các service class của identity sang hàm cấp module (GD-A, GD-E5).
- **[GD]** Tên file trang chưa thống nhất: ordering `list.html`/`detail.html`/`page.html`, catalog `products.html`/`home.html`/`product_detail.html`. Thống nhất theo ordering?
- **[GD]** Tên router JSON: ordering `api_storefront.py`, promotion `api_portal_promotions.py`, shopping `api_carts.py`/`api_wishlists.py`. Chọn một mẫu.
- **[GD]** `ORDER_STATUS_LABELS` còn hai bản (`ordering/errors.py`, `reporting/services/dashboard.py`); ordering đặt nhãn trong `errors.py`. Đề xuất: ordering xuất qua facade, reporting dùng lại.
- **[GD]** shopping (và vài chỗ catalog) vẫn dùng SQL thuần `text(...)`, trái AGENTS §3; shopping chưa có ORM cho `cart`, `cart_item`, `cart_merge`.
- **[GD]** promotion: nhánh lỗi giải mã UTF-8 của body thô không còn (Starlette đọc form theo latin-1); multipart nay được parse đúng; JSON danh sách giữ `discount_percentage` dạng số.
- **[GD]** ordering: tham số lạ trên URL `next` không còn giữ; ô form không phải chuỗi coi như không gửi; file phụ `_*.py` trong routers/services/repository.
- **[GD]** Layout `shared/layouts/admin.html` còn hộp thoại tạo tài khoản và `identity_css /admin.css` của identity; chưa gộp 2 bộ icon.
- Dev cần đổi `GOOGLE_REDIRECT_URI` (`.env`, Google Console) sang `/login/google/callback`.
- Dọn môi trường: 8 DB `uc01test_<module>` và 4 worktree của sub-agent (`.claude/worktrees/agent-*`) còn giữ; `uc37_test` nên giữ để chạy test reporting.

