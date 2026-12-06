# GET /api/v1/catalog/staff/taxonomy/{kind}/{key}/candidates

UC-17 luồng 2d.1. Ngăn chọn tải lại fragment khi nhập tên hoặc mã sản phẩm hay đổi danh mục.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.staff_router
    participant S as CatalogService
    participant P as CatalogRepository
    participant DB as PostgreSQL
    NV->>R: GET candidates với q và category_key qua htmx
    R->>R: Kiểm tra phiên Nhân viên và tham số
    R->>S: get_taxonomy_candidates(kind, key, query)
    S->>P: Kiểm tra mục còn tồn tại
    P->>DB: SELECT mục
    alt Có mục
        S->>P: Tìm tối đa 50 sản phẩm Đang bán hoặc Ngừng bán
        P->>DB: SELECT phần chưa thuộc mục, lọc bằng EXISTS trên product_category
        P->>DB: SELECT các danh mục của sản phẩm trong kết quả
        P-->>S: Danh sách ứng viên và các danh mục
        S-->>R: Context fragment
        R-->>NV: HTML _taxonomy_candidates.html
    else Mục không tồn tại
        R-->>NV: Fragment 404 với thông báo
    end
```
