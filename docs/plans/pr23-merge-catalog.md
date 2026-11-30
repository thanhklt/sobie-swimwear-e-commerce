# Plan: Merge main vào `feat/catalog` (PR #23) và port catalog lên kiến trúc main

> **Dev đã duyệt 30/11/2026 (chat).** Chốt: (1) port code PR lên kiến trúc main; (2) giữ trang chủ UC-09 và chi tiết UC-12 của main; (3) trang khách kế thừa `storefront.html` của main, portal nhân viên giữ layout PR; (4) merge `origin/main` vào `feat/catalog`; (5) **mọi endpoint port từ PR theo đúng API Contract v1** (Drive `api_contract_v1.md`, mục catalog C02, C03, C05–C20); (6) không dùng CSRF token — chống CSRF bằng cookie `SameSite=Lax` + kiểm tra `Origin` của `SessionMiddleware`; (7) D3 cách 2 (router tự kiểm tra form bằng Pydantic, lỗi render lại form 400). D4–D9 theo đề xuất.
> Nhánh: `feat/catalog` (PR #23, cùng repo). Dev chốt 30/11/2026: làm ngay trong checkout `D:/Workspace/soobin-swimwear-e-commerce` (đang ở `feat/catalog`); `infra/docker-compose.yml` đang sửa dở của dev — không đụng, không stage.

## Goal

1. PR #23 hết conflict với `main` (`3bd3ecb`), merge được qua GitHub.
2. Catalog sau merge chỉ có **một** kiến trúc: SQLModel ORM (`models/`), `CatalogRepository`, `CatalogService` gắn `app.state.catalog`, `facade.py`, schema Pydantic — đúng AGENTS.md §2–3. Không còn `sqlalchemy.text` trong `app/modules/catalog/`.
3. Giữ tính năng PR chưa có ở main, theo URL/trường/mã lỗi của API Contract v1: danh mục có lọc/sắp xếp/phân trang/khoảng giá (UC-10, C02), tìm kiếm (UC-11, C03), trang thông tin (UC-13, C05), portal nhân viên UC-14–17 (C06–C20; các thao tác PR đang trả 503 "chưa tích hợp" giữ 503).
4. Không đổi hành vi các trang main đã có: `/`, `/products/{product_id}`, `/san-pham/{kind}/{group_key}`, `/phu-kien`, `/api/v1/catalog/navigation`, giỏ hàng, yêu thích. Test hiện có của main giữ kết quả.

## Hiện trạng

- Merge base: `eaa1410`. Main có 11 commit sau base, gồm refactor ORM catalog (PR #25), trang chi tiết sản phẩm, bỏ thuộc tính màu (PR #27), trang hồ sơ (PR #26).
- `git merge-tree` báo **15 file conflict**:

| Nhóm | File | Bản chất |
|---|---|---|
| Code | `app/main.py` | Cả hai thêm `catalog_router`; main dùng `CatalogServiceDep` + `storefront_home(request, catalog)` sync; PR đổi `root` sang async và đổi thư mục template catalog. |
| Code | `app/modules/catalog/models.py` | main xóa (chuyển sang `models/`), PR sửa docstring. |
| Code | `app/modules/catalog/{repository,router,service}.py` | main: lớp `CatalogRepository`/`CatalogService` ORM. PR: hàm rời, SQL thuần, `session_factory` cấp module. |
| Specs | `BR-GIAIDOAN1.md`, `data_model_v2.{dbml,md}`, `entity_diagram_v2.md` | Cả hai cùng chuyển sang size-only; main là bản chính thức (v43, 30/11). PR có thêm lọc khoảng giá (28/11). |
| Specs | `UC-10`, `UC-12`, `UC-14`…`UC-17` | Chỉ xung đột ở changelog cuối file. |

- File auto-merge nhưng **sai về ngữ nghĩa** sau merge (phải sửa tay):
  - `tests/identity/conftest.py`: PR thêm `monkeypatch.setattr("app.modules.catalog.service.session_factory", ...)` — main không còn thuộc tính này → test identity lỗi.
  - `docs/sequence/catalog/get-home.md`: PR đổi sang luồng home đọc DB; vì giữ home của main nên trả về bản main.
  - `app/modules/catalog/schemas.py`: auto-merge trộn hàm kiểm tra rời của PR với DTO của main → viết lại theo Phase 3.
  - `infra/postgres/init.sql`: auto-merge OK (PR thêm `unaccent` + 5 unique index chuẩn hóa tên; main bỏ cột country).
- Main đã chống CSRF bằng `SameSite=Lax` + `Origin` (`app/security/session.py` dòng 16, 44–47: middleware trả 403 cho POST sai/thiếu `Origin`). Form header `_storefront/header.html` đang trỏ `action="/search"` — route này chưa tồn tại.

## Quyết định đã chốt

- **D1 (đổi 30/11/2026: theo contract)** — URL trang khách port từ PR:
  - C02 UC-10: `GET /api/v1/catalog/categories/{category_key}/products`, query `gender_key`, `size_key`, `collection_key`, `sort`, `page` (+ `min_price`, `max_price` theo UC-10 v11). 200 HTML; **400 bộ lọc sai** (định dạng sai: UUID hỏng, sort/page/giá sai); 404 danh mục không tồn tại.
  - C03 UC-11: `GET /api/v1/catalog/search`, query `q`, `sort`, `page` (+ `min_price`, `max_price` theo UC-11). 200 HTML; 400 query không hợp lệ.
  - C05 UC-13: `GET /api/v1/catalog/pages/{slug}`, `slug` ∈ `about`, `policies`, `faq`; 404 slug khác.
  - Route `/san-pham/{kind}/{group_key}` của main giữ nguyên, không thêm lọc.
  - Sửa `_storefront/header.html`: form tìm kiếm `action` → `request.url_for('storefront_search').path`; link "Giới thiệu" → trang `about`.
  - Trang khách: `Cache-Control: private, no-cache`; `Vary: HX-Request` nếu route trả cả mảnh HTMX.
- **D2 (theo contract)** — route staff `/api/v1/catalog/staff/...` C06–C20, trường form và status đúng bảng contract: 303 về route GET đích (`?saved=1`); 400 lỗi trường; 403 sai vai trò/Origin; 404 không thấy; 409 xung đột; 503 lỗi tạm thời. Trang staff `Cache-Control: no-store`, `Vary: HX-Request`.
  - GET thiếu phiên → chuyển trang đăng nhập portal. **POST hết phiên → 401** kèm HTML có liên kết đăng nhập portal.
  - Request HTMX (`HX-Request: true`) của form tạo/xóa chuyển trang → `200` + header `HX-Redirect` cùng đích 303.
  - **Bỏ C21** `POST .../variants/{variant_key}/status` (contract không có): xóa route, service, nút trên template, sequence.
  - C13 gallery: nhận các dòng `gallery_key` (tùy chọn, UUID ảnh đã lưu, phải thuộc sản phẩm) + `image_url` + `order_no`; vẫn thay toàn bộ gallery trong một transaction.
  - Không làm `color_key` (C14) và `kind=colors` (C17) — BR v43 đã bỏ màu.
  - **Không dùng `csrf_token`.** Không gọi `has_allowed_origin` trong router catalog — `SessionMiddleware` đã kiểm `Origin` cho mọi POST.
- **D3 (cách 2)** — Model Pydantic trong `schemas.py`; router đọc form, gọi `Model.model_validate(...)`, bắt `ValidationError` → render lại template form với dữ liệu đã nhập + thông báo theo trường bằng tiếng Việt, status 400. Lỗi nghiệp vụ ở service ném `CatalogError(message, status)` → router render lại form/trang lỗi với `exc.status`. Query trang khách dùng `Annotated[Model, Query()]`; lỗi validation của route khách trả trang HTML 400 (không JSON 422).
- **D4** — Giữ `CATALOG_DEMO` (mặc định `false`; khi bật bỏ qua đăng nhập portal).
- **D5** — `app/static/catalog.css` → tách `app/static/css/catalog-staff.css` (portal) và `app/static/css/catalog-listing.css` (sidebar lọc, phân trang trang khách); `app/static/catalog-filters.js` → `app/static/js/catalog-filters.js`. Bỏ mount `/static` toàn thư mục mà PR thêm.
- **D6** — Xóa `specs/decisions/2026-11-29-catalog-main.md`, bỏ dòng changelog "2026-11-29: ghi nhận quyết định…" ở UC-12/14–17, bỏ dòng link quyết định ở đầu `data_model_v2.md`.
- **D7** — Không viết test AC mới lần này. 4 file `.artifact/check_catalog_*.py` viết lại theo API mới (hoặc xóa nếu không còn ý nghĩa, ghi lý do).
- **D8** — `app/database/engine.py` lấy bản PR.
- **D9** — 5 unique index chuẩn hóa tên giữ ở `init.sql`, không khai báo trong lớp ORM; `IntegrityError` → 409. (Dev chốt 30/11/2026 sau merge: bỏ thư mục `infra/postgres/migrations/`, index đặt ngay dưới từng bảng trong `init.sql`.)

## Các bước thực hiện

### Phase 0 — Chuẩn bị (Claude làm trước khi gọi Codex)
1. Checkout hiện tại đã ở `feat/catalog` = `origin/feat/catalog` (`f50878e`).
2. Baseline test trên `origin/main` (worktree tạm detached trong scratchpad).
3. `git merge --no-commit --no-ff origin/main` (để lại conflict cho Codex).

### Phase 1 — Specs (lấy main làm nền)
| File | Cách giải |
|---|---|
| `BR-GIAIDOAN1.md` dòng 28 | Lấy 2 dòng của main, chèn "và khoảng giá (bổ sung 28/11/2026)" sau "bộ sưu tập" ở dòng Trang bán hàng. Không lấy "chọn màu và size" / "màu × size" của PR. |
| `BR-GIAIDOAN1.md` changelog | Giữ v42, v43 của main; thêm `v44 (2026-11-28, nhập 30/11/2026): bổ sung lọc khoảng giá theo giá thấp nhất trên thẻ cho UC-10/11.` |
| `data_model_v2.dbml`, `data_model_v2.md`, `entity_diagram_v2.md` | Lấy bản main toàn bộ (D6). |
| `UC-10` changelog | Giữ `v10 (2026-11-30)` của main; đánh lại 2 dòng PR thành `v11 (2026-11-28)` lọc khoảng giá AC-28..30, `v12 (2026-11-28)` sắp xếp tên AC-31..32. Thân UC-10/UC-11 không còn chữ "màu". |
| `UC-12`, `UC-14`…`UC-17` | Lấy dòng changelog của main, bỏ dòng 2026-11-29 của PR (D6). |
| `specs/decisions/2026-11-29-catalog-main.md` | Xóa (D6). |

### Phase 2 — File dùng chung
| File | Cách giải |
|---|---|
| `app/main.py` | Lấy bản main. Thêm `app.include_router(catalog_staff_router)` nếu tách router staff. Không lấy mount `/static`, đổi thư mục template, `async root` của PR. |
| `app/modules/catalog/models.py` | Xóa file (giữ `models/` của main). |
| `__init__.py`, `.gitignore`, `.env.example`, `app/config/settings.py` | Giữ kết quả auto-merge (`CATALOG_DEMO`). |
| `app/database/engine.py` | Bản PR (D8). |
| `app/security/session.py` | Giữ thay đổi PR (prefix `/api/v1/catalog/staff` dùng `portal_session`). |
| `app/shared/web/rendering.py` | Giữ filter `vntime` của PR. |
| `app/shared/web/templates/_storefront/header.html` | Theo D1 (action tìm kiếm, link Giới thiệu). |
| `tests/identity/conftest.py` | Bỏ dòng `monkeypatch.setattr("app.modules.catalog.service.session_factory", …)`; nếu test identity render trang chủ cần catalog thì `monkeypatch.setitem(app.state._state, "catalog", CatalogService(session_factory))`. |
| `infra/postgres/*` | Giữ auto-merge. |

### Phase 3 — Port code catalog lên kiến trúc main
Nguồn hành vi: `git show origin/feat/catalog:app/modules/catalog/{service,repository,router,schemas}.py`. Giữ **nguyên** thông báo lỗi tiếng Việt, quy tắc nghiệp vụ, khóa (`FOR UPDATE`, `FOR KEY SHARE`, `pg_advisory_xact_lock`), transaction, `IntegrityError` → 409, cỡ trang (12 khách / 20 staff), lọc khoảng giá sau truy vấn theo `min_price` trên thẻ; status code chỉnh theo D1/D2.

**`schemas.py`** (giữ toàn bộ DTO của main, thêm):
- `CatalogError(Exception)` (message, status).
- Query/path: `CategoryProductsParams(category_key: UUID)`; `ProductListQuery` (`gender_key/size_key/collection_key: UUID | None`, `sort: Literal["newest","price_asc","price_desc","name_asc","name_desc"] = "newest"`, `page: int ≥ 1 = 1`, `min_price/max_price: int | None` 0…999999999999, validator min ≤ max); `SearchQuery(ProductListQuery)` thêm `q: str` (strip, 1…100); `StaffProductListQuery` (`q`, `status: Literal["ACTIVE","INACTIVE"] | None`, `page`); `InfoPageParams(slug: Literal["about","policies","faq"])`; `TaxonomyKindParams(kind: Literal["categories","collections","genders","sizes"])`; `ProductKeyParams`, `TaxonomyItemParams`, `VariantParams` (UUID).
- Form theo mẫu AGENTS §3: `ProductBase` (name 1…255 sau strip, description, category_key, gender_key, collection_key: list[UUID]), `ProductCreate(ProductBase)` (+ `image_url: list[str]`), `ProductUpdate`; `TaxonomyNameForm` (name, giới hạn 255 cho category/collection, 50 cho gender/size — kiểm ở service theo kind); `ConfirmForm(confirm: Literal["yes"])`; `ProductStatusForm`; `GalleryForm` (`gallery_key: list[UUID | None]`, `image_url: list[str]`, `order_no: list[int]`); `VariantBatchForm(size_key: list[UUID], min 1)`; `SizePriceForm` (`size_key: list[UUID]`, `sell_price: list[int | None]` 1…999999999999). Validator URL ảnh (http/https hoặc `/static/`, ≤500, không userinfo).
- Hàm `field_errors(exc: ValidationError) -> dict[str, str]` đổi lỗi sang câu tiếng Việt của PR (ví dụ "Tên bắt buộc, tối đa 255 ký tự", "Giá phải là số nguyên VND từ 1 đến 999999999999").
- Tiền `int` VND, không `float`.

**`repository.py`** — thêm method vào `CatalogRepository` bằng `select`/`db.exec`, `update`, `delete`, `func` (không `text`):
`list_taxonomy`, `find_taxonomy_item(…, lock)`, `find_taxonomy_by_name(…, exclude_key)`, `list_taxonomy_usage`, `insert/update/delete_taxonomy`, `lock_scope(db, scope)` (`func.pg_advisory_xact_lock(func.hashtextextended(scope, 0))`), `find_product_by_key(…, lock)`, `list_variants_by_product_key`, `list_gallery`, `list_product_collection_keys`, `search_products(db, filters, *, staff)` (giữ `unaccent ILIKE` có escape `%`/`_`, LATERAL min/max giá biến thể ACTIVE, ảnh order 1, sắp xếp + khóa phụ `product_id ASC`), `next_product_code`, `insert_product`, `update_product`, `replace_collections`, `replace_gallery`, `lock_references` (`FOR KEY SHARE`). Tái dùng `_product_cards_query` của main khi trùng cột.

**`service.py`** — thêm method vào `CatalogService` (`self._open_session()` + `app.database.transaction.transaction`):
`list_category_products(category_key, query)`, `search_products(query)`, `get_info_page(slug)`, `list_staff_products(query)`, `get_taxonomy_page(kind)`, `create_taxonomy`, `rename_taxonomy`, `delete_taxonomy`, `get_new_product_page()`, `get_product_editor(product_key)`, `create_product(body)`, `update_product(product_key, body)`, `change_product_status`, `delete_product`, `replace_gallery`, `create_variants`, `delete_variant`, `set_size_prices`. Thao tác PR trả 503 giữ 503 và thông báo nguyên văn. Không port `home()`, `detail()`, `get_home_page()` module-level của PR.

**`router.py`** — giữ toàn bộ route main; thêm:
- Khách (prefix `/api/v1/catalog`): `storefront_category_products` (C02), `storefront_search` (C03), `storefront_info_page` (C05).
- Staff `APIRouter(prefix="/api/v1/catalog/staff")`: 15 route C06–C20; dependency nhân viên (giữ `CATALOG_DEMO`; GET thiếu phiên → login portal, POST → 401); D3 cho mọi POST; HTMX → `HX-Redirect`. Route chỉ gọi `CatalogServiceDep`.

**Template** (`app/modules/catalog/templates/`, prefix `catalog/`):
- Khách: `category_products.html`, `search.html`, `info_page.html` — `extends "storefront.html"`, thẻ dùng `_partials/catalog_card.html`, sidebar lọc/sắp xếp/phân trang/ô + thanh giá chuyển từ `filter-sidebar.html`, `listing.html` của PR.
- Staff: `templates/staff/` gồm `layout.html` (chỉ nhánh portal), `products.html`, `edit.html` (form hiển thị `errors` theo trường, bỏ nút đổi trạng thái biến thể), `taxonomy.html`, `components.html`, `error.html`, `unauthorized.html` (401).
- Xóa `templates/catalog/` của PR (home, detail, cards, …).
- Static theo D5.

**Comment UC** (chỉ các hàm sau): router `storefront_category_products` (UC-10), `storefront_search` (UC-11), `storefront_info_page` (UC-13), các route staff sản phẩm/gallery (UC-14), biến thể (UC-15), giá size (UC-16), taxonomy (UC-17); service `list_category_products`, `search_products`, `get_info_page`, `create_product`, `update_product`, `change_product_status`, `delete_product`, `replace_gallery`, `create_variants`, `delete_variant`, `set_size_prices`, `create_taxonomy`, `rename_taxonomy`, `delete_taxonomy`. Mẫu: `# UC-XX <Tên UC> — <bước/luồng> (specs/use-cases/catalog/UC-XX-<slug>.md)`.

### Phase 4 — Sequence & tài liệu
- Chuyển `docs/sequence/C*.md` của PR sang `docs/sequence/catalog/<method>-<tên>.md`, vẽ lại `catalog.router → CatalogService → CatalogRepository → PostgreSQL`, ghi mã contract (C02…) trong tiêu đề:
  - Xóa C01, C04, C21.
  - C02 `get-category-products.md`; C03 `get-search.md`; C05 `get-info-page.md`; C06 `get-staff-products.md`; C07 `get-staff-product-new.md`; C08 `post-staff-product-new.md`; C09 `get-staff-product-edit.md`; C10 `post-staff-product-edit.md`; C11 `post-staff-product-status.md`; C12 `post-staff-product-delete.md`; C13 `post-staff-product-gallery.md`; C14 `post-staff-variants.md`; C15 `post-staff-variant-delete.md`; C16 `post-staff-size-prices.md`; C17 `get-staff-taxonomy.md`; C18 `post-staff-taxonomy-create.md`; C19 `post-staff-taxonomy-edit.md`; C20 `post-staff-taxonomy-delete.md`.
- `docs/sequence/catalog/get-home.md`: trả về bản main.
- `docs/catalog-demo.md`: cập nhật URL.

### Phase 5 — Kiểm chứng
```bash
poetry run python -c "import app.main"
git grep -n "sqlalchemy import text\|text(" -- app/modules/catalog          # rỗng
git grep -n -e "^<<<<<<<" -e "^>>>>>>>" -e "^=======$" -- .                # rỗng
git grep -n "csrf_token\|has_allowed_origin" -- app/modules/catalog          # rỗng
git grep -n "variant-status\|variant_status" -- app/modules/catalog/router.py # rỗng
node --check app/static/js/catalog-filters.js
poetry run pytest -q -p no:cacheprovider tests
```
Claude kiểm chứng thêm: `git diff origin/main` từng file; chạy app, gọi `/`, `/products/SP-0001`, `/api/v1/catalog/categories/<key>/products?min_price=…&sort=name_asc&page=2`, `…?gender_key=abc` (400), `/api/v1/catalog/search?q=…`, `/api/v1/catalog/pages/about`, `/api/v1/catalog/pages/x` (404), `/api/v1/catalog/staff/products` (chưa đăng nhập → login portal), POST staff không phiên (401), POST form tên trống (400 + form giữ dữ liệu); đối chiếu bảng contract C02–C20.

**Điều kiện đạt:** 0 conflict marker; `import app.main` OK; không `text(` trong catalog; test `tests/` không có lỗi mới so với baseline main; các trang trên trả đúng status contract.

### Phase 6 — Kết thúc
- Codex không commit. Sau khi Claude kiểm chứng và dev duyệt: `git add` đúng file, commit merge trên `feat/catalog`:
  `merge: đồng bộ main vào feat/catalog, port catalog sang ORM/CatalogService theo API Contract v1`
- Push `feat/catalog` chỉ khi dev yêu cầu; không force push.

## Ràng buộc cho Codex
- Đọc `AGENTS.md` trước. **Không dùng skill superpowers và gitnexus.**
- Làm trong `D:/Workspace/soobin-swimwear-e-commerce`; không sửa `infra/docker-compose.yml`.
- Không chạy lệnh git ghi (`add`, `rm`, `commit`, `merge`, `checkout`, `reset`, `stash`, `push`); chỉ sửa/xóa file. Lệnh git đọc (`show`, `diff`, `grep`, `status`, `log`) được dùng.
- Không chạy migration, không động DB/Docker/seed thật; không đổi `pyproject.toml`/`poetry.lock`.
- Chỉ sửa file liệt kê trong plan; buộc sửa file khác thì ghi lý do.
- Kiến trúc 3 tầng; route không gọi repository; module khác chỉ qua `facade.py`; tiền `int` VND; thời gian UTC.
- Không sửa hành vi trang/route main đã có; không làm yếu test hiện có.
- Báo lại: file đã sửa/xóa, kết quả thực tế từng lệnh kiểm chứng, điểm lệch plan. Không sửa mục "Kết quả".

## Ngoài phạm vi
- Test AC mới cho UC-10/11/13–17 (D7).
- Tích hợp inventory/ordering/promotion cho thao tác staff đang trả 503.
- Khối "Bán chạy nhất" và sắp xếp bán chạy.
- Đổi URL home/chi tiết của main sang contract (C01, C04).

## Câu hỏi mở
- `[GD]` API Contract v1 cần cập nhật: thêm `min_price`/`max_price` (C02, C03) và `sort=name_asc|name_desc` (UC-10 v12); bỏ `color_key` (C04, C14), `kind=colors` (C17), "chọn màu" ở mục Catalog; bỏ `csrf_token` ở quy ước HTTP (đã chốt SameSite=Lax + Origin); ghi chú C01/C04 đang chạy ở `/` và `/products/{product_id}`.
- `[GD]` C02 với UUID hợp lệ nhưng không tồn tại ở `gender_key/size_key/collection_key`: giữ hành vi PR (bỏ qua bộ lọc đó), chỉ trả 400 khi sai định dạng.
- `[GD]` C03 `q` rỗng: contract ghi 400; PR trả 200 kèm "Vui lòng nhập từ khóa" → theo contract trả 400 kèm thông báo đó.
- `[GD]` PR #23 do `vttbinh031125` mở; dev xác nhận được phép push merge commit lên `feat/catalog`.

## Kết quả

Thực thi 30/11/2026: Codex làm Phase 1–4 (lần chạy thứ hai; lần đầu bị dừng trước khi sửa file). Claude kiểm chứng Phase 5 và stage. Chưa commit.

- **Conflict:** 15 file đã giải, không còn conflict marker. `app/modules/catalog/models.py` đã xóa (dùng `models/` của main).
- **Kiến trúc:** catalog không còn `sqlalchemy.text`, `csrf_token`, `has_allowed_origin`, route C21. Route khách C02/C03/C05 nằm trong `router.py`; route staff C06–C20 tách sang `app/modules/catalog/staff_router.py` (lệch nhỏ so với plan: file riêng thay vì chung `router.py`).
- **pytest** (DB `uc01test` tạo mới từ `init.sql` + `seed.sql` + `uc02-cart-merge.sql`): `132 passed, 1 skipped`. Baseline main không có DB: `6 passed, 1 skipped, 126 errors` (toàn bộ do thiếu `UC01_TEST_DATABASE_URL`).
- **Gọi HTTP trên `uc01test`** (`CATALOG_DEMO=true`): C02 lọc/sắp xếp/phân trang/khoảng giá 200, danh mục không tồn tại 404, bộ lọc sai định dạng 400; C03 tìm có `unaccent` 200, `q` rỗng 400; C05 200/404; staff: tạo 303, trùng tên 409, tên trống 400 giữ form, sửa 303, gallery đổi thứ tự + giữ `gallery_key` + thêm ảnh 303 và lưu đúng, thứ tự sai 400, ngừng bán 303, mở bán 409, biến thể/giá size/xóa sản phẩm 503, biến thể lạ 404, thiếu `confirm` 400, HTMX 200 + `HX-Redirect`, taxonomy tạo/sửa/xóa 303, trùng tên sau chuẩn hóa 409, size > 50 ký tự 400, xóa mục đang dùng 409, `kind=colors` 404; GET staff chưa đăng nhập 303 về login portal, POST 401, POST thiếu Origin 403. Trang `/`, `/products/SP-0001`, `/san-pham/danh-muc/...` của main vẫn 200.
- **Giao diện:** trang danh mục, tìm kiếm, giới thiệu dùng `storefront.html` của main; portal nhân viên giữ layout PR; mobile 375px không tràn ngang.
- **Lưu ý môi trường:** `sobieDB` của dev chưa có extension `unaccent` → tìm kiếm và sắp xếp theo tên sẽ lỗi 503 cho tới khi bật `unaccent` (`init.sql` hiện tại đã có `CREATE EXTENSION IF NOT EXISTS unaccent;`).
- **Câu hỏi mở còn lại:** cập nhật API Contract v1 (mục Câu hỏi mở); quyền push merge commit lên `feat/catalog`.
