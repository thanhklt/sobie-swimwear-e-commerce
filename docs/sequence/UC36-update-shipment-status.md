# UC-36 — Cập nhật trạng thái giao hàng

Nhánh giao không thành công thực hiện UC-35 trong cùng transaction cập nhật đơn.

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant Mock as Shipping Simulator
    participant R as API Shipping (Sobie)
    participant S as Shipping Service
    participant F as ordering.facade
    participant O as Ordering Service
    participant I as inventory.facade
    participant C as catalog.facade
    participant CR as catalog.repository
    participant P as Ordering Repository
    participant DB as PostgreSQL
    participant Redis
    Demo->>Mock: POST /orders/{code}/status
    Mock->>Mock: Kiểm tra Origin của trình duyệt
    Mock->>R: POST /api/v1/internal/shipping/status (Bearer token, mã đơn, thao tác)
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
        O->>P: Đọc dòng hàng kèm order_detail_net_amount
        O->>C: Lấy tên, variant_id, size và URL ảnh biến thể
        O->>O: Giá dòng từ net_amount đã lưu (không đọc % khuyến mãi hiện tại)
        Note over O: Thành tiền dòng = net_amount; nhóm đơn giá phân bổ theo số lượng và phần dư; tổng giảm theo sản phẩm = tạm tính gốc − (tổng − ship + giảm đơn)
        O->>O: payment_status = PAID nếu COD, ngược lại lấy trạng thái thanh toán của đơn
        O->>P: Tạo snapshot hóa đơn (có image_url, payment_status, line_total, unit_price_groups); chỉ COD chuyển sang đã thanh toán
    end
    O->>P: Cập nhật trạng thái và ghi lịch sử
    O->>DB: COMMIT
    opt Giao không thành công và có biến thể chuyển tồn từ 0 lên dương
        O->>C: invalidate_product_list()
        C->>Redis: DEL catalog:products
    end
    Note over O,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
    Note over R,O: Trả 404 khi thiếu đơn, 409 kèm trạng thái hiện tại khi thao tác đã cũ.
    R-->>Mock: Trạng thái đã cập nhật hoặc lỗi
    Mock-->>Demo: Cập nhật danh sách hoặc hiện lỗi
    Note over Demo,Mock: Đơn giao thất bại hiện khi bộ lọc phù hợp; dòng không còn nút thao tác.
```
