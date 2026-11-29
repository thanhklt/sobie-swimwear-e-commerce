# Sequence — GET /dev/shopping/products/{product_key}

UI thử PDP (feature/shopping). Actor: khách / tester.

```mermaid
sequenceDiagram
  actor U as User
  participant R as shopping.router
  participant A as adapters (GD seed)
  participant S as shopping.service
  participant DB as PostgreSQL

  U->>R: GET /dev/shopping/products/{product_key}
  R->>A: get_product_detail
  A->>DB: product, variants, gallery, stock
  alt không tìm thấy
    A-->>R: None
    R-->>U: 303 → /dev/shopping/products?error=...
  else có sản phẩm
    A-->>R: product detail
    R->>S: get_wishlist (tim)
    R-->>U: 200 shopping_product_detail.html
  end
```

## POST thêm giỏ từ PDP

Form `POST /dev/shopping/cart/add` với `redirect_to` = PDP path → 303 `?cart=open` (mở mini-cart).  
Nút **Thanh toán** gửi thêm `go_checkout=1` → 303 `/dev/ordering/checkout`.
