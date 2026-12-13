# C09 — GET /portal/catalog/products/{product_key}/edit

Nếu sản phẩm đã có biến thể trên phiếu nhập xác nhận, form thông tin chỉ cho sửa mô tả và danh mục tương thích. Nhân viên vẫn có thể đổi trạng thái bán và sửa giá của size đã có trong khung "Biến thể và giá theo size". Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Common as catalog.services._common
    participant ProductsRepo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant InvService as inventory.services.goods_receipts
    participant InvRepo as inventory.repository.goods_receipts
    participant DB as PostgreSQL

    Browser->>Router: staff_product_edit() — GET /portal/catalog/products/{product_key}/edit
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 303 về portal_login, sai vai trò 403, ProductKeyParams sai 400 "Khóa không hợp lệ", StaffProductListQuery sai 400 "Bộ lọc không hợp lệ"
    Router->>Helper: _page(request, "portal/products/list", _workspace(session_factory, query, params.product_key))
    Helper->>Router: await _workspace(session_factory, query, params.product_key)
    Router->>Service: list_staff_products(session_factory, query)
    Note over Service,DB: _common._read_session(session_factory): mở session đọc, lỗi DB thành CatalogError 503
    Service->>ProductsRepo: read_products(db, filters, staff=True)
    ProductsRepo->>DB: read_products() — SELECT product JOIN gender, giá min/max, ảnh thứ tự 1
    DB-->>ProductsRepo: rows
    opt Có sản phẩm
        ProductsRepo->>TaxonomyRepo: read_products_taxonomies(db, "categories", product_keys)
        TaxonomyRepo->>DB: read_products_taxonomies() — SELECT product JOIN category
        DB-->>TaxonomyRepo: rows
        TaxonomyRepo-->>ProductsRepo: dict[product_key, list]
    end
    ProductsRepo-->>Service: list[dict]
    Service->>TaxonomyRepo: read_taxonomies(db, "categories")
    TaxonomyRepo->>DB: read_taxonomies() — SELECT category
    DB-->>TaxonomyRepo: rows
    TaxonomyRepo-->>Service: list[dict]
    Service->>Common: _pagination(len(items), query.page, page_size=20)
    Common-->>Service: page, pages, window
    Service-->>Router: dict(items, filters, categories, total, pages, page)
    Router->>Service: get_product_editor(session_factory, product_key)
    Note over Service,DB: _common._read_session(session_factory)
    Service->>Service: _require_product(db, product_key)
    Service->>ProductsRepo: read_a_product_by_key(db, product_key)
    ProductsRepo->>DB: read_a_product_by_key() — SELECT product
    DB-->>ProductsRepo: Product | None
    ProductsRepo-->>Service: Product | None
    alt Không có sản phẩm
        Service-->>Router: CatalogError 404 "Không tìm thấy sản phẩm"
        Router-->>Browser: 404 _common/error.html (qua _page)
    end
    Service->>VariantsRepo: read_variants_by_product_key(db, product_key)
    VariantsRepo->>DB: read_variants_by_product_key() — SELECT variant JOIN size
    DB-->>VariantsRepo: rows
    VariantsRepo-->>Service: list[dict]
    Service->>Common: _require_taxonomy_item(db, "categories", product_category_key)
    Common->>TaxonomyRepo: read_a_taxonomy(db, "categories", item_key)
    TaxonomyRepo->>DB: read_a_taxonomy() — SELECT category
    DB-->>TaxonomyRepo: Category | None
    TaxonomyRepo-->>Common: Category | None
    Common-->>Service: Category
    Service->>Common: _taxonomies(db)
    loop categories, collections, genders, sizes
        Common->>TaxonomyRepo: read_taxonomies(db, kind)
        TaxonomyRepo->>DB: read_taxonomies() — SELECT theo bảng phân loại
        DB-->>TaxonomyRepo: rows
        TaxonomyRepo-->>Common: list[dict]
    end
    Common-->>Service: taxa
    Service->>Service: allowed_sizes(db, category_size_type)
    Service->>VariantsRepo: read_sizes_by_name(db, names)
    VariantsRepo->>DB: read_sizes_by_name() — SELECT size
    DB-->>VariantsRepo: rows
    VariantsRepo-->>Service: dict[size_key, name]
    Service->>TaxonomyRepo: read_products_taxonomies(db, "collections", [product_key])
    TaxonomyRepo->>DB: read_products_taxonomies() — SELECT product_collection JOIN collection
    DB-->>TaxonomyRepo: rows
    TaxonomyRepo-->>Service: dict
    Service->>ProductsRepo: read_galleries(db, product_key)
    ProductsRepo->>DB: read_galleries() — SELECT gallery
    DB-->>ProductsRepo: rows
    ProductsRepo-->>Service: list[Gallery]
    Service->>InvService: has_confirmed_receipt(db, variant_keys)
    InvService->>InvRepo: read_a_goods_receipt_detail_exists_for_confirmed_receipts(db, variant_keys)
    InvRepo->>DB: read_a_goods_receipt_detail_exists_for_confirmed_receipts() — SELECT detail JOIN receipt CONFIRMED LIMIT 1
    DB-->>InvRepo: row | None
    InvRepo-->>InvService: bool
    InvService-->>Service: locked
    Service-->>Router: dict(product, variants, gallery, taxa, product_collections, locked)
    Router-->>Helper: context
    Helper->>Helper: _render(request, "portal/products/list", context)
    Helper-->>Router: TemplateResponse
    Router-->>Browser: 200 catalog/portal/products/list.html
    Note over Helper,Browser: CatalogError → _render _common/error với exc.status. SQLAlchemyError → 503
```
