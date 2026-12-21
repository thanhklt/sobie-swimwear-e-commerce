# GET /portal/catalog/taxonomy/{kind}/{key}/candidates

UC-17 luồng 2d.1. Ngăn chọn tải lại fragment khi nhập tên hoặc mã sản phẩm hay đổi danh mục.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant RouterCommon as catalog.routers._portal
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant DB as PostgreSQL

    Browser->>Router: staff_taxonomy_candidates() — GET /portal/catalog/taxonomy/{kind}/{key}/candidates
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 303 → portal_login, sai vai trò 403, kind sai 404, key/query sai 400
    Router->>Service: get_taxonomy_candidates(session_factory, kind, key, query)
    Service->>Common: _read_session(session_factory)
    Common-->>Service: db
    Service->>Common: _require_taxonomy_item(db, kind, key)
    Common->>Repo: read_a_taxonomy(db, kind, key)
    Repo->>DB: read_a_taxonomy() — SELECT category hoặc collection theo khóa
    DB-->>Repo: row
    Repo-->>Common: Category | Collection | None
    alt Không tìm thấy
        Common-->>Service: CatalogError 404
        Service-->>Router: CatalogError
        Router->>RouterCommon: _render(request, "portal/taxonomy/_taxonomy_candidates", {"message"}, 404)
        RouterCommon-->>Browser: 404 fragment thông báo lỗi
    end
    Common-->>Service: item
    Service->>Repo: read_products_by_taxonomy(db, kind, key, q, candidates=True, category_key, limit=50, size_type)
    Repo->>DB: read_products_by_taxonomy() — SELECT product chưa thuộc mục JOIN category + ảnh đầu, lọc size_type khi là danh mục
    DB-->>Repo: rows
    Repo-->>Service: items, 0
    Service-->>Router: {"kind", "items"}
    Router->>RouterCommon: _render(request, "portal/taxonomy/_taxonomy_candidates", context)
    RouterCommon-->>Browser: 200 fragment ứng viên
    Note over Service,Browser: Lỗi DB → CatalogError 503 từ _read_session, router trả fragment lỗi 503
```
