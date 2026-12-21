# UC-36 — Danh sách đơn trên trang vận chuyển GHTK

Trang giả lập vận chuyển (GHTK) là hệ thống độc lập có kho SQLite riêng, nhận đơn bàn giao từ Sobie qua HTTP (`POST /api/shipments`) và đọc trực tiếp dữ liệu từ SQLite khi hiển thị danh sách (không gọi API đọc DB của Sobie).

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant MR as shipping_mock.router
    participant MS as shipping_mock.store
    participant SQL as GHTK SQLite (shipping.db)
    Demo->>MR: shipping_simulator() — GET /?q, status
    MR->>MS: list_shipments(db_path, q, status)
    MS->>MS: init_db(db_path)
    MS->>SQL: init_db() — CREATE TABLE IF NOT EXISTS shipments
    opt status không thuộc AWAITING_PICKUP, SHIPPING, DELIVERY_FAILED
        MS-->>MR: []
    end
    MS->>MS: chuẩn hóa q — bỏ khoảng trắng và "#" ở đầu, viết hoa
    MS->>SQL: list_shipments() — SELECT order_code, status, status_label [WHERE UPPER(order_code) LIKE %q%] ORDER BY updated_at DESC
    SQL-->>MS: các dòng vận đơn
    MS-->>MR: list mã đơn và trạng thái
    alt Accept application/json
        MR-->>Demo: 200 JSON orders, q, status
    else Trang HTML
        MR-->>Demo: 200 shipping.html
    end
```
