# Sequence — Đơn hàng của tôi / Checkout

## GET `/account/orders`

```mermaid
sequenceDiagram
  participant ShoppingFacade as shopping.facade
  participant Shopping as shopping.facade → services
  participant ShoppingRepo as shopping.repository.carts + wishlists
  participant Browser
  participant Router as ordering.routers.storefront_orders
  participant Identity as identity.facade
  participant Account as identity.services.accounts
  participant Service as ordering.services.customer_orders
  participant Repo as ordering.repository.orders
  participant Catalog as catalog.facade
  participant CatalogLookups as catalog.services.lookups
  participant CatalogRepo as catalog.repository.variants
  participant DB

  Browser->>Router: GET /account/orders?status=&page=&q=&days=
  alt chưa đăng nhập
    Router-->>Browser: 303 login
  else khách hàng
    Router->>ShoppingFacade: load_header_counts(request)
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade->>Shopping: get_header_counts(account_key)
        Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
        ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
        Shopping-->>ShoppingFacade: cart_count và wishlist_count
    end
    Router->>Identity: load_account_summary(request, session_factory)
    Identity->>Account: get_account_details(session_factory, account_key, customers_only=True)
    Identity-->>Router: request.state.account_summary
    Router->>Router: Chuẩn hóa trang, bỏ khoảng ngày ngoài 7/30/90
    Router->>Service: list_customer_orders(tab, page, q, days)
    Service->>Service: Tính ngưỡng UTC now − N × 24 giờ nếu chọn khoảng ngày
    opt Có từ khóa
      Service->>Catalog: find_variant_keys_by_product_name(q)
      Catalog->>CatalogLookups: find_variant_keys_by_product_name(q)
      CatalogLookups->>CatalogRepo: Tìm biến thể theo tên sản phẩm
      CatalogRepo->>DB: Đọc khóa biến thể khớp tên trong catalog
      Catalog-->>Service: Danh sách khóa biến thể
    end
    Service->>Repo: Đếm đơn theo trạng thái với bộ lọc tài khoản, từ khóa và thời gian
    Repo->>DB: Tìm theo mã đơn hoặc dòng có biến thể khớp rồi đếm theo trạng thái
    Service->>Service: Đếm riêng từng trạng thái, chốt trang theo tab, tối đa 10 đơn/trang
    Service->>Repo: Đọc trang đơn và thông tin thanh toán với cùng bộ lọc và tab đang chọn
    Repo->>DB: Áp bộ lọc trước LIMIT/OFFSET, đọc dòng hàng của trang
    DB-->>Repo: rows
    Service->>Catalog: get_cart_variants (ảnh + tên)
    Service-->>Router: view model (tabs, thumbs)
    Router-->>Browser: HTML storefront/orders/list.html
    Note over Router,Browser: Form GET giữ tab và về trang 1. Liên kết tab và phân trang giữ q và days.
  end
```

## GET `/account/orders/{order_code}/placed`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.routers.storefront_orders
  participant Shopping as shopping.facade
  participant Identity as identity.facade
  participant Errors as error.handlers
  participant Service as ordering.services.customer_orders
  participant Repo as ordering.repository.orders
  participant DB

  Browser->>Router: GET /account/orders/{order_code}/placed
  Router->>Shopping: load_header_counts(request)
  Router->>Identity: load_account_summary(request, session_factory)
  Note over Router,Browser: Cache-Control no-store
  alt Mã sai dạng Crockford Base32
    Router->>Errors: Xử lý lỗi OrderCodeParams theo register_validation_page
    Errors-->>Browser: 404 HTML Không tìm thấy đơn hàng
  else Chưa đăng nhập
    Router-->>Browser: 303 tới đăng nhập kèm return_url về /account/orders/{order_code}/placed
  else Phiên Nhân viên hoặc Admin
    Router-->>Browser: 403
  else Phiên Khách hàng
    Router->>Service: get_customer_order(account_key, order_code)
    Service->>Repo: read_a_order_for_account(account_key, order_code)
    Repo->>DB: Đọc đơn theo mã và khóa tài khoản
    DB-->>Repo: Đơn của khách hoặc không có kết quả
    Repo-->>Service: Đơn của khách hoặc None
    opt Tìm thấy đơn của khách
      Service->>Repo: Đọc dòng hàng và lịch sử trạng thái
      Repo->>DB: Truy vấn theo khóa đơn
    end
    Service-->>Router: Dữ liệu đơn hoặc None
    alt Không tìm thấy đơn của tài khoản
      Router->>Service: list_customer_orders chỉ cho tài khoản đang đăng nhập
      Router-->>Browser: 404 HTML storefront/orders/list.html với số đếm thực
    else Đơn đã rời PENDING
      Router-->>Browser: 303 tới customer_order_detail
    else Đơn PENDING
      Router-->>Browser: 200 HTML storefront/orders/placed.html với tạm tính trước ưu đãi, giảm theo sản phẩm và tổng tiền
      opt Đơn QR
        Browser->>Browser: Dùng partial QR chung khi chưa thanh toán và còn hạn; quá hạn thì hiện ghi chú hết hạn
      end
    end
  end
