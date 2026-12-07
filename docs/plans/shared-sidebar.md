# Plan: đưa sidebar Admin, Nhân viên, Khách hàng vào `app/shared`; nạp CSS/JS bằng file tĩnh

Ngày lập: 07/12/2026, cập nhật lần 5 cùng ngày. Trạng thái: **chờ dev duyệt. Codex chỉ thực thi sau khi dev duyệt.**

## Mục tiêu (dev yêu cầu 07/12/2026)

1. Mỗi sidebar có id là `side-bar`.
2. Template sidebar dùng chung nằm trong `app/shared`, tách thư mục theo vai trò: `_admin`, `_employee`, `_customer`.
3. CSS sidebar nằm ở `app/shared/static/css`, cũng tách theo vai trò. Không module nào chép lại hay ghi đè rule của sidebar.
4. Sửa lỗi hiện tại: sidebar nhân viên ở Tổng quan và Thống kê trông khác các trang còn lại.
5. Không nhúng CSS hay JS vào template bằng Jinja (`<style>{% include %}</style>`, `<script>{% include %}</script>`), và bỏ khối `<style>` viết tay ở `promotions.html`. CSS nạp bằng `<link rel="stylesheet">`, JS nạp bằng `<script src>`, tới file tĩnh (dev duyệt GD-7, GD-8).
6. **Không đánh phiên bản `?v=`** cho link CSS/JS. Dev quyết ngày 07/12/2026: CSS và JS dung lượng nhỏ nên không cần cơ chế này. Bỏ phần `asset_url` đã đề xuất ở GD-9.

## Cấu trúc đích

```
app/shared/
├── static/                       (mới, mount /static/shared, tên route shared_static)
│   └── css/
│       ├── _admin/sidebar.css
│       ├── _employee/sidebar.css
│       └── _customer/sidebar.css
└── web/templates/                (gốc loader hiện có, xem [GD-1])
    ├── _admin/sidebar.html       (mới, tách từ identity/_layouts/admin.html)
    ├── _employee/sidebar.html    (chuyển từ reporting/_sidebar.html)
    ├── _customer/sidebar.html    (chuyển từ _storefront/account_sidebar.html)
    ├── _storefront/              (giữ nguyên: header, footer, icons, pagination… xem [GD-2])
    └── base.html, storefront.html, storefront_not_found.html
```

Link tĩnh viết theo cách repo đang dùng, không có `?v=`:

```jinja
<link rel="stylesheet" href="{{ request.url_for('shared_static', path='/css/_employee/sidebar.css').path }}">
<script src="{{ request.url_for('static_js', path='/reporting-dashboard.js').path }}"></script>
```

## Hiện trạng (đã kiểm trên main `2bc3f76`)

| Vai trò | Template hiện tại | Nơi dùng | CSS hiện tại |
|---|---|---|---|
| Admin | Viết thẳng trong `identity/_layouts/admin.html` dòng 10–23: `<aside class="portal-sidebar">`, gồm brand `SOBIE SWIMWEAR`, `<details class="portal-menu">` với Tài khoản, Vai trò (chưa triển khai), Đổi mật khẩu, và ô `admin-identity` | Mọi trang Admin, qua `admin.html` | `app/static/css/catalog-staff.css` dòng 56–69, cùng các dòng sidebar trong media 1023px/767px. `identity/css/admin.css` dòng 5, 6, 9, cùng `.admin-identity` trong media 767px |
| Nhân viên | `reporting/_sidebar.html`, `<aside class="sidebar" id="portal-sidebar">` | `identity/_layouts/portal.html` dòng 13 (31 trang nhân viên). Hai trang báo cáo include lại trong `_dashboard_page.html` và `_statistics_page.html` để thay bằng `hx-swap-oob` | `reporting/_sidebar.css`, nhúng inline ở `portal.html` dòng 8. File này gộp cả rule bố cục `.skip-link`, `.workspace`, `.main`, `.content`. `reporting/dashboard.css` dòng 36–54 và 204–227 chép lại rule sidebar nhưng thiếu `.portal-sub`, đồng thời khai báo lại `--paper`, `--lime`, `--display-font`. Đây là nguyên nhân sidebar ở Tổng quan và Thống kê trông khác |
| Khách hàng | `_storefront/account_sidebar.html`, `<aside class="profile-sidebar">` (DECISION D1) | `identity/account/profile.html`, `ordering/orders.html`, `ordering/order_detail.html`, `shopping/wishlist.html` | `identity/css/profile.css`: `.profile-sidebar`, `.profile-account*`, `.profile-avatar`, `.profile-menu*`, `.profile-logout*`, `.profile-support*` (khoảng dòng 38–50 và 95–240), cùng phần sidebar trong media 640–1023px và 1023px |

