# Sequence — GET /dev/ordering/orders/{code}

UI thử chi tiết đơn (UC-20 xem lại VietQR khi còn hạn + UNPAID).

```mermaid
sequenceDiagram
  actor U as Tester / KH
  participant R as ordering.router
  participant A as adapters (GD)
  participant S as ordering.service
  participant Repo as ordering.repository
  participant DB as PostgreSQL

  U->>R: GET /dev/ordering/orders/{code}
  R->>A: get_account_key_by_email
  R->>S: get_customer_order
  S->>Repo: load order + list_status_history + order_detail
  Repo->>DB: ordering.*
  S->>S: to_order_view (lines + VietQR + status_history, note=None)
  S-->>R: OrderView
  R-->>U: HTML — timeline ngang + dòng SP + tổng + giao/TT + QR nếu còn
```

Ghi chú:

- Timeline ngang theo `order_status`; lịch sử chi tiết vẫn liệt kê bên dưới.
- KH không thấy `order_status_history_note`; NV xem qua `get_staff_order`.
- Quét VietQR không gọi app. PAID qua SePay (UC-25) /dev giả webhook.
