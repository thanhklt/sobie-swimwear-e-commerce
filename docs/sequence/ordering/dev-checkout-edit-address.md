# Sequence — POST /dev/ordering/checkout/addresses/edit

Sửa địa chỉ trong sổ tại checkout (UC-41).

```mermaid
sequenceDiagram
  actor U as Tester
  participant R as ordering.router
  participant A as adapters (GD)
  participant Id as identity.service
  participant DB as PostgreSQL

  U->>R: POST address_key + name/phone/house/ward/city
  R->>A: get_account_key_by_email
  R->>Id: update_shipping_address
  Id->>DB: update shipping_address
  alt địa chỉ đang mặc định
    Id->>DB: sync account mirror
  end
  Id-->>R: ShippingAddressView
  R-->>U: 303 → /checkout?selected={key}
```
