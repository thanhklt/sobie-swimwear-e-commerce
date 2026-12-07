# C18 — POST /api/v1/catalog/staff/taxonomy/{kind}

Hai popup nhận `name` và danh sách `product_key` tùy chọn. Bộ sưu tập nhận thêm ảnh `banner_image` bắt buộc và `banner_description` tùy chọn qua multipart. Loại không hỗ trợ trả 404, tên trùng trả 409. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    participant Files as Thư mục ảnh bộ sưu tập
    Client->>Session: POST /api/v1/catalog/staff/taxonomy/{kind}
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: HTTP 403
    end
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: HTML 401 có liên kết đăng nhập portal
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    Route->>Route: Kiểm tra khóa trên path và đọc form
    Note over Route: Form gửi kèm tham số hai khung
    Route->>Route: CollectionCreateForm hoặc CategoryCreateForm; đọc product_key lặp cho cả hai loại
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, popup tự mở lại, giữ tên/mô tả/lựa chọn; thiếu banner báo lỗi tại ô ảnh
    end
    Route->>Service: create_taxonomy(kind, body)
    opt Tạo bộ sưu tập
        Service->>Service: Kiểm chữ ký JPEG, PNG, WebP và giới hạn 5 MB
        Service->>Files: Ghi ảnh tên UUID
    end
    Service->>Service: Mở transaction
    Service->>Service: Kiểm tra giới hạn tên theo loại
    Service->>Repo: Khóa tên theo loại và tìm trùng tên
    Repo->>DB: pg_advisory_xact_lock và SELECT tên
    opt Có sản phẩm được chọn
        Service->>Repo: count_products_by_keys(db, khóa không trùng)
        Repo->>DB: SELECT COUNT sản phẩm còn tồn tại
        break Có sản phẩm không còn tồn tại
            Service->>Service: Rollback; không gửi DEL
            Route-->>Client: HTML 404, mở lại popup với lỗi
        end
    end
    Service->>Repo: insert_collection với URL ảnh hoặc insert_taxonomy khi tên chưa tồn tại
    Repo->>DB: INSERT mục phân loại và trả khóa
    opt Có sản phẩm được chọn
        Service->>Repo: add_taxonomy_products trong cùng transaction
        Repo->>DB: INSERT catalog.product_category hoặc catalog.product_collection
        Note over Service,DB: Lỗi liên kết rollback cả mục và liên kết; lỗi FK do sản phẩm bị xóa trả thông báo 404. Banner mới được dọn khi rollback.
    end
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:taxa catalog:products
        Service-->>Route: Hoàn tất
        alt Tạo danh mục
            Route-->>Client: 303 về trang hai khung với khóa vừa tạo, các bộ lọc, page=1 và created=1
        else Tạo bộ sưu tập
            Route->>Service: get_created_collection_query với khóa bộ vừa tạo và tham số hai khung
            Service->>Repo: Đọc danh sách bộ sưu tập và tổng liên kết
            Repo->>DB: SELECT các bộ và COUNT liên kết
            Service-->>Route: Vị trí bộ mới trong kết quả, nới bộ lọc trái nếu cần
            Route-->>Client: 303 về hai khung với collection_key, collection_page, các bộ lọc, page=1 và created=1
        end
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        opt Đã ghi ảnh mới
            Service->>Files: Xóa ảnh vừa ghi
        end
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, mở lại popup và giữ tên/mô tả/checkbox; banner cần chọn lại
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
