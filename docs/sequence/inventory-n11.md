# N11 — GET /portal/inventory/goods-receipts/{receipt_key}

Coverage: UC-33 AC-7,14; UC-34 AC-1,4,7. Authority: Inventory Todoist endpoint N11 and specs/use-cases/inventory/.

Full pages render `inventory/portal/_page.html` in the shared employee portal (`active_nav=receipts`). HTMX responses render `inventory/portal/_content.html`. Both show the filtered, paginated receipt list on the left and a detail/form subform on the right. The list endpoint shows a selection prompt until a receipt is opened. List links, form actions and redirects retain the current filter/page query string.

```mermaid
sequenceDiagram
    actor Staff
    participant Web as Session middleware / inventory.routers.portal_goods_receipts
    participant Identity as Identity public service
    participant Service as inventory.services.goods_receipts
    participant Repo as inventory.repository.goods_receipts / inventory.repository.suppliers
    participant DB as PostgreSQL
    Staff->>Web: GET /portal/inventory/goods-receipts/{receipt_key}
    Web->>Identity: authenticate portal_session and renew valid session
    Identity-->>Web: current account and role
    Web->>Web: require EMPLOYEE (Admin/Customer denied)
    Web->>Service: get_receipt(receipt_key)
    Service->>DB: BEGIN (shared transaction)
    participant Catalog as Catalog public service
    participant CatalogRepo as Catalog repository
    Service->>Catalog: metadata / variants / categories (same session)
    Catalog->>CatalogRepo: read Catalog-owned tables only
    CatalogRepo->>DB: SELECT current metadata / stable filtered page
    Service->>Repo: read_a_goods_receipt, read_a_supplier and read_goods_receipt_details; enrich variant metadata via Catalog; show form only if DRAFT
    Repo->>DB: SELECT Inventory-owned rows
    DB-->>Repo: current rows
    Repo-->>Service: result
    Service->>DB: COMMIT
    Service-->>Web: result
    Web->>Service: list_receipts(status,supplier_key,page) for left pane
    Service->>Repo: read_goods_receipts and read_suppliers for filter choices
    Repo->>DB: SELECT Inventory-owned rows
    DB-->>Repo: list and total
    Repo-->>Service: list and total
    Service-->>Web: receipt_list (separate from ACTIVE form suppliers)
    Web-->>Staff: 200 full HTML or HTMX fragment with main/subform
    Note over Service,DB: Database write/commit failure rolls back entire transaction; no success or cache increment.
    Note over Web,Staff: Cache-Control no-store; Vary HX-Request; private DOM history disabled.
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_goods_receipt, read_a_supplier and read_goods_receipt_details; enrich variant metadata via Catalog; show form only if DRAFT.

The draft subform uses the saved receipt-line quantity rather than Catalog stock metadata. Saved unit prices render as integer VND strings, including when PostgreSQL returns a Decimal in scientific notation; invalid submitted strings remain unchanged for validation feedback.

The saved/submitted variant preselects its product and size radio box. Only that product's existing variants are shown; choosing a different product clears the old variant selection. Each line still submits one `variant_key` to the existing create/edit flow.
