# C02 — GET /api/v1/catalog/categories/{category_key}/products

Trả HTML với `Cache-Control: private, no-cache`. Bộ lọc phụ có UUID đúng định dạng nhưng không tồn tại được bỏ qua.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Route as catalog.router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Route: GET /api/v1/catalog/categories/{category_key}/products
    break UUID, sort, page hoặc khoảng giá sai
        Route-->>Client: HTML 400
    end
    Route->>Service: list_category_products(category_key, ProductListQuery)
    Service->>Repo: list_taxonomy cho bốn loại bộ lọc
    Repo->>DB: SELECT danh mục, bộ sưu tập, giới tính và size
    DB-->>Repo: Phân loại
    Repo-->>Service: Danh sách lựa chọn
    break Danh mục không tồn tại
        Service-->>Route: CatalogError 404
        Route-->>Client: HTML 404
    end
    Service->>Service: Bỏ qua khóa bộ lọc phụ không có trong phân loại
    Service->>Repo: search_products với bộ lọc hợp lệ
    Repo->>DB: SELECT sản phẩm ACTIVE thuộc danh mục, LATERAL min/max giá và ảnh thứ nhất
    DB-->>Repo: Sản phẩm và giá biến thể ACTIVE
    Repo-->>Service: Kết quả đã sắp xếp, product_id ASC khi bằng nhau
    Service->>Service: Lọc theo giá thấp nhất trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc và miền thanh giá
    Route-->>Client: HTML 200, category_products.html
```
