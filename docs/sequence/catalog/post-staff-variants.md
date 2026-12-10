# C14 — POST /api/v1/catalog/staff/products/{product_key}/variants

Nhận `size_key` lặp. UC-15 tạo biến thể cho các size mới thuộc loại của danh mục sản phẩm. Giao dịch khóa phạm vi danh mục trước khóa sản phẩm. PostgreSQL đặt tồn kho và giá vốn mặc định bằng 0. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/variants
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
    Route->>Route: VariantBatchForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: create_variants(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm và đọc biến thể hiện có
    Repo->>DB: SELECT catalog.product FOR UPDATE, SELECT catalog.variant
    participant Inventory as inventory.facade
    Service->>Inventory: has_confirmed_receipt(db, variant_keys)
    Service->>Repo: Đọc loại size của danh mục, kiểm tra size đã chọn và trùng SKU
    alt Sản phẩm đã nhập kho, size sai, SKU lỗi, hoặc đang bán và có size mới chưa có giá
        Service->>DB: ROLLBACK
        Service-->>Route: CatalogError
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập
    else Toàn bộ size đã có biến thể
        Service->>DB: COMMIT không ghi
        Service-->>Route: Số lượng tạo bằng 0
        Route-->>Client: Chuyển hướng đến biến thể và báo tất cả size đã có
    else Có size mới hợp lệ
        Service->>Repo: insert_variants(db, variants)
        Repo->>DB: INSERT catalog.variant (tồn kho và giá vốn mặc định 0)
        Service->>DB: COMMIT
        participant Redis
        Service->>Redis: DEL catalog:products
        Service-->>Route: Số lượng tạo và số size bỏ qua
        Route-->>Client: Chuyển hướng đến biến thể và báo kết quả
    end
    Note over Service,DB: Lỗi ghi hoặc commit rollback cả lô. DEL chỉ chạy sau commit thành công.
```
