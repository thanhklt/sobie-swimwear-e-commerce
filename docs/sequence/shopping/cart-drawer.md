# Sequence — Giỏ hàng sidebar / API cart

## GET `/api/v1/shopping/cart`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Catalog as catalog.facade
  participant DB

  Browser->>Router: GET /api/v1/shopping/cart
  Router->>Service: get_cart_view
  Service->>Repo: cart_quantities
  Service->>Catalog: get_cart_variants
  Catalog->>DB: SELECT variant/product/size
  Service-->>Router: items + subtotal + cart_count
  Router-->>Browser: JSON
```

## POST set-qty / remove

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Inventory as inventory.service

  Browser->>Router: POST /cart/set-qty hoặc /cart/remove
  Router->>Service: set_cart_item_quantity
  Service->>Repo: lock_cart
  Service->>Inventory: get_stock_for_cart_merge
  Service->>Repo: set_cart_quantity
  Service-->>Router: cart_count
  Router-->>Browser: JSON
```
