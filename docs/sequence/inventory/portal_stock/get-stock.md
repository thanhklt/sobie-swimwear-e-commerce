# N15 — GET /portal/inventory/stock

Coverage: UC-39 AC-1–24. Authority: Inventory Todoist endpoint N15 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=stock`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_stock
    participant Service as inventory.services.stock
    participant CatLookups as catalog.services.lookups
    participant CatTaxonomyRepo as catalog.repository.taxonomy
    participant CatVariantsRepo as catalog.repository.variants
    participant CatProductsRepo as catalog.repository.products
    participant DB as PostgreSQL

    Browser->>Router: stock() — GET /portal/inventory/stock
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. StockQuery sai trả 422
    Router->>Service: list_stock(session_factory, **query.model_dump())
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>CatLookups: inventory_categories(db)
        CatLookups->>CatTaxonomyRepo: read_categories_for_inventory(db)
        CatTaxonomyRepo->>DB: read_categories_for_inventory() — SELECT category
        DB-->>CatTaxonomyRepo: rows
        CatTaxonomyRepo-->>CatLookups: list[dict]
        CatLookups-->>Service: categories
        alt category_key không có trong danh mục
            Service-->>Router: InventoryError 400 "Danh mục không hợp lệ"
            Router-->>Browser: 400 view=error (_error)
        end
        Service->>CatLookups: inventory_products(db, q, category_key, sort, status, offset, limit=8)
        CatLookups->>CatVariantsRepo: read_products_for_inventory(db, **filters)
        CatVariantsRepo->>DB: read_products_for_inventory() — SELECT count + SELECT product GROUP BY, HAVING theo status
        CatVariantsRepo->>DB: read_products_for_inventory() — SELECT variant JOIN size của các sản phẩm trên trang
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: products, variants, count
        CatLookups->>CatProductsRepo: read_products_by_keys(db, product_keys)
        CatProductsRepo->>DB: read_products_by_keys() — SELECT product + ảnh gallery đầu tiên
        DB-->>CatProductsRepo: rows
        CatProductsRepo-->>CatLookups: dict[product_key, row]
        CatLookups-->>Service: list[dict] sản phẩm kèm sizes, total
    end
    Service-->>Router: dict(products, total, page, categories, ...)
    Router->>Router: _render(request, "stock", context)
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    Note over Router,Browser: Lỗi DB trong _database đổi thành InventoryError 503 rồi _error()
```

Malformed page/UUID or unsupported sort: 422 (StockQuery validation); unknown category: 400; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

Catalog filters variants of any status by whole word/contiguous phrase in the product name, ignoring accents and case, or by case-insensitive partial product code (product_id), combined with category when selected. Name matching uses PostgreSQL unaccent and escaped regular expressions with word boundaries; special characters are literal. The status filter matches at least one size before pagination. Legacy low_stock=true maps to warning (0–5). The only view lists eight products per page, sorted by product name or total quantity. Details always include all sizes. Legacy mode parameters are ignored.
