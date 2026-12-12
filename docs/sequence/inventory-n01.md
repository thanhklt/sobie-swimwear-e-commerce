# N01 — GET /portal/inventory/suppliers

Coverage: UC-32 AC-1,4,6,8,10–12. Authority: Inventory Todoist endpoint N01 and specs/use-cases/inventory/.

Full pages render `inventory/portal/_page.html` in the shared employee portal (`active_nav=suppliers`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_suppliers
    participant Identity as Identity public service
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant DB as PostgreSQL
    Staff->>Web: GET /portal/inventory/suppliers
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Service: list_suppliers(q,page)
    Service->>DB: BEGIN (shared transaction)
    Service->>Repo: read_suppliers (list and count); trimmed literal name search; stable pagination
    Repo->>DB: SELECT Inventory-owned rows
    DB-->>Repo: current rows
    Repo-->>Service: result
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 200 full HTML or HTMX fragment
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_suppliers (list and count); trimmed literal name search; stable pagination.