```

## GET `/account/orders/{order_code}`

```mermaid
sequenceDiagram
  participant ShoppingFacade as shopping.facade
  participant Shopping as shopping.facade → services
  participant ShoppingRepo as shopping.repository.carts + wishlists
  participant Browser
  participant Router as ordering.routers.storefront_orders
  participant Identity as identity.facade
  participant Account as identity.services.accounts
  participant Service as ordering.services.customer_orders
  participant Repo as ordering.repository.orders
  participant Catalog as catalog.facade
  participant Invoices as ordering.services.invoices
  participant DB

  Browser->>Router: GET /account/orders/{code}
  Router->>ShoppingFacade: load_header_counts(request)
  opt Phiên Khách hàng, Accept có text/html và không phải HTMX
      ShoppingFacade->>Shopping: get_header_counts(account_key)
      Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
      ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
      Shopping-->>ShoppingFacade: cart_count và wishlist_count
  end
  Router->>Identity: load_account_summary(request, session_factory)
  opt Phiên Khách hàng
    Identity->>Account: get_account_details(session_factory, account_key, customers_only=True)
    Identity-->>Router: request.state.account_summary
  end
  Router->>Service: get_customer_order
  Service->>Repo: read_a_order_for_account + read_order_details + read_order_status_histories
  Repo->>DB: SELECT order / detail / history
  Service->>Catalog: get_cart_variants (ảnh dòng)
  Service->>Service: net_line_amounts: phân bổ order_detail_net_amount thành một hoặc hai nhóm đơn giá nguyên VND
  Note over Service: DELIVERY_FAILED kết thúc bằng bước Giao không thành công với thời điểm trong lịch sử trạng thái
  Note over Service: Tạm tính lấy giá gốc từng dòng; suy ra giảm theo sản phẩm từ tổng đơn đã lưu, phí vận chuyển và giảm giá đơn
  Note over Service: VietQR chỉ hiện khi QR chưa trả tiền, PENDING và chưa đến hạn UTC
  Service-->>Router: timeline + lines + QR
  alt Không tìm thấy đơn của tài khoản
    Router->>Service: list_customer_orders chỉ cho tài khoản đang đăng nhập
    Router-->>Browser: 404 HTML storefront/orders/list.html với số đếm thực và sidebar tài khoản
  else Đơn thuộc tài khoản
    opt Đơn đã giao thành công
      Router->>Invoices: Tìm hóa đơn theo mã đơn và tài khoản trong phiên
      Invoices-->>Router: Mã hóa đơn nếu đã xuất
    end
    Router->>Router: Tra thông báo hủy từ mã cancel_error đã biết
    Router-->>Browser: 200 HTML storefront/orders/detail.html với timeline, ghi chú QR, nút hủy khi PENDING và liên kết hóa đơn nếu có
  end
