# Sequence — GET /dev/shopping/cart/mini

Fragment JSON cho mini-cart drawer. Actor: browser JS.

```mermaid
sequenceDiagram
  actor U as Browser
  participant R as shopping.router
  participant A as adapters (GD seed)
  participant S as shopping.service
  participant DB as PostgreSQL

  U->>R: GET /dev/shopping/cart/mini (Accept JSON)
  R->>A: get_demo_account_key + SeedAvailability/Pricing
  R->>S: get_cart(...)
  S-->>R: CartView
  R->>A: cart_line_display(variant_keys)
  A->>DB: variant / gallery
  R-->>U: 200 { html, subtotal, item_count }
```

Mở drawer: icon bag (`data-open-mini-cart`) hoặc query `?cart=open` sau khi thêm giỏ.
