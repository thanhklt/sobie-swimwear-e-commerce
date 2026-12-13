# C18 — POST /portal/catalog/taxonomy/{kind}

Popup Danh mục nhận `name` và `size_type`. Popup Bộ sưu tập nhận `name`, ảnh `banner_image` bắt buộc, `banner_description` và danh sách `product_key` tùy chọn qua multipart. Loại không hỗ trợ trả 404, tên trùng trả 409. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_taxonomy
    participant Service as catalog.services.taxonomy
    participant Repo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    participant Files as Thư mục ảnh bộ sưu tập
    Client->>Session: POST /portal/catalog/taxonomy/{kind}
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
    Route->>Route: Kiểm tra khóa trên path và đọc form
    Note over Route: Form gửi kèm tham số hai khung
    Route->>Route: CategoryCreateForm hoặc CollectionCreateForm, chỉ đọc danh sách product_key cho bộ sưu tập
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, tự mở popup và giữ dữ liệu theo loại. Thiếu banner báo lỗi tại ô ảnh.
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
    alt Tạo danh mục
        Service->>Repo: create_a_category(db, name, size_type)
        Repo->>DB: INSERT danh mục rỗng và trả khóa
    else Tạo bộ sưu tập
        opt Có sản phẩm được chọn
            Service->>Repo: read_a_product_count_by_keys(db, khóa không trùng)
            Repo->>DB: SELECT COUNT sản phẩm còn tồn tại
            break Có sản phẩm không còn tồn tại
                Service->>Service: Rollback, dọn banner và bỏ qua DEL
                Route-->>Client: HTML 404, mở lại popup với lỗi
            end
        end
        Service->>Repo: create_a_collection với URL ảnh
        Repo->>DB: INSERT bộ sưu tập và trả khóa
        opt Có sản phẩm được chọn
            Service->>Repo: create_product_collections trong cùng transaction
            Repo->>DB: INSERT catalog.product_collection
            Note over Service,DB: Lỗi liên kết rollback cả mục và liên kết. Lỗi FK do sản phẩm bị xóa trả 404. Banner mới được dọn khi rollback.
        end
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
        Route-->>Client: HTML lỗi, popup mở lại và giữ dữ liệu theo loại. Nhân viên chọn lại ảnh nếu đang tạo bộ sưu tập.
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
