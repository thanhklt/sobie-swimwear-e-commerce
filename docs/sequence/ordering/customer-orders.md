# Sequence — Đơn hàng của tôi / Checkout

## GET `/api/v1/ordering/orders`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as ordering.router
  participant Service as ordering.service
  participant Repo as ordering.repository
  participant Catalog as catalog.facade
  participant Identity as identity.facade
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
    Router->>Identity: customer_account_sidebar
    Router-->>Browser: HTML orders.html + sidebar tài khoản chung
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
  participant Identity as identity.facade
  participant DB

  Browser->>Router: GET /orders/{code}
  Router->>Identity: customer_account_sidebar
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
  Router-->>Browser: HTML order_detail.html + sidebar tài khoản chung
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
  Router-->>Browser: checkout.html (form gửi quoted_subtotal, quoted_discount, quoted_source)

  Browser->>Router: POST /checkout/cod hoặc /checkout/qr (voucher + quote đang hiển thị)
  Router->>Service: build_checkout_quote (đọc thông tin hồ sơ)
  Router->>Service: place_cod_order hoặc place_qr_order (previous_quote)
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
    Router-->>Browser: 303 checkout?error=...&voucher=...
  else thành công
    opt Có khuyến mãi hóa đơn hoặc voucher được chọn
      Service->>Promotion: consume_promotion (khuyến mãi được chọn)
      Promotion->>DB: UPDATE lượt sử dụng có điều kiện
      Promotion-->>Service: Kết quả tăng lượt
      break Tăng lượt thất bại
        Service->>DB: ROLLBACK
        Service-->>Router: DiscountChangedError
        Router-->>Browser: 303 checkout?error=...&voucher=...
      end
    end
    Service->>Inventory: deduct_stock (từng dòng)
    Service->>Repo: create_customer_order, add_order_detail, add_status_history
    Note over Repo: Dòng đơn lưu đơn giá gốc và khóa khuyến mãi sản phẩm
    Service->>Shopping: remove_ordered_variants
    Service->>DB: COMMIT
    Service-->>Router: order
    Router-->>Browser: 303 order detail (hiển thị VietQR cho đơn QR chưa thanh toán)
  end
  Note over Router,DB: Lỗi trong transaction rollback và chuyển về checkout nếu thuộc _PLACE_ERRORS
```
