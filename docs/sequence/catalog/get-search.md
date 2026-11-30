# C03 — GET /api/v1/catalog/search

Trả HTML với `Cache-Control: private, no-cache`. `q` là tùy chọn. Sau khi cắt khoảng trắng ở hai đầu, hệ thống tự lấy 100 ký tự đầu nếu `q` còn dài hơn 100 ký tự. Khi thiếu `q` hoặc từ khóa rỗng sau khi cắt khoảng trắng, truy vấn lấy toàn bộ sản phẩm hợp lệ theo bộ lọc.

`exclude_accessories` mặc định là `false`. Giá trị `true` loại sản phẩm thuộc danh mục "Phụ kiện". Trên C03, đổi bộ lọc, sắp xếp, chuyển trang và "Xóa bộ lọc" đều giữ `q` và `exclude_accessories`. Nút danh mục điều hướng sang [C02](get-category-products.md).

Tiêu đề có từ khóa là "Kết quả tìm kiếm". Khi không có từ khóa, hệ thống dùng "Đồ bơi" (kèm tên giới tính viết thường nếu `gender_key` hợp lệ) nếu `exclude_accessories=true`, hoặc "Tất cả sản phẩm" nếu `exclude_accessories=false`. Breadcrumb hiển thị `Trang chủ / <tiêu đề>`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Route as catalog.router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Route: GET /api/v1/catalog/search
    Note over Route: Cắt khoảng trắng hai đầu q rồi lấy tối đa 100 ký tự đầu
    break Tham số truy vấn không hợp lệ
        Route-->>Client: HTML 400
    end
    Route->>Service: search_products(SearchQuery)
    Service->>Repo: list_taxonomy cho bốn loại bộ lọc
    Repo->>DB: SELECT danh mục, bộ sưu tập, giới tính và size
    DB-->>Repo: Phân loại
    Repo-->>Service: Danh sách lựa chọn
    opt exclude_accessories=true
        Service->>Service: Tra exclude_category_key từ danh mục Phụ kiện
    end
    Service->>Repo: search_products với bộ lọc hợp lệ
    Repo->>DB: SELECT sản phẩm hợp lệ, loại exclude_category_key nếu có
    Note over Repo,DB: Dùng unaccent và ILIKE khi q có nội dung, escape ký tự đại diện, lấy min/max giá và ảnh thứ nhất
    DB-->>Repo: Sản phẩm và giá biến thể ACTIVE
    Repo-->>Service: Kết quả đã sắp xếp, product_id ASC khi bằng nhau
    Service->>Service: Lọc theo giá thấp nhất trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc, miền thanh giá và page_title
    Route-->>Client: HTML 200, search.html
```
