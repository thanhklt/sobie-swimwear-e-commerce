# Phân tích giao diện website mẫu Sobie

> Nguồn tham chiếu: `https://booth-nag-starlet.ngrok-free.dev/`  
> Thời điểm phân tích: 28/11/2026  
> Phương pháp: trình duyệt (DOM + screenshot desktop/mobile) + CSS `/static/css/storefront.css` + HTML trang chủ/đăng nhập/đăng ký  
> **Chưa viết source code Frontend mới ở giai đoạn này.**

## 1. Khả năng truy cập

| Kiểm tra | Kết quả |
|---|---|
| Cảnh báo ngrok free | Có `Visit Site` / header `ngrok-skip-browser-warning` |
| `GET /` (Accept mặc định / API client) | JSON `{"message":"Welcome to the Sobie Swimwear E-commerce API"}` |
| `GET /` trong trình duyệt (`Accept: text/html`) | HTML storefront trang chủ **Sobie Swimwear** — đây là giao diện mẫu |
| `/api/v1/identity/login`, `/register` | HTML auth dùng chung layout storefront |
| `/static/css/storefront.css`, ảnh `/static/images/...` | 200 — nguồn token thiết kế và media |

**Kết luận:** Website mẫu **truy cập được**. Phân tích dưới đây dựa trên UI live, không suy đoán mù.

## 2. Tổng quan thương hiệu & hướng visual

- Thương hiệu chữ **SOBIE** (logo text, không dùng ảnh logo).
- Phong cách: athletic / performance swimwear, tối giản, tương phản cao.
- Tone: nền giấy trắng kem nhạt + navy đậm + accent **lime** nổi bật.
- Nhiếp ảnh lifestyle hồ bơi / biển; hero full-bleed; typography condensed italic cho tiêu đề lớn.

## 3. Design tokens (từ `:root` CSS mẫu)

| Token | Giá trị | Vai trò |
|---|---|---|
| `--store-navy` | `#0c1f2d` | Footer, badge, collection panel, icon |
| `--store-lime` | `#d4ef3c` | CTA, dải lợi ích, underline nav active, accent |
| `--store-cream` | `#f5f2ea` | Hover icon, nền phụ |
| `--store-red` | `#c62828` | Giá KM, badge giảm giá |
| `--store-ink` | `#111` | Chữ chính |
| `--store-muted` | `#6b6b6b` | Hotline bar, giá gốc gạch ngang |
| `--store-paper` | `#fdfdfc` | Nền body |
| `--store-gutter` | `20px` (desktop) / `14px` (&lt;640px) | Lề ngang |
| Container | `min(1200px, 100% - 2*gutter)` | `.store-wrap` |
| Font display | **Barlow Condensed** 500–800 (+ italic 700/800) | Logo, nav, hero, section titles |
| Font body | **Be Vietnam Pro** 400–700 | Đoạn văn, form, giá |
| Focus ring | `#4d7a8a`, 2px, offset 4px | A11y |

**Border / radius / shadow (quan sát CSS):**

- Search: border `#d8d9d4`, radius `22px` (pill), cao 38px.
- Nút CTA `.store-button`: radius `5px`, nền lime, hover `#e4f675`.
- Thẻ sản phẩm: radius `10px`, nền `#f8f6f0`, **không** shadow nặng.
- Account dropdown: border `#e5e4de`, radius `7px`, shadow `0 6px 20px #0c1f2d26`.
- Category tile: radius `3px`.
- Collection: clip-path chéo cạnh phải ảnh (`polygon(... 81% 100% ...)`), stripe lime 3px.
- Auth visual: clip-path chéo tương tự (`--auth-cut: 73%`).

## 4. Cấu trúc layout trang chủ (trên → dưới)

```
┌─ store-contact (hotline + Zalo, phải) ─────────────────────┐
├─ Header: logo | nav | search | heart/user/bag ─────────────┤
├─ Hero full-bleed (ảnh + H1 + mô tả + CTA lime) ────────────┤
├─ Benefits bar lime × 3 (ship / COD·QR / Zalo) ─────────────┤
├─ Categories grid 4 ô ảnh dọc ──────────────────────────────┤
├─ Product section: Bán chạy trong tuần (+ link xem tất cả) ─┤
├─ Product section: Khám phá thêm (+ link xem tất cả) ───────┤
├─ Collection banner 2 cột (ảnh | navy + tiêu đề lime) ──────┤
├─ Coupon strip (HE2026 · giảm %) ───────────────────────────┤
└─ Footer navy (brand | 4 cột link | COD/QR) ────────────────┘
```

