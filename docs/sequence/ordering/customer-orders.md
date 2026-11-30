# Sequence — Đơn hàng của tôi / Checkout

## GET `/api/v1/ordering/orders`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Repo as ordering.repository
  participant Catalog as catalog.facade
  participant DB

  Browser->>Router: GET /api/v1/ordering/orders?status=
  alt chưa đăng nhập
    Router-->>Browser: 303 login
  else khách hàng
    Router->>Service: list_customer_orders(status tab)
    Service->>Repo: list_orders_for_account / count / line summaries
    Repo->>DB: SELECT ordering.order + order_detail
    DB-->>Repo: rows
    Service->>Catalog: get_cart_variants (ảnh + tên)
    Service-->>Router: view model (tabs, thumbs)
    Router-->>Browser: HTML orders.html
  end
```

## GET `/api/v1/ordering/orders/{order_code}`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Repo as ordering.repository
  participant Catalog as catalog.facade
  participant DB

  Browser->>Router: GET /orders/{code}
  Router->>Service: get_customer_order
  Service->>Repo: get_order_for_account + details + status_history
  Repo->>DB: SELECT order / detail / history
  Service->>Catalog: get_cart_variants (ảnh dòng)
  Note over Service: VietQR khi payment=QR và chưa PAID
  Service-->>Router: timeline + lines + QR
  Router-->>Browser: HTML order_detail.html
```

## GET `/api/v1/ordering/checkout` + POST COD/QR

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Shopping as shopping.service
  participant Inventory as inventory.service
  participant Identity as identity.facade
  participant Repo as ordering.repository
  participant DB

  Browser->>Router: GET /checkout
  Router->>Service: build_checkout_quote
  Service->>Shopping: get_checkout_items
  Service->>Identity: account_checkout_profile
  Service-->>Router: quote (lines + profile_ready)
  Router-->>Browser: checkout.html (ẩn COD/QR nếu thiếu địa chỉ)

  Browser->>Router: POST /checkout/cod
  Router->>Service: place_cod_order
  Service->>Shopping: list_cart_variant_quantities
  Service->>Inventory: deduct_stock (từng dòng)
  Service->>Repo: create_customer_order + details + history
  Service->>Shopping: remove_ordered_variants
  Service-->>Router: order
  alt EmptyCart / MissingShipping / InsufficientStock / LookupError
    Router-->>Browser: 303 checkout?error=
  else thành công
    Router-->>Browser: 303 order detail
  end
```
