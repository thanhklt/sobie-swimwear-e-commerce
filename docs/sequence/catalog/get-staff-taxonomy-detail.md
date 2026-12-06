# GET /api/v1/catalog/staff/taxonomy/{kind}/{key}

UC-17 luồng 2c. Nhân viên xem sản phẩm của một danh mục hoặc bộ sưu tập theo tên hoặc mã, 20 sản phẩm mỗi trang.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.staff_router
    participant S as CatalogService
    participant P as CatalogRepository
    participant DB as PostgreSQL
    NV->>R: GET chi tiết với q và page
    R->>R: Kiểm tra phiên Nhân viên, loại mục và UUID
    R->>S: get_taxonomy_detail(kind, key, query)
    S->>P: Đọc mục, đếm liên kết và tìm sản phẩm
    P->>DB: SELECT mục và liên kết qua product_category hoặc product_collection
    alt Mục còn tồn tại
        P->>DB: SELECT tối đa 20 sản phẩm và các danh mục đang liên kết
        DB-->>P: Sản phẩm, ảnh đầu, mã, danh mục, trạng thái
        P-->>S: Dữ liệu và số kết quả tìm
        S-->>R: Context, số sản phẩm và phân trang
        R-->>NV: HTML taxonomy_detail.html trong portal chung
    else Mục đã bị xóa
        R-->>NV: HTML 404
    end
```
