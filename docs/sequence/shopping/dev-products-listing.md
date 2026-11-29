# Sequence — GET /dev/shopping/products

UI thử listing sản phẩm (feature/shopping). Actor: khách / tester.

```mermaid
sequenceDiagram
  actor U as User
  participant R as shopping.router
  participant A as adapters (GD seed)
  participant S as shopping.service
  participant DB as PostgreSQL

  U->>R: GET /dev/shopping/products
  R->>A: list_seed_products
  A->>DB: product / variant / gallery
  A-->>R: products[]
  R->>A: get_demo_account_key
  R->>S: get_wishlist(...)
  S-->>R: wishlist keys
  R-->>U: 200 shopping_products.html
```
