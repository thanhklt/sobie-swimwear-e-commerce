# GET /account/wishlist

UC-38 · Xem danh sách yêu thích theo tài khoản, 12 sản phẩm mỗi trang.

```mermaid
sequenceDiagram
  actor Browser as Trình duyệt
  participant Router as shopping.routers.storefront_wishlists
  participant Header as shopping.facade
  participant Identity as identity.facade
  participant Account as identity.services.accounts
  participant Service as shopping.services.wishlists
  participant Repo as shopping.repository.wishlists
  participant Catalog as catalog.facade
  participant CatalogLookups as catalog.services.lookups
  participant Promo as promotion.facade → service
  participant DB as PostgreSQL
  participant Redis

  Browser->>Router: GET /account/wishlist?page=
  Note over Router: Trang thiếu hoặc không hợp lệ về 1; trang vượt giới hạn về trang cuối
  Router->>Header: load_header_counts(request)
  opt Phiên Khách hàng, Accept có text/html và không phải HTMX
    Header->>Service: header_counts.get_header_counts(account_key)
    Service->>Repo: Đọc giỏ và đếm mục yêu thích
  end
  Router->>Identity: load_account_summary(request, session_factory)
  opt Phiên Khách hàng
    Identity->>Account: get_account_details(session_factory, account_key, customers_only=True)
    Account-->>Identity: Hồ sơ tài khoản
    Identity-->>Router: request.state.account_summary
  end
  alt Chưa đăng nhập
    Router-->>Browser: 303 đăng nhập với return_url=/account/wishlist
  else Phiên không phải Khách hàng
    Router-->>Browser: 403
  else Phiên Khách hàng
    Router->>Service: get_wishlist_page(account_key, page)
    Service->>Repo: read_wishlist_item_product_keys(account_key, newest_first=True)
    Repo->>DB: Đọc khóa sản phẩm theo wishlist_item_added_at DESC, wishlist_item_product_key ASC
    Service->>Service: Giới hạn số trang yêu cầu và lấy tối đa 12 khóa
    opt Trang có sản phẩm
      Service->>Catalog: get_wishlist_products(product_keys)
      Catalog-->>Service: Tên, ảnh, tình trạng, giá thấp nhất và khoảng giá
      Service->>Promo: product_promotions_for_products(đối với sản phẩm có giá)
      Service->>Service: Tính giá sau giảm và làm tròn ROUND_HALF_UP
      opt Có mục đang bán và còn hàng
        Service->>Catalog: quick_add_options(product_ids, db=db)
        Catalog->>CatalogLookups: quick_add_options(product_ids, db=db)
        CatalogLookups->>Redis: GET catalog:products
        Note over CatalogLookups,Redis: Thiếu key, thiếu variants hoặc Redis lỗi thì dựng lại như GET tìm kiếm
        CatalogLookups-->>Catalog: Tùy chọn theo product_id
        Catalog-->>Service: Tùy chọn thêm nhanh
      end
    end
    Service-->>Router: items, total, page, pages
    Router-->>Browser: 200 HTML shopping/storefront/wishlists/list.html có quick_add.html cho mục có tùy chọn, Cache-Control no-store
    opt Khách hàng bấm bỏ tim
      Browser->>Router: DELETE /api/v1/storefront/shopping/wishlist/items/{product_id}
      Router->>Service: unlike_product(account_key, product_id)
      Service-->>Router: liked=false và wishlist_count
      Router-->>Browser: 200 JSON
      Browser->>Browser: Gỡ thẻ, cập nhật số ở header, hiển thị trạng thái rỗng khi danh sách hết mục
    end
  end
```
