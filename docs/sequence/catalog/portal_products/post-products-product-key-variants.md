# C14 — POST /portal/catalog/products/{product_key}/variants

Nhận `size_key` lặp và `sell_price_<size_key>`. UC-15 tạo biến thể có giá cho size mới và sửa giá size đã có trong một giao dịch. Khi có size được tick, giao dịch khóa phạm vi danh mục trước khóa sản phẩm. PostgreSQL đặt tồn kho và giá vốn mặc định bằng 0. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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

    Browser->>Router: staff_variants_create() — POST /portal/catalog/products/{product_key}/variants
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, khóa sai 400
    Router->>Helper: _submit(submission, request, VariantBatchSubmission, partial(create_variants, session_factory, product_key), destination, load=_workspace(...))
    Helper->>Helper: submission.form_data(), từ chối tệp, submission.size_prices(form), VariantBatchSubmission.model_validate(values)
    Helper->>Service: create_variants(session_factory, product_key, submission)
    rect rgb(235, 245, 255)
        Note over Service,DB: _common._write_transaction(session_factory): session + transaction
        opt Có size được tick
            Service->>Common: _lock_category_sizes(db)
            Common->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.name.category")
            TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        end
        Service->>Service: _require_product(db, product_key, lock=True)
        Service->>ProductsRepo: read_a_product_by_key(db, product_key, lock=True)
        ProductsRepo->>DB: read_a_product_by_key() — SELECT product FOR UPDATE
        DB-->>ProductsRepo: Product | None
        ProductsRepo-->>Service: Product | None (None thì CatalogError 404)
        Service->>VariantsRepo: read_variants_by_product_key(db, product_key)
        VariantsRepo->>DB: read_variants_by_product_key() — SELECT variant JOIN size
        DB-->>VariantsRepo: rows
        VariantsRepo-->>Service: list[dict]
        opt Có size được tick
            Service->>Common: _require_taxonomy_item(db, "categories", product_category_key)
            Common->>TaxonomyRepo: read_a_taxonomy(db, "categories", item_key)
            TaxonomyRepo->>DB: read_a_taxonomy() — SELECT category
            DB-->>TaxonomyRepo: Category | None
            TaxonomyRepo-->>Common: Category | None
            Common-->>Service: Category hoặc CatalogError 404
            Service->>Service: allowed_sizes(db, category_size_type)
            Service->>VariantsRepo: read_sizes_by_name(db, names)
            VariantsRepo->>DB: read_sizes_by_name() — SELECT size
            DB-->>VariantsRepo: rows
            VariantsRepo-->>Service: dict[size_key, name]
            Service->>Service: _validate_selected_sizes(db, sizes, selected)
            opt Size ngoài loại của danh mục
                Service->>TaxonomyRepo: read_taxonomies(db, "sizes")
                TaxonomyRepo->>DB: read_taxonomies() — SELECT size
                DB-->>TaxonomyRepo: rows
                TaxonomyRepo-->>Service: list[dict]
                Service-->>Helper: CatalogError 404 hoặc 400 size_key
            end
        end
        Note over Service: VariantBatchForm.model_validate rồi tách size mới và giá cần sửa
        alt Thiếu giá size mới hoặc xóa giá size đã có
            Service-->>Helper: CatalogError 400 lỗi sell_price theo size
        else Không có size mới và không đổi giá
            Service-->>Helper: (0, skipped, 0) hoặc CatalogError 400 khi không tick size
        end
        opt Có size mới
            Service->>Service: _require_editable(db, product_key, variants=variants)
            Service->>InvService: has_confirmed_receipt(db, variant_keys)
            InvService->>InvRepo: read_a_goods_receipt_detail_exists_for_confirmed_receipts(db, variant_keys)
            InvRepo->>DB: read_a_goods_receipt_detail_exists_for_confirmed_receipts() — SELECT detail JOIN receipt CONFIRMED LIMIT 1
            DB-->>InvRepo: row | None
            InvRepo-->>InvService: bool
            InvService-->>Service: bool (true thì CatalogError 409)
            Service->>Service: _insert_variants(db, product_key, product_id, sizes, new_sizes, new_prices)
            Service->>VariantsRepo: read_variants_existing_ids(db, variant_ids)
            VariantsRepo->>DB: read_variants_existing_ids() — SELECT variant_id
            DB-->>VariantsRepo: rows
            VariantsRepo-->>Service: set[str] (SKU trùng hoặc sai mẫu thì CatalogError 409)
            Service->>VariantsRepo: create_variants(db, variants)
            VariantsRepo->>DB: create_variants() — db.add_all, INSERT variant khi flush
        end
        opt Có giá cần sửa
            Service->>VariantsRepo: update_variants_prices(db, changed)
            VariantsRepo->>DB: update_variants_prices() — UPDATE variant_sell_price từng biến thể
        end
        Note over Service,DB: Thoát khối: COMMIT, lỗi thì ROLLBACK (IntegrityError 409, lỗi DB 503)
    end
    alt Thành công
        Service->>Cache: invalidate(PRODUCTS)
        Cache->>Redis: invalidate() — DEL catalog:products (lỗi chỉ ghi log)
        Service-->>Helper: (created, skipped, updated)
        Helper->>Router: destination(counts)
        Router-->>Helper: edit_url + "?tab=variants&created=..&skipped=..&updated=.." + anchor product-variants
        Helper->>Helper: _redirect(request, target)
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
        Router-->>Browser: 400, 404, 409 hoặc 503 catalog/portal/products/list.html, form_section=variants
    end
```
