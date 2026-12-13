# C07 — GET /portal/catalog/products/new

Mở mẫu tạo sản phẩm. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant DB as PostgreSQL

    Browser->>Router: staff_product_new() — GET /portal/catalog/products/new
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 303 về portal_login, sai vai trò 403
    Router->>Helper: _page(request, "portal/products/form", get_new_product_page(session_factory))
    Helper->>Service: await get_new_product_page(session_factory)
    Note over Service,DB: _common._read_session(session_factory): lỗi DB thành CatalogError 503
    Service->>TaxonomyRepo: read_taxonomies(db, "genders")
    TaxonomyRepo->>DB: read_taxonomies() — SELECT gender
    DB-->>TaxonomyRepo: rows
    TaxonomyRepo-->>Service: list[dict]
    Service->>TaxonomyRepo: read_taxonomies(db, "categories")
    TaxonomyRepo->>DB: read_taxonomies() — SELECT category kèm size_type
    DB-->>TaxonomyRepo: rows
    TaxonomyRepo-->>Service: list[dict]
    Service-->>Helper: dict(taxa, product=None, locked=False, sizes=(), size_type=None)
    Helper->>Helper: _render(request, "portal/products/form", context)
    Helper-->>Router: TemplateResponse
    Router-->>Browser: 200 catalog/portal/products/form.html
    Note over Helper,Browser: CatalogError → _common/error với exc.status. SQLAlchemyError → 503
```