### 4.1 Header

1. **Top contact bar** — border-bottom `#eeeee9`, font ~0.7rem muted, căn phải: `Hotline {tel}` · `Zalo`.
2. **Hàng chính** (desktop grid 4 cột):  
   - Logo text `SOBIE` (~2.75rem, weight 800).  
   - Nav: Trang chủ · Sản phẩm · Bộ sưu tập · Bảng size · Giới thiệu. Active/hover: gạch chân lime 2px.  
   - Search pill: icon kính lúp + placeholder `Tìm sản phẩm`, `GET /search?q=`.  
   - Actions: wishlist (heart) · account (`<details>` dropdown Đăng nhập/Đăng ký hoặc Tài khoản) · giỏ (bag).

### 4.2 Hero

- `min-height: clamp(340px, 42.4vw, 700px)`, nền navy fallback.
- Ảnh `/static/images/home/hero.jpg`, `object-fit: cover`.
- Overlay gradient trái → phải tối dần để chữ trắng đọc được.
- H1 italic 800: `Bơi theo / cách của bạn.`
- Đoạn phụ trắng; CTA `Khám phá sản phẩm →` (anchor `#danh-muc`).

### 4.3 Benefits

- Full-bleed nền lime; 3 cột; divider `#839627`.
- Icon SVG stroke + nhãn bold display: Giao hàng 12.000₫ · Thanh toán COD / QR · Tư vấn Zalo (link).

### 4.4 Categories (`#danh-muc`)

- Grid 4 cột; mỗi ô aspect ~0.69; gradient tối đáy; nhãn trắng + mũi tên.
- Live labels: **Đồ bơi nữ** · **Đồ bơi nam** · **Đồ bơi trẻ em** · **Phụ kiện**.

### 4.5 Product sections

| Section | Heading live | Card size | Grid CSS |
|---|---|---|---|
| Best sellers | Bán chạy trong tuần | `home-card--large` | `.home-product-grid--best` 4 cột |
| Secondary | Khám phá thêm | `home-card--small` | `.home-product-grid--new` 4 cột |

Mỗi section có link phải `Xem tất cả sản phẩm →`.

**Product card (`home-card`):**

- Media ratio 2:3; ảnh `object-fit: contain` trên nền kem.
- Badge trái: `-N%` (đỏ) và/hoặc `Hết hàng` (navy).
- Icon heart góc phải (decorative trên home mẫu).
- Tên (`h3`); giá `Từ **…₫**`; nếu KM: giá sale đỏ + `<del>` giá gốc.
- Hàng dưới: chấm màu (`--swatch`) + link `Xem chi tiết →` (pseudo absolute phủ cả card).

### 4.6 Collection (`#bo-suu-tap`)

- Grid 56% / 44%; ảnh clip chéo; panel navy.
- Eyebrow `BỘ SƯU TẬP` letter-spacing rộng.
- H2 lime italic uppercase (live: **Resort Essentials**).
- Mô tả trắng; CTA lime `Khám phá bộ sưu tập →`.

### 4.7 Coupon

- Nền `#f7f4e2`, radius 9px; icon ticket · divider · `HE2026 · Giảm 15% cho đơn từ 300.000₫`.

### 4.8 Footer

- Nền navy, chữ `#f8fafb` / `#d2dbe1`.
- Brand: logo + tagline + Giới thiệu / Hotline / Zalo.
- Nav 4 cột: Danh mục · Chính sách · FAQ · Bảng size.
- Payments: 2 ô viền — **COD**, **QR**.

## 5. Trang Auth (Đăng nhập / Đăng ký)

Dùng chung header + footer storefront. Khối chính `.storefront-auth`:

- Desktop: 2 cột — visual cắt chéo (ảnh + caption `Bơi theo cách của bạn.` + gạch lime) | form panel.
- Login: tiêu đề italic `ĐĂNG NHẬP`, fields Tài khoản / Mật khẩu, hiện mật khẩu, `Quên mật khẩu?` (nút no-op theo BR), CTA navy, divider `hoặc`, Google secondary, link Đăng ký.
- Register bước email: `TẠO TÀI KHOẢN` + stepper 3 bước (Email · Xác minh · Mật khẩu) + form gửi mã.

CSS riêng: `/static/identity/storefront-auth.css`.

## 6. Inventory UI components

### Layout / chrome
- `StoreHeader` (contact + logo + nav + search + actions)
- `StoreFooter`
- `StoreIcon` (SVG sprite/partial: search, heart, user, bag, arrow, truck, card, chat, ticket, box, qr, …)
- `StoreButton` (lime primary)
- `StoreWrap` (container)

