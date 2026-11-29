# Sequence diagrams — module ordering

## UI thử (`/dev/ordering`)

| Endpoint | Sequence |
|---|---|
| GET `/dev/ordering/checkout` | [dev-checkout.md](./dev-checkout.md) |
| POST `/dev/ordering/checkout/addresses` | [dev-checkout-add-address.md](./dev-checkout-add-address.md) |
| POST `/dev/ordering/checkout/addresses/default` | [dev-checkout-set-default.md](./dev-checkout-set-default.md) |
| POST `/dev/ordering/checkout/cod` | [dev-place-cod.md](./dev-place-cod.md) |
| POST `/dev/ordering/checkout/qr` | [dev-place-qr.md](./dev-place-qr.md) |
| GET `/dev/ordering/orders` | [dev-orders-list.md](./dev-orders-list.md) |
| GET `/dev/ordering/orders/{code}` | [dev-order-detail.md](./dev-order-detail.md) |
| POST `/dev/ordering/orders/{code}/cancel` | [dev-cancel-customer.md](./dev-cancel-customer.md) |
| GET `/dev/ordering/orders/{code}/invoice` | [dev-invoice.md](./dev-invoice.md) |

Route production (storefront) chưa gắn — khi làm sẽ bổ sung sequence riêng.
