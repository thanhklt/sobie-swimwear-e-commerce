# Tài liệu báo cáo đồ án — Chức năng ↔ Hàm logic

Dùng khi bảo vệ / trình bày với giảng viên: cô hỏi chức năng → chỉ đúng **hàm nghiệp vụ (service)** và file chứa hàm đó.

## Cách trả lời chuẩn (3 tầng)

Kiến trúc dự án: **Route → Service → Repository → Database**.

| Tầng | Vai trò | Ví dụ khi cô hỏi “thống kê” |
|------|---------|------------------------------|
| **Route** | Nhận HTTP, validate tham số, trả HTML | `statistics` trong `app/modules/reporting/router.py` |
| **Service** | **Hàm logic chính** (nên chỉ hàm này trước) | `get_quarterly_statistics` trong `app/modules/reporting/service.py` |
| **Repository** | Truy vấn DB (nếu cần đào sâu) | `get_sales_stats` / `get_variant_revenues` trong `app/modules/ordering/repository.py` |

Câu trả lời mẫu:

> “Chức năng thống kê nằm ở module `reporting`. Route gọi hàm `get_quarterly_statistics` trong `reporting/service.py`. Hàm này lấy doanh thu qua `get_sales_stats` và `get_variant_revenues` của module `ordering`.”

---

## A. Bảng trả lời nhanh (cô hỏi → hàm)

| Cô hỏi / chức năng | Hàm logic chính | File |
|--------------------|-----------------|------|
| **Thống kê** (tổng thu/chi theo năm, top SP quý) | `get_quarterly_statistics` | `app/modules/reporting/service.py` |
| **Dashboard / Tổng quan** | `get_dashboard` | `app/modules/reporting/service.py` |
| **Tính doanh thu / tổng tiền bán** | `get_sales_stats` | `app/modules/ordering/service.py` (+ `repository.py`) |
| **Doanh thu theo sản phẩm/quý** | `get_variant_revenues` | `app/modules/ordering/service.py` (+ `repository.py`) |
| **Tổng tiền nhập hàng (báo cáo)** | `get_purchase_totals` | `app/modules/inventory/service.py` |
| **Xuất Excel thống kê** | `build_statistics_xlsx` | `app/modules/reporting/excel_export.py` |
| **Đặt hàng COD** | `place_cod_order` | `app/modules/ordering/service.py` |
| **Đặt hàng QR** | `place_qr_order` | `app/modules/ordering/service.py` |
| **Tính / áp khuyến mãi đơn** | `quote_order_discount` / `confirm_order_discount` | `app/modules/promotion/service.py` |
| **Xác nhận đơn (NV)** | `confirm_order` | `app/modules/ordering/staff_portal_service.py` |
| **Hủy đơn** | `cancel_order` | `app/modules/ordering/cancellation_service.py` |
| **Bàn giao vận chuyển** | `handoff_order` | `app/modules/shipping/service.py` → ordering |
| **Cập nhật trạng thái giao (giả lập)** | `update_simulator_status` | `app/modules/shipping/service.py` |
| **Tự xuất hóa đơn** | `process_pending_invoice` | `app/modules/ordering/service.py` |
| **Xem / PDF hóa đơn (NV)** | `get_staff_invoice` + `build_invoice_pdf` | `staff_portal_service.py` / `invoice_pdf.py` |
| **Đăng nhập** | `login_with_password` | `app/modules/identity/service/auth.py` |
| **Đăng ký (email OTP)** | `start_email_registration` → `complete_email_registration` | `identity/service/registration.py` |
| **Giỏ hàng — thêm** | `add_cart_item` | `app/modules/shopping/service.py` |
| **Wishlist** | `like_product` / `unlike_product` | `app/modules/shopping/service.py` |
| **Quản lý sản phẩm (NV)** | `create_product` / `update_product` | `app/modules/catalog/service.py` |
| **Xác nhận phiếu nhập** | `confirm_receipt` | `app/modules/inventory/service.py` |
| **Xem tồn kho** | `list_stock` | `app/modules/inventory/service.py` |
| **Cộng lại tồn khi giao thất bại** | `restore_failed_delivery_stock` | `app/modules/inventory/service.py` |

---

## B. Chi tiết theo module / UC

### 1. Reporting — Dashboard & Thống kê (UC-37) ★ hay bị hỏi

