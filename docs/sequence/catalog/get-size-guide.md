# GET /pages/size-guide

Liên kết Bảng size trên header và Hướng dẫn chọn size ở footer mở trang thông tin UC-13. Nội dung cố định gồm ba bảng giới tính dùng chung với trang chi tiết và tab Chân vịt và giày gồm hai bảng tương ứng. Cả hai dạng phản hồi có `Cache-Control: private, no-cache` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Route as catalog.routers.storefront_pages
    participant ShoppingFacade as shopping.facade
    participant Service as catalog.services.info_pages
    participant SizeData as _hard_code_value.py
    participant Template as Jinja
    Client->>Route: GET /pages/size-guide
    Route->>ShoppingFacade: load_header_counts(request)
    Note over Route: Dependency identity.facade nạp tên Khách hàng để render header storefront
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade-->>Route: Gắn số lượng giỏ hàng và yêu thích vào request
    end
    Route->>Service: get_info_page("size-guide")
    Service->>SizeData: Đọc ba bảng giới tính, bảng chân vịt và bảng giày
    SizeData-->>Service: Số đo, mẹo chọn size và cách đo
    Service-->>Route: Tiêu đề và nội dung bảng size
    alt HX-Request là true
        Route->>Template: Render catalog/storefront/pages/_fragment.html gồm catalog/storefront/pages/_size_guide.html
        Template-->>Route: Mảnh HTML
        Route-->>Client: 200, mảnh HTML
        Client->>Client: Thay nội dung #main-content và cập nhật URL
        opt Bấm liên kết ở footer
            Client->>Client: Cuộn lên đầu trang
        end
    else Truy cập trực tiếp
        Route->>Template: Render catalog/storefront/pages/info_page.html gồm catalog/storefront/pages/_size_guide.html
        Template-->>Route: Trang HTML đầy đủ
        Route-->>Client: 200, trang HTML đầy đủ
    end
    Client->>Client: Mở tab Nữ mặc định, hỗ trợ đổi tab bằng chuột hoặc bàn phím
```
