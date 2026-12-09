# C16 — POST /api/v1/catalog/staff/products/{product_key}/size-prices

Nhận các cặp size_key và sell_price. Nhân viên có thể lưu giá bán cho sản phẩm ở cả hai trạng thái, kể cả sau xác nhận nhập kho. Form staff trả Cache-Control: no-store và Vary: HX-Request.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/size-prices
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
    Route->>Route: SizePriceForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: set_size_prices(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: find_product_by_key với lock=True
    Repo->>DB: SELECT FOR UPDATE trên sản phẩm
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    Service->>Repo: list_variants_by_product_key
    Repo->>DB: Đọc các size của sản phẩm và giá hiện tại
    Service->>Service: Kiểm tra size, giá để trống và xác định các thay đổi
    alt Dữ liệu hợp lệ và có giá cần đổi
        Service->>Repo: update_variant_prices
        Repo->>DB: UPDATE variant_sell_price theo variant_key
        alt Lỗi ghi hoặc commit
            Service->>DB: ROLLBACK toàn bộ
            Service-->>Route: CatalogError
            Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập
        else Ghi thành công
            Service->>DB: COMMIT
            Service->>Redis: DEL catalog:products
            opt Redis lỗi hoặc timeout
                Service->>Service: Ghi log cảnh báo
            end
            Service-->>Route: Hoàn tất
            Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa với saved=1
        end
    else Bảng giá gửi lên trùng giá hiện tại
        Service->>DB: Kết thúc transaction
        Service-->>Route: Hoàn tất
        Route-->>Client: Chuyển về trang chỉnh sửa
    else Dữ liệu không hợp lệ
        Service->>DB: ROLLBACK
        Service-->>Route: CatalogError
        Route-->>Client: HTML 400, giữ dữ liệu và hiển thị lỗi tại size tương ứng
    end
```
