# N14 — POST /portal/inventory/goods-receipts/{receipt_key}/confirm

Coverage: UC-34 AC-1–18. Authority: Inventory Todoist endpoint N14 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_goods_receipts
    participant Identity as Identity public service
    participant Service as inventory.services.goods_receipts
    participant Repo as inventory.repository.goods_receipts
    participant DB as PostgreSQL
    Staff->>Web: POST /portal/inventory/goods-receipts/{receipt_key}/confirm
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Web: require same Origin; parse and validate form
    Web->>Service: confirm_receipt(receipt_key)
    Service->>DB: BEGIN (shared transaction)
    Service->>Repo: read_a_goods_receipt_for_update; recheck DRAFT; read_goods_receipt_details
    Repo->>DB: SELECT receipt FOR UPDATE; reread details
    participant Catalog as Catalog facade
    participant CatalogRepo as Catalog repository
    Service->>Catalog: lock_stock(db, variant_keys, mode="update")
    Catalog->>CatalogRepo: lock all parents, then all variants (same session)
    CatalogRepo->>DB: SELECT catalog.product ORDER BY product_key FOR UPDATE
    CatalogRepo->>DB: SELECT quantity and cost FROM catalog.variant ORDER BY variant_key FOR UPDATE
    Catalog-->>Service: Locked quantities and costs
    Service->>Service: weighted average using Decimal, ROUND_HALF_UP
    loop Each receipt line
        Service->>Catalog: set_stock(db, variant_key, quantity, cost_price)
        Catalog->>CatalogRepo: update quantity and cost
        CatalogRepo->>DB: UPDATE variant_quantity and variant_cost_price
    end
    Service->>Repo: update_a_goods_receipt_to_confirmed
    Repo->>DB: UPDATE inventory.goods_receipt
    Service->>DB: COMMIT all changes
    participant Redis
    Service->>Catalog: bump_catalog_version() AFTER commit
    Catalog->>Redis: INCR catalog:version with bounded timeout
    alt INCR fails or times out
        Catalog-->>Service: raise error
        Service->>Service: log receipt ID; no rollback and no retry
    else INCR succeeds
        Catalog->>Redis: DEL catalog:products via catalog.cache.invalidate
        opt Redis DEL fails
            Catalog->>Catalog: cache invalidation logs a warning
        end
    end
    Service-->>Web: committed success
    Web-->>Staff: 303 receipt detail with current filter/page query string (even if cache failed)
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success, INCR or DEL.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

The receipt lock comes first, followed by parent products and variants in ascending key order. The weighted cost and CONFIRMED status commit together. UC-16 writes the selling price independently under the same product lock.