### Home
- `HomeHero`
- `HomeBenefits`
- `HomeCategoryTile` / `HomeCategoryGrid`
- `HomeProductSection` (heading + link + grid)
- `ProductCard` (large/small; badges; colors; price; CTA)
- `HomeCollectionBanner`
- `HomeCoupon`

### Auth
- `AuthSplitLayout`
- `IdentityIntro`
- `IdentitySteps`
- `IdentityForm` / `IdentityField` / `PasswordToggle`
- `IdentityButton` (primary / secondary Google)

### Tái sử dụng cao
- Header, Footer, Icon, Button, ProductCard, container/wrap, format tiền VND.

## 7. Responsive

| Breakpoint | Hành vi chính |
|---|---|
| ≥1024px | Header 1 hàng 4 cột; categories/products 4 cột; collection 2 cột; footer 3 vùng |
| ≤1023px | Nav xuống hàng 2, cuộn ngang; categories & product grids → **2 cột**; collection xếp dọc, bỏ clip-path; footer payments full width |
| ≤639px | Logo nhỏ hơn; search full width hàng 2; nav hàng 3; hero cao tối thiểu 390px, `object-position: 82%`; benefits icon xếp cột; heading section thu nhỏ; footer 1 cột, nav 2×2 |

Quan sát mobile ~390px trên live: benefits 3 cột vẫn hiện; categories 2×2; không tràn ngang nhờ gutter/clamp.

## 8. Hình ảnh & icon

| Nhóm | Đường dẫn mẫu | Ghi chú |
|---|---|---|
| Hero | `/static/images/home/hero.jpg` | Lifestyle hồ bơi, khoảng trống trái cho chữ |
| Category | `/static/images/home/cat-*.jpg` (hoặc tương đương live) | Portrait |
| Collection | `/static/images/home/collection-resort.jpg` | Banner |
| Product | `/static/images/products/...` | Flat-lay / product shot |
| Auth side | `/static/images/auth/side.jpg` | Cột visual login/register |
| Icon | Inline SVG stroke 1.7, size ~1.35em | Không dùng thư viện icon ngoài |

**Ràng buộc tái tạo:** chỉ dùng ảnh đã có trên mẫu / được phép trong repo (`app/static/images/...`). Không thay bằng stock tùy ý.

## 9. Tương tác & hiệu ứng

- Nav underline xuất hiện `:hover` / `[aria-current="page"]`.
- Icon action hover nền cream.
- Button lime hover sáng hơn.
- Account: native `<details>` panel (không framework).
- Password toggle JS thuần (đổi `type` + `aria-pressed`).
- Card: link “Xem chi tiết” phủ toàn card qua `::after`.
- **Không** thấy carousel hero, mega menu, toast phức tạp, animation nặng trên home (đúng Out of Scope BR: mega menu, banner tùy chỉnh động, … — banner/collection tĩnh trên mẫu là cố định UI).

## 10. Lệch nhẹ so với bản plan nội bộ cũ / UC-09

Ghi nhận để developer quyết định khi tái tạo pixel-faithful:

1. Khối sản phẩm thứ 2 trên live là **“Khám phá thêm”**, trong plan/UC-09 thường gọi **“Hàng mới” / “Mới cập bến”**. `[GD]`
2. Ô danh mục live: Đồ bơi nữ/nam/trẻ em/Phụ kiện — khác nhãn mẫu cũ (Bikini / một mảnh / …). `[GD]`
3. Hero, Resort Essentials, dải HE2026 là nội dung tĩnh trên UI mẫu; UC-09 Notes xếp “banner tùy chỉnh” Out of Scope — UI mẫu vẫn hiển thị cố định. `[GD]`
4. Chấm màu trên thẻ chưa nằm trong quy chuẩn thẻ UC-09 (“không tự thêm định dạng thẻ mới”) nhưng **có trên mẫu**. `[GD]`

## 11. Kết luận giai đoạn 1

- Đã nắm đủ layout, components, tokens, responsive, media và tương tác của storefront mẫu.
- Stack UI mẫu hiện tại: **FastAPI + Jinja templates + CSS tĩnh** (không phải SPA).
- Sẵn sàng chuyển sang kế hoạch cấu trúc & triển khai (xem `docs/frontend-structure.md`, `docs/implementation-plan.md`).
- Chờ developer xác nhận (đặc biệt các mục `[GD]` và hướng stack Frontend) trước khi viết source code mới.
