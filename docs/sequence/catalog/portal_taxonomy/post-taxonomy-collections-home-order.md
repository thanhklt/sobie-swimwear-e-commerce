# POST /portal/catalog/taxonomy/collections/home-order

Luồng 2b của UC-17. Form gửi `collection_key` lặp lại theo thứ tự hiển thị. Danh sách có từ 0 đến 5 khóa.
Query của form giữ trạng thái hai khung để dùng cho URL chuyển hướng.
Mã lỗi `home_order_error` (`too_many`, `duplicate`, `not_found`, `invalid`) được tab Bộ sưu tập đổi sang câu thông báo cố định,
không in nguyên văn chuỗi trên URL.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant Cache as catalog.cache
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: staff_collection_home_order() — POST /portal/catalog/taxonomy/collections/home-order
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401 trang unauthorized, sai vai trò 403
    Router->>Router: kiểm tra content-type, request.form_error, submission.form_data()
    Router->>Router: CollectionHomeOrderForm.model_validate({"collection_key": [...]})
    alt ValidationError hoặc form lỗi
        Router-->>Browser: 303 → taxonomy_url(collections, home_order_error=too_many, duplicate hoặc invalid)
    end
    Router->>Service: set_collection_home_order(session_factory, body.collection_key)
    alt Hơn 5 khóa hoặc trùng
        Service-->>Router: CatalogError 400
        Router-->>Browser: 303 → taxonomy_url(collections, home_order_error=invalid)
    end
    Service->>Common: _write_transaction(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: _write_transaction: session_factory() + transaction(db)
        Service->>Repo: create_a_catalog_lock(db, "catalog.name.collection")
        Repo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>Repo: read_collections_for_update(db, keys)
        Repo->>DB: read_collections_for_update() — SELECT collection đang ở trang chủ hoặc trong keys FOR UPDATE
        DB-->>Repo: rows
        Repo-->>Service: list[Collection]
        alt Có khóa không tồn tại
            Service-->>Router: CatalogError 404 (rollback)
            Router-->>Browser: 303 → taxonomy_url(collections, home_order_error=not_found)
        end
        Service->>Repo: update_collections_home_order(db, collections, ordered)
        Repo->>DB: update_collections_home_order() — flush UPDATE home_order_no = NULL rồi gán 1..n khi commit
    end
    Service->>Cache: invalidate(TAXA, PRODUCTS)
    Cache->>Redis: invalidate() — DEL catalog:taxa catalog:products
    Note over Cache,Redis: Lỗi Redis chỉ ghi log cảnh báo
    Service-->>Router: None
    Router-->>Browser: 303 → /portal/catalog/taxonomy/collections?...&saved=1
    Note over Common,Router: Lỗi DB → CatalogError 409/503 → home_order_error=invalid
```
