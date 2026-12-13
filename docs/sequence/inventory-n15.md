# N15 — GET /portal/inventory/stock

Coverage: UC-39 AC-1–24. Authority: Inventory Todoist endpoint N15 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=stock`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_stock
    participant Identity as Identity public service
    participant Service as inventory.services.stock
    participant DB as PostgreSQL
    Staff->>Web: GET /portal/inventory/stock (automatic form submit on category/sort/status change)
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Web: Validate StockQuery(q,category_key,sort,status,low_stock,page)
    Web->>Service: list_stock(q,category_key,sort,status,low_stock,page)
    Service->>DB: BEGIN (shared transaction)
    participant Catalog as catalog.facade
    participant CatalogRepo as Catalog repository
        Service->>Catalog: inventory_categories and inventory_products(q,category_key,sort,status,page)
        Catalog->>CatalogRepo: Group by product, match any size for status, order and page 8 products
        CatalogRepo->>DB: Load all sizes and first gallery image for page keys in batches
        Catalog-->>Service: Products, quantities and SKU details
        Note over Staff,Web: Selecting another product on the page swaps details locally
    Service->>Service: Flag quantities at or below 5
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 200 full HTML or HTMX fragment
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Malformed page/UUID or unsupported sort: 422 (StockQuery validation); unknown category: 400; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

Catalog filters variants of any status by whole word/contiguous phrase in the product name, ignoring accents and case, or by case-insensitive partial product code (product_id), combined with category when selected. Name matching uses PostgreSQL unaccent and escaped regular expressions with word boundaries; special characters are literal. The status filter matches at least one size before pagination. Legacy low_stock=true maps to warning (0–5). The only view lists eight products per page, sorted by product name or total quantity. Details always include all sizes. Legacy mode parameters are ignored.
