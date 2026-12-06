# N15 — GET /api/v1/inventory/staff/stock

Coverage: UC-39 AC-1–20. Authority: Inventory Todoist endpoint N15 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / Inventory route
    participant Identity as Identity public service
    participant Service as Inventory service
    participant DB as PostgreSQL
    Staff->>Web: GET /api/v1/inventory/staff/stock
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Service: list_stock(q,category_key,page)
    Service->>DB: BEGIN (shared transaction)
    participant Catalog as catalog.facade
    participant CatalogRepo as Catalog repository
    Service->>Catalog: inventory_categories and list_inventory_variants (same session)
    Catalog->>CatalogRepo: read Catalog-owned tables
    CatalogRepo->>DB: SELECT product name, size, SKU and catalog.variant.variant_quantity
    Catalog-->>Service: Page of variants with current quantities
    Service->>Service: Flag quantities at or below 5
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 200 full HTML or HTMX fragment
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

Catalog filters variants of any status by literal name or category and returns 20 per page, sorted by product name then SKU.
