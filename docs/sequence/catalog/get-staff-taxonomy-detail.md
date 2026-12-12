# GET /portal/catalog/taxonomy/{kind}/{key}

UC-17 luồng 2c. Liên kết chi tiết cũ của Danh mục và Bộ sưu tập chuyển về trang hai khung. Khung Danh mục hiển thị loại size và thao tác chuyển sản phẩm.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.routers.portal_taxonomy
    participant S as catalog.services.taxonomy
    NV->>R: GET chi tiết với q và page
    R->>R: Kiểm tra phiên Nhân viên, loại mục và UUID
    R->>S: get_taxonomy_detail(kind, key, query)
    S-->>R: Tham số hai khung với khóa mục và từ khóa sản phẩm
    alt Danh mục
        R-->>NV: 303 tới /taxonomy/categories với category_key=key, q đổi thành product_q và giữ page
    else Bộ sưu tập
        R-->>NV: 303 tới /taxonomy/collections với collection_key=key, q đổi thành product_q và giữ page
    end
    Note over NV,R: GET trang hai khung chọn mục đầu tiên khi khóa nằm ngoài kết quả. Với Bộ sưu tập, khung trái hiển thị trang chứa bộ được chọn.
```
