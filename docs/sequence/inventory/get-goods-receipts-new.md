# GET /portal/inventory/goods-receipts/new — Lập phiếu nhập

Đặc tả: `specs/use-cases/inventory/UC-33-create-goods-receipt.md`, AC-1–4, AC-6.

```mermaid
sequenceDiagram
    actor Staff as Nhân viên
    participant Browser as Trình duyệt
    participant Route as inventory.routers.portal_goods_receipts
    participant Service as inventory.services.goods_receipts
    participant Catalog as catalog.facade
    participant Repo as inventory.repository
    participant DB as PostgreSQL
    Staff->>Browser: Mở Lập phiếu nhập
    Browser->>Route: GET /portal/inventory/goods-receipts/new
    Route->>Route: Kiểm tra phiên và quyền EMPLOYEE
    Route->>Service: receipt_form_data(session_factory)
    Service->>Catalog: list_inventory_variants(db, limit=None)
    Catalog-->>Service: Sản phẩm và các biến thể size hiện có
    Service->>Repo: read_suppliers_active(db)
    Repo->>DB: Đọc nhà cung cấp đang hợp tác
    DB-->>Repo: Danh sách nhà cung cấp
    Repo-->>Service: Nhà cung cấp
    Service-->>Route: Dữ liệu form
    Route->>Service: list_receipts(session_factory, bộ lọc, trang)
    Service->>Repo: Đọc danh sách phiếu và nhà cung cấp
    Repo->>DB: Truy vấn danh sách
    DB-->>Repo: Kết quả
    Repo-->>Service: Phiếu và nhà cung cấp
    Service-->>Route: Dữ liệu danh sách
    Route-->>Browser: 200 HTML danh sách và form lập phiếu
    Staff->>Browser: Chọn sản phẩm, tick nhiều size
    Browser->>Browser: Khóa sản phẩm đã chọn trong các dropdown khác, ghi nhãn Đã thêm vào phiếu
    Note over Browser: Xóa hoặc đổi sản phẩm mở lại lựa chọn. Khóa nút Thêm sản phẩm khi đã chọn hết sản phẩm; mở lại khi còn sản phẩm chưa chọn.
    Note over Browser: Nếu sản phẩm chỉ có một biến thể và chưa có dữ liệu dòng, tự chọn biến thể đó.
    Browser->>Browser: Mở ô size và bật số lượng, giá nhập cho các size đã chọn
    Note over Browser: Size chưa chọn chỉ hiện checkbox và tên. Bỏ tick thu gọn ô, giữ nội dung đã nhập khi tick lại.
    Staff->>Browser: Nhập số lượng và giá nhập từng size
    Browser->>Browser: Tính thành tiền từng size, sản phẩm và tổng phiếu bằng số nguyên
    Note over Browser,Route: Form POST giữ các trường variant_key, quantity, unit_price lặp lại cho từng size đã chọn. Size bỏ tick không được gửi.
```

Mở form và chọn size không ghi DB, không đổi tồn kho hay giá vốn. Form sửa phiếu nháp dùng cùng lưới, khôi phục các size đã lưu theo sản phẩm; khi báo lỗi, giữ giá trị và lỗi của từng dòng. Trùng biến thể vẫn được backend từ chối theo UC-33 AC-4.
