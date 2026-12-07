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
    Note over NV,R: Với Danh mục, form ngăn chọn giữ các tham số hai khung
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
        alt Thêm vào danh mục
            R-->>NV: 303 hoặc HTMX 200 + HX-Redirect về hai khung với khóa danh mục, tham số lọc, trang và thông báo
        else Thêm vào bộ sưu tập
            R-->>NV: 303 về chi tiết với thông báo thành công
        end
    else Mục hoặc sản phẩm không còn tồn tại
        S->>DB: ROLLBACK
        S-->>R: E5
        R-->>NV: Báo lỗi tại trang của mục hoặc chuyển về danh sách nếu mục đã bị xóa
        Note over NV,R: Với danh mục đã xóa, giữ bộ lọc hai khung, bỏ khóa danh mục, page=1 và missing=1.
    end
```
