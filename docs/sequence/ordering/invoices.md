# UC-27 Xem hóa đơn

## GET /account/orders/{order_code}/invoice

```mermaid
sequenceDiagram
    actor Customer as Khách hàng
    participant Route
    participant Shopping as shopping.facade
    participant Service
    participant Repository
    participant DB as PostgreSQL
    Customer->>Route: Xem hóa đơn của đơn hàng
    Route->>Route: Kiểm tra phiên storefront và vai trò khách hàng
    Route->>Shopping: load_header_counts
    Note over Route: Dependency identity.facade nạp tên Khách hàng cho header
    Shopping-->>Route: Badge giỏ còn bán và còn hàng, badge yêu thích
    Route->>Service: Mã đơn và khóa tài khoản trong phiên
    Service->>Repository: Tìm đơn của khách và hóa đơn đã lưu
    Repository->>DB: SELECT đơn LEFT JOIN hóa đơn theo mã đơn và chủ đơn
    DB-->>Repository: Trạng thái đơn và hóa đơn nếu có
    Repository-->>Service: Kết quả
    alt Đơn thuộc khách, đã giao thành công và có hóa đơn
        Service-->>Route: Snapshot trên hóa đơn
        Route-->>Customer: Trang hóa đơn chỉ đọc, no-store
    else Đơn thuộc khách nhưng chưa có hóa đơn để xem
        Route-->>Customer: 404, Đơn chưa có hóa đơn
    else Đơn không tồn tại hoặc thuộc khách khác
        Route-->>Customer: 404, Không tìm thấy hóa đơn
    end
```

## GET /portal/ordering/invoices

Giao diện quản lý hóa đơn (main–sub form): xem `staff-invoices-list.md`.

## GET /portal/ordering/invoices/{invoice_id}

Link cũ tới một hóa đơn; chuyển sang giao diện quản lý hóa đơn và chọn sẵn hóa đơn đó.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Route as ordering.routers.portal_invoices
    participant Service as ordering.services.invoices
    participant Repository as ordering.repository.invoices
    participant DB as PostgreSQL
    Employee->>Route: GET /portal/ordering/invoices/{invoice_id}
    Route->>Route: Kiểm tra phiên portal và vai trò nhân viên; mã sai định dạng thì trang 404
    Route->>Service: get_staff_invoice_by_id(invoice_id)
    Service->>Repository: read_a_invoice_by_id
    Repository->>DB: SELECT hóa đơn và mã đơn liên quan
    DB-->>Repository: Kết quả
    Repository-->>Service: Hóa đơn nếu có
    alt Hóa đơn tồn tại
        Route-->>Employee: 303 tới /portal/ordering/invoices?selected={invoice_id}, no-store
    else Hóa đơn không tồn tại
        Route-->>Employee: 404, Không tìm thấy hóa đơn
    end
```
