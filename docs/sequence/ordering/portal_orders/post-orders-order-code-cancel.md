# Nhân viên hủy đơn

`POST /portal/ordering/orders/{order_code}/cancel` (`employee_cancel_order`)

UC-22 Main 3–4; E3; AC-8–AC-11, AC-13. Form gồm `reason` và `next` (đường dẫn danh sách đơn khi hủy từ danh sách).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.cancellation
    participant StaffSvc as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant InvStock as inventory.services.stock
    participant CatStock as catalog.services.stock
    participant CatVariantsRepo as catalog.repository.variants
    participant PromoDiscounts as promotion.services.discounts
    participant CampRepo as promotion.repository.campaigns
    participant PromoRepo as promotion.repository.promotions
    participant ShipWebhook as shipping.services.carrier_webhook
    participant CatCache as catalog.cache
    participant DB as PostgreSQL
    participant Redis
    participant GHTK as GHTK (SHIPPING_CARRIER_BASE_URL)

    Browser->>Router: employee_cancel_order() — POST /portal/ordering/orders/{order_code}/cancel
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. OrderCodeParams sai trả trang 404
    Router->>Service: cancel_order(session_factory, code, actor=actor, reason=form.reason)
    Service->>Service: EmployeeCancellation(reason=reason).reason
    alt Lý do trống hoặc quá 500 ký tự
        Service-->>Router: CancellationReasonError
        Router->>Router: _render_orders(session_factory, request, next + selected=code, status_code=422)
        Router->>StaffSvc: list_staff_orders(...) rồi get_staff_order(...)
        Note over StaffSvc,DB: Cùng luồng truy vấn như GET /portal/ordering/orders
        StaffSvc-->>Router: page, selected_order
        Router-->>Browser: 422 ordering/portal/orders/list.html, mở lại hộp thoại lý do kèm lỗi
    else Lý do hợp lệ
        rect rgb(235, 245, 255)
            Note over Service,DB: session_factory() + transaction(db)
            Service->>Repo: read_a_order_for_update(db, code, account_key=None)
            Repo->>DB: read_a_order_for_update() — SELECT order FOR UPDATE
            DB-->>Repo: models.Order | None
            Repo-->>Service: models.Order | None
            alt Không có đơn
                Service-->>Router: OrderNotFound
            else Trạng thái không thuộc PENDING, CONFIRMED, AWAITING_PICKUP
                Service-->>Router: CancellationError(code=status_...)
            else Được hủy
                Service->>Repo: read_order_details_for_stock(db, order_key)
                Repo->>DB: read_order_details_for_stock() — SELECT variant_key, quantity FROM order_detail
                DB-->>Repo: rows
                Repo-->>Service: list[(variant_key, quantity)]
                Service->>InvStock: restore_failed_delivery_stock(db, lines)
                loop Mỗi dòng theo variant_key
                    InvStock->>CatStock: restore_stock(db, variant_key, quantity)
                    CatStock->>CatVariantsRepo: update_a_variant_restore_stock(db, variant_key, quantity)
                    CatVariantsRepo->>DB: update_a_variant_restore_stock() — UPDATE variant SET quantity + n RETURNING quantity
                    DB-->>CatVariantsRepo: quantity
                    CatVariantsRepo-->>CatStock: bool tồn từ 0 lên dương
                    CatStock-->>InvStock: bool
                end
                InvStock-->>Service: stock_restored
                Note over PromoDiscounts,DB: Cập nhật ngân sách theo campaign_key tăng dần trước khi cập nhật lượt dùng
                Service->>Repo: read_order_details_for_promotion_refund(db, order_key)
                Repo->>DB: read_order_details_for_promotion_refund() — SELECT product_promotion_key, unit_price, quantity FROM order_detail
                Service->>PromoDiscounts: refund_campaign_budgets(db, order_promotion_key, order_discount_amount, product_lines)
                opt Đơn có giảm giá thuộc chiến dịch
                    PromoDiscounts->>CampRepo: update_a_campaign_used_amount_decrement(db, campaign_key, amount)
                    CampRepo->>DB: update_a_campaign_used_amount_decrement() — UPDATE campaign SET used_amount = greatest(0, used_amount - amount)
                end
                opt Đơn có code_promotion_key hoặc order_promotion_key
                    Service->>PromoDiscounts: refund_promotion(db, promotion_key)
                    PromoDiscounts->>PromoRepo: update_a_promotion_used_amount_decrement(db, promotion_key)
                    PromoRepo->>DB: update_a_promotion_used_amount_decrement() — UPDATE promotion SET used_amount = greatest(0, used_amount - 1)
                    DB-->>PromoRepo: ok
                    PromoRepo-->>PromoDiscounts: None
                    PromoDiscounts-->>Service: None
                end
                Note over Service: order.order_status = "CANCELLED", order.order_updated_date = now (ORM, flush khi commit)
                Service->>Repo: create_a_order_status_history_for_cancellation(db, order_key, old_status, actor_key, EMPLOYEE, reason)
                Note over Repo: db.add(OrderStatusHistory), INSERT khi commit
                opt Trạng thái cũ là AWAITING_PICKUP
                    Service->>ShipWebhook: notify_order_cancelled(code)
                    opt SHIPPING_CARRIER_BASE_URL có giá trị
                        ShipWebhook->>GHTK: _post_to_carrier() — POST /api/shipments/{code}/cancel
                        GHTK-->>ShipWebhook: status_code
                        alt Lỗi kết nối hoặc status ≥ 400 khác 404
                            ShipWebhook-->>Service: ShippingCarrierError
                        end
                    end
                    ShipWebhook-->>Service: None
                end
            end
        end
        alt SQLAlchemyError, ValueError hoặc ShippingCarrierError
            Service->>Service: rollback, đổi thành CancellationError(failed)
        else Commit thành công
            opt stock_restored hoặc campaign_refunded
                Service->>CatCache: invalidate(PRODUCTS)
                CatCache->>Redis: invalidate() — DEL catalog:products
            end
            opt Có promotion_key hoặc campaign_refunded
                Service->>CatCache: invalidate(HOME_VOUCHERS)
                CatCache->>Redis: invalidate() — DEL catalog:home_vouchers
            end
            Service-->>Router: None
        end
        alt OrderNotFound
            Router-->>Browser: 404 render_not_found_page "Không tìm thấy đơn hàng"
        else CancellationError
            Router-->>Browser: 303 _action_redirect(cancel_error=exc.code)
        else Thành công
            Router-->>Browser: 303 _action_redirect(notice=cancelled)
        end
    end
    Note over Router,Browser: _action_redirect: /portal/ordering/orders + bộ lọc lấy từ next (_safe_list_next) + selected={code}
```
