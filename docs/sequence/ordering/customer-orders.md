# Sequence — Đơn hàng của tôi / Checkout

## GET `/api/v1/ordering/orders`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Repo as ordering.repository
  participant Catalog as catalog.facade
  participant DB

  Browser->>Router: GET /api/v1/ordering/orders?status=
  alt chưa đăng nhập
    Router-->>Browser: 303 login
  else khách hàng
    Router->>Service: list_customer_orders(status tab)
    Service->>Repo: list_orders_for_account / count / line summaries
    Repo->>DB: SELECT ordering.order + order_detail
    DB-->>Repo: rows
    Service->>Catalog: get_cart_variants (ảnh + tên)
    Service-->>Router: view model (tabs, thumbs)
    Router-->>Browser: HTML orders.html
  end
```

## GET `/api/v1/ordering/orders/{order_code}`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Repo as ordering.repository
  participant Catalog as catalog.facade
  participant Promotion as promotion.service
  participant Invoices as ordering.invoice_service
  participant DB

  Browser->>Router: GET /orders/{code}
  Router->>Service: get_customer_order
  Service->>Repo: get_order_for_account + details + status_history
  Repo->>DB: SELECT order / detail / history
  Service->>Catalog: get_cart_variants (ảnh dòng)
  opt Dòng đơn có khuyến mãi sản phẩm
    Service->>Promotion: product_promotion_discount theo khóa đã lưu
    Service->>Service: Tính đơn giá và thành tiền sau giảm từ giá gốc
  end
  Note over Service: VietQR khi payment=QR và chưa PAID
  Service-->>Router: timeline + lines + QR
  opt Đơn đã giao thành công
    Router->>Invoices: Tìm hóa đơn theo mã đơn và tài khoản trong phiên
    Invoices-->>Router: Mã hóa đơn nếu đã xuất
  end
  Router-->>Browser: Chi tiết đơn, nút hủy khi PENDING, liên kết hóa đơn nếu có
```

## GET `/api/v1/ordering/checkout` + POST COD/QR

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Shopping as shopping.service
  participant Catalog as catalog.facade
  participant Inventory as inventory.service
  participant Identity as identity.facade
  participant Promotion as promotion.service
  participant Repo as ordering.repository
  participant DB

  Browser->>Router: GET /checkout
  Router->>Service: build_checkout_quote
  Service->>Shopping: get_checkout_items (giá sau khuyến mãi theo dòng)
  Service->>Identity: account_checkout_profile
  Service->>Promotion: quote_order_discount(tạm tính dòng còn bán, voucher)
  Service-->>Router: quote (tạm tính, mức giảm, nguồn, dòng giỏ và hồ sơ)
  Router-->>Browser: checkout.html với thông tin nhận hàng có thể nhập tay hoặc sao chép từ hồ sơ
  opt Khách áp dụng voucher
    Browser->>Router: POST /discount-preview (voucher)
    Router->>Service: preview_cart_discount
    Router-->>Browser: Tổng tiền, mức giảm và nguồn ưu đãi
    Browser->>Browser: Cập nhật báo giá và giữ các trường nhận hàng đang nhập
  end

  Browser->>Router: POST /checkout/cod hoặc /checkout/qr (thông tin nhận hàng + voucher + báo giá)
  Router->>Service: place_cod_order hoặc place_qr_order (shipping, previous_quote)
  Service->>Service: Kiểm tra dữ liệu nhận hàng theo biểu mẫu
  break Thông tin nhận hàng chưa hợp lệ
    Service-->>Router: MissingShippingInfoError
    Router-->>Browser: 400 checkout giữ thông tin và phương thức thanh toán đã nhập
  end
  Service->>DB: BEGIN
  Service->>Shopping: list_cart_variant_quantities(for_update=True)
  Shopping->>DB: Khóa giỏ rồi đọc số lượng từng dòng
  Service->>Catalog: get_cart_variants
  Service->>Inventory: lock_stock_for_order
  Inventory->>DB: SELECT tồn kho ORDER BY stock_variant_key FOR UPDATE
  Service->>Promotion: product_promotions_for_products
  Service->>Service: Kiểm tra dòng giỏ và tính tạm tính theo đơn giá sau giảm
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
      Promotion-->>Service: Kết quả tăng lượt
      break Tăng lượt thất bại
        Service->>DB: ROLLBACK
        Service-->>Router: DiscountChangedError
        Router-->>Browser: 409 checkout với báo giá mới và thông tin nhận hàng đã nhập
      end
    end
    Service->>Inventory: deduct_stock (từng dòng)
    Service->>Repo: create_customer_order, add_order_detail, add_status_history
    Note over Repo: Đơn lưu thông tin nhận hàng cuối cùng trong form; mỗi dòng giữ đơn giá gốc, khóa khuyến mãi sản phẩm và doanh thu ròng
    Service->>Shopping: remove_ordered_variants
    Service->>DB: COMMIT
    Service-->>Router: order
    Router-->>Browser: 303 order detail (hiển thị VietQR cho đơn QR chưa thanh toán)
  end
  Note over Router,DB: Lỗi trong transaction rollback; checkout hiển thị lại dữ liệu đã nhập
```
