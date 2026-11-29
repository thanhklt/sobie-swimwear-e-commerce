# GET /products/{product_id}

Trang chi tiết đọc tên, mô tả (`product_description`), ảnh và giá theo mã sản phẩm. Số lượng tồn lấy qua service công khai của Inventory. Size chỉ được chọn sau khi người dùng bấm. Khi thêm vào giỏ, storefront gửi yêu cầu riêng để Shopping kiểm tra lại tồn kho.

Catalog chọn tối đa bốn sản phẩm ACTIVE có ít nhất một biến thể ACTIVE có giá bán hợp lệ. Thứ tự ưu tiên là có chung ít nhất một bộ sưu tập với sản phẩm đang xem, cùng giới tính và cùng danh mục, rồi cùng giới tính ở danh mục khác. Mỗi mức chỉ bổ sung số lượng còn thiếu và sắp theo `product_id`. Sản phẩm đang xem bị loại và mỗi sản phẩm chỉ xuất hiện một lần. Thẻ dùng ảnh đầu tiên và giá thấp nhất của biến thể ACTIVE có giá. Khi không có ứng viên, trang ẩn khối đề xuất. Nút “Xem thêm” chờ UC-11.

Trang đồ bơi hiển thị bảng size và hướng dẫn phù hợp với dòng sản phẩm. Toàn bộ đồ bơi nữ dùng bố cục bảng thông số đã duyệt, gồm số đo ba vòng, chiều cao và cân nặng. Nguồn tham khảo là [bảng SOBIE Sea Side](https://sobie.vn/products/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi nam có bảng số đo tham khảo Watersport Nam và hướng dẫn đo ngực, eo, chiều cao. Nguồn bảng là [SOBIE](https://sobie.vn/products/ao-boi-nam-black). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi trẻ em dùng bảng chiều cao và cân nặng, phân biệt [Kid](https://sobie.vn/products/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1), [Baby](https://sobie.vn/products/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale), [Teen](https://sobie.vn/products/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan) và [Wetsuit Kid](https://sobie.vn/products/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink). Nhận diện Baby theo nhãn size có tuổi, Teen theo tên hoặc size 3XL/4XL, sau đó dùng nhóm giới tính và danh mục Catalog. Bố cục, màu và cách mở bảng giữ chung với mẫu đã duyệt.

Quy đổi nhãn XXL về 2XL khi tra bảng, vẫn hiển thị đúng nhãn biến thể. Size chưa có số đo công bố xuất hiện trong bảng với lời nhắc liên hệ tư vấn. Tình trạng hết hàng hoặc chưa có giá không làm mất hướng dẫn size.

Phụ kiện chân vịt và giày giữ bảng riêng; các nhóm còn hiển thị bảng dùng kích thước đã có hoặc hướng dẫn cách chọn. Theo quyết định giao diện, kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo chống nước không hiển thị bảng size hoặc liên kết đến bảng.

Catalog chuẩn bị bảng size và nội dung bảo quản từ các quy tắc sẵn có để Jinja render đủ nội dung. JavaScript điều khiển tab đang mở. Khi tắt JavaScript, khách vẫn đọc được mô tả, bảng size nếu áp dụng và thông tin giao hàng.

Khi người dùng cuộn qua phần chọn mua, trang hiện khung mua hàng nổi nhỏ gọn, căn giữa và cách mép dưới màn hình, với ảnh, tên, giá, trạng thái, chọn size và nút thêm giỏ. Khung có chiều rộng tối đa 960px, tự điều chỉnh trên điện thoại. Thanh dùng chung lựa chọn size, số lượng và xử lý thêm giỏ với phần chính, đồng bộ giá và trạng thái sau phản hồi của Shopping. Cuộn lên phần chọn mua sẽ ẩn thanh. Thêm giỏ vẫn gọi endpoint UC-18 hiện có.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant Inventory as Inventory service
    participant Stock as Inventory repository
    participant Shopping as Shopping service
    participant DB as PostgreSQL
    participant Render as Jinja
    Browser->>Route: GET /products/{product_id}
    Route->>Service: get_product_detail(product_id)
    Service->>Repo: find_product(product_id)
    Repo->>DB: Đọc sản phẩm ACTIVE
    alt Sản phẩm không tồn tại hoặc INACTIVE
        Service-->>Route: Không có sản phẩm
        Route-->>Browser: 404 HTML
    else Sản phẩm ACTIVE
        Service->>Repo: Đọc ảnh, biến thể và danh sách phụ kiện nếu cần
        Repo->>DB: Đọc bảng Catalog
        Service->>Inventory: get_stock(variant_keys)
        Inventory->>Stock: find_stock_quantities(variant_keys)
        Stock->>DB: Đọc tồn kho
        Service->>Repo: list_related_products(product_key, category_key, gender_key)
        Repo->>DB: Chọn tối đa 4 sản phẩm ACTIVE có biến thể ACTIVE có giá
        Note over Repo,DB: Ưu tiên cùng bộ sưu tập, rồi cùng giới tính và danh mục, rồi cùng giới tính ở danh mục khác
        DB-->>Repo: Sản phẩm đề xuất với ảnh đầu tiên và giá thấp nhất
        Repo-->>Service: Các dòng dữ liệu cho thẻ đề xuất
        Service->>Service: Chuẩn bị nội dung bảng size và bảo quản theo dòng sản phẩm
        Service-->>Route: ProductDetail
        opt Có phiên Khách hàng
            Route->>Shopping: get_cart_count(account_key)
            Route->>Shopping: is_product_liked(account_key, product_key)
            Shopping-->>Route: Trạng thái đã thích
        end
        Route->>Render: catalog/product_detail.html với liked, wishlistUrl và loginUrl
        Route-->>Browser: 200 HTML
        opt Khách vãng lai bấm nút tim
            Browser->>Browser: Mở đăng nhập storefront với return_url trỏ về trang sản phẩm
        end
    end
```

[Thêm vào giỏ hàng](../shopping/post-cart-items.md) · [Thả tim](../shopping/put-wishlist-item.md) · [Bỏ tim](../shopping/delete-wishlist-item.md)
