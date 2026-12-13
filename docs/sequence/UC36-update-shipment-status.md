# UC-36 — Cập nhật trạng thái giao hàng

Nhánh giao không thành công thực hiện UC-35 trong cùng transaction cập nhật đơn.

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant Mock as Shipping Simulator (GHTK)
    participant Store as GHTK SQLite (shipping.db)
    participant R as shipping.routers.internal_shipping
    participant S as shipping.services.simulator
    participant F as ordering.facade
    participant O as Ordering Service
    participant I as inventory.facade
    participant C as catalog.facade
    participant CR as catalog.repository.variants
    participant P as Ordering Repository
    participant DB as PostgreSQL
    participant Redis
    Demo->>Mock: POST /orders/{code}/status
    Mock->>Mock: Kiểm tra Origin của trình duyệt
    Mock->>R: POST /api/v1/webhooks/shipping (Bearer token, mã đơn, thao tác)
    R->>R: Xác thực token và kiểm tra payload
    R->>S: update_simulator_status(code, action)
    S->>F: update_shipping_status(code, action)
    F->>O: update_shipping_status(code, action)
    O->>P: Khóa đơn và kiểm tra trạng thái nguồn
    P->>DB: SELECT ... FOR UPDATE
    alt Giao không thành công
        O->>I: restore_failed_delivery_stock(db, lines)
        loop Từng biến thể theo variant_key ASC
            I->>C: restore_stock(db, variant_key, quantity)
            C->>CR: Cộng tồn trên dòng biến thể
            CR->>DB: UPDATE catalog.variant SET variant_quantity = variant_quantity + quantity
        end
        I-->>O: Có biến thể chuyển tồn từ 0 lên dương hay không
    else Giao thành công
        O->>P: Đánh dấu đã thanh toán nếu là COD và lưu tác vụ xuất hóa đơn
    end
    O->>P: Cập nhật trạng thái và ghi lịch sử
    O->>DB: COMMIT
    opt Giao thành công
        O->>P: Nhận tác vụ đã commit qua FOR UPDATE SKIP LOCKED
        O->>DB: Mở savepoint cho phần phát hành
        O->>P: Kiểm tra hóa đơn hiện có và đọc dòng hàng kèm net_amount
        O->>C: Đọc tên, mã biến thể, size và URL ảnh
        O->>P: Lưu một hóa đơn từ dữ liệu thời điểm phát hành
        alt Phát hành thành công hoặc hóa đơn đã có
            O->>P: Xóa tác vụ hoàn tất
        else Phát hành lỗi
            O->>DB: Rollback savepoint và lưu thời điểm thử lại
            Note over O,DB: Tiến trình nền nhận lại tác vụ khi đến hạn. Trạng thái giao và thanh toán đã được commit.
        end
    end
    opt Giao không thành công và có biến thể chuyển tồn từ 0 lên dương
        O->>C: invalidate_product_list()
        C->>Redis: DEL catalog:products
    end
    Note over O,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
    Note over R,O: Trả 404 khi thiếu đơn, 409 kèm trạng thái hiện tại khi thao tác đã cũ.
    R-->>Mock: Trạng thái đã cập nhật hoặc lỗi 409/404
    alt Webhook trả 200 hoặc 409 kèm trạng thái thực tế
        Mock->>Store: apply_shipment_status(code, status)
    end
    Mock-->>Demo: Cập nhật danh sách hoặc hiện lỗi
    Note over Demo,Mock: Đơn giao thất bại hiện khi bộ lọc phù hợp; dòng không còn nút thao tác.
```
