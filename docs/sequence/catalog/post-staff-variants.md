# C14 — POST /portal/catalog/products/{product_key}/variants

Nhận `size_key` lặp và `sell_price_<size_key>`. UC-15 tạo biến thể có giá cho size mới và sửa giá size đã có trong một giao dịch. Khi có size được tick, giao dịch khóa phạm vi danh mục trước khóa sản phẩm. PostgreSQL đặt tồn kho và giá vốn mặc định bằng 0. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    Note over Client: Khi lỗi, giữ tab, bộ lọc, trang và dữ liệu form đã nhập
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant ProductsRepo as catalog.repository.products
    participant DB as PostgreSQL
    Client->>Session: POST /portal/catalog/products/{product_key}/variants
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
    Route->>Route: Kiểm tra khóa size và gom mọi sell_price_<size_key>
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: create_variants(product_key, size_key và mọi giá gửi lên)
    Service->>Service: Mở transaction
    opt Có size được tick
        Service->>TaxonomyRepo: Khóa phạm vi danh mục
    end
    Service->>ProductsRepo: Khóa sản phẩm và đọc biến thể hiện có
    ProductsRepo->>DB: SELECT catalog.product FOR UPDATE, SELECT catalog.variant
    opt Có size được tick
        Service->>TaxonomyRepo: Đọc loại size của danh mục và các size hợp lệ
        Service->>Service: Kiểm tra size đã chọn thuộc loại size
    end
    Service->>Service: Xác định size mới và kiểm tra giá của size mới hoặc size đã có
    Note over Service: Size mới bắt buộc giá. Giá đã lưu không được xóa trắng.
    break Sai loại size, thiếu hoặc sai giá, hoặc E1 không chọn size và không đổi giá
        Service->>DB: ROLLBACK
        Service-->>Route: CatalogError hoặc ValidationError theo trường
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập
    end
    participant Inventory as inventory.facade
    opt Có size mới
        Service->>Inventory: has_confirmed_receipt(db, variant_keys)
        Service->>Repo: Kiểm tra SKU nếu sản phẩm được thêm size
    end
    break E7 có size mới và sản phẩm đã nhập kho, hoặc SKU lỗi
        Service->>DB: ROLLBACK
        Service-->>Route: CatalogError
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập
    end
    alt Chỉ chọn size đã có và không đổi giá
        Service->>DB: COMMIT không ghi
        Service-->>Route: (0, skipped, 0)
    else Có size mới hoặc giá thay đổi
        opt Có size mới
            Service->>Repo: create_variants(db, variants)
            Repo->>DB: INSERT catalog.variant kèm variant_sell_price
        end
        opt Có giá thay đổi
            Service->>Repo: update_variants_prices(db, prices)
            Repo->>DB: UPDATE variant_sell_price
        end
        Service->>DB: COMMIT
        participant Redis
        Service->>Redis: DEL catalog:products
        Service-->>Route: (created, skipped, updated)
    end
    Route-->>Client: Chuyển hướng đến tab=variants, giữ bộ lọc và báo kết quả
    Note over Service,DB: Lỗi ghi hoặc commit rollback cả lô. DEL chỉ chạy sau commit thành công.
```
