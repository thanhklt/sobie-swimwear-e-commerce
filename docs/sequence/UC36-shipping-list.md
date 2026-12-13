# UC-36 — Danh sách đơn trên trang vận chuyển GHTK

Trang giả lập vận chuyển (GHTK) là hệ thống độc lập có kho SQLite riêng, nhận đơn bàn giao từ Sobie qua HTTP (`POST /api/shipments`) và đọc trực tiếp dữ liệu từ SQLite khi hiển thị danh sách (không gọi API đọc DB của Sobie).

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant Mock as Shipping Simulator (GHTK :8001)
    participant Store as GHTK SQLite (shipping.db)
    Demo->>Mock: GET /?q=…&status=…
    Mock->>Store: list_shipments(q, status)
    Store-->>Mock: Các vận đơn AWAITING_PICKUP / SHIPPING / DELIVERY_FAILED (chỉ mã đơn và trạng thái)
    Mock-->>Demo: HTML hoặc JSON của trang giả lập
```