Nhúng bằng Jinja và style viết tay:

| Chỗ | Nội dung | Có cú pháp Jinja bên trong? |
|---|---|---|
| `identity/_layouts/portal.html:8` | `<style>{% include "reporting/reporting/_sidebar.css" %}</style>`, 50 dòng | Không |
| `inventory/page.html:7` | `<style>{% include "inventory/styles.css" %}</style>`, 145 dòng | Không |
| `reporting/_layout.html:4` | `<style>` include `dashboard.css` (244 dòng) và `statistics.css` (294 dòng) | Không |
| `reporting/_layout.html:7–8` | `<script>` include `dashboard.js` (182 dòng) và `status-chart.js` (116 dòng), nằm trong block `portal_scripts` ở cuối `<body>` | Không |
| `inventory/content.html:115` | `<script>{% include 'inventory/interactions.js' %}</script>`, 43 dòng, một IIFE gắn sự kiện lên `#inventory-content`. Nằm **trong fragment HTMX**, nên chạy lại mỗi lần fragment được thay | Không |
| `promotion/promotions.html:7–9` | `<style>` viết tay, 1 rule: `label[hidden],[hidden]{display:none!important}` | — |

Ghi chú khác:
- Không test, sơ đồ sequence hay spec nào tham chiếu tên file, class hay id của ba sidebar, hay URL tĩnh.
- `catalog-staff.css` còn 4 rule không dùng đến: `.nav-group-label`, `.sidebar-home`, `.portal-caption`, `.staff-identity`. Chúng sót lại từ layout catalog cũ đã xóa ở PR #45.
- CSS/JS trang của các module vẫn để ở `app/static/css` và `app/static/js`, xem [GD-3].

## Thay đổi

### A. Hạ tầng dùng chung
| # | File | Việc làm |
|---|---|---|
| A1 | `app/main.py` | Thêm `app.mount("/static/shared", StaticFiles(directory=app_dir / "shared" / "static"), name="shared_static")` cạnh các mount hiện có (dòng 111–114). Đường dẫn tính từ `app_dir = Path(__file__).parent`, không viết cứng. |
| A2 | `app/shared/static/css/_admin/`, `_employee/`, `_customer/` | Tạo thư mục. |

