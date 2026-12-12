# N07 — POST /portal/inventory/suppliers/{supplier_key}/delete

Coverage: UC-32 AC-5,8. Authority: Inventory Todoist endpoint N07 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_suppliers
    participant Identity as Identity public service
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers / inventory.repository.goods_receipts
    participant DB as PostgreSQL
    Staff->>Web: POST /portal/inventory/suppliers/{supplier_key}/delete
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Web: require same Origin; parse and validate form
    Web->>Service: delete_supplier(supplier_key)
    Service->>DB: BEGIN (shared transaction)
    Service->>Repo: read_a_supplier_for_update; read_a_goods_receipt_exists_for_supplier (all states); refuse references or delete_a_supplier
    Repo->>DB: lock / validate / write Inventory-owned rows
    DB-->>Repo: current rows
    Repo-->>Service: result
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 303 supplier list or receipt detail
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_supplier_for_update; read_a_goods_receipt_exists_for_supplier (all states); refuse references or delete_a_supplier.
