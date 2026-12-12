# UC-22 — Hủy đơn hàng

Danh sách và chi tiết đơn của Nhân viên: xem `staff-orders-list.md` và `staff-order-detail.md`. Nhánh Nhân viên của POST hủy: xem thêm `staff-cancel-order.md`.

## POST `/account/orders/{order_code}/cancel` và `/portal/ordering/orders/{order_code}/cancel`

```mermaid
sequenceDiagram
    actor User as Khách hàng hoặc Nhân viên
    participant Route as ordering.routers (storefront_orders, portal_orders)
    participant Service as ordering.services.cancellation
    participant Repo as ordering.repository.orders
    participant Inventory as inventory.facade
    participant CatalogRepo as catalog.repository.variants
    participant Promotion as promotion.facade
    participant Catalog as catalog.facade
    participant DB as PostgreSQL

    User->>Route: POST hủy đơn (Origin hợp lệ, phiên, lý do và next nếu Nhân viên)
    Route->>Route: Kiểm tra vai trò theo cổng
    Route->>Service: cancel_order(mã đơn, actor, lý do)
    Service->>Service: Kiểm tra lý do của Nhân viên (trống / quá 500 ký tự)
    alt Lý do không hợp lệ
        Service-->>Route: CancellationReasonError kèm thông báo đúng lỗi
        Route-->>User: 422 chi tiết đơn, mở popup, giữ nội dung đã nhập
    end
    Service->>DB: BEGIN
    Service->>Repo: read_a_order_for_update(mã đơn, ràng buộc chủ đơn nếu là Khách hàng)
    Repo->>DB: SELECT ordering.order FOR UPDATE
    Service->>Service: Kiểm tra trạng thái sau khi lấy khóa
    alt Không đủ quyền hoặc trạng thái không hợp lệ
        Service->>DB: ROLLBACK
        Route-->>User: 404 hoặc 303 kèm cancel_error (Nhân viên: về next nếu là danh sách đơn, ngược lại về chi tiết)
    else Được phép hủy
        Service->>Repo: Đọc dòng đơn theo thứ tự khóa biến thể
        Service->>Inventory: restore_failed_delivery_stock(db, lines)
        Inventory->>Catalog: restore_stock(db, variant_key, quantity) cho từng dòng
        Catalog->>CatalogRepo: Cộng tồn nguyên tử
        CatalogRepo->>DB: UPDATE catalog.variant.variant_quantity
        Inventory-->>Service: Cờ tồn chuyển từ 0 lên dương
        opt Có voucher hoặc khuyến mãi theo hóa đơn
            Service->>Promotion: refund_promotion
        end
        Service->>Repo: Cập nhật Đã hủy và thêm dòng lịch sử
        alt Lỗi ghi dữ liệu
            Service->>DB: ROLLBACK
            Route-->>User: 303 kèm cancel_error=failed
        else Thành công
            Service->>DB: COMMIT
            opt Tồn chuyển từ 0 lên dương
                Service->>Catalog: invalidate_product_list
            end
            opt Đã hoàn lượt ưu đãi
                Service->>Catalog: invalidate_home_vouchers
            end
            Route-->>User: 303 (Khách: chi tiết đơn ?cancelled=1; Nhân viên: next hoặc chi tiết ?notice=cancelled)
        end
    end
```