| Chức năng UI | Route | Hàm logic | File |
|--------------|-------|-----------|------|
| Tổng quan (dashboard) | `dashboard` | `get_dashboard` | `reporting/service.py` |
| Thống kê theo năm | `statistics` | `get_quarterly_statistics` | `reporting/service.py` |
| Xuất Excel | `statistics_export` | `get_quarterly_statistics` + `build_statistics_xlsx` | `reporting/service.py`, `reporting/excel_export.py` |
| Top bán chạy trang chủ (cache) | job nền | `compute_top_sellers` / `get_top_sellers` | `reporting/service.py` |

**Luồng thống kê (nên thuộc lòng):**

```
statistics (router)
  └─ get_quarterly_statistics (reporting/service)
       ├─ get_sales_stats (ordering)     → tổng thu, giá vốn, LN năm
       └─ get_variant_revenues (ordering) → doanh thu theo SP / quý
```

**Luồng dashboard:**

```
dashboard (router)
  └─ get_dashboard (reporting/service)
       ├─ get_sales_stats (ordering)       → doanh thu, LN gộp, đơn theo TT
       ├─ get_purchase_totals (inventory)  → tổng tiền nhập
       └─ get_low_stock (catalog)          → tồn thấp
```

**Công thức tiền (để trả lời miệng):**
- Doanh thu (revenue): từ đơn **Giao thành công**, lấy `order_total_price - order_shipping_fee`.
- Lợi nhuận gộp dashboard: `revenue - cost_of_goods`.
- Trang thống kê: tổng thu = revenue; tổng chi `[GD]` tạm = giá vốn; LN ròng = thu − chi.

---

### 2. Identity — Tài khoản (UC-01 … UC-08)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-01 Đăng ký email | `start_email_registration`, `verify_registration_email`, `complete_email_registration` | `identity/service/registration.py` |
| Đăng ký Google | `begin_google_registration`, `complete_google_registration` | `identity/service/google.py` |
| UC-02 Đăng nhập | `login_with_password` | `identity/service/auth.py` |
| UC-03 Đăng xuất | `logout` | `identity/service/auth.py` |
| UC-04 Sửa hồ sơ KH | `update_profile` | `identity/service/account.py` |
| UC-05 Đổi mật khẩu | `change_password` | `identity/service/account.py` |
| UC-06 Admin tạo TK | `create_managed_account` | `identity/service/admin.py` |
| UC-07 Sửa TK | `edit_managed_account` | `identity/service/admin.py` |
| UC-08 Khóa / mở khóa | `set_account_lock` | `identity/service/admin.py` |
| NV xem DS KH / NV | `search_accounts` | `identity/service/admin.py` |

---

### 3. Catalog — Trang bán & quản lý SP (UC-09 … UC-17)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-09 Trang chủ | `get_home_page` | `catalog/service.py` |
| UC-10 / UC-11 Duyệt / tìm SP | (search/list trong `CatalogService`) | `catalog/service.py` |
| UC-12 Chi tiết SP | `get_product_detail` | `catalog/service.py` |
| UC-13 Trang info | `get_info_page` | `catalog/service.py` |
| UC-14 Quản lý SP | `list_staff_products`, `create_product`, `update_product`, `change_product_status`, `replace_gallery` | `catalog/service.py` |
| UC-15 / UC-16 Biến thể & giá size | `create_variants` | `catalog/service.py` |
| UC-17 Taxonomy | `get_taxonomy_page`, `create_taxonomy`, `rename_taxonomy`, `delete_taxonomy`, `add_taxonomy_products`, `set_collection_home_order` | `catalog/service.py` |

Route NV: `app/modules/catalog/staff_router.py` (prefix `/api/v1/catalog/staff`).

---

### 4. Shopping — Giỏ & yêu thích (UC-18, UC-38)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-18 Thêm / sửa / xóa giỏ | `add_cart_item`, `set_cart_item_quantity`, `remove_cart_item` | `shopping/service.py` |
| Xem giỏ | `get_cart_view` / `get_guest_cart_view` | `shopping/service.py` |
| Gộp giỏ khách | `merge_guest_cart` | `shopping/service.py` |
| UC-38 Wishlist | `like_product`, `unlike_product`, `get_wishlist_page` | `shopping/service.py` |

---

