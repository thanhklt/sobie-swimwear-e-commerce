# Cấu trúc Frontend đề xuất (bám website mẫu Sobie)

> Dựa trên `docs/ui-analysis.md` và stack mẫu đang chạy (Jinja + CSS).  
> **Chưa triển khai code mới.** Chờ developer duyệt.

## 1. Nguyên tắc

1. **Trung thành mẫu** — class, spacing, token màu/font giữ theo `/static/css/storefront.css` và DOM mẫu; không redesign.
2. **Bám kiến trúc dự án** — BR-GIAIDOAN1: storefront render server (FastAPI + Jinja + HTMX), session cookie, cùng domain với API. Route → Service → (mock/Repository).
3. **Mock data giai giai** — service trả dữ liệu mẫu; sau này thay bằng DB/API nội bộ module mà **không đổi template**.
4. **Sẵn sàng REST sau này** — tách schema/DTO rõ; endpoint HTML và (nếu cần) JSON cùng service; client không nhúng business logic.
5. **Tái sử dụng** — header/footer/icon/product card dùng chung mọi trang storefront.

### `[GD]` Hướng stack Frontend

| Phương án | Mô tả | Khuyến nghị |
|---|---|---|
| **A. Tiếp tục SSR mẫu** | Jinja + CSS (+ HTMX khi cần) trong `app/` như site ngrok | **Đề xuất mặc định** — khớp mẫu, khớp BR, ít lệch |
| **B. SPA riêng** (React/Vue/…) | App `frontend/` gọi REST FastAPI | Chỉ chọn nếu dev chủ đích tách client; phải **clone visual** từ CSS/DOM mẫu, không tự sáng tạo |

Tài liệu dưới mô tả **phương án A**. Nếu chọn B, giữ nguyên bản đồ components/tokens; đổi thư mục sang `frontend/src/...` và lớp `api/` fetch JSON.

## 2. Cây thư mục đề xuất (phương án A)

Bám cấu trúc đã có trên mẫu / commit catalog; chuẩn hóa và bổ sung chỗ còn thiếu:

```
app/
  config/
    store.py                 # hotline, zalo, shipping_fee hiển thị
  shared/web/
    rendering.py             # Jinja env, filter vnd, global store
    templates/
      base.html
      storefront.html        # layout: fonts + storefront.css + header/footer
      _storefront/
        header.html
        footer.html
        icons.html
  static/
    css/
      storefront.css         # design system storefront (source of visual truth)
      # trang khác: catalog-*.css, shopping-*.css khi mở rộng
    identity/
      storefront-auth.css
    images/
      home/                  # hero, categories, collection
      products/              # ảnh thẻ / gallery
      auth/                  # side.jpg
  modules/
    catalog/
      router.py              # GET / (HTML), sau này + JSON nếu cần
      service.py             # get_home_page()
      schemas.py             # HomePage, HomeProductCard, …
      home_sample.py         # mock — thay khi UC-09 đầy đủ
      templates/
        home.html
        _partials/
          product_card.html
        # category.html, product_detail.html, info_pages… (giai đoạn sau)
    identity/
      …                      # login/register đã có — giữ visual auth
    shopping/
      …                      # cart/wishlist UI theo mẫu sau
    ordering/
      …                      # checkout/orders UI theo mẫu sau
```

### Nếu chọn phương án B (SPA) — khung tham chiếu

```
frontend/
  public/assets/…            # copy ảnh được phép từ mẫu
  src/
    styles/tokens.css        # port :root từ storefront.css
    styles/storefront.css
    components/
      layout/Header, Footer, StoreIcon, StoreButton
      home/Hero, Benefits, CategoryGrid, ProductSection, Collection, Coupon
      product/ProductCard
      auth/…
    pages/Home, Login, Register, …
    api/                     # fetch /api/v1/… ; types khớp schemas
    mocks/home.ts
    lib/money.ts             # format VND integer, không float
```

## 3. Bản đồ components

### 3.1 Dùng chung (reusable)

