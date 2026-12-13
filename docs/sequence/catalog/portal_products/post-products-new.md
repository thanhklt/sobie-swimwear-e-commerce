# C08 — POST /portal/catalog/products/new

Tạo sản phẩm INACTIVE và một biến thể có giá bán cho mỗi size trong cùng transaction. Tồn kho và giá vốn mặc định 0. Form multipart/form-data nhận `name`, `description`, `gender_key`, `category_key`, `size_key` theo loại, các ô `sell_price_<size_key>` và các tệp `gallery_image` tùy chọn. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Common as catalog.services._common
    participant Storage as catalog.gallery_storage
    participant Cache as catalog.cache
    participant ProductsRepo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    participant R2 as Cloudflare R2

    Browser->>Router: staff_product_create() — POST /portal/catalog/products/new
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401 _common/unauthorized.html, sai vai trò 403
    Router->>Helper: _submit(submission, request, ProductCreate, partial(create_product, session_factory), destination, load=get_new_product_page, load_sizes=get_product_size_options)
    Helper->>Helper: submission.form_data(), tách tệp gallery_image, submission.size_prices(form)
    opt Có giá nhưng không tick size
        Helper->>Service: get_product_size_options(session_factory, category_key)
        Note over Service,DB: _read_session: _require_taxonomy_item + allowed_sizes như GET /new/sizes
        Service-->>Helper: dict(sizes, size_type)
        Note over Helper: size_type FREE thì tự chọn size duy nhất
    end
    Helper->>Helper: ProductCreate.model_validate(values)
    Helper->>Service: create_product(session_factory, body)
    Service->>Storage: validate_images(body.gallery_image)
    Storage->>Storage: _inspect_image(upload) — tối đa 5 MB, JPEG/PNG/WebP
    Storage-->>Service: list[GalleryImage]
    rect rgb(235, 245, 255)
        Note over Service,DB: _gallery_transaction → _common._write_transaction(session_factory): session + transaction
        Service->>Common: _lock_category_sizes(db)
        Common->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.name.category")
        TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>Common: _require_taxonomy_item(db, "categories", category_key)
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
        opt Size đã chọn ngoài loại của danh mục
            Service->>TaxonomyRepo: read_taxonomies(db, "sizes")
            TaxonomyRepo->>DB: read_taxonomies() — SELECT size
            DB-->>TaxonomyRepo: rows
            TaxonomyRepo-->>Service: list[dict]
            Service-->>Helper: CatalogError 404 hoặc 400 size_key
        end
        alt Thiếu giá của size đã chọn
            Service-->>Helper: CatalogError 400 lỗi sell_price theo từng size
        end
        Service->>Service: _lock_unique_product_name(db, body.name)
        Service->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.name.product")
        TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>ProductsRepo: read_a_product_by_name(db, name)
        ProductsRepo->>DB: read_a_product_by_name() — SELECT product_key
        DB-->>ProductsRepo: UUID | None
        ProductsRepo-->>Service: UUID | None
        alt Tên đã tồn tại
            Service-->>Helper: CatalogError 409 "Tên sản phẩm đã tồn tại"
        end
        Service->>ProductsRepo: read_a_product_next_code(db)
        ProductsRepo->>TaxonomyRepo: create_a_catalog_lock(db, "catalog.product.code")
        TaxonomyRepo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        ProductsRepo->>DB: read_a_product_next_code() — SELECT max(substr(product_id)) + 1
        DB-->>ProductsRepo: int
        ProductsRepo-->>Service: code (lớn hơn 9999 thì CatalogError 409)
        Service->>ProductsRepo: create_a_product(db, Product(product_id, ...))
        ProductsRepo->>DB: create_a_product() — INSERT product (flush)
        DB-->>ProductsRepo: product_key
        ProductsRepo-->>Service: product_key
        Service->>Service: _insert_variants(db, product_key, product_id, sizes, selected, prices)
        Service->>VariantsRepo: read_variants_existing_ids(db, variant_ids)
        VariantsRepo->>DB: read_variants_existing_ids() — SELECT variant_id
        DB-->>VariantsRepo: rows
        VariantsRepo-->>Service: set[str] (SKU trùng hoặc sai mẫu thì CatalogError 409)
        Service->>VariantsRepo: create_variants(db, variants)
        VariantsRepo->>DB: create_variants() — db.add_all, INSERT variant khi flush
        opt Có ảnh tải lên
            Service->>Storage: upload_images(product_id, images, attempted)
            Storage->>R2: _put_object(image, key, write_id) — PUT product-image/SP-xxxx/uuid.ext
            R2-->>Storage: OK hoặc lỗi (CatalogError 503)
            Storage-->>Service: list[url]
            Service->>ProductsRepo: update_galleries(db, product_key, rows)
            ProductsRepo->>DB: update_galleries() — DELETE gallery rồi INSERT theo thứ tự
        end
        Note over Service,DB: Thoát khối: COMMIT
    end
    alt Thành công
        Service->>Cache: invalidate(PRODUCTS)
        Cache->>Redis: invalidate() — DEL catalog:products (lỗi chỉ ghi log)
        Service-->>Helper: product_key
        Helper->>Helper: _redirect(request, edit_url + "?product_created=1")
        Helper-->>Router: Response
        Router-->>Browser: 303 → /portal/catalog/products/{key}/edit?product_created=1 (HTMX: 200 + HX-Redirect)
    else Lỗi bất kỳ trong khối giao dịch
        Note over Service,DB: ROLLBACK. IntegrityError thành CatalogError 409, lỗi DB khác 503
        Service->>Service: _remove_unused_gallery_images(session_factory, attempted)
        opt Đã thử tải ảnh do kho quản lý
            Service->>ProductsRepo: read_galleries_referenced_urls(db, urls)
            ProductsRepo->>DB: read_galleries_referenced_urls() — SELECT gallery_url
            DB-->>ProductsRepo: rows
            ProductsRepo-->>Service: set[str]
            loop URL không còn được tham chiếu
                Service->>Storage: delete_owned_image(url, write_id)
                Storage->>R2: _delete_owned(url, write_id) — HEAD rồi DELETE nếu đúng owner và write-id
            end
        end
        Service-->>Helper: CatalogError hoặc ValidationError
        Helper->>Service: get_new_product_page(session_factory)
        Note over Service,DB: _read_session: read_taxonomies genders và categories như GET /new
        Service-->>Helper: context
        opt Form có category_key
            Helper->>Service: get_product_size_options(session_factory, category_key)
            Service-->>Helper: dict(sizes, size_type)
        end
        Helper->>Helper: _render(request, "portal/products/form", context, status)
        Helper-->>Router: TemplateResponse
        Router-->>Browser: 400, 404, 409 hoặc 503 catalog/portal/products/form.html giữ dữ liệu đã nhập
    end
```
