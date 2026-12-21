# UC-22 — POST /account/orders/{order_code}/cancel

Khách hàng hủy đơn của mình (`customer_cancel_order`). UC-22 Main (nhánh Khách hàng), AC-1–AC-5, AC-7, AC-13–AC-14; UC-31 AC-11. Form không có lý do. Nhánh Nhân viên: `../portal_orders/post-orders-order-code-cancel.md`. Origin được `SessionMiddleware` kiểm tra trước (sai thì 403). `order_code` sai định dạng trả trang 404 "Không tìm thấy đơn hàng" (`register_validation_page`). Phản hồi 303 mang `Cache-Control: no-store`, `Vary: HX-Request`, `Referrer-Policy: strict-origin`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_orders
    participant Service as ordering.services.cancellation
    participant OrderRepo as ordering.repository.orders
    participant InvStock as inventory.services.stock
    participant CatStock as catalog.services.stock
    participant CatVariantsRepo as catalog.repository.variants
    participant PromoDiscounts as promotion.services.discounts
    participant CampRepo as promotion.repository.campaigns
    participant PromoRepo as promotion.repository.promotions
    participant CatCache as catalog.cache
    participant ErrHandlers as app.error.handlers
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: customer_cancel_order() — POST /account/orders/{order_code}/cancel
    Note over Router: require_roles(Role.CUSTOMER): thiếu phiên chuyển tới /login, sai vai trò 403. OrderCodeParams sai trả trang 404
    Router->>Service: cancel_order(session_factory, order_code, actor=actor)
    Note over Service: Khách hàng: chỉ hủy được PENDING, owner = account_key, không có lý do
    rect rgb(235, 245, 255)
        Note over Service,DB: session_factory() + transaction(db): hoàn tồn, hoàn lượt KM, đổi trạng thái, ghi lịch sử
        Service->>OrderRepo: read_a_order_for_update(db, code, account_key=owner)
        OrderRepo->>DB: read_a_order_for_update() — SELECT order FOR UPDATE
        DB-->>OrderRepo: Order | None
        OrderRepo-->>Service: Order | None
        alt Không có đơn
            Service-->>Router: OrderNotFound
            Router->>ErrHandlers: render_not_found_page(request, "Không tìm thấy đơn hàng", ...)
            ErrHandlers-->>Browser: 404 trang lỗi
        else Trạng thái khác PENDING
            Service-->>Router: CancellationError(code=status_...)
            Router-->>Browser: 303 → /account/orders/{order_code}?cancel_error=status_...
        end
        Service->>OrderRepo: read_order_details_for_stock(db, order_key)
        OrderRepo->>DB: read_order_details_for_stock() — SELECT variant_key, quantity FROM order_detail
        DB-->>OrderRepo: rows
        OrderRepo-->>Service: list[(variant_key, quantity)]
        Service->>InvStock: restore_failed_delivery_stock(db, lines)
        loop Mỗi dòng theo variant_key
            InvStock->>CatStock: restore_stock(db, variant_key, quantity)
            CatStock->>CatVariantsRepo: update_a_variant_restore_stock(db, variant_key, quantity)
            CatVariantsRepo->>DB: update_a_variant_restore_stock() — UPDATE variant_quantity + quantity RETURNING
            DB-->>CatVariantsRepo: row
            CatVariantsRepo-->>CatStock: bool (tồn từ 0 lên dương)
            CatStock-->>InvStock: bool
        end
        InvStock-->>Service: stock_restored
        Note over PromoDiscounts,DB: Cập nhật ngân sách theo campaign_key tăng dần trước khi cập nhật lượt dùng
        Service->>OrderRepo: read_order_details_for_promotion_refund(db, order_key)
        OrderRepo->>DB: read_order_details_for_promotion_refund() — SELECT product_promotion_key, unit_price, quantity FROM order_detail
        Service->>PromoDiscounts: refund_campaign_budgets(db, order_promotion_key, order_discount_amount, product_lines)
        opt Đơn có giảm giá thuộc chiến dịch
            PromoDiscounts->>CampRepo: update_a_campaign_used_amount_decrement(db, campaign_key, amount)
            CampRepo->>DB: update_a_campaign_used_amount_decrement() — UPDATE campaign SET used_amount = greatest(0, used_amount - amount)
        end
        opt Đơn có code_promotion_key hoặc order_promotion_key
            Service->>PromoDiscounts: refund_promotion(db, promotion_key)
            PromoDiscounts->>PromoRepo: update_a_promotion_used_amount_decrement(db, promotion_key)
            PromoRepo->>DB: update_a_promotion_used_amount_decrement() — UPDATE used_amount = greatest(0, used_amount - 1)
        end
        Note over Service: order.order_status = "CANCELLED", order.order_updated_date = now
        Service->>OrderRepo: create_a_order_status_history_for_cancellation(db, order_key, old_status, actor_key, source="CUSTOMER", reason=None)
        OrderRepo->>DB: create_a_order_status_history_for_cancellation() — db.add order_status_history
        Note over Service,DB: COMMIT ghi UPDATE order và INSERT lịch sử. SQLAlchemyError/ValueError → ROLLBACK, CancellationError("failed")
    end
    opt stock_restored hoặc campaign_refunded
        Service->>CatCache: invalidate(PRODUCTS)
        CatCache->>Redis: invalidate() — DEL catalog:products
    end
    opt Có promotion_key hoặc campaign_refunded
        Service->>CatCache: invalidate(HOME_VOUCHERS)
        CatCache->>Redis: invalidate() — DEL catalog:home_vouchers
    end
    Service-->>Router: None
    alt Thành công
        Router->>Router: _order_redirect(request, order_code, cancelled=1)
        Router-->>Browser: 303 → /account/orders/{order_code}?cancelled=1
    else CancellationError
        Router->>Router: _order_redirect(request, order_code, cancel_error=exc.code)
        Router-->>Browser: 303 → /account/orders/{order_code}?cancel_error=...
    end
```