### B. Nhân viên
| # | File | Việc làm |
|---|---|---|
| B1 | `app/shared/web/templates/_employee/sidebar.html` (mới) | Chuyển nguyên `reporting/_sidebar.html` sang, đổi thẻ thành `<aside class="sidebar" id="side-bar" …>`. Giữ `hx-swap-oob` theo `oob_sidebar`, hai macro `report_link`/`portal_link`, `active_nav` và `report_navigation`. |
| B2 | `reporting/_sidebar.html`, `reporting/_sidebar.css` | Xóa. |
| B3 | `identity/_layouts/portal.html` | Dòng 13 include `_employee/sidebar.html`. Dòng 8 thay `<style>{% include %}</style>` bằng `<link rel="stylesheet" href="{{ request.url_for('shared_static', path='/css/_employee/sidebar.css').path }}">`. |
| B4 | `reporting/_dashboard_page.html`, `reporting/_statistics_page.html` | Đổi include sang `_employee/sidebar.html`. Trong `_statistics_page.html`, chỉ giữ các `{% set … %}` mà trang còn dùng. |
| B5 | `app/shared/static/css/_employee/sidebar.css` (mới) | Chuyển rule sidebar từ `_sidebar.css` sang. Mọi selector đặt dưới `#side-bar` (`#side-bar .brand`, `#side-bar .portal-item`, `#side-bar .portal-sub`…). Khai báo biến ngay trên `#side-bar`: `--paper: #ffffff`, `--lime: #d6f34b`, `--display-font: "Bahnschrift Condensed", "Arial Narrow", "Segoe UI", system-ui, sans-serif`, cùng `--navy*` và `--nav-*`. Đây là giá trị đang hiện ở Tổng quan, theo mẫu dev chọn. Giữ phần sidebar trong media 1150px và 635px. |
| B6 | `identity/css/portal.css` | Nhận phần bố cục chuyển từ `_sidebar.css`: `.skip-link`, `.workspace` (lưới 236px), `.main`, `.content` và media query tương ứng. |
| B7 | CSS trang báo cáo (chuyển chỗ ở F3) | Xóa rule chép lại trong `dashboard.css`: dòng 36–52, dòng 54 (`.main`), dòng 204 (`.workspace`), dòng 218–227. Giữ biến `:root` và `.content` riêng của trang báo cáo. |
| B8 | CSS Thống kê (chuyển chỗ ở F3) | Rule in ấn (`statistics.css` dòng 292): đổi `.sidebar` thành `#side-bar`. |

### C. Admin
| # | File | Việc làm |
|---|---|---|
| C1 | `app/shared/web/templates/_admin/sidebar.html` (mới) | Tách dòng 10–23 của `admin.html`, đổi thẻ thành `<aside class="portal-sidebar" id="side-bar">`. Import `icon` từ `_storefront/icons.html` như hiện tại. Giữ nguyên nội dung và logic `aria-current`. |
| C2 | `identity/_layouts/admin.html` | Thay dòng 10–23 bằng `{% include "_admin/sidebar.html" %}`. Thêm `<link>` tới `request.url_for('shared_static', path='/css/_admin/sidebar.css')`. |
| C3 | `app/shared/static/css/_admin/sidebar.css` (mới) | Chuyển sang, với selector đặt dưới `#side-bar`: rule `.portal-sidebar`, `.sidebar-brand`, `.portal-menu*` và `:focus-visible` từ `catalog-staff.css` dòng 56–69, cùng phần sidebar trong media 1023px/767px. Lấy thêm từ `admin.css` dòng 5, 6, 9 và `.admin-identity`. Khai báo lại `--brand-lime` và `--brand-ink` ngay trên `#side-bar`, giữ giá trị trang Admin đang hiện. |
| C4 | `app/static/css/catalog-staff.css`, `identity/css/admin.css` | Xóa các rule đã chuyển ở C3 và 4 rule không dùng đến `.nav-group-label`, `.sidebar-home`, `.portal-caption`, `.staff-identity`. Bố cục admin (`.portal-shell`, `.portal-main`, `.portal-topbar`, `.portal-workspace`) giữ nguyên chỗ cũ, xem [GD-4]. |

