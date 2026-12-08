# POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/products/remove

UC-17 luồng 2e. Gỡ một hoặc nhiều liên kết đã xác nhận. Sản phẩm có thể còn 0 danh mục.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.staff_router
    participant S as CatalogService
    participant P as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    NV->>R: POST product_key và confirm=yes
    R->>R: Kiểm tra Origin, phiên Nhân viên và form
    Note over NV,R: Form xác nhận gỡ các dòng đã chọn ở trang hiện tại và gửi kèm tham số hai khung.
    R->>S: remove_taxonomy_products(kind, key, body)
    S->>DB: BEGIN
    S->>P: Khóa mục và kiểm tra sản phẩm đã chọn
    P->>DB: SELECT mục FOR KEY SHARE, SELECT các sản phẩm
    alt Mục và sản phẩm còn tồn tại
        S->>P: Xóa các liên kết được chọn
        P->>DB: DELETE từ product_category hoặc product_collection RETURNING khóa sản phẩm
        S->>DB: COMMIT
        S->>Redis: DEL catalog:taxa catalog:products
        S-->>R: Số liên kết vừa gỡ
        R-->>NV: 303 hoặc HTMX 200 + HX-Redirect về hai khung với khóa mục, tham số lọc, trang và thông báo
        Note over NV,R: Lượt GET lấy số lượng và thứ tự mới, dùng trang sản phẩm cuối còn hợp lệ nếu trang yêu cầu vượt số trang.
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
