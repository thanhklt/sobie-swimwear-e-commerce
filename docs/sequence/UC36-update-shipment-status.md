# UC-36 — Cập nhật trạng thái giao hàng

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant R as Route Shipping
    participant S as Shipping Service
    participant O as Ordering Service
    participant I as Inventory Service
    participant C as Catalog Service
    participant P as Ordering Repository
    participant DB as PostgreSQL
    participant Cache as catalog.facade
    participant Redis
    Demo->>R: POST /orders/{code}/status
    R->>R: Kiểm tra Origin và thao tác
    R->>S: update_simulator_status(code, action)
    S->>O: update_shipping_status(code, action)
    O->>P: Khóa đơn và kiểm tra trạng thái nguồn
    P->>DB: SELECT ... FOR UPDATE
    alt Giao không thành công
        O->>I: Cộng lại tồn trong transaction
        I-->>O: Có biến thể chuyển tồn từ 0 lên dương hay không
    else Giao thành công
        O->>P: Đọc dòng hàng kèm order_detail_net_amount
        O->>C: Lấy tên, variant_id, size và URL ảnh biến thể
        O->>O: Giá dòng từ net_amount đã lưu (không đọc % khuyến mãi hiện tại)
        Note over O: Thành tiền dòng = net_amount; đơn giá sau giảm = net // số lượng; tổng giảm theo sản phẩm = tạm tính gốc − (tổng − ship + giảm đơn)
        O->>O: payment_status = PAID nếu COD, ngược lại lấy trạng thái thanh toán của đơn
        O->>P: Tạo snapshot hóa đơn (có image_url, payment_status, line_total); chỉ COD chuyển sang đã thanh toán
    end
    O->>P: Cập nhật trạng thái và ghi lịch sử
    O->>DB: COMMIT
    opt Giao không thành công và có biến thể chuyển tồn từ 0 lên dương
        O->>Cache: invalidate_product_list()
        Cache->>Redis: DEL catalog:products
    end
    Note over O,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
    R-->>Demo: Tải lại danh sách trạng thái
```
