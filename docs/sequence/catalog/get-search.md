# C03 — GET /api/v1/catalog/search

Trả HTML với `Cache-Control: private, no-cache`. Từ khóa được bỏ khoảng trắng hai đầu và phải dài 1–100 ký tự. Từ khóa được giữ khi đổi trang.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Route as catalog.router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Route: GET /api/v1/catalog/search
    break Từ khóa, sort, page hoặc khoảng giá sai
        Route-->>Client: HTML 400
    end
    Route->>Service: search_products(SearchQuery)
    Service->>Repo: list_taxonomy cho bốn loại bộ lọc
    Repo->>DB: SELECT danh mục, bộ sưu tập, giới tính và size
    DB-->>Repo: Phân loại
    Repo-->>Service: Danh sách lựa chọn
    Service->>Repo: search_products với bộ lọc hợp lệ
    Repo->>DB: SELECT bằng unaccent và ILIKE, escape ký tự đại diện, lấy min/max giá và ảnh thứ nhất
    DB-->>Repo: Sản phẩm và giá biến thể ACTIVE
    Repo-->>Service: Kết quả đã sắp xếp, product_id ASC khi bằng nhau
    Service->>Service: Lọc theo giá thấp nhất trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc và miền thanh giá
    Route-->>Client: HTML 200, search.html
```
