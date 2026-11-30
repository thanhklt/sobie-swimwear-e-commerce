# GET /

Trang chủ catalog render dữ liệu demo từ `catalog/home_sample.py` và tra khóa giới tính khi render. Bốn thẻ bán chạy theo thứ tự của seed demo. Trình duyệt tải ảnh danh mục và sản phẩm từ R2.

Thẻ sản phẩm mở [trang chi tiết](get-product-detail.md). Tab và thẻ Phụ kiện mở [mục Phụ kiện](get-accessories.md).

Các ô Đồ bơi nữ, nam và trẻ em mở [trang tìm kiếm](get-search.md) với `exclude_accessories=true` và `gender_key` tương ứng nếu tìm được theo tên. Nếu thiếu tên hoặc có lỗi khi đọc danh sách giới tính, liên kết chỉ chứa `exclude_accessories=true`. Hai liên kết "Xem tất cả sản phẩm" mở trang tìm kiếm không kèm tham số, sắp xếp mặc định "Mới nhất".

Khi mở menu Sản phẩm hoặc Bộ sưu tập, trình duyệt gọi [API điều hướng Catalog](get-navigation.md).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Main as main.root
    participant Router as catalog.router
    participant Service as catalog.service
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Sample as catalog.home_sample
    participant Render as Jinja
    participant R2 as Cloudflare R2
    Browser->>Main: GET /
    alt Accept chứa text/html
        Main->>Router: await storefront_home(request, catalog)
        Router->>Service: await get_home_page()
        Service->>Repo: list_taxonomy(db, "genders")
        Repo->>DB: SELECT khóa và tên giới tính
        alt Đọc được dữ liệu giới tính
            DB-->>Repo: Danh sách giới tính
            Repo-->>Service: Khóa và tên giới tính
        else Lỗi truy vấn hoặc kết nối
            Repo-->>Service: Lỗi đọc giới tính
            Service->>Service: Dùng danh sách giới tính rỗng
        end
        Service->>Sample: Đọc dữ liệu mẫu
        Sample-->>Service: HomePage
        Service->>Service: Tạo URL tìm kiếm cho ba ô Đồ bơi
        Service-->>Router: HomePage với URL đã cập nhật
        Router->>Render: catalog/home.html + HomePage + request
        Render-->>Router: HTML (khu vực tài khoản dựa trên phiên middleware đã xác thực)
        Router-->>Main: HTML (private, no-cache; Vary: Accept)
        Main-->>Browser: 200 HTML
        Browser->>R2: GET ảnh danh mục và ảnh sản phẩm
        R2-->>Browser: 200 ảnh
    else Accept khác
        Main-->>Browser: 200 JSON (Vary: Accept)
    end
```
