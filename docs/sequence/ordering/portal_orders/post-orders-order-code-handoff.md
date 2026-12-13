# Bàn giao vận chuyển từ chi tiết đơn

`POST /portal/ordering/orders/{order_code}/handoff` (`employee_handoff_order`)

Nút "Bàn giao vận chuyển" nằm ở đầu khung chi tiết của danh sách đơn (main–sub), form gửi `next` = URL danh sách đang xem.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant ShipWebhook as shipping.services.carrier_webhook
    participant DB as PostgreSQL
    participant GHTK as GHTK (SHIPPING_CARRIER_BASE_URL)

    Browser->>Router: employee_handoff_order() — POST /portal/ordering/orders/{order_code}/handoff
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. OrderCodeParams sai trả trang 404
    Router->>Router: has_allowed_origin(request)
    alt Origin không hợp lệ
        Router-->>Browser: 403 "Yêu cầu không hợp lệ."
    end
    Router->>Service: handoff_order(session_factory, code, actor.account_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: session_factory() + transaction(db)
        Service->>Repo: update_a_order_to_awaiting_pickup(db, code, employee_key)
        Repo->>DB: update_a_order_to_awaiting_pickup() — UPDATE order SET AWAITING_PICKUP WHERE CONFIRMED RETURNING order_key
        DB-->>Repo: order_key | None
        opt Có order_key
            Repo->>DB: update_a_order_to_awaiting_pickup() — INSERT order_status_history CONFIRMED → AWAITING_PICKUP
        end
        Repo-->>Service: str | None
        alt Đã cập nhật
            Service->>ShipWebhook: notify_order_handed_off(code)
            opt SHIPPING_CARRIER_BASE_URL có giá trị
                ShipWebhook->>GHTK: _post_to_carrier() — POST /api/shipments {order_code}
                GHTK-->>ShipWebhook: status_code
                alt Lỗi kết nối hoặc status ≥ 400
                    ShipWebhook-->>Service: ShippingCarrierError, rollback
                end
            end
            ShipWebhook-->>Service: None
            Service-->>Router: True, commit
        else Không cập nhật được
            Service->>Repo: read_a_order_status_by_code(db, code)
            Repo->>DB: read_a_order_status_by_code() — SELECT order_status
            DB-->>Repo: status | None
            Repo-->>Service: str | None
            alt Không có đơn
                Service-->>Router: LookupError
            else Sai trạng thái
                Service-->>Router: ValueError
            end
        end
    end
    alt LookupError
        Router-->>Browser: 303 _action_redirect(error=not_found)
    else ShippingCarrierError
        Router-->>Browser: 303 _action_redirect(error=carrier_unavailable)
    else ValueError
        Router-->>Browser: 303 _action_redirect(error=handoff_failed)
    else Thành công
        Router-->>Browser: 303 _action_redirect(notice=handed_off)
    end
    Note over Router,Browser: _action_redirect: /portal/ordering/orders + bộ lọc lấy từ next (_safe_list_next) + selected={code}
```
