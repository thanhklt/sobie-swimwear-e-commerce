# Inventory implementation

Inventory uses the staff portal at `/api/v1/inventory/staff`. The Employee overview links to suppliers, goods receipts and stock. Session middleware selects the portal cookie and validates Origin on writes. Inventory routes require Employee. The [Inventory sequence diagrams](sequence/inventory-n01.md) document N01–N15. UC-32, UC-33, UC-34, UC-35 and UC-39 in `specs/` define the business rules.

## Transactions and module interfaces

- A variant identifies a product and size. Inventory reads Catalog data through its public facade. UC-34 locks the draft receipt, Catalog products, Catalog variants and Inventory stock in that order. A confirmed receipt restricts later Catalog product edits to the description.
- A single transaction confirms the receipt and updates quantity and weighted average cost. Cache invalidation increments Redis `catalog:version` after commit. A cache failure logs the receipt code and the confirmation still succeeds.
- Ordering uses `deduct_stock` during order placement and `restore_failed_delivery_stock` when restoring quantities. Ordering holds the transaction and updates the order and its history. The staff stock page reads its own row representation, while `get_stock` continues to return quantity by variant for storefront use.

## Database setup

Fresh Docker Compose databases load `infra/postgres/inventory-support.sql` after `init.sql` and `seed.sql`. Apply `inventory-support.sql` to an existing database before enabling the Inventory routes. The migration initializes supplier and receipt sequences from existing ID watermarks and adds a unique index on trimmed, case-insensitive supplier names. Resolve any existing duplicate normalized supplier names before applying the index. Sequence gaps after rollback are expected. Both natural ID sequences are limited to 9999.

The Inventory acceptance tests use the same dedicated `UC01_TEST_DATABASE_URL` fixture as the Catalog and Ordering tests. Load the Inventory migration before running those tests.
