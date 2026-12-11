# N13 — POST /api/v1/inventory/staff/goods-receipts/{receipt_key}/cancel

Coverage: UC-33 AC-8,11–13. Authority: Inventory Todoist endpoint N13 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / Inventory route
    participant Identity as Identity public service
    participant Service as Inventory service
    participant Repo as Inventory repository
    participant DB as PostgreSQL
    Staff->>Web: POST /api/v1/inventory/staff/goods-receipts/{receipt_key}/cancel
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Web: require same Origin; parse and validate form
    Web->>Service: cancel_receipt(receipt_key)
    Service->>DB: BEGIN (shared transaction)
    Service->>Repo: lock receipt FIRST; recheck DRAFT; update CANCELLED; keep details, stock and cost unchanged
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

lock receipt FIRST; recheck DRAFT; update CANCELLED; keep details, stock and cost unchanged.
