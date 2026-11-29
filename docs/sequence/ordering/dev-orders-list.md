# Sequence — GET /dev/ordering/orders

UI thử danh sách đơn khách (UC-21). Query: `status` (tab), `q` (prefix mã đơn).

```mermaid
sequenceDiagram
  actor U as Tester
  participant R as ordering.router
  participant A as adapters (GD)
  participant S as ordering.service
  participant Repo as ordering.repository
  participant Shop as shopping.adapters (GD)
  participant DB as PostgreSQL

  U->>R: GET /dev/ordering/orders?status=&q=
  R->>A: get_account_key_by_email
  R->>S: list_customer_orders(status_tab, q)
  S->>Repo: count/list orders (status_in) + count by status
  Repo->>DB: ordering.order
  loop mỗi đơn
    S->>Repo: list_order_details
    S->>Shop: cart_line_display (nhãn + ảnh)
  end
  S-->>R: OrderView[], total, tab_counts
  R-->>U: HTML danh sách + tabs
```
