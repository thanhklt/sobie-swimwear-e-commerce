# UC-22 — Hủy đơn hàng

## GET `/admin/orders`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant Route as cancellation_router
    participant Service as cancellation_service
    participant Repo as cancellation_repository
    participant DB as PostgreSQL

    NV->>Route: GET /admin/orders (phiên portal)
    Route->>Route: Kiểm tra vai trò Nhân viên
    Route->>Service: list_employee_orders(page)
    Service->>Repo: Đếm và đọc đơn theo trang
    Repo->>DB: SELECT ordering.order
    DB-->>Route: Dữ liệu danh sách qua Repository và Service
    Route-->>NV: HTML employee_orders.html trong portal chung, active_nav=orders (no-store)
```

## GET `/admin/orders/{order_code}`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant Route as cancellation_router
    participant Service as cancellation_service
    participant Repo as cancellation_repository
    participant Invoice as invoice_service
    participant DB as PostgreSQL

    NV->>Route: GET /admin/orders/{order_code} (phiên portal)
    Route->>Route: Kiểm tra vai trò Nhân viên
    Route->>Service: get_employee_order(order_code)
    Service->>Repo: Đọc đơn, thanh toán, lý do hủy nếu có
    Repo->>DB: SELECT dữ liệu đơn
    alt Không tìm thấy đơn
        Route-->>NV: 404 Không tìm thấy đơn hàng
    else Đơn tồn tại
        opt Đơn đã giao thành công
            Route->>Invoice: staff_invoice_id_for_order
        end
        Route-->>NV: HTML employee_order_detail.html trong portal chung, active_nav=orders (no-store)
    end
```

## POST `/api/v1/ordering/orders/{order_code}/cancel` và `/admin/orders/{order_code}/cancel`

```mermaid
sequenceDiagram
    actor User as Khách hàng hoặc Nhân viên
    participant Route as cancellation_router
    participant Service as cancellation_service
    participant Repo as cancellation_repository
    participant Inventory as inventory.facade
    participant CatalogRepo as catalog.repository
    participant Promotion as promotion.service
    participant Catalog as catalog.facade
    participant DB as PostgreSQL

    User->>Route: POST hủy đơn (Origin hợp lệ, phiên, lý do nếu Nhân viên)
    Route->>Route: Kiểm tra vai trò theo cổng
    Route->>Service: cancel_order(mã đơn, actor, lý do)
    Service->>Service: Kiểm tra lý do của Nhân viên
    Service->>DB: BEGIN
    Service->>Repo: lock_order(mã đơn, ràng buộc chủ đơn nếu là Khách hàng)
    Repo->>DB: SELECT ordering.order FOR UPDATE
    Service->>Service: Kiểm tra trạng thái sau khi lấy khóa
    alt Không đủ quyền hoặc trạng thái không hợp lệ
        Service->>DB: ROLLBACK
        Route-->>User: 404 hoặc chuyển về chi tiết (storefront gửi mã cancel_error)
    else Được phép hủy
        Service->>Repo: Đọc dòng đơn theo thứ tự khóa biến thể
        Service->>Inventory: restore_failed_delivery_stock(db, lines)
        Inventory->>Catalog: restore_stock(db, variant_key, quantity) cho từng dòng
        Catalog->>CatalogRepo: Cộng tồn nguyên tử
        CatalogRepo->>DB: UPDATE catalog.variant.variant_quantity
        Inventory-->>Service: Cờ tồn chuyển từ 0 lên dương
        opt Có voucher hoặc khuyến mãi theo hóa đơn
            Service->>Promotion: Hoàn lượt sử dụng
        end
        Service->>Repo: Cập nhật Đã hủy và thêm dòng lịch sử
        alt Lỗi ghi dữ liệu
            Service->>DB: ROLLBACK
            Route-->>User: Về chi tiết (storefront gửi mã cancel_error=failed)
        else Thành công
            Service->>DB: COMMIT
            opt Tồn chuyển từ 0 lên dương
                Service->>Catalog: invalidate_product_list
            end
            opt Đã hoàn lượt ưu đãi
                Service->>Catalog: invalidate_home_vouchers
            end
            Route-->>User: 303 về chi tiết đơn
        end
    end
```