| Component | File / partial | Dùng ở |
|---|---|---|
| StorefrontLayout | `storefront.html` | Mọi trang bán hàng |
| Header | `_storefront/header.html` | Home, auth, catalog, cart… |
| Footer | `_storefront/footer.html` | Như trên |
| Icons | `_storefront/icons.html` | Toàn storefront |
| StoreButton | class `.store-button` | Hero, collection, CTA |
| ProductCard | `catalog/_partials/product_card.html` | Home, category, search, wishlist |
| Money (`vnd` filter) | `rendering.py` | Mọi chỗ hiển thị giá |
| Store config | `config/store.py` | Hotline, Zalo, phí ship |

### 3.2 Trang chủ (page-specific)

| Component | Class / block |
|---|---|
| HomeHero | `.home-hero` |
| HomeBenefits | `.home-benefits` |
| HomeCategoryGrid | `.home-categories` / `.home-category` |
| HomeProductSection | `.home-products` + grid modifier |
| HomeCollection | `.home-collection` |
| HomeCoupon | `.home-coupon` |

### 3.3 Auth

| Component | Class |
|---|---|
| AuthSplitLayout | `.storefront-auth` |
| IdentityIntro / Steps / Form / Field / Button | `.identity-*` |

## 4. Hợp đồng dữ liệu mock → API sau này

Giữ shape ổn định (đã có trên mẫu):

```text
HomePage
  best_sellers: HomeProductCard[]   # ≤5 khi UC-09
  new_arrivals / explore: HomeProductCard[]  # ≤8; [GD] tên khối live
  categories: HomeCategoryTile[]    # 4 ô
  collection: HomeCollectionBanner | null
  coupon: HomeCoupon | null

HomeProductCard
  product_id, name, image_url
  price: int (VND)
  sale_price: int | null
  discount_percent: int | null
  colors: string[]  # hex — [GD] so với UC-09
  out_of_stock: bool
  detail_url: string
```

**Tích hợp FastAPI sau này:**

1. Service `get_home_page()` đổi từ `home_sample` → gọi repository / service công khai (reporting, promotion, inventory) đúng UC-09.
2. Template **không đổi** nếu schema giữ nguyên.
3. Tuỳ chọn: thêm `GET /api/v1/catalog/home` (JSON, cùng DTO) cho SPA hoặc client khác — `[GD]` (đã nêu trong plan home cũ).
4. Header cá nhân hoá (session): render server mỗi request; `Cache-Control: private, no-cache` theo BR.

## 5. Quy ước CSS & asset

- **Một file nền** `storefront.css` chứa token + layout + home; trang auth tách `storefront-auth.css`.
- Không nhét style inline lan rộng; chỉ biến swatch `--swatch` trên chấm màu.
- Ảnh: chỉ `/static/images/...` đã có trên mẫu / được phép; giữ `width`/`height` hoặc aspect-ratio chống CLS.
- Font: Google Fonts như mẫu (Barlow Condensed + Be Vietnam Pro) — `[GD]` tự host sau nếu cần.

## 6. Ranh giới module (modular monolith)

| UI | Module sở hữu template/service |
|---|---|
| Home, category, product detail, info pages | `catalog` |
| Login, register, profile, password | `identity` |
| Cart, wishlist | `shopping` |
| Checkout, orders, invoice | `ordering` |
| Layout header/footer/icons/css dùng chung | `shared/web` + `static` |

Module không đọc DB/table của module khác từ template; chỉ nhận DTO từ service của chính mình (service đó mới gọi service công khai module khác).

## 7. Những gì **không** đưa vào cấu trúc giai này

- Portal quản trị (đã có luồng riêng).
- Mega menu, outlet, blog, AI chat (Out of Scope BR).
- Thêm nhanh vào giỏ từ thẻ sản phẩm (Out of Scope).
- Framework CSS mới (Tailwind/Bootstrap) nếu làm lệch visual mẫu.
- Hardcode secret; hotline/Zalo lấy từ config/env đã chốt.
