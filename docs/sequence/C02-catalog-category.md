# C02: GET /api/v1/catalog/categories/{category_key}/products

Endpoint trả HTML; vai trò Nhân viên cho đường dẫn staff. CATALOG_DEMO=true bỏ đăng nhập chỉ trong môi trường demo.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog Route
    participant Service as Catalog Service
    participant Repository as Catalog Repository
    participant DB as PostgreSQL catalog
    Browser->>Route: GET /api/v1/catalog/categories/{category_key}/products
    Route->>Service: Dữ liệu đầu vào
    Service->>Service: Validate min_price/max_price và các tham số
    Service->>Repository: Truy vấn dữ liệu catalog nếu cần
    Repository->>DB: SELECT parameterized, ORDER BY tên/giá/ngày và product_id ASC
    DB-->>Repository: Dữ liệu
    Repository-->>Service: Dữ liệu
    Service->>Service: Lọc giá trên thẻ trước đếm và phân trang
    Service-->>Route: Context, miền thanh kéo hoặc lỗi
    Route-->>Browser: HTML 200 hoặc 400/404/503
```
