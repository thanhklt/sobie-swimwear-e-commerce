# Danh sách đơn hàng nhân viên (main–sub)

`GET /portal/ordering/orders`

UC-23 Main 1–12; 2a; AC-6, AC-9–AC-24. Cache: `Cache-Control: no-store`.

Một trang gồm danh sách đơn bên trái (10 đơn/trang) và chi tiết đơn đang chọn bên phải. Đơn đang chọn nằm trong query `selected`. Bấm dòng gọi lại endpoint này bằng HTMX (`HX-Request`) với `page` + `selected` và thay vùng `#staff-order-results` (cả danh sách lẫn chi tiết).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.staff_orders
    participant P as ordering.repository.orders
    participant I as identity.facade
    participant C as catalog.facade
    participant DB as PostgreSQL
    NV->>R: GET /portal/ordering/orders?status&payment_method&preset&amount_preset&q&page&selected
    R->>R: EMPLOYEE; validate StaffOrdersQuery
    Note over R: Bỏ qua payment_status, notice, error, cancel_error khi validate
    Note over R: preset/amount != custom bỏ qua date_*/amount_* sót
    R->>R: Thông báo kết quả xác nhận/hủy/bàn giao từ notice, error, cancel_error
    alt Khoảng tùy chỉnh không hợp lệ
        R->>S: empty_staff_orders_page(filters đã nhập)
        R-->>NV: HTML form + lỗi; không truy vấn DB, khung chi tiết trống
    else Hợp lệ
        R->>S: list_staff_orders(session_factory, ..., page, selected)
        S->>S: Bounds HCM; future date; order_total_price
        opt Có selected và không có page
            S->>P: read_a_staff_order_position(code, cùng bộ lọc)
            P->>DB: row_number() OVER (order_created_date DESC, order_code DESC) trên tập đã lọc
            DB-->>P: Vị trí của đơn (hoặc không có)
            S->>S: page = ceil(vị trí / 10)
        end
        S->>P: read_a_staff_order_count
        S->>S: Kẹp page vào [1, page_count]
        S->>P: read_staff_orders(limit 10)
        P->>DB: WHERE status AND payment_name AND created_at AND total AND ILIKE fold
        DB-->>P: Trang, created_at DESC
        P-->>S: Dòng đơn
        S->>S: Không có selected thì chọn đơn đầu trang
        S-->>R: Nhãn VND, ngày, phân trang, selected, base_query
        opt Có đơn được chọn
            R->>S: get_staff_order(selected)
            S->>P: read_a_order_by_code, dòng hàng, lịch sử trạng thái; hóa đơn qua repository.invoices
            S->>C: invoice_variant_details (tên, SKU, phân loại, ảnh)
            S->>I: account_email, account_display_names (khách + người đổi trạng thái)
            S->>S: Tiền dòng theo net_line_amounts; tạm tính, giảm giá sản phẩm, giảm giá đơn, ship, tổng
            S->>S: Lịch sử đảo ngược (mới nhất trước)
            S-->>R: Chi tiết + cờ xác nhận/hủy/bàn giao (hoặc None → báo không tìm thấy)
        end
        R->>R: list_next = URL danh sách hiện tại (không kèm notice/error)
        alt HX-Request
            R-->>NV: Fragment portal/orders/_results.html (danh sách + khung chi tiết)
        else Full page
            R-->>NV: portal/orders/list.html no-store / "Không tìm thấy đơn hàng phù hợp"
        end
    end
```
