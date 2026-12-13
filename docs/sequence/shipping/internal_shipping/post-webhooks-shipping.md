# UC-36 — Cập nhật trạng thái giao hàng

Nhánh giao không thành công thực hiện UC-35 trong cùng transaction cập nhật đơn.

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant MR as shipping_mock.router
    participant MC as shipping_mock.sobie_client
    participant MS as shipping_mock.store
    participant SQL as GHTK SQLite (shipping.db)
    participant R as shipping.routers.internal_shipping
    participant S as shipping.services.simulator
    participant OSS as ordering.services.shipping_status
    participant OOR as ordering.repository.orders
    participant OIR as ordering.repository.invoices
    participant OIJ as ordering.services.invoice_jobs
    participant OCO as ordering.services.customer_orders
    participant IS as inventory.services.stock
    participant CSt as catalog.services.stock
    participant CL as catalog.services.lookups
    participant CV as catalog.repository.variants
    participant IA as identity.services.accounts
    participant IAR as identity.repository.accounts
    participant CCa as catalog.cache
    participant DB as PostgreSQL
    participant Redis as Redis
    Demo->>MR: shipping_update_status() — POST /orders/{order_code}/status
    opt Origin khác máy chủ giả lập
        MR-->>Demo: 403 Yêu cầu không hợp lệ
    end
    MR->>MC: update_status(order_code, action)
    MC->>R: _request(POST, /api/v1/webhooks/shipping, json) — http.request
    R->>R: _require_carrier(credentials) so Bearer với SHIPPING_MOCK_TOKEN
    opt Sai token
        R-->>MC: 401
    end
    R->>R: shipping_webhook(session_factory, payload, response)
    R->>S: update_simulator_status(session_factory, order_code, action)
    S->>OSS: update_shipping_status(db, order_code, action)
    Note over S,OSS: Qua ordering.facade.update_shipping_status
    rect rgb(240, 245, 250)
        Note over OSS,DB: transaction(db)
        OSS->>OOR: read_a_order_for_shipping_update(db, order_code)
        OOR->>DB: read_a_order_for_shipping_update() — SELECT order JOIN payment FOR UPDATE OF order
        opt Không có đơn
            OSS-->>R: raise LookupError
        end
        opt Trạng thái nguồn không khớp
            OSS-->>R: raise ShippingStatusConflict(order_status)
        end
        alt failed
            OSS->>OOR: read_order_details_for_delivery(db, order_key)
            OOR->>DB: read_order_details_for_delivery() — SELECT order_detail
            OSS->>IS: restore_failed_delivery_stock(db, lines)
            Note over OSS,IS: Qua inventory.facade.restore_failed_delivery_stock
            loop Từng biến thể theo variant_key tăng dần
                IS->>CSt: restore_stock(db, variant_key, quantity)
                CSt->>CV: update_a_variant_restore_stock(db, variant_key, quantity)
                CV->>DB: update_a_variant_restore_stock() — UPDATE variant_quantity cộng quantity
            end
            IS-->>OSS: stock_restored
        else delivered
            OSS->>OOR: update_a_order_cod_paid(db, order_key)
            OOR->>DB: update_a_order_cod_paid() — UPDATE order_payment_status PAID nếu COD
            OSS->>OIR: create_a_invoice_job(db, order_key)
            OIR->>DB: create_a_invoice_job() — INSERT invoice_job
        end
        OSS->>OOR: update_a_order_shipping_status(db, order_key, old_status, new_status)
        OOR->>DB: update_a_order_shipping_status() — UPDATE order_status, INSERT order_status_history SHIPPING_SIMULATOR
        Note over OSS,DB: Commit khi thành công, rollback khi lỗi
    end
    opt delivered
        OSS->>OIJ: process_pending_invoice(db, order_key)
        rect rgb(240, 245, 250)
            Note over OIJ,DB: transaction(db)
            OIJ->>OIR: read_a_invoice_job_for_update(db, order_key)
            OIR->>DB: read_a_invoice_job_for_update() — SELECT invoice_job FOR UPDATE SKIP LOCKED
            Note over OIJ,DB: db.begin_nested() savepoint cho phần phát hành
            OIJ->>OIR: read_a_invoice_exists_for_order(db, order_key)
            OIR->>DB: read_a_invoice_exists_for_order() — SELECT invoice
            opt Chưa có hóa đơn
                OIJ->>OOR: read_a_delivered_order(db, order_key)
                OOR->>DB: read_a_delivered_order() — SELECT order JOIN payment
                OIJ->>OIJ: _build_invoice_snapshot(db, order)
                OIJ->>OOR: read_order_details_for_delivery(db, order_key)
                OOR->>DB: read_order_details_for_delivery() — SELECT order_detail
                OIJ->>CL: invoice_variant_details(db, variant_keys)
                CL->>CV: read_variants_for_invoice(db, variant_keys)
                CV->>DB: read_variants_for_invoice() — SELECT tên, mã biến thể, size, ảnh
                OIJ->>OCO: net_line_amounts(line)
                OIJ->>IA: account_email(db, order_account_key)
                IA->>IAR: read_a_account_for_update(db, account_key)
                IAR->>DB: read_a_account() — SELECT account JOIN role FOR UPDATE
                OIJ->>OIR: create_a_invoice(db, order, snapshot)
                OIR->>DB: create_a_invoice() — INSERT invoice
            end
            alt Phát hành lỗi
                OIJ->>OIR: update_a_invoice_job_retry_at(db, job, now cộng 30 giây)
                OIR->>DB: update_a_invoice_job_retry_at() — UPDATE retry_at sau rollback savepoint
            else Thành công hoặc hóa đơn đã có
                OIJ->>OIR: delete_a_invoice_job(db, job)
                OIR->>DB: delete_a_invoice_job() — DELETE invoice_job
            end
        end
        Note over OSS,OIJ: Ngoại lệ chỉ ghi log, trạng thái giao đã commit
    end
    opt failed và có biến thể được cộng tồn
        OSS->>CCa: invalidate(PRODUCTS)
        Note over OSS,CCa: Qua catalog.facade.invalidate_product_list(), facade gọi thẳng catalog.cache
        CCa->>Redis: invalidate() — DEL PRODUCTS, lỗi chỉ ghi log
    end
    OSS-->>S: nhãn trạng thái mới
    S->>S: ShippingStatusUpdateResult(order_code, status, status_label, is_terminal)
    Note over S: status_label lấy từ ordering.facade.order_status_labels()
    S-->>R: ShippingStatusUpdateResult
    alt LookupError
        R-->>MC: 404 detail
    else ShippingStatusConflict
        R-->>MC: 409 detail error, status, status_label, is_terminal
    else Thành công
        R-->>MC: 200 JSON ShippingStatusUpdateResult, no-store
    end
    MC-->>MR: order hoặc raise SobieError(status_code, conflict)
    opt 200, hoặc 409 kèm trạng thái thực tế
        MR->>MS: apply_shipment_status(db_path, order_code, status, status_label)
        MS->>SQL: apply_shipment_status() — UPDATE shipments
    end
    alt Accept application/json
        MR-->>Demo: JSON ok, order hoặc error, conflict
    else Trang HTML
        MR-->>Demo: 303 → / hoặc /?error
    end
```
