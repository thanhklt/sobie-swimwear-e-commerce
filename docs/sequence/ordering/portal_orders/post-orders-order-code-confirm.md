# Xác nhận đơn hàng nhân viên

`POST /portal/ordering/orders/{order_code}/confirm`

UC-23 Main 13–16; AC-1–AC-5, AC-7–AC-8. Cache: `Cache-Control: no-store`. Form có `next` khi bấm từ danh sách đơn.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant DB as PostgreSQL

    Browser->>Router: employee_confirm_order() — POST /portal/ordering/orders/{order_code}/confirm
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. OrderCodeParams sai trả trang 404
    Router->>Router: has_allowed_origin(request)
    alt Origin không hợp lệ
        Router-->>Browser: 403 "Yêu cầu không hợp lệ."
    end
    Router->>Service: confirm_order(session_factory, code, actor.account_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: session_factory() + transaction(db)
        Service->>Repo: read_a_order_by_code(db, code, for_update=True)
        Repo->>DB: read_a_order_by_code() — SELECT order JOIN payment FOR UPDATE OF order
        DB-->>Repo: row
        Repo-->>Service: dict | None
        alt Không có đơn
            Service-->>Router: LookupError
        else Không ở PENDING hoặc QR chưa PAID
            Service-->>Router: ValueError
        else Hợp lệ
            Service->>Repo: update_a_order_to_confirmed(db, order_key)
            Repo->>DB: update_a_order_to_confirmed() — UPDATE order SET CONFIRMED WHERE PENDING
            DB-->>Repo: rowcount
            Repo-->>Service: int
            alt rowcount khác 1
                Service-->>Router: RuntimeError, rollback
            else Đổi đúng một dòng
                Service->>Repo: create_a_order_status_history(db, PENDING → CONFIRMED, EMPLOYEE)
                Repo->>DB: create_a_order_status_history() — INSERT order_status_history (flush)
                DB-->>Repo: ok
                Repo-->>Service: None
                Service-->>Router: "CONFIRMED", commit
            end
        end
    end
    alt LookupError
        Router-->>Browser: 303 _action_redirect(error=not_found)
    else ValueError
        Router-->>Browser: 303 _action_redirect(error=not_pending hoặc unpaid_qr)
    else RuntimeError hoặc SQLAlchemyError
        Router-->>Browser: 303 _action_redirect(error=confirm_failed)
    else Thành công
        Router-->>Browser: 303 _action_redirect(notice=confirmed)
    end
    Note over Router,Browser: _action_redirect: /portal/ordering/orders + bộ lọc lấy từ next (_safe_list_next) + selected={code}
```
