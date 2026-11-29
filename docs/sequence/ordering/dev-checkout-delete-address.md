# Sequence — POST /dev/ordering/checkout/addresses/delete

Xóa địa chỉ khỏi sổ tại popup checkout (UC-41).

```mermaid
sequenceDiagram
  actor U as Tester
  participant R as ordering.router
  participant A as adapters (GD)
  participant Id as identity.service
  participant DB as PostgreSQL

  U->>R: POST address_key (+ selected hiện tại)
  R->>A: get_account_key_by_email
  R->>Id: delete_shipping_address
  Id->>DB: delete shipping_address
  alt còn địa chỉ khác và đã xóa mặc định
    Id->>DB: set default + sync account mirror
  else không còn địa chỉ
    Id->>DB: clear account mirror
  end
  Id-->>R: ShippingAddressView | None
  R-->>U: 303 → /checkout?selected=…&addr=1 (hoặc view=add)
```
