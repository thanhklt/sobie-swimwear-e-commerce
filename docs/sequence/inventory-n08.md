# N08 — GET /portal/inventory/goods-receipts

Coverage: UC-33 AC-14. Authority: Inventory Todoist endpoint N08 and specs/use-cases/inventory/.

Full pages render `inventory/portal/_page.html` in the shared employee portal (`active_nav=receipts`). HTMX responses render `inventory/portal/_content.html`. Both show the filtered, paginated receipt list on the left and a detail/form subform on the right. The list endpoint shows a selection prompt until a receipt is opened. List links, form actions and redirects retain the current filter/page query string.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_goods_receipts
    participant Identity as Identity public service
    participant Service as inventory.services.goods_receipts
    participant Repo as inventory.repository.goods_receipts / inventory.repository.suppliers
    participant DB as PostgreSQL
    Staff->>Web: GET /portal/inventory/goods-receipts
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Service: list_receipts(status,supplier_key,page)
    Service->>DB: BEGIN (shared transaction)
    Service->>Repo: read_goods_receipts and read_suppliers for filter choices, including inactive suppliers
    Repo->>DB: SELECT Inventory-owned rows
    DB-->>Repo: current rows
    Repo-->>Service: result
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 200 main/subform HTML with list and detail selection prompt
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_goods_receipts and read_suppliers for filter choices, including inactive suppliers.
