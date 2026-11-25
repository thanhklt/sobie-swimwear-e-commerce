# POST /api/v1/inventory/staff/suppliers/{supplier_key}/reactivate

Coverage: UC-32 AC-13/14. Nhân viên hợp tác lại với nhà cung cấp ngừng hợp tác.

```mermaid
sequenceDiagram
    actor Staff as Nhân viên
    participant Route as Inventory route / session middleware
    participant Identity as Identity service
    participant Service as Inventory service
    participant Repo as Inventory repository
    participant DB as PostgreSQL
    Staff->>Route: POST /suppliers/{supplier_key}/reactivate (confirm=yes)
    Route->>Identity: Xác thực portal_session
    Identity-->>Route: Phiên và vai trò hiện tại
    Route->>Route: Yêu cầu EMPLOYEE, cùng Origin, UUID hợp lệ, confirm=yes
    Route->>Service: reactivate_supplier(supplier_key)
    Service->>DB: BEGIN
    Service->>Repo: get_supplier(lock=True)
    Repo->>DB: SELECT supplier FOR UPDATE
    DB-->>Repo: Nhà cung cấp hiện tại
    Repo-->>Service: Nhà cung cấp hoặc không tìm thấy
    alt Không tìm thấy hoặc không còn INACTIVE
        Service->>DB: ROLLBACK
        Service-->>Route: 404 hoặc 409
        Route-->>Staff: Trang lỗi
    else INACTIVE
        Service->>Repo: reactivate_supplier(supplier_key)
        Repo->>DB: UPDATE supplier_status = ACTIVE
        Service->>DB: COMMIT
        Service-->>Route: Thành công
        Route-->>Staff: 303 về danh sách nhà cung cấp
    end
    Note over Service,DB: Chỉ đổi trạng thái; giữ nguyên thông tin, khóa và các phiếu nhập cũ. Lỗi DB rollback và trả 503.
    Note over Route,Staff: Chưa đăng nhập theo luồng lỗi phiên dùng chung; Admin/Customer bị từ chối. Origin sai trả 403; đầu vào sai trả 400. Response no-store, Vary HX-Request.
```