### D. Khách hàng
| # | File | Việc làm |
|---|---|---|
| D1 | `app/shared/web/templates/_customer/sidebar.html` (mới) | Chuyển nguyên `_storefront/account_sidebar.html` sang, đổi thẻ thành `<aside class="profile-sidebar" id="side-bar" aria-label="Tài khoản">`. |
| D2 | `_storefront/account_sidebar.html` | Xóa. |
| D3 | `identity/account/profile.html`, `ordering/orders.html`, `ordering/order_detail.html`, `shopping/wishlist.html` | Đổi include sang `_customer/sidebar.html`. Thêm `<link>` tới `request.url_for('shared_static', path='/css/_customer/sidebar.css')`, đặt sau `profile.css`. |
| D4 | `app/shared/static/css/_customer/sidebar.css` (mới) | Chuyển các rule sidebar khách từ `profile.css` (liệt kê ở bảng Hiện trạng) sang, selector đặt dưới `#side-bar`, giữ phần media query của sidebar. Nếu `storefront.css` không có `--store-cream` và `--profile-selected` thì khai báo hai biến này ngay trên `#side-bar`. |
| D5 | `identity/css/profile.css` | Xóa các rule đã chuyển. Giữ rule nội dung trang hồ sơ và rule bố cục hai cột. |

### F. Bỏ nhúng CSS/JS bằng Jinja và style viết tay

| # | Chỗ hiện tại | Chuyển thành |
|---|---|---|
| F1 | `portal.html:8` (`_sidebar.css`) | Đã làm ở B3. |
| F2 | `inventory/page.html:7` (`inventory/styles.css`) | Chuyển file sang `app/static/css/inventory-staff.css`, theo quy ước CSS trang module như `catalog-staff.css`. Trong `page.html` thay bằng `<link rel="stylesheet" href="{{ request.url_for('static_css', path='/inventory-staff.css').path }}">`. Fragment `content.html` không cần nạp CSS vì trang đầy đủ đã nạp. |
| F3 | `reporting/_layout.html:4` (`dashboard.css`, `statistics.css`) | Chuyển sang `app/static/css/reporting-dashboard.css` và `reporting-statistics.css`, đã áp dụng sửa đổi B7 và B8. Thay bằng hai `<link>` qua `static_css`. Chuyển tab Tổng quan ↔ Thống kê bằng HTMX không thay `<head>`, nên CSS vẫn còn. |
| F4 | `reporting/_layout.html:7–8` (`dashboard.js`, `status-chart.js`) | Chuyển sang `app/static/js/reporting-dashboard.js` và `reporting-status-chart.js`. Thay bằng `<script src="{{ request.url_for('static_js', path='/reporting-dashboard.js').path }}"></script>`, file còn lại làm tương tự. Giữ **đúng vị trí và thứ tự** trong block `portal_scripts`. Không thêm `defer` hay `async`, để thời điểm chạy giống script inline hiện tại: cuối `<body>`, khi DOM đã có. |
| F5 | `inventory/content.html:115` (`interactions.js`) | Chuyển sang `app/static/js/inventory-staff.js`. Thay bằng `<script src="{{ request.url_for('static_js', path='/inventory-staff.js').path }}"></script>` **ở đúng vị trí cũ trong fragment**. HTMX tạo lại thẻ `<script>` khi swap, nên script vẫn chạy cho fragment mới. Hành vi giữ như hiện tại, xem mục Kiểm chứng 5. |
| F6 | `promotion/promotions.html:7–9` (`<style>` viết tay) | Tách thành file riêng `app/static/css/promotion-admin.css`, chứa đúng rule `label[hidden],[hidden]{display:none!important}`. Nạp bằng `<link>` qua `static_css`, đặt **sau** `promotion.css` để giữ nguyên thứ tự áp dụng. Xóa khối `<style>`. Xem [GD-10]. |
| F8 | 10 chỗ `?v=YYYYMMDD` sửa tay (dev duyệt GD-13: xóa hết) | Xóa đuôi `?v=…` và giữ nguyên phần còn lại của link, ở: `identity/account/profile.html:8`, `identity/auth/portal_login.html:11`, `ordering/checkout.html:8`, `ordering/orders.html:11–12`, `ordering/order_detail.html:10–11`, `ordering/order_placed.html:9`, `shopping/wishlist.html:9`, `shared/web/templates/storefront.html:8`. |
| F7 | File nguồn cũ trong `templates/` | Xóa `inventory/styles.css`, `inventory/interactions.js`, `reporting/dashboard.css`, `reporting/statistics.css`, `reporting/dashboard.js`, `reporting/status-chart.js`. Từ nay thư mục `templates/` chỉ chứa `.html`. |

