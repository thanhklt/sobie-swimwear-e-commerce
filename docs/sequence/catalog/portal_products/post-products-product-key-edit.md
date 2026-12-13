# C10 — POST /portal/catalog/products/{product_key}/edit

Cập nhật tên, mô tả và giới tính. Đổi tên hoặc giới tính của sản phẩm có phiếu nhập đã xác nhận trả 409. Sửa mô tả vẫn được. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Form nhận một danh mục. Khi đổi danh mục, giao dịch kiểm tra tất cả size của sản phẩm và từ chối nếu có size ngoài loại của danh mục đích.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Common as catalog.services._common
    participant Cache as catalog.cache
    participant ProductsRepo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant InvService as inventory.services.goods_receipts
    participant InvRepo as inventory.repository.goods_receipts
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: staff_product_update() — POST /portal/catalog/products/{product_key}/edit
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, khóa sai 400
    Router->>Router: _submit_editor(submission, request, session_factory, product_key, query, ProductUpdate, partial(update_product, ...), "product")
    Router->>Helper: _submit(submission, request, ProductUpdate, save, destination, page="portal/products/list", load=_workspace(...))
    Helper->>Helper: submission.form_data(), từ chối tệp tải lên, ProductUpdate.model_validate(values)
    Helper->>Service: update_product(session_factory, product_key, body)
    rect rgb(235, 245, 255)
        Note over Service,DB: _common._write_transaction(session_factory): session + transaction
        Service->>Common: _lock_category_sizes(db)
        Common->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.name.category")
        TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>Service: _require_product(db, product_key, lock=True)
        Service->>ProductsRepo: read_a_product_by_key(db, product_key, lock=True)
        ProductsRepo->>DB: read_a_product_by_key() — SELECT product FOR UPDATE
        DB-->>ProductsRepo: Product | None
        ProductsRepo-->>Service: Product | None (None thì CatalogError 404)
        opt Đổi tên hoặc giới tính
            Service->>Service: _require_editable(db, product_key)
            Service->>VariantsRepo: read_variants_by_product_key(db, product_key)
            VariantsRepo->>DB: read_variants_by_product_key() — SELECT variant JOIN size
            DB-->>VariantsRepo: rows
            VariantsRepo-->>Service: list[dict]
            Service->>InvService: has_confirmed_receipt(db, variant_keys)
            InvService->>InvRepo: read_a_goods_receipt_detail_exists_for_confirmed_receipts(db, variant_keys)
            InvRepo->>DB: read_a_goods_receipt_detail_exists_for_confirmed_receipts() — SELECT detail JOIN receipt CONFIRMED LIMIT 1
            DB-->>InvRepo: row | None
            InvRepo-->>InvService: bool
            InvService-->>Service: bool
            alt Đã có phiếu nhập xác nhận
                Service-->>Helper: CatalogError 409 "Sản phẩm đã nhập kho..."
            end
            Service->>Service: _lock_unique_product_name(db, name, exclude_key=product_key)
            Service->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.name.product")
            TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
            Service->>ProductsRepo: read_a_product_by_name(db, name, exclude_key)
            ProductsRepo->>DB: read_a_product_by_name() — SELECT product_key
            DB-->>ProductsRepo: UUID | None
            ProductsRepo-->>Service: UUID | None (trùng thì CatalogError 409)
        end
        opt Đổi danh mục
            Service->>Common: _require_taxonomy_item(db, "categories", category_key)
            Common->>TaxonomyRepo: read_a_taxonomy(db, "categories", item_key)
            TaxonomyRepo->>DB: read_a_taxonomy() — SELECT category
            DB-->>TaxonomyRepo: Category | None
            TaxonomyRepo-->>Common: Category | None
            Common-->>Service: Category hoặc CatalogError 404
            Service->>VariantsRepo: read_sizes_for_variants(db, product_keys=[product_key])
            VariantsRepo->>DB: read_sizes_for_variants() — SELECT DISTINCT size_name
            DB-->>VariantsRepo: rows
            VariantsRepo-->>Service: set[str]
            Service->>Common: _check_size_type(size_type, names, field="category_key")
            Common-->>Service: OK hoặc CatalogError 409
        end
        Service->>ProductsRepo: update_a_product(db, product)
        ProductsRepo->>DB: update_a_product() — UPDATE product, product_updated_at = now() (flush)
        Note over Service,DB: Thoát khối: COMMIT, lỗi thì ROLLBACK (IntegrityError 409, lỗi DB 503)
    end
    alt Thành công
        Service->>Cache: invalidate(PRODUCTS)
        Cache->>Redis: invalidate() — DEL catalog:products (lỗi chỉ ghi log)
        Service-->>Helper: product_key
        Helper->>Helper: _redirect(request, edit_url + "?tab=product&saved=1" kèm bộ lọc)
        Helper-->>Router: Response
        Router-->>Browser: 303 → /portal/catalog/products/{key}/edit (HTMX: 200 + HX-Redirect)
    else ValidationError hoặc CatalogError
        Helper->>Router: load() → _workspace(session_factory, query, product_key)
        Router->>Service: list_staff_products(session_factory, query)
        Router->>Service: get_product_editor(session_factory, product_key)
        Note over Service,DB: Đọc lại như GET /portal/catalog/products/{product_key}/edit
        Service-->>Router: context
        Router-->>Helper: context
        Helper->>Helper: _render(request, "portal/products/list", context, status)
        Helper-->>Router: TemplateResponse
        Router-->>Browser: 400, 404, 409 hoặc 503 catalog/portal/products/list.html, form_section=product
    end
```
