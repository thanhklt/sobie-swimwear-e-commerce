# C08 — POST /portal/catalog/products/new

Tạo sản phẩm INACTIVE và một biến thể có giá bán cho mỗi size trong cùng transaction. Tồn kho và giá vốn mặc định 0. Form multipart/form-data nhận `name`, `description`, `gender_key`, `category_key`, `size_key` theo loại, các ô `sell_price_<size_key>` và các tệp `gallery_image` tùy chọn. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    participant R2 as Cloudflare R2
    Client->>Session: POST /portal/catalog/products/new
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: HTTP 403
    end
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: HTML 401 có liên kết đăng nhập portal
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    Route->>Route: Đọc form multipart và gom các ô sell_price theo khóa size
    opt Có giá gửi kèm và không gửi size_key
        Route->>Service: get_product_size_options(category_key) để xác định Free size
        Service-->>Route: Loại size và các size của danh mục
    end
    Route->>Route: Chỉ giữ giá của size đã chọn hoặc Free size do hệ thống chọn
    Route->>Route: ProductCreate.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: create_product(body)
    Service->>Service: Kiểm tra các tệp JPEG, PNG hoặc WebP tối đa 5 MB
    Service->>Service: Mở transaction
    Service->>TaxonomyRepo: Khóa giao dịch danh mục, đọc loại size và tập size
    Service->>Service: Kiểm tra size hoặc tự chọn Free size, yêu cầu đủ giá
    break Thiếu giá của size đã chọn
        Service-->>Route: CatalogError 400 với lỗi của từng ô giá thiếu
        Route-->>Client: Hiển thị lại form và dữ liệu đã nhập
    end
    Service->>Repo: Khóa tên, kiểm tra trùng và cấp mã sản phẩm
    Repo->>DB: pg_advisory_xact_lock và SELECT
    Service->>Repo: create_a_product với category_key và kiểm tra SKU
    Repo->>DB: INSERT sản phẩm và SELECT SKU đang tồn tại
    Service->>VariantsRepo: create_variants
    VariantsRepo->>DB: INSERT một variant cho mỗi size với SKU mã SP-size và variant_sell_price
    opt Có ảnh tải lên
        Service->>R2: PUT dưới product-image/{product_id}/{uuid_hex}.{đuôi}
        Service->>Repo: Lưu URL công khai theo thứ tự tệp trong danh sách xem trước, ảnh đầu là ảnh đại diện
        Repo->>DB: INSERT gallery
    end
    DB-->>Repo: Kết quả hoặc lỗi ràng buộc
    Repo-->>Service: product_key, lỗi trùng trả 409
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa sản phẩm?product_created=1
    else Lỗi nghiệp vụ, tải ảnh hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service->>Repo: Đọc lại tham chiếu sau lỗi lưu khi đã thử tải ảnh
        Service->>R2: Dọn object mới hết tham chiếu và đúng mã lượt tải
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
