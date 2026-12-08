# POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/products

UC-17 luồng 2d. Form gửi một hoặc nhiều giá trị `product_key`. Số sản phẩm trong thông báo là số liên kết vừa thêm.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.staff_router
    participant S as CatalogService
    participant P as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    NV->>R: POST danh sách product_key
    R->>R: Kiểm tra Origin, phiên Nhân viên và form
    Note over NV,R: Form ngăn chọn gửi kèm các tham số hai khung.
    R->>S: add_taxonomy_products(kind, key, body)
    S->>DB: BEGIN
    S->>P: Khóa mục và kiểm tra tất cả sản phẩm đã chọn
    P->>DB: SELECT mục FOR KEY SHARE, SELECT các sản phẩm
    alt Mục và sản phẩm còn tồn tại
        S->>P: Ghi liên kết vào bảng của loại mục
        P->>DB: INSERT ON CONFLICT DO NOTHING RETURNING khóa sản phẩm
        S->>DB: COMMIT
        S->>Redis: DEL catalog:taxa catalog:products
        S-->>R: Số liên kết vừa thêm
        R-->>NV: 303 hoặc HTMX 200 + HX-Redirect về hai khung với khóa mục, tham số lọc, trang và thông báo
        Note over NV,R: Với Bộ sưu tập, lượt GET cập nhật số lượng, thứ tự và trang trái. Mục đã chọn được giữ nếu còn khớp bộ lọc.
    else Mục hoặc sản phẩm không còn tồn tại
        S->>DB: ROLLBACK
        S-->>R: E5
        alt Danh mục đã bị xóa
            R-->>NV: Chuyển về danh sách, giữ bộ lọc hai khung, bỏ khóa danh mục, page=1 và missing=1
        else Bộ sưu tập đã bị xóa
            R-->>NV: HTML 404 trong hai khung, giữ bộ lọc, mở bộ còn phù hợp và báo lỗi
        else Sản phẩm đã bị xóa
            R-->>NV: HTML 404 kèm thông báo tải lại danh sách
        end
    end
```