### E. Tài liệu
| # | File | Việc làm |
|---|---|---|
| E1 | `docs/DECISION.md` | Sửa D1: sidebar khách hàng chuyển sang `_customer/sidebar.html`. Thêm dòng D mới: "Sidebar theo vai trò đặt ở `app/shared/web/templates/_{admin,employee,customer}/sidebar.html`, id `side-bar`. CSS đặt ở `app/shared/static/css/_{vai trò}/sidebar.css`, mount `/static/shared`. Module không được chép lại hay ghi đè rule sidebar." |
| E2 | `docs/DECISION.md` | Thêm dòng D mới: "CSS và JS nạp bằng `<link>` hoặc `<script src>` tới file tĩnh qua `request.url_for(<mount>, path=…)`. Không nhúng CSS/JS bằng Jinja include, không viết `<style>` trong template, không đặt `.css`/`.js` trong thư mục `templates/`. Không đánh phiên bản `?v=` (dev quyết 07/12/2026)." |
| E3 | `app/modules/reporting/DESIGN.md` | Sửa đường dẫn sidebar nhân viên và đường dẫn CSS/JS của trang báo cáo. |

Không đổi route, service hay dữ liệu, nên **không cập nhật sơ đồ sequence**. Specs không nhắc tới sidebar hay cách nạp CSS/JS.

## Test

- `tests/` không có test nào tham chiếu sidebar hay URL tĩnh. Theo quy tắc sửa test AC cùng code, Codex vẫn chạy lại **toàn bộ** suite trên `uc01test` bằng `.artifact/setup-uc01test.py --run-tests`. Kết quả không được có test mới fail so với mốc ngày 07/12/2026: 381 passed, 29 skipped, và 5 test UC-13 fail trong sandbox chỉ vì không tải được HTMX từ CDN.
- Không thêm test vào `tests/` vì không có AC tương ứng. Phần kiểm giao diện viết ở `.artifact/verify-shared-sidebar.py`.

## Kiểm chứng (Claude làm sau khi Codex xong)

Trước khi sửa, Codex chụp màn hình các trang dưới đây để Claude so sánh trước và sau.

1. **Nhân viên:** đăng nhập tài khoản seed, mở 31 trang nhân viên. Mỗi trang có đúng một `#side-bar`, không còn `#portal-sidebar`. Logo, tiêu đề nhóm và các mục giống hệt trang Tổng quan về tọa độ, font, màu, chỉ khác mục `aria-current`. Bấm Thống kê rồi quay lại Tổng quan: sidebar được thay qua oob, không bị nhân đôi, biểu đồ trạng thái đơn và biểu đồ năm vẫn vẽ.
2. **Admin:** đăng nhập admin seed, mở Tài khoản, Đổi mật khẩu, Tổng quan Admin. Mỗi trang có một `#side-bar`, giao diện giống ảnh trước khi sửa.
3. **Khách hàng:** đăng nhập khách seed, mở Hồ sơ, Đơn hàng, Chi tiết đơn, Yêu thích. Mỗi trang có một `#side-bar`, giao diện giống ảnh trước khi sửa.
4. Ở màn rộng 635px, 767px và 1023px, sidebar của ba vai trò co giãn như trước. Lệnh in ở trang Thống kê ẩn sidebar.
5. **Kho hàng:** Nhà cung cấp, Phiếu nhập, Tồn kho giống ảnh trước khi sửa. Sau khi chuyển trang trong kho bằng HTMX, hộp xác nhận vẫn mở, nút Quay lại và Xác nhận chạy đúng, form **chỉ gửi một lần** (không bị gắn sự kiện trùng).
6. **Khuyến mãi:** phần tử `[hidden]` vẫn ẩn như trước.
7. Trong tab Network, mọi CSS/JS tĩnh mới trả HTTP 200.
8. `grep` trong `app/`: không còn `{% include` trỏ tới `.css`/`.js`, không còn `<style` trong template, không còn file `.css`/`.js` trong thư mục `templates/`, không còn `reporting/_sidebar`, `account_sidebar` hay id `portal-sidebar`, không còn `?v=` trong link CSS/JS.

