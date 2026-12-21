# POST /portal/catalog/taxonomy/collections/{key}/products/remove

UC-17 luồng 2e. Gỡ một hoặc nhiều liên kết đã xác nhận. Chỉ áp dụng cho bộ sưu tập.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant RouterCommon as catalog.routers._portal
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant Cache as catalog.cache
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: staff_taxonomy_products_remove() — POST /portal/catalog/taxonomy/collections/{key}/products/remove
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, key sai 400
    Router->>Router: _submit_membership(submission, request, item, query, session_factory, remove=True)
    Router->>RouterCommon: _submit(submission, request, TaxonomyProductsRemoveForm, save, destination, load, section="membership")
    RouterCommon->>RouterCommon: TaxonomyProductsRemoveForm.model_validate(values)
    RouterCommon->>Service: remove_taxonomy_products(session_factory, key, body)
    Service->>Common: _write_transaction(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: _write_transaction: session_factory() + transaction(db)
        Service->>Common: _require_taxonomy_item(db, "collections", key, key_share=True)
        Common->>Repo: read_a_taxonomy(db, "collections", key, key_share=True)
        Repo->>DB: read_a_taxonomy() — SELECT collection FOR KEY SHARE
        Repo-->>Common: Collection | None
        Common-->>Service: item hoặc CatalogError 404
        Service->>Service: _require_taxonomy_products(db, body)
        Service->>Repo: read_a_product_count_by_keys(db, keys)
        Repo->>DB: read_a_product_count_by_keys() — SELECT count product
        Repo-->>Service: int
        Note over Service: Thiếu sản phẩm → CatalogError 404
        Service->>Repo: delete_product_collections(db, key, keys)
        Repo->>DB: delete_product_collections() — DELETE product_collection RETURNING
        Repo-->>Service: removed
    end
    Service->>Cache: invalidate(TAXA, PRODUCTS)
    Cache->>Redis: invalidate() — DEL catalog:taxa catalog:products
    Service-->>RouterCommon: removed
    alt Thành công
        RouterCommon->>RouterCommon: _redirect(request, taxonomy_url(collections, removed=n))
        RouterCommon-->>Browser: 303 hoặc HTMX 200 + HX-Redirect
    else ValidationError, CatalogError hoặc SQLAlchemyError
        RouterCommon->>Router: load() = _taxonomy_page(request, session_factory, "collections", current)
        Router->>Service: get_taxonomy_page(session_factory, "collections", current)
        Note over Service,DB: Đọc lại hai khung như sơ đồ GET /portal/catalog/taxonomy/{kind}
        Service-->>Router: context
        Router-->>RouterCommon: context
        RouterCommon->>RouterCommon: _render(request, "portal/taxonomy/page", context, status)
        RouterCommon-->>Browser: 400/404/409/503 trang hai khung kèm lỗi, hoặc _common/error khi không tải lại được
    end
```
