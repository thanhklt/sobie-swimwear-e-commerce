# GET /portal/catalog/taxonomy/{kind}/{key}

UC-17 luồng 2c. Liên kết chi tiết cũ của Danh mục và Bộ sưu tập chuyển về trang hai khung. Khung Danh mục hiển thị loại size và thao tác chuyển sản phẩm.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant Service as catalog.services.taxonomy

    Browser->>Router: staff_taxonomy_detail() — GET /portal/catalog/taxonomy/{kind}/{key}
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 303 → portal_login, sai vai trò 403, kind sai 404, key sai 400
    Router->>Service: get_taxonomy_detail(kind, key, query)
    Note over Service: Hàm đồng bộ, không mở DB. Gán category_key hoặc collection_key = key, xóa q, chuyển q cũ sang product_q
    Service-->>Router: TaxonomyListQuery
    Router->>Router: _taxonomy_url(request, kind, current, page=query.page)
    Router-->>Browser: 303 → /portal/catalog/taxonomy/{kind}?category_key hoặc collection_key=key
```