## Đã duyệt (07/12/2026)

- **GD-7:** đổi luôn JS nhúng bằng Jinja sang `<script src>` (F4, F5).
- **GD-8:** tách khối `<style>` của `promotions.html` thành file CSS riêng (F6).
- **GD-9:** **bỏ**. Dev quyết không đánh phiên bản `?v=` vì CSS và JS dung lượng nhỏ. Plan không thêm `asset_url`.
- **GD-13:** xóa hết 10 chỗ `?v=` sửa tay đang có (F8).
- **GD-14:** **không** thêm `Cache-Control` cho file tĩnh, giữ nguyên hành vi `StaticFiles` (chỉ có `ETag` và `Last-Modified`, đã kiểm ngày 07/12/2026). Dev quyết: thay đổi CSS/JS đến người dùng qua quy trình deploy, và chỉ dev mới thao tác trực tiếp với bản chưa deploy.

## Câu hỏi mở

- **[GD-1] Vị trí thư mục template.** Dev viết `app/shared/_admin`, nhưng loader Jinja chỉ đọc `app/shared/web/templates`, nơi đã có `base.html` và `_storefront/`.
  - **Đề xuất:** dùng `app/shared/web/templates/_admin|_employee|_customer/`, không phải sửa loader.
  - Phương án khác: dùng đúng `app/shared/_admin/` và thêm `app/shared` vào `FileSystemLoader`. Cách này khiến loader đọc cả thư mục chứa file `.py`.
- **[GD-2] `_storefront/`** giữ nguyên, vì header, footer, icons và pagination dùng cho cả khách vãng lai lẫn khách đã đăng nhập. Chỉ sidebar tài khoản chuyển sang `_customer/`.
- **[GD-3] `app/static/css` và `app/static/js`.** CSS/JS trang module vẫn ở đây, kể cả các file mới ở F2–F6. Chỉ CSS sidebar đưa vào `app/shared/static/css`. Muốn gom cả `app/static` thì lập plan riêng.
- **[GD-4] Bố cục trang Admin** (`.portal-shell`, `.portal-main`, `.portal-topbar`, `.portal-workspace`) vẫn nằm trong `catalog-staff.css`. Có thể chuyển sang `identity/css/admin.css` ở plan sau.
- **[GD-5] Danh mục và Bộ sưu tập** vẫn thụt vào như mục con của Sản phẩm (`.portal-sub`) trên mọi trang. Muốn ngang hàng thì bỏ `.portal-sub`.
- **[GD-6]** Cả ba sidebar cùng id `side-bar`. Mỗi trang chỉ render một sidebar nên không xung đột.
- **[GD-10] Tên file CSS tách từ `promotions.html`.** Đề xuất đặt là `promotion-admin.css`. Phương án khác là gộp rule `[hidden]` vào cuối `promotion.css` và không thêm file.
- **[GD-11] Script viết tay trong template.** Khoảng 9 template có khối `<script>` viết thẳng, không include bằng Jinja (ví dụ `staff/edit.html`, `checkout.html`, `order_detail.html`). Plan không đụng tới các khối này.

## Thực thi

**Chỉ bắt đầu sau khi dev duyệt plan này.** Codex chụp màn hình trước khi sửa (theo mục Kiểm chứng), làm theo thứ tự A → B → C → D → F → E, chạy test ở mục Test và ghi kết quả vào mục "Kết quả" của file này. Codex không commit và không dùng skill superpowers hay gitnexus. Sau đó Claude kiểm chứng theo mục Kiểm chứng rồi báo dev quyết định commit.

## Kết quả

### File theo từng bước

