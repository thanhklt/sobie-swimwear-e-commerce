# Sobie · Swimwear E-commerce — V1

<p align="center">
  <a href="README.md">Tiếng Việt</a> | <a href="README.en.md">English</a> | <a href="README.jp.md">日本語</a>
</p>

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![HTMX](https://img.shields.io/badge/HTMX-3366CC)
![Jinja](https://img.shields.io/badge/Jinja-B41717)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Redis](https://img.shields.io/badge/Redis-DC382D)

Sobie connects online shopping with store operations. Customers choose styles and sizes and place orders on the **Storefront**. Staff use the **Portal** to track orders, manage stock and coordinate deliveries.

[Screenshots](#showcase) · [Local setup](#start) · [Architecture](#architecture) · [Documentation](#docs)

## Contents

| Product | Design | Development |
|---|---|---|
| [1. Overview](#overview) | [4. Technology stack](#stack) | [8. Project structure](#structure) |
| [2. Screenshots](#showcase) | [5. Architecture](#architecture) | [9. Local setup](#start) |
| [3. Features](#features) | [6. Data model](#data) | [10. Testing](#tests) |
| [12. Roadmap](#roadmap) | [7. Engineering highlights](#engineering) | [11. Documentation](#docs) |

<a id="overview"></a>
## 1. Overview

<p align="center">
  <img src="images/sobie_logo.webp" alt="Sobie logo" width="240">
</p>

**Sobie** sells swimwear and beach accessories from a single warehouse. Each Storefront order updates the available quantity for each size and appears in the Portal for staff to process.

<a id="showcase"></a>
## 2. Screenshots

### Storefront · Home page

[![Sobie home page with search, categories and a button to browse products](images/storefront.png)](images/storefront.png)

### Portal · Sales dashboard

[![Staff dashboard showing sample revenue, gross profit, order status and bestsellers](images/portal.png)](images/portal.png)

### Portal · Statistics

[![Staff view of income and expenses, annual profit comparisons and quarterly product sales](images/portal-statistics.png)](images/portal-statistics.png)

<a id="features"></a>
## 3. Features by role

The business function diagram (BFD) groups the site’s features into **eight areas**. Each column lists the tasks within one area.

[![Sobie’s eight functional areas, from account management to reporting and search](images/sobie_bfd.webp)](images/sobie_bfd.webp)

- **Guests** browse categories and collections, search for products and filter results. When guests sign in, Sobie syncs their cart with their account.
- **Customers** manage their profile and wishlist, select sizes, apply vouchers, place cash-on-delivery (COD) orders and track deliveries.
- **Staff** manage products, suppliers, stock receipts and promotions. In the Portal, they find and confirm orders, hand them over to the carrier, track sales and export Excel reports.
- **Administrators** manage accounts, assign roles when creating accounts and switch users between staff and administrator roles.

The **shipping simulator** models pickup and delivery outcomes. A successful delivery queues an invoice job. A failed delivery restores stock for each size in the order.

<a id="stack"></a>
## 4. Technology stack

| Component | Technology |
|---|---|
| Web application | Python 3.11+, FastAPI, Jinja2, Pydantic Settings |
| Data access | SQLModel, SQLAlchemy AsyncIO, asyncpg |
| Storage | PostgreSQL, Redis |
| Invoices and reports | fpdf2, openpyxl |
| Development environment | Poetry, Docker Compose |
| Testing | pytest, Playwright |

<a id="architecture"></a>
## 5. System architecture

### 5.1. System overview

Sobie is a **modular monolith**. The Storefront and Portal run in one FastAPI application and share PostgreSQL and Redis. Modules communicate through Python function calls. The shipping simulator runs in a separate process and communicates with Sobie over HTTP.

```mermaid
flowchart TB
    Customer[Guests and customers] --> Store
    Staff[Staff and administrators] --> Portal
    subgraph Sobie["Sobie · FastAPI"]
        Store["Storefront"] --> Routes
        Portal["Portal"] --> Routes
        Routes[Routing and access checks] --> Services
        Webhook[Shipping webhook] --> Services
        Jobs[Background jobs] --> Services
        Services[Module services] --> Repos[Module repositories]
    end
    Repos --> PG[("PostgreSQL")]
    Repos --> Redis[("Redis")]
    Services -->|Cache| Redis
    Services -->|Sign in| Google["Google OIDC"]
    Services -->|Send OTP| Mail[SMTP server]
    Services -->|Store product images| R2["Cloudflare R2"]
    Services -->|Hand off order| Carrier[Shipping simulator]
    Carrier -->|Update delivery status| Webhook
```

- **Access control** - FastAPI renders HTML with Jinja2 and exposes JSON endpoints. Shoppers use the Storefront. The Portal checks staff and administrator roles before granting access to internal features.
- **Storage** - PostgreSQL stores accounts, products, stock, orders and business transactions. Redis holds short-lived registration verification data, cached catalog data and bestseller rankings.
- **Background jobs** - The [application lifespan handler](app/main.py) starts a job for pending invoices. It also starts the bestseller refresh job when `TOP_SELLERS_JOB_ENABLED` is enabled. Both run in the FastAPI process.

### 5.2. Module boundaries and interactions

The [application entry point](app/main.py) registers routers for nine modules. Each module controls access to its own data. Services call another module through the functions it exposes in `facade.py`.

Arrows point from the caller to the module that provides the operation.

```mermaid
flowchart LR
    identity -->|Send OTP| notification
    identity -->|Initialize cart| shopping
    search --> identity
    search --> catalog
    search --> ordering
    reporting -->|Sales data| ordering
    reporting -->|Product details| catalog
    ordering -->|Read and update cart| shopping
    ordering -->|Validate discount| promotion
    ordering -->|Lock and deduct stock| catalog
    ordering -->|Request stock restoration| inventory
    inventory -->|Update stock by size| catalog
    ordering -->|Hand off order| shipping
    shipping -->|Delivery outcome| ordering
```

The two other [modules](app/modules/) serve different purposes. [notification](app/modules/notification/facade.py) provides an internal email service. The [payment](app/modules/payment/router.py) router is a stub and is not registered with FastAPI. The `ordering` module currently handles COD.

### 5.3. Checkout architecture

During [checkout](app/modules/ordering/services/checkout.py), `ordering` calls `shopping` to read the cart, `catalog` to lock and deduct stock by size and `promotion` to validate discounts. All modules share a database session for the checkout transaction.

```mermaid
flowchart TD
    Store[Storefront] --> Route
    subgraph Ordering
        Route[Router] --> Checkout[Checkout service]
        Checkout --> Orders[Order repository]
    end
    subgraph Catalog
        Facade[Catalog facade] --> Stock[Stock service]
        Stock --> Items[Variant repository]
    end
    Checkout --> Cart[Shopping facade]
    Checkout --> Facade
    Checkout --> Promo[Promotion facade]
    Orders --> DB[(PostgreSQL)]
    Items --> DB
```

The router validates input. The service coordinates business operations and manages the transaction. Repositories read and write tables owned by their module.

<a id="data"></a>
## 6. Data model

[![Sobie data model](images/data_model.png)](images/data_model.png)

<a id="engineering"></a>
## 7. Engineering highlights

### 7.1. Authentication and authorization

Both the Storefront and Portal use **session-based authentication**. After a successful sign-in, the server creates a session and sends its identifier to the browser in a cookie. On subsequent requests, the server uses this identifier to establish the user’s identity before checking permissions.

- **Account authentication** - Customers can register with an email one-time password (OTP) or sign in with Google. For password accounts, the [identity module](app/modules/identity/repository/accounts.py) uses PostgreSQL’s `pgcrypto` to create and verify bcrypt hashes with a cost factor of 10.
- **Session management** - The Storefront and Portal use separate cookies, `storefront_session` and `portal_session`. On requests carrying a session cookie, the [authentication service](app/modules/identity/services/sessions.py) checks the server-side session and extends it if valid.
- **Role-based access control (RBAC)** - Routes declare permitted roles through [`require_roles()`](app/security/session.py). Only administrators can create accounts or change roles in the [Portal](app/modules/identity/routers/portal_accounts.py). Signed-in staff cannot access these routes directly.

### 7.2. Concurrency control

- **Pessimistic locking** - When two customers order the last item in the same size, the first transaction locks the rows with `FOR UPDATE` before checking stock. The second transaction waits for the lock to be released before checking the remaining quantity.

  Stock checks, promotion redemption, stock deduction and order creation run in **one transaction**. If any step fails, all changes roll back. When a customer [cancels an order](app/modules/ordering/services/cancellation.py), Sobie restores stock within the cancellation transaction.

  <details>
  <summary>View a simplified Python checkout example</summary>

  In [checkout.py](app/modules/ordering/services/checkout.py), each module receives the same `db` session. This example omits price calculations, construction of `lines` and order creation arguments.

  ```python
  async with session_factory() as db, transaction(db):
      quantities = await shopping_facade.list_cart_variant_quantities(
          db, account_key, for_update=True
      )
      stock = await catalog_facade.lock_stock(db, quantities, mode="update")

      for variant_key, quantity in quantities.items():
          locked = stock.get(variant_key)
          if locked is None or quantity > locked["quantity"]:
              raise errors.InsufficientStockError("Insufficient stock for the selected size.")

      # ... Check prices, build lines and confirm the selected discount.
      if selected_promotion_key:
          consumed = await promotion_facade.consume_promotion(db, selected_promotion_key)
          if not consumed:
              raise errors.DiscountChangedError("The discount is no longer valid.")

      for line in lines:
          await catalog_facade.deduct_stock(db, line.variant_key, line.quantity)

      order = await order_repository.create_a_order(db, ...)  # Arguments omitted
      # ... Save order lines and status history, then remove purchased items from the cart.
  ```

  If order creation fails after stock deduction, [transaction(db)](app/database/transaction.py) rolls back both the stock deduction and the promotion redemption. On success, the changes commit together.

  </details>

- **Discount validation** - A discount in the cart may reach its usage limit before checkout. At [order confirmation](app/modules/ordering/services/checkout.py), Sobie rechecks prices, campaign budgets and remaining redemptions. If the discount is no longer valid, Sobie stops checkout and asks the customer to confirm the revised total.

- **Order state transitions** - When a [delivery update arrives](app/modules/ordering/services/shipping_status.py), Sobie locks the order and checks that its current state matches the expected previous state to prevent duplicate processing. A failed delivery restores stock. For a successful delivery, the same transaction updates the status, records COD payment and queues an invoice job. Invoice processing starts after commit.

### 7.3. Redis caching

The Storefront reads four datasets from Redis. The diagram shows each key, its maximum time to live (TTL) and its contents.

```mermaid
flowchart LR
    R[("Redis")] --> P["catalog:products"]
    R --> T["catalog:taxa"]
    R --> V["catalog:home_vouchers"]
    R --> S["reporting:top_sellers:week"]
    P -->|60 min| PD["Name, image, price range and discount<br/>Sizes and availability"]
    T -->|60 min| TD["Categories, collections, gender,<br/>sizes and navigation menu"]
    V -->|Up to 60 min| VD["Voucher code, discount percentage<br/>and minimum order value"]
    S -->|30 min| SD["Top 15 products over the last 7 days<br/>Product ID and units delivered"]
```

- **Storefront data** - On a cache miss or Redis outage, the [catalog module](app/modules/catalog/cache.py) reads from PostgreSQL. For [home page vouchers](app/modules/catalog/services/home.py), Sobie shortens the TTL if voucher eligibility changes within the next hour.
- **Invalidation after checkout** - [Checkout](app/modules/ordering/services/checkout.py) checks stock and discounts within the transaction. After commit, Sobie clears the product list cache if a size sells out or the order uses campaign funds. It clears the home page voucher cache when a voucher reaches its limit or a campaign exhausts its budget.
- **Bestsellers** - When `TOP_SELLERS_JOB_ENABLED` is enabled, a [background job](app/modules/reporting/jobs.py) recalculates the rankings, stores them in Redis for 30 minutes and waits 10 minutes before the next refresh. If the cache is missing, malformed or unavailable, the [reporting service](app/modules/reporting/services/top_sellers.py) calculates the rankings from sales data.

The [identity module](app/modules/identity/repository/challenges.py) also uses Redis to store registration progress, limit OTP requests and count password sign-in attempts by IP address.

<a id="structure"></a>
## 8. Project structure

```text
app/
├── main.py           # Application setup, routers and background jobs
├── modules/          # Business and notification modules
├── security/         # Security infrastructure
└── shared/           # Shared utilities and UI components
infra/                # Docker Compose and PostgreSQL scripts
shipping_mock/        # Shipping simulator
specs/                # Requirements, use cases and data models
docs/sequence/        # Sequence diagrams by module
tests/                # Tests by module
```

<a id="start"></a>
## 9. Local setup

Install Python 3.11 or later, Poetry and Docker with Compose. Open PowerShell in the project root.

**Step 1. Install dependencies and create a local configuration**

```powershell
poetry install --no-root --with test
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Fill in `.env` using the [example configuration](.env.example). Check that connection settings match [Docker Compose](infra/docker-compose.yml) and keep credentials local.

**Step 2. Start PostgreSQL and Redis**

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
docker compose -f infra/docker-compose.yml ps
```

Wait for PostgreSQL to finish initializing. It loads sample data when initializing an empty database.

**Step 3. Start the application**

```powershell
poetry run uvicorn app.main:app --reload
```

Open the [Storefront](http://127.0.0.1:8000/) and compare it with the [screenshots](#showcase).

To test deliveries, run the [shipping simulator](shipping_mock/) in a separate Python environment. From `shipping_mock/`, run `python -m pip install .` and then `python -m shipping_mock`. The simulator and Sobie share `SHIPPING_MOCK_TOKEN` in the root `.env`.

<a id="tests"></a>
## 10. Testing

Tests are grouped by module. Names such as `test_ucXX_acN_...` map tests to acceptance criteria in the [use case specifications](specs/use-cases/README.md).

```powershell
# Run only the ordering tests
poetry run pytest tests/ordering

# Run the full suite
poetry run pytest
```

If Playwright’s Chromium browser is missing, run `poetry run playwright install chromium` before running UI tests.

<a id="docs"></a>
## 11. Documentation

| Topic | Reference |
|---|---|
| Business requirements | [Phase 1 scope](specs/business-requirements/BR-GIAIDOAN1.md) |
| Workflows and acceptance criteria | [Use cases](specs/use-cases/README.md) |
| Entities and relationships | [Entity diagram](specs/entity-model/entity_diagram_v2.md) |
| Data model and sample data | [DBML](specs/entity-model/data_model_v2.dbml) · [PostgreSQL setup](infra/postgres/init.sql) · [Seed data](infra/postgres/seed.sql) |

<a id="roadmap"></a>
## 12. Roadmap

The [specification](specs/use-cases/README.md) divides payment support into two phases.

- **Phase 1** — [Cash on delivery (COD)](specs/use-cases/ordering/UC-19-place-order-cod.md).
- **Phase 2** — [VietQR payments](specs/use-cases/ordering/UC-20-place-order-qr.md), [SePay reconciliation](specs/use-cases/payment/UC-25-confirm-bank-transfer.md) and [automatic cancellation of overdue orders](specs/use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md).

By [default](app/config/settings.py), `QR_PAYMENT_ENABLED=False`. Checkout displays a disabled QR option and accepts COD orders only.
