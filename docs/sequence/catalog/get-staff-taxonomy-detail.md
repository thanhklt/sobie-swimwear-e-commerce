# GET /api/v1/catalog/staff/taxonomy/{kind}/{key}

UC-17 luồng 2c. Liên kết chi tiết Danh mục cũ chuyển về trang hai khung. Bộ sưu tập có trang chi tiết riêng, 20 sản phẩm mỗi trang.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.staff_router
    participant S as CatalogService
    participant P as CatalogRepository
    participant DB as PostgreSQL
    NV->>R: GET chi tiết với q và page
    R->>R: Kiểm tra phiên Nhân viên, loại mục và UUID
    alt Danh mục
        R-->>NV: 303 tới /taxonomy/categories với category_key=key, q đổi thành product_q và giữ page
        Note over NV,R: Trang hai khung xử lý khóa nằm ngoài kết quả theo quy tắc chọn mục đầu tiên
    else Bộ sưu tập
        R->>S: get_taxonomy_detail(kind, key, query)
        S->>P: Đọc mục, đếm liên kết và tìm sản phẩm
        P->>DB: SELECT bộ sưu tập và liên kết qua product_collection
        alt Bộ sưu tập còn tồn tại
            P->>DB: SELECT tối đa 20 sản phẩm và các danh mục đang liên kết
            DB-->>P: Sản phẩm, ảnh đầu, mã, danh mục, trạng thái
            P-->>S: Dữ liệu và số kết quả tìm
            S-->>R: Context, số sản phẩm và phân trang
            R-->>NV: HTML taxonomy_detail.html trong portal chung
        else Bộ sưu tập đã bị xóa
            R-->>NV: HTML 404
        end
    end
```