- **A**
  - Sửa `app/main.py` để mount `/static/shared` với tên `shared_static`.
  - Tạo ba thư mục CSS vai trò dưới `app/shared/static/css/`.
- **B**
  - Tạo `app/shared/web/templates/_employee/sidebar.html` và `app/shared/static/css/_employee/sidebar.css`.
  - Sửa `app/modules/identity/templates/_layouts/portal.html` và `app/modules/identity/css/portal.css`.
  - Sửa `_dashboard_page.html`, `_statistics_page.html`, `dashboard.css` và `statistics.css` trong `app/modules/reporting/templates/reporting/`. Hai file CSS được chuyển ở bước F.
  - Xóa `_sidebar.html` và `_sidebar.css` trong `app/modules/reporting/templates/reporting/`.
- **C**
  - Tạo `app/shared/web/templates/_admin/sidebar.html` và `app/shared/static/css/_admin/sidebar.css`.
  - Sửa `app/modules/identity/templates/_layouts/admin.html`, `app/modules/identity/css/admin.css` và `app/static/css/catalog-staff.css`.
- **D**
  - Tạo `app/shared/web/templates/_customer/sidebar.html` và `app/shared/static/css/_customer/sidebar.css`.
  - Sửa `app/modules/identity/templates/account/profile.html`, `app/modules/ordering/templates/orders.html`, `app/modules/ordering/templates/order_detail.html`, `app/modules/shopping/templates/wishlist.html` và `app/modules/identity/css/profile.css`.
  - Xóa `app/shared/web/templates/_storefront/account_sidebar.html`.
- **F**
  - Tạo `app/static/css/inventory-staff.css`, `app/static/css/reporting-dashboard.css`, `app/static/css/reporting-statistics.css`, `app/static/css/promotion-admin.css`, `app/static/js/inventory-staff.js`, `app/static/js/reporting-dashboard.js` và `app/static/js/reporting-status-chart.js`.
  - Sửa `page.html` và `content.html` trong `app/modules/inventory/templates/inventory/`, `app/modules/reporting/templates/reporting/_layout.html` và `app/modules/promotion/templates/promotions.html`.
  - Xóa `styles.css` và `interactions.js` trong `app/modules/inventory/templates/inventory/`, cùng `dashboard.css`, `statistics.css`, `dashboard.js` và `status-chart.js` trong `app/modules/reporting/templates/reporting/`.
  - F8 sửa bốn template khách ở D, `app/modules/identity/templates/auth/portal_login.html`, `app/modules/ordering/templates/checkout.html`, `app/modules/ordering/templates/order_placed.html` và `app/shared/web/templates/storefront.html`. Đã xóa đúng 10 hậu tố `?v=`.
- **E**
  - Sửa `docs/DECISION.md` ở D1 và bổ sung D17, D18. Sửa `app/modules/reporting/DESIGN.md` để ghi đường dẫn template và file tĩnh mới.
  - Thêm mục này vào `docs/plans/shared-sidebar.md`.
- **Kiểm tra nhanh** tạo `.artifact/verify-shared-sidebar.py`.

### Kiểm tra nhanh

| Bước | Kết quả |
|---|---|
| 1. Import | `poetry run python -c "import app.main"` thoát với mã 0. |
| 2. File tĩnh | Cả 10 URL trả HTTP 200 qua `TestClient(app)` chạy ngoài lifespan. |
| 3. Jinja | Cả 14 template yêu cầu biên dịch thành công qua `templates.env.get_template(...)`. |
| 4. Rà soát mã nguồn | Có 0 kết quả khớp trong `app/` cho Jinja include CSS/JS, thẻ `<style>`, file CSS/JS trong `templates/`, đường dẫn sidebar cũ, id `portal-sidebar` và hậu tố `?v=` trên link CSS/JS. |

Chạy lại bằng `poetry run python .artifact/verify-shared-sidebar.py`.

### Đối chiếu với plan