### 5. Ordering — Đặt hàng, đơn, hóa đơn (UC-19 … UC-27)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| Báo giá checkout | `build_checkout_quote` | `ordering/service.py` |
| UC-19 Đặt COD | `place_cod_order` | `ordering/service.py` |
| UC-20 Đặt QR | `place_qr_order` | `ordering/service.py` |
| UC-21 Theo dõi đơn (KH) | `list_customer_orders`, `get_customer_order` | `ordering/service.py` |
| UC-22 Hủy đơn | `cancel_order` | `ordering/cancellation_service.py` |
| UC-23 Xác nhận đơn (NV) | `confirm_order` | `ordering/staff_portal_service.py` |
| DS đơn NV | `list_staff_orders` | `ordering/staff_portal_service.py` |
| Chi tiết đơn NV | `get_staff_order` | `ordering/staff_portal_service.py` |
| UC-26 Tự xuất HĐ | `process_pending_invoice` | `ordering/service.py` |
| UC-27 Xem HĐ (NV) | `list_staff_invoices`, `get_staff_invoice` | `ordering/staff_portal_service.py` |
| PDF HĐ | `build_invoice_pdf` | `ordering/invoice_pdf.py` |
| **Doanh thu báo cáo** | `get_sales_stats`, `get_variant_revenues` | `ordering/service.py` → `repository.py` |

---

### 6. Promotion — Khuyến mãi (UC-28 … UC-31)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-28/29/30 Quản lý KM | `list_promotions`, `create_promotion`, `end_promotion`, `set_voucher_home_order` | `promotion/service.py` |
| Validate form KM | `validate_promotion` | `promotion/service.py` |
| UC-31 Tính giảm giá đơn | `quote_order_discount`, `confirm_order_discount` | `promotion/service.py` |
| Giảm giá SP (card/chi tiết) | `product_price` | `promotion/service.py` |

---

### 7. Inventory — Kho & nhập (UC-32 … UC-35, UC-39)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-32 Nhà cung cấp | `list_suppliers`, `save_supplier`, `deactivate_supplier`, `delete_supplier` | `inventory/service.py` |
| UC-33 Lập phiếu nhập | `save_receipt` | `inventory/service.py` |
| UC-34 Xác nhận phiếu | `confirm_receipt` | `inventory/service.py` |
| Hủy phiếu nháp | `cancel_receipt` | `inventory/service.py` |
| UC-35 Cộng tồn giao fail | `restore_failed_delivery_stock` | `inventory/service.py` |
| UC-39 Xem tồn | `list_stock` | `inventory/service.py` |
| Tổng tiền nhập (báo cáo) | `get_purchase_totals` | `inventory/service.py` |

---

### 8. Shipping (UC-36, UC-40)

| UC / chức năng | Hàm logic | File |
|----------------|-----------|------|
| UC-40 Bàn giao | `handoff_order` | `shipping/service.py` (gọi ordering) |
| DS đơn chờ bàn giao | `list_orders_ready_for_handoff` | `shipping/service.py` |
| UC-36 Giả lập vận chuyển | `list_simulator_orders`, `update_simulator_status` | `shipping/service.py` |
| Đổi TT đơn thật | `update_shipping_status` | `ordering/service.py` |

---

## C. Script trả lời miệng (copy ngắn)

### “Chỉ ra hàm thống kê”
> Module `reporting`, hàm **`get_quarterly_statistics`** trong `app/modules/reporting/service.py`.  
> Route: `statistics` trong `reporting/router.py`.  
> Số liệu tiền lấy từ **`get_sales_stats`** và **`get_variant_revenues`** ở module `ordering`.

### “Tổng tiền / doanh thu tính ở đâu?”
> Hàm **`get_sales_stats`** trong `ordering/service.py`, query thật ở `ordering/repository.py`.  
> Chỉ tính đơn **Giao thành công**; doanh thu = tổng tiền đơn trừ phí ship.

### “Dashboard khác thống kê thế nào?”
> Dashboard: **`get_dashboard`** — theo khoảng ngày, có tồn thấp + tiền nhập.  
> Thống kê: **`get_quarterly_statistics`** — theo năm/quý, biểu đồ thu-chi và top sản phẩm.

### “Xác nhận đơn nằm ở hàm nào?”
> **`confirm_order`** trong `ordering/staff_portal_service.py`, gọi từ route `employee_confirm_order`.

### “Kiến trúc gọi hàm thế nào?”
> Route không gọi DB trực tiếp; luôn **Route → Service → Repository**. Module khác chỉ gọi qua **facade** khi cần.

---

## D. Sơ đồ module (nhắc nhanh)

```
identity | catalog | shopping | ordering | promotion
         | inventory | shipping | reporting | (payment GĐ2)
```

- `reporting`, `shipping`: **không có bảng riêng** — đọc/ghi qua service module khác.
- Tiền: số nguyên VND / `Decimal`, không dùng `float`.

---

*File bổ sung chi tiết portal NV: `docs/staff-function-map.md`.*
