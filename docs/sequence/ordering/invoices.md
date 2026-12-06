# UC-27 Xem hóa đơn

## GET /api/v1/ordering/orders/{order_code}/invoice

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

## GET /admin/invoices

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Route
    participant Service
    participant Repository
    participant DB as PostgreSQL
    Employee->>Route: Mở danh sách hoặc nhập mã để tìm
    Route->>Route: Kiểm tra phiên portal và vai trò nhân viên
    Route->>Service: Bộ lọc và trang
    Service->>Repository: Lấy trang hóa đơn theo mã đơn hoặc mã hóa đơn
    Repository->>DB: Đếm kết quả và đọc trang theo thời điểm mới nhất
    DB-->>Repository: Mã hóa đơn, mã đơn và ngày phát hành
    Repository-->>Service: Dữ liệu và phân trang
    Service-->>Route: Danh sách hóa đơn
    Route-->>Employee: HTML staff_invoices.html trong portal chung, active_nav=invoices, no-store
```

## GET /admin/invoices/{invoice_id}

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Route
    participant Service
    participant Repository
    participant DB as PostgreSQL
    Employee->>Route: Mở một hóa đơn
    Route->>Route: Kiểm tra phiên portal và vai trò nhân viên
    Route->>Service: Mã hóa đơn
    Service->>Repository: Tìm hóa đơn theo mã
    Repository->>DB: SELECT hóa đơn và mã đơn liên quan
    DB-->>Repository: Kết quả
    Repository-->>Service: Hóa đơn nếu có
    alt Hóa đơn tồn tại
        Service-->>Route: Snapshot trên hóa đơn
        Route-->>Employee: HTML staff_invoice.html trong portal chung, active_nav=invoices, no-store
    else Hóa đơn không tồn tại
        Route-->>Employee: 404, Không tìm thấy hóa đơn
    end
```
