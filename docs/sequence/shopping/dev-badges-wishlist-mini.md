# Sequence — badges & wishlist mini

## GET `/dev/shopping/badges`

```mermaid
sequenceDiagram
  actor U as Browser
  participant R as shopping.router
  participant S as shopping.service
  participant A as adapters
  U->>R: GET /dev/shopping/badges
  R->>S: get_cart + get_wishlist
  R-->>U: { cart_count, wishlist_count }
```

Badge header hiển thị `n` hoặc `99+` nếu `n > 99`; ẩn khi `n = 0`.

## GET `/dev/shopping/wishlist/mini`

```mermaid
sequenceDiagram
  actor U as Browser
  participant R as shopping.router
  participant S as shopping.service
  U->>R: GET /dev/shopping/wishlist/mini
  R->>S: get_wishlist
  R-->>U: { html, count }
```

Icon tim header mở drawer yêu thích (giống mini-cart).