```

## GET `/checkout` + POST COD/QR

```mermaid
sequenceDiagram
  participant ShoppingFacade as shopping.facade
  participant ShoppingRepo as shopping.repository.carts + wishlists
  participant Browser
  participant Router as ordering.routers.storefront_checkout
  participant Service as ordering.services.checkout
  participant Shopping as shopping.facade → services
  participant Config as app.config.settings
  participant Catalog as catalog.facade
  participant CatalogRepo as catalog.repository.variants
  participant Identity as identity.facade
  participant Promotion as promotion.facade → service
  participant Repo as ordering.repository.orders
  participant DB
  participant Redis

  Browser->>Router: GET /checkout
  Router->>ShoppingFacade: load_header_counts(request)
  opt Phiên Khách hàng, Accept có text/html và không phải HTMX
      ShoppingFacade->>Shopping: get_header_counts(account_key)
      Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
      ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
      Shopping-->>ShoppingFacade: cart_count và wishlist_count
  end
  Router->>Service: build_checkout_quote
  Service->>ShoppingFacade: get_checkout_items
  ShoppingFacade->>Shopping: get_checkout_items (giá sau khuyến mãi và tồn hiện hành)
  Service->>Identity: account_checkout_profile
  Service->>Promotion: quote_order_discount(tạm tính dòng còn bán và còn hàng, voucher)
  Service-->>Router: quote (tạm tính, mức giảm, nguồn, dòng giỏ và hồ sơ)
  Router-->>Browser: storefront/checkout/page.html với thông tin nhận hàng, báo giá và chỉ hiện QR khi cờ bật
  Note over Browser,Router: Có dòng không thể đặt thì đánh dấu từng dòng và khóa nút đặt hàng
  opt Khách áp dụng voucher
    Browser->>Router: POST /api/v1/storefront/ordering/discount-preview (voucher)
    Note over Browser,Service: Xem sequence discount-preview bên dưới
    Router-->>Browser: Tổng tiền, mức giảm và nguồn ưu đãi
    Browser->>Browser: Cập nhật báo giá và giữ các trường nhận hàng đang nhập
  end

  Browser->>Browser: Khóa nút Đặt hàng khi biểu mẫu hợp lệ được gửi
  Browser->>Router: POST /checkout/cod hoặc POST /checkout/qr khi được bật (thông tin nhận hàng + voucher + báo giá)
  opt POST /checkout/qr với phiên Khách hàng
    Router->>Config: Đọc QR_PAYMENT_ENABLED
    break Cờ tắt
      Router->>Service: build_checkout_quote với voucher tùy chọn
      Router-->>Browser: 409 checkout chỉ COD, giữ dữ liệu biểu mẫu và thông báo COD
    end
  end
  Router->>Service: place_cod_order hoặc place_qr_order (shipping, previous_quote)
  Service->>Service: Kiểm tra dữ liệu nhận hàng theo biểu mẫu
  break Thông tin nhận hàng chưa hợp lệ
    Service-->>Router: MissingShippingInfoError với tên các trường thiếu
    Router-->>Browser: 400 checkout giữ thông tin và phương thức thanh toán đã nhập
  end
  Service->>DB: BEGIN
  Service->>ShoppingFacade: list_cart_variant_quantities(for_update=True)
  ShoppingFacade->>Shopping: list_cart_variant_quantities(for_update=True)
  Shopping->>DB: Khóa giỏ rồi đọc số lượng từng dòng
  Service->>Catalog: lock_stock(db, variant_keys, mode="update")
  Catalog->>CatalogRepo: Khóa sản phẩm cha rồi biến thể
  CatalogRepo->>DB: SELECT catalog.product ORDER BY product_key FOR UPDATE
  CatalogRepo->>DB: SELECT catalog.variant ORDER BY variant_key FOR UPDATE
  Service->>Catalog: get_cart_variants (đọc trạng thái sản phẩm cha và giá size sau khi khóa)
  Service->>Promotion: product_promotions_for_products
  Service->>Service: Kiểm tra dòng giỏ và tính tạm tính theo đơn giá sau giảm
  break Sản phẩm đã ngừng bán, size chưa có giá hợp lệ hoặc không đủ tồn
    Service->>DB: ROLLBACK
    Service-->>Router: InsufficientStockError với tên sản phẩm và size nếu còn thông tin biến thể
    Router-->>Browser: 409 checkout báo dòng có lỗi
  end
  Service->>Catalog: get_cost_price(db, variant_key) để chụp giá vốn từng dòng
  Service->>Promotion: confirm_order_discount (previous_quote + product_lines)
  Service->>Service: Kiểm tra voucher và so sánh tạm tính, mức giảm, nguồn
  Note over Service: Chỉ thay đổi lượt còn lại và ưu đãi vẫn hợp lệ thì tiếp tục
  alt Voucher lỗi hoặc quote thiếu, sai định dạng hay thay đổi
    Service->>DB: ROLLBACK
    Service-->>Router: DiscountChangedError
    Router-->>Browser: 409 checkout với báo giá mới và thông tin nhận hàng đã nhập
  else thành công
    Service->>Service: Phân bổ giảm cấp đơn theo tiền hàng từng dòng sau giảm sản phẩm
    opt Có khuyến mãi hóa đơn hoặc voucher được chọn
      Service->>Promotion: consume_promotion (khuyến mãi được chọn)
      Promotion->>DB: UPDATE lượt sử dụng có điều kiện
      Promotion-->>Service: Thành công và đã hết lượt hay chưa
      break Tăng lượt thất bại
        Service->>DB: ROLLBACK
        Service-->>Router: DiscountChangedError
        Router-->>Browser: 409 checkout với báo giá mới và thông tin nhận hàng đã nhập
      end
    end
    Service->>Catalog: deduct_stock(db, variant_key, quantity) cho từng dòng
    Catalog->>CatalogRepo: Trừ tồn có điều kiện
    CatalogRepo->>DB: UPDATE catalog.variant WHERE variant_quantity >= quantity
    Service->>Repo: create_a_order, create_a_order_detail, create_a_order_status_history
    Note over Repo: Đơn lưu thông tin nhận hàng cuối cùng trong form; mỗi dòng giữ đơn giá gốc, khóa khuyến mãi sản phẩm và doanh thu ròng
    Service->>ShoppingFacade: remove_ordered_variants
    ShoppingFacade->>Shopping: remove_ordered_variants
    Service->>DB: COMMIT
    opt Biến thể chuyển tồn dương về 0, dựa trên số tồn đã khóa
      Service->>Catalog: invalidate_product_list()
      Catalog->>Redis: DEL catalog:products
    end
    opt Đơn dùng lượt cuối của voucher
      Service->>Catalog: invalidate_home_vouchers()
      Catalog->>Redis: DEL catalog:home_vouchers
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
    Service-->>Router: order
    alt Đơn COD
      Router-->>Browser: 303 Location /account/orders/{order_code}/placed (order_placed)
    else Đơn QR
      Router-->>Browser: 303 Location /account/orders/{order_code} (hiển thị VietQR cho đơn QR chưa thanh toán)
    end
  end
  Note over Router,DB: Lỗi trong transaction rollback; checkout hiển thị lại dữ liệu đã nhập
