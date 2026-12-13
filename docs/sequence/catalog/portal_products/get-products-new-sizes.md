# C07b — GET /portal/catalog/products/new/sizes


UC-14 bước 3. Form tạo gọi HTMX khi đổi `category_key` và thay toàn bộ khối size và giá. Lựa chọn size và giá đã nhập bị xóa khi đổi danh mục. Xóa lựa chọn danh mục đưa khối về trạng thái ban đầu.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên, HTMX)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Common as catalog.services._common
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant VariantsRepo as catalog.repository.variants
    participant DB as PostgreSQL

    Browser->>Router: staff_product_new_sizes() — GET /portal/catalog/products/new/sizes
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). ProductSizeOptionsQuery sai 400 "Bộ lọc không hợp lệ"
    Router->>Helper: _page(request, "portal/products/_product_size_options", get_product_size_options(session_factory, query.category_key))
    Helper->>Service: await get_product_size_options(session_factory, category_key)
    alt category_key rỗng
        Service-->>Helper: dict(sizes=(), size_type=None)
    else Có category_key
        Note over Service,DB: _common._read_session(session_factory)
        Service->>Common: _require_taxonomy_item(db, "categories", category_key)
        Common->>TaxonomyRepo: read_a_taxonomy(db, "categories", item_key)
        TaxonomyRepo->>DB: read_a_taxonomy() — SELECT category
        DB-->>TaxonomyRepo: Category | None
        TaxonomyRepo-->>Common: Category | None
        alt Không tìm thấy danh mục
            Common-->>Service: CatalogError 404 "Không tìm thấy danh mục"
            Service-->>Helper: CatalogError 404
            Helper-->>Router: 404 _common/error.html
            Router-->>Browser: 404
        end
        Common-->>Service: Category
        Service->>Service: allowed_sizes(db, category_size_type)
        Service->>VariantsRepo: read_sizes_by_name(db, SIZES_BY_TYPE[size_type])
        VariantsRepo->>DB: read_sizes_by_name() — SELECT size WHERE size_name IN
        DB-->>VariantsRepo: rows
        VariantsRepo-->>Service: dict[size_key, name]
        Service-->>Helper: dict(sizes, size_type)
    end
    Helper->>Helper: _render(request, "portal/products/_product_size_options", context)
    Helper-->>Router: TemplateResponse
    Router-->>Browser: 200 catalog/portal/products/_product_size_options.html
```
