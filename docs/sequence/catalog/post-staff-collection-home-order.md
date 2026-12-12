# POST /portal/catalog/taxonomy/collections/home-order

Luồng 2b của UC-17. Form gửi `collection_key` lặp lại theo thứ tự hiển thị. Danh sách có từ 0 đến 5 khóa.
Query của form giữ trạng thái hai khung để dùng cho URL chuyển hướng.
Mã lỗi `home_order_error` (`too_many`, `duplicate`, `not_found`, `invalid`) được tab Bộ sưu tập đổi sang câu thông báo cố định,
không in nguyên văn chuỗi trên URL.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_taxonomy
    participant Service as catalog.services.taxonomy
    participant Repo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST danh sách collection_key theo thứ tự, kèm query hai khung
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: 403
    end
    Session->>Route: Xác thực phiên portal
    break Thiếu phiên hoặc sai vai trò
        Route-->>Client: HTML 401 hoặc 403
    end
    Route->>Route: CollectionHomeOrderForm kiểm tra UUID, tối đa 5 khóa và không trùng
    break Form không hợp lệ
        Route-->>Client: 303 về tab Bộ sưu tập, giữ trạng thái hai khung và kèm mã lỗi home_order_error
    end
    Route->>Service: set_collection_home_order(keys)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa thao tác ghi bộ sưu tập và đọc các bộ hiện có vị trí hoặc được gửi
    Repo->>DB: pg_advisory_xact_lock rồi SELECT FOR UPDATE theo collection_key
    Repo-->>Service: Các dòng đã khóa
    alt Mọi khóa tồn tại và cập nhật thành công
        Service->>Repo: Đặt vị trí cũ thành NULL, flush rồi gán 1..n theo thứ tự gửi
        Repo->>DB: UPDATE collection_home_order_no
        Service->>DB: Commit
        Service->>Redis: DEL catalog:taxa catalog:products
        Note over Service,Redis: DEL lỗi ghi cảnh báo, dữ liệu đã commit được giữ
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 về tab Bộ sưu tập với trạng thái hai khung và saved=1
        Note over Client,Route: GET áp dụng lại bộ lọc và hiển thị nhãn Trang chủ theo vị trí mới.
    else Khóa không tồn tại hoặc cập nhật thất bại
        Service->>DB: Rollback
        Service-->>Route: CatalogError
        Route-->>Client: 303 về tab Bộ sưu tập, giữ trạng thái hai khung và kèm mã lỗi home_order_error
    end
```