```

## POST `/api/v1/storefront/ordering/discount-preview`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.routers.api_storefront_discount_preview
  participant Service as ordering.services.checkout
  participant Shopping as shopping.facade
  participant Identity as identity.facade
  participant Promotion as promotion.facade → service

  Browser->>Router: POST discount-preview (voucher và cặp variant_key/quantity nếu vãng lai)
  alt Origin thiếu hoặc không hợp lệ, hoặc phiên Nhân viên/Admin
    Router-->>Browser: 403
  else Form giỏ vãng lai không hợp lệ hoặc vượt 100 cặp
    Router-->>Browser: 400 JSON với message
  else Yêu cầu hợp lệ
    opt Khách vãng lai
      Router->>Shopping: normalize_guest_quantities (cộng dồn khóa trùng)
    end
    Router->>Service: preview_cart_discount → build_checkout_quote
    alt Khách vãng lai
      Service->>Shopping: get_guest_cart_items từ giỏ trong request
    else Khách hàng
      Service->>Shopping: get_checkout_items từ giỏ tài khoản
      Service->>Identity: account_checkout_profile
    end
    Service->>Shopping: Tổng hợp dòng còn bán và còn hàng, tách tạm tính trước giảm và giảm theo sản phẩm
    opt Có dòng được tính vào tạm tính
      Service->>Promotion: quote_order_discount(tiền hàng sau giảm theo sản phẩm, voucher)
    end
    Service-->>Router: Báo giá, tồn hiện hành từng dòng và điều kiện chặn đặt hàng
    Router-->>Browser: 200 JSON, Cache-Control no-store
  end
```
