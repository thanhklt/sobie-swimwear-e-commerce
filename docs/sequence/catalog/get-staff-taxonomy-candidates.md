# GET /portal/catalog/taxonomy/{kind}/{key}/candidates

UC-17 luồng 2d.1. Ngăn chọn tải lại fragment khi nhập tên hoặc mã sản phẩm hay đổi danh mục.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as catalog.routers.portal_taxonomy
    participant S as catalog.services.taxonomy
    participant P as catalog.repository.taxonomy
    participant DB as PostgreSQL
    NV->>R: GET candidates với q và category_key qua htmx
    R->>R: Kiểm tra phiên Nhân viên và tham số
    R->>S: get_taxonomy_candidates(kind, key, query)
    S->>P: Kiểm tra mục còn tồn tại
    P->>DB: SELECT mục
    alt Có mục
        alt Danh mục
            S->>P: Tìm tối đa 50 ứng viên với loại size của danh mục đích
            P->>DB: JOIN danh mục hiện tại, lọc danh mục khác đích và cùng loại size, áp dụng q và category_key
            Note over S,DB: Nếu category_key khác loại size thì kết quả rỗng.
        else Bộ sưu tập
            S->>P: Tìm tối đa 50 ứng viên chưa thuộc bộ sưu tập
            P->>DB: SELECT ứng viên kèm danh mục hiện tại, áp dụng q và category_key
        end
        P-->>S: Danh sách ứng viên và danh mục hiện tại
        S-->>R: Context fragment
        R-->>NV: HTML catalog/portal/taxonomy/_taxonomy_candidates.html
    else Mục không tồn tại
        R-->>NV: Fragment 404 với thông báo
    end
```
