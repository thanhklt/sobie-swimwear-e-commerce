# N12 — POST /portal/inventory/goods-receipts/{receipt_key}/edit

Coverage: UC-33 AC-5,7–10,12. Authority: Inventory Todoist endpoint N12 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_goods_receipts
    participant Identity as Identity public service
    participant Service as inventory.services.goods_receipts
    participant Repo as inventory.repository.goods_receipts / inventory.repository.suppliers
    participant DB as PostgreSQL
    Staff->>Web: POST /portal/inventory/goods-receipts/{receipt_key}/edit
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Web: require same Origin; parse and validate form
    Web->>Service: save_receipt(data,account_key,receipt_key)
    Service->>DB: BEGIN (shared transaction)
    participant Catalog as Catalog public service
    participant CatalogRepo as Catalog repository
    Service->>Catalog: metadata / variants / categories (same session)
    Catalog->>CatalogRepo: read Catalog-owned tables only
    CatalogRepo->>DB: SELECT current metadata / stable filtered page
    Service->>Repo: read_a_goods_receipt_for_update FIRST; recheck DRAFT; read_a_supplier_for_update; require ACTIVE; validate Catalog variants; update_a_goods_receipt (including total); update_goods_receipt_details_for_receipt in the same transaction
    Repo->>DB: lock / validate / write Inventory-owned rows
    DB-->>Repo: current rows
    Repo-->>Service: result
    Service->>DB: COMMIT
    Service-->>Web: result
    Web-->>Staff: 303 receipt detail with current filter/page query string
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_goods_receipt_for_update FIRST; recheck DRAFT; read_a_supplier_for_update; require ACTIVE; validate Catalog variants; update_a_goods_receipt (including total); update_goods_receipt_details_for_receipt in the same transaction.

Validation failure: reload form choices and `list_receipts(status,supplier_key,page)`, then render the submitted values and field errors in the right subform with the receipt list on the left. Invalid list filters or a list loading failure use the existing inventory error response.