- B6 giữ `--navy: #0b202b` ở `:root` của `portal.css` vì `.skip-link` nằm ngoài `#side-bar`. Media 1150px từ CSS cũ chỉ chứa rule bố cục nên được chuyển toàn bộ vào `portal.css`.
- C3 chuyển thêm các rule logo `.brand` và `.admin-role-placeholder small` vào CSS Admin. Các rule logo cũ trong `catalog-staff.css` còn tác động lên logo Nhân viên ở trang Catalog và Đơn hàng. `admin.html` giữ import `icon` vì template con `admin/accounts.html` dùng macro này cho nút tạo tài khoản, tìm kiếm và sửa.
- `reporting/DESIGN.md` chưa có đường dẫn cũ để thay thế. Đã bổ sung liên kết mới vào phần giới thiệu.
- `specs/business-requirements/BR-GIAIDOAN1.md:83` còn quy định cache một năm và tên file có phiên bản cho `/static`. Thực thi theo quyết định dev ngày 07/12/2026 ở GD-9, GD-13 và GD-14. Các yêu cầu điều hướng sidebar trong UC-07 và UC-17 phù hợp với plan.
- Theo yêu cầu thực thi, đã bỏ bước chụp màn hình trước khi sửa và chạy toàn suite trong plan. Phạm vi xác minh là bốn kiểm tra nhanh trên. So sánh giao diện và thao tác HTMX trên trình duyệt chưa được xác minh. CSS toàn trang của portal và báo cáo vẫn có `line-height` kế thừa khác nhau.

**Tóm tắt.** Ba sidebar đã dùng chung `id="side-bar"` và nạp CSS theo vai trò. File CSS/JS được phục vụ qua các mount tĩnh và bốn kiểm tra nhanh đều đạt.

### Kiểm chứng của Claude (07/12/2026)

Theo yêu cầu dev, chỉ kiểm sidebar giống nhau và hoạt động, không chạy lại toàn bộ test.

- **Nhân viên:** so computed style (tọa độ, màu, nền, cỡ chữ, độ đậm, font) của logo, các mục, tiêu đề nhóm và chân sidebar trên 21 trang (14 trang danh sách cùng trang chi tiết và trang tạo mới). Ban đầu ô "Nhân viên" ở chân sidebar lệch 1px giữa trang báo cáo và các trang khác do sidebar kế thừa `line-height` của trang. Claude sửa bằng cách khai báo `font-size: 14px; line-height: 1.5` trên `#side-bar` trong `_employee/sidebar.css`. Sau khi sửa, cả 21 trang **giống hệt** trang Tổng quan, chỉ khác mục đang chọn. Mỗi trang có đúng một `#side-bar`, không còn `#portal-sidebar`. Mục đang chọn chỉ có một kiểu: chữ trắng, nền `#173643`, vạch lime.
- **Hoạt động:** 14 link sidebar đều mở đúng trang và tô sáng đúng mục. Bấm thật Tổng quan → Thống kê → Tổng quan qua HTMX: sidebar thay bằng oob, chỉ có một `#side-bar`, mục đang chọn đổi đúng, nội dung (4 thẻ chỉ số, biểu đồ vòng, bảng thống kê) hiển thị. Ở khung 634px, sidebar thành thanh ngang đúng theo media query 635px.
- **Admin:** Tổng quan Admin và Đổi mật khẩu đều có một `#side-bar`, rộng 248px, sticky, mục đang chọn tô nền.
- **Khách hàng:** Hồ sơ, Đơn hàng và Yêu thích đều có một `#side-bar`, mọi phần tử bên trong giống nhau, chỉ khác mục đang chọn. Ở trang Đơn hàng, sidebar thấp hơn 38px vì trang này có thêm dòng mô tả "Quản lý và theo dõi…" phía trên. Dòng này có sẵn từ trước, không do thay đổi lần này. Trang Đổi mật khẩu của khách không có sidebar, giống như trước khi sửa.
