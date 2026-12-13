# GET /products/{product_id}

Trang chi tiết đọc tên, mô tả (`product_description`), ảnh và giá theo mã sản phẩm. Catalog đọc số lượng tồn từ `catalog.variant.variant_quantity`. Size chỉ được chọn sau khi người dùng bấm. Khi thêm vào giỏ, storefront gửi yêu cầu riêng để Shopping kiểm tra lại tồn kho.

Breadcrumb liên kết [tìm kiếm](get-search.md) với tên danh mục duy nhất của sản phẩm.

Catalog chọn tối đa bốn sản phẩm ACTIVE có ít nhất một biến thể có giá bán hợp lệ. Thứ tự ưu tiên là có chung ít nhất một bộ sưu tập với sản phẩm đang xem, cùng giới tính và cùng danh mục, rồi các sản phẩm cùng giới tính còn lại. Mỗi mức chỉ bổ sung số lượng còn thiếu và sắp theo `product_id`. Sản phẩm đang xem bị loại và mỗi sản phẩm chỉ xuất hiện một lần. Thẻ dùng ảnh đầu tiên và giá thấp nhất của biến thể có giá. Khi không có ứng viên, trang ẩn khối đề xuất. Nút “Xem thêm” chờ UC-11.

Trang đồ bơi chọn bảng size theo giới tính từ `app/modules/catalog/_hard_code_value.py`, cùng nguồn với [trang Bảng size](get-size-guide.md). Toàn bộ đồ bơi nữ dùng bảng số đo ba vòng, chiều cao và cân nặng. Nguồn tham khảo là [bảng SOBIE Sea Side](https://sobie.vn/products/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi nam có bảng số đo tham khảo Watersport Nam và hướng dẫn đo ngực, eo, chiều cao. Nguồn bảng là [SOBIE](https://sobie.vn/products/ao-boi-nam-black). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi trẻ em dùng một bảng chiều cao và cân nặng. Các nhãn có tuổi như S (2Y) được tra riêng với S. Unisex dùng bảng Nữ.

Quy đổi nhãn XXL về 2XL khi tra bảng, vẫn hiển thị đúng nhãn biến thể. Size chưa có số đo công bố xuất hiện trong bảng với lời nhắc liên hệ tư vấn. Tình trạng hết hàng hoặc chưa có giá không làm mất hướng dẫn size.

Mẫu tên sản phẩm xác định phần biên tập và hướng dẫn size riêng. Chân vịt và giày có bảng riêng. Kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo chống nước không có bảng size. Vòng đầu của nón nằm trong mô tả nếu có số đo. Sản phẩm không khớp mẫu dùng bảng theo giới tính.

Catalog chuẩn bị bảng size và nội dung bảo quản từ các quy tắc sẵn có để Jinja render đủ nội dung. JavaScript điều khiển tab đang mở. Khi tắt JavaScript, khách vẫn đọc được mô tả, bảng size nếu áp dụng và thông tin giao hàng.

Khi người dùng cuộn qua phần chọn mua, trang hiện khung mua hàng nổi nhỏ gọn, căn giữa và cách mép dưới màn hình, với ảnh, tên, giá, trạng thái, chọn size và nút thêm giỏ. Khung có chiều rộng tối đa 960px, tự điều chỉnh trên điện thoại. Thanh dùng chung lựa chọn size, số lượng và xử lý thêm giỏ với phần chính, đồng bộ giá và trạng thái sau phản hồi của Shopping. Cuộn lên phần chọn mua sẽ ẩn thanh. Thêm giỏ vẫn gọi endpoint UC-18 hiện có.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant Route as catalog.routers.storefront_products
    participant Service as catalog.services.product_detail
    participant SizeData as _hard_code_value.py
    participant Repo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant StorefrontRepo as catalog.repository.storefront
    participant Promotion as promotion.facade
    participant Shopping as shopping.facade → services
    participant DB as PostgreSQL
    participant Redis
    participant Error as Handler 404
    participant Render as Jinja
    Browser->>Route: GET /products/{product_id}
    Route->>ShoppingFacade: load_header_counts(request)
    Note over Route: Dependency identity.facade nạp tên Khách hàng để render header storefront
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade->>Shopping: get_header_counts(account_key)
        Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
        ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
        Shopping-->>ShoppingFacade: cart_count và wishlist_count
    end
    break Mã sản phẩm sai định dạng
        Route->>Error: request_validation_error gọi render_not_found_page
        Error-->>Browser: 404 theo định dạng request
    end
    Route->>Service: get_product_detail(product_id)
    Service->>Repo: read_a_product(product_id) và đọc tên danh mục qua product_category_key
    Repo->>DB: Đọc sản phẩm ACTIVE
    alt Sản phẩm không tồn tại hoặc INACTIVE
        Service-->>Route: Không có sản phẩm
        Route->>Error: render_not_found_page với tiêu đề và thông báo sản phẩm
        alt Request HTML đầy đủ
            Error->>ShoppingFacade: load_header_counts(request), dùng lại số đã nạp
            Error->>Render: storefront_not_found.html
            Error-->>Browser: 404 trang storefront
        else Request HTMX
            Error->>Render: _storefront/not_found_fragment.html
            Error-->>Browser: 404 mảnh HTML
        else Request không chấp nhận HTML
            Error-->>Browser: 404 JSON
        end
    else Sản phẩm ACTIVE
        Service->>Repo: Đọc ảnh và biến thể
        Repo->>DB: Đọc bảng Catalog
        Service->>VariantsRepo: read_variants_stock(variant_keys)
        VariantsRepo->>DB: SELECT variant_quantity FROM catalog.variant
        opt Có biến thể giá dương
            Service->>Promotion: product_promotions_for_products(product_key)
            Service->>Service: Tính giá giảm từng size và khoảng giá bằng ROUND_HALF_UP, kể cả size ACTIVE đã hết hàng
        end
        Service->>StorefrontRepo: read_products_related(product_key, gender_key)
        StorefrontRepo->>DB: Chọn tối đa 4 sản phẩm ACTIVE có biến thể có giá
        Note over StorefrontRepo,DB: Ưu tiên cùng bộ sưu tập, rồi cùng giới tính và chung danh mục, rồi cùng giới tính còn lại
        DB-->>StorefrontRepo: Sản phẩm đề xuất với ảnh đầu tiên và giá thấp nhất
        StorefrontRepo-->>Service: Các dòng dữ liệu cho thẻ đề xuất
        opt Có sản phẩm liên quan
            Service->>Redis: GET catalog:products
            Note over Service,Redis: Thiếu key, thiếu variants hoặc Redis lỗi thì dựng lại như GET tìm kiếm
            Service->>Service: Dựng thẻ đề xuất từ cùng dữ liệu giá, giảm giá, tồn và biến thể của danh sách
        end
        Service->>SizeData: Chọn hướng dẫn theo mẫu tên hoặc bảng theo giới tính
        SizeData-->>Service: Số đo và ghi chú
        Service->>Service: Ghép nhãn size biến thể và chuẩn bị nội dung bảo quản
        Service-->>Route: ProductDetail
        opt Có phiên Khách hàng
            Route->>ShoppingFacade: is_product_liked(account_key, product_key)
            ShoppingFacade->>Shopping: is_product_liked(account_key, product_key)
            Shopping-->>ShoppingFacade: Trạng thái đã thích
            ShoppingFacade-->>Route: Trạng thái đã thích
        end
        Route->>Render: catalog/storefront/products/product_detail.html với giá gốc, giá giảm, discountPercent và trạng thái yêu thích
        Note over Render: Thông tin thanh toán chỉ giới thiệu VietQR khi QR_PAYMENT_ENABLED bật.
        Note over Render: Breadcrumb dùng đường dẫn tương đối; thẻ đề xuất dùng catalog/_common/_product_card.html
        Route-->>Browser: 200 HTML
        opt Khách chọn size
            Browser->>Browser: Cập nhật giá bán, giá gốc gạch ngang và nhãn giảm
        end
        opt HTMX thay main-content
            Browser->>Browser: Gỡ listener và observer, bỏ lớp tạo khoảng trống cho thanh mua hàng
        end
        opt Khách vãng lai bấm nút tim
            Browser->>Browser: Mở đăng nhập storefront với return_url trỏ về trang sản phẩm
        end
    end
```

[Thêm vào giỏ hàng](../shopping/post-cart-items.md) · [Thả tim](../shopping/put-wishlist-item.md) · [Bỏ tim](../shopping/delete-wishlist-item.md)

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
