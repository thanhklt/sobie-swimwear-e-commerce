# Sequence — Wishlist sidebar / API wishlist

## GET `/api/v1/shopping/wishlist`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Catalog as catalog.facade
  participant DB

  Browser->>Router: GET /api/v1/shopping/wishlist
  Router->>Service: get_wishlist_view
  Service->>Repo: list_wishlist_product_keys
  Service->>Catalog: get_products_by_keys
  Catalog->>DB: SELECT product + gallery
  Service-->>Router: items + wishlist_count
  Router-->>Browser: JSON
```

## PUT / DELETE wishlist item

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service

  Browser->>Router: PUT/DELETE /wishlist/items/{product_id}
  Router->>Service: like_product / unlike_product
  Service-->>Router: liked + wishlist_count
  Router-->>Browser: JSON (badge +1 / -1)
```
