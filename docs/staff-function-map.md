# Bản đồ hàm chức năng portal Nhân viên

Tài liệu tra cứu: chức năng trên sidebar nhân viên → route handler → hàm nghiệp vụ (service) → (nếu có) repository.  
**Không phải đặc tả thay đổi code** — chỉ ghi vị trí và tên hàm hiện có trong codebase.

Nguồn menu: `app/shared/web/templates/_employee/sidebar.html`

---

## 1. Tổng quan (Dashboard)

| Chức năng | Route (router) | Service / nghiệp vụ | Ghi chú |
|-----------|----------------|---------------------|---------|
| Xem dashboard theo khoảng ngày | `dashboard` — `app/modules/reporting/router.py` | `get_dashboard` — `app/modules/reporting/service.py` | Doanh thu, lợi nhuận gộp, đơn theo trạng thái, top SP, tồn thấp, tổng nhập |
| Tính doanh thu / giá vốn / số đơn trong kỳ | (gọi từ reporting) | `get_sales_stats` — `app/modules/ordering/service.py` → `get_sales_stats` — `app/modules/ordering/repository.py` | **Tổng tiền bán (revenue)** = tổng `(order_total_price - shipping)` đơn giao thành công |
| Tổng tiền nhập trong kỳ | (gọi từ reporting) | `get_purchase_totals` — `app/modules/inventory/service.py` → repository inventory | Dùng cho khối “tiền nhập” trên dashboard |
| Tồn thấp | (gọi từ reporting) | `get_low_stock` — catalog facade | Ngưỡng qua `inventory.LOW_STOCK_THRESHOLD` |

URL prefix: `/api/v1/reporting/staff/dashboard` (`STAFF_REPORTING_PREFIX`).

---

## 2. Thống kê (và tổng thu / tổng chi / lợi nhuận)

| Chức năng | Route (router) | Service / nghiệp vụ | Ghi chú |
|-----------|----------------|---------------------|---------|
| Trang thống kê theo năm | `statistics` — `app/modules/reporting/router.py` | `get_quarterly_statistics` — `app/modules/reporting/service.py` | Tổng thu / tổng chi / LN ròng 3 năm; Top SP theo quý |
| Xuất Excel thống kê | `statistics_export` — `app/modules/reporting/router.py` | `get_quarterly_statistics` + `build_statistics_xlsx` — `app/modules/reporting/excel_export.py` | File `.xlsx` |
| Doanh thu theo năm (tổng thu) | trong `get_quarterly_statistics` | `ordering.get_sales_stats` → `revenue` | Field `AnnualFinancialSummary.revenue` |
| Tổng chi / LN ròng (năm) | trong `get_quarterly_statistics` | cùng `get_sales_stats` | `[GD]` expense tạm = `cost_of_goods`; `net_profit = revenue - expense` |
| Doanh thu theo variant/quý | trong `get_quarterly_statistics` | `get_variant_revenues` — `app/modules/ordering/service.py` → repository | Gom theo sản phẩm → Top 10 năm / Top 5 quý |
| Format số tiền trên UI | helper trong router | `_format_vnd`, `_format_amount`, `_format_millions` — `reporting/router.py` | Chỉ hiển thị, không tính nghiệp vụ |

URL: `/api/v1/reporting/staff/statistics`, export `/statistics/export`.

---

## 3. Đơn hàng (nhân viên)

| Chức năng | Route (router) | Service | Ghi chú |
|-----------|----------------|---------|---------|
| Danh sách / lọc đơn | `employee_orders` — `app/modules/ordering/cancellation_router.py` | `list_staff_orders` — `app/modules/ordering/staff_portal_service.py` | Có lọc theo **tổng tiền** (`amount_preset` / `amount_from`–`amount_to`) |
| Chi tiết đơn | `employee_order_detail` — `cancellation_router.py` | `get_staff_order` — `staff_portal_service.py` | Hiển thị tổng thanh toán từ snapshot / đơn |
| Xác nhận đơn | `employee_confirm_order` | `confirm_order` — `staff_portal_service.py` | |
| Hủy đơn (NV) | `employee_cancel_order` | `cancel_order` — `app/modules/ordering/cancellation_service.py` | |
| Bàn giao từ trang đơn | `employee_handoff_order` | `handoff_order` — `staff_portal_service.py` | Cũng dùng luồng shipping |

URL chính: `/admin/orders`, `/admin/orders/{order_code}/…`.

**Tổng tiền trên danh sách đơn:** lọc/sắp xếp theo `order_total_price` trong `app/modules/ordering/repository.py` (`_staff_filters`, list staff orders). Hiển thị qua `staff_portal_service` (`_vnd`, field `total` trên từng dòng).

---

## 4. Hóa đơn

| Chức năng | Route (router) | Service | Ghi chú |
|-----------|----------------|---------|---------|
| Danh sách hóa đơn | `staff_invoices` — `app/modules/ordering/invoice_router.py` | `list_staff_invoices` — `staff_portal_service.py` | Lọc/sắp theo **tổng tiền hóa đơn** (`total_asc` / `total_desc`, amount presets) |
| Chi tiết hóa đơn | `staff_invoice_detail` | `get_staff_invoice` — `staff_portal_service.py` | Snapshot: `subtotal`, `total_payment` |
| Tải PDF hóa đơn | `employee_invoice_pdf` | `get_staff_invoice` + `build_invoice_pdf` — `app/modules/ordering/invoice_pdf.py` | |

Biểu thức tổng tiền HĐ trong DB: `_invoice_total_expr` — `app/modules/ordering/repository.py` (`total_payment` / fallback `total_price` trong snapshot).

---

## 5. Sản phẩm / danh mục / bộ sưu tập

Prefix router: `/api/v1/catalog/staff` — `app/modules/catalog/staff_router.py`  
Service: lớp `CatalogService` — `app/modules/catalog/service.py`

| Chức năng | Route handler | Hàm service |
|-----------|---------------|-------------|
| Danh sách SP | `staff_products` | `list_staff_products` |
| Form tạo SP | `staff_product_new` | `get_new_product_page` |
| Tạo SP | `staff_product_create` | `create_product` |
| Options size theo DM | `staff_product_new_sizes` | `get_product_size_options` |
| Form sửa SP | `staff_product_edit` | `get_product_editor` |
| Lưu SP | `staff_product_update` | `update_product` |
| Đổi trạng thái SP | `staff_product_status` | `change_product_status` |
| Lưu gallery | `staff_product_gallery` | `replace_gallery` |
| Thêm/cập nhật biến thể | `staff_variants_create` | `create_variants` |
| Trang taxonomy | `staff_taxonomy` | `get_taxonomy_page` |
| Tạo taxonomy | `staff_taxonomy_create` | `create_taxonomy` |
| Thứ tự BST trang chủ | `staff_collection_home_order` | `set_collection_home_order` |
| Sửa tên taxonomy | `staff_taxonomy_edit` | `rename_taxonomy` |
| Xóa taxonomy | `staff_taxonomy_delete` | `delete_taxonomy` |
| Chi tiết taxonomy | `staff_taxonomy_detail` | `get_taxonomy_detail` |
| Ứng viên SP gắn taxonomy | `staff_taxonomy_candidates` | `get_taxonomy_candidates` |
| Thêm SP vào taxonomy | `staff_taxonomy_products_add` | `add_taxonomy_products` |
| Gỡ SP khỏi BST | `staff_taxonomy_products_remove` | `remove_taxonomy_products` |

---

## 6. Khuyến mãi

Prefix: `/admin/promotions` — `app/modules/promotion/router.py`  
Service: `app/modules/promotion/service.py`

| Chức năng | Route | Service |
|-----------|-------|---------|
| Danh sách / lọc KM | `promotion_admin` | `list_promotions`, `parse_filter_dates`, `filter_promotions_by_date`, `list_selectable_products` |
| Tạo KM / voucher | `promotion_create` | `create_promotion` |
| Validate form KM | `promotion_validate` | `validate_promotion` |
| Thứ tự voucher home | `promotion_home_order` | `set_voucher_home_order` |
| Kết thúc KM | `promotion_end` | `end_promotion` |

(Các hàm `quote_order_discount`, `confirm_order_discount`, … phục vụ checkout khách, không phải màn NV quản lý.)

---

## 7. Bàn giao vận chuyển

| Chức năng | Route | Service |
|-----------|-------|---------|
| Danh sách đơn sẵn sàng bàn giao | `shipping_handoff` — `app/modules/shipping/router.py` | `list_orders_ready_for_handoff` — `app/modules/shipping/service.py` |
| Bàn giao 1 đơn | `shipping_handoff_order` | `handoff_order` — `shipping/service.py` → ordering `handoff_order` |

URL: `/admin/shipping`.

---

## 8. Kho & nhập hàng

Prefix: `/api/v1/inventory/staff` — `app/modules/inventory/router.py`  
Service: `app/modules/inventory/service.py`

| Chức năng | Route | Service |
|-----------|-------|---------|
| NCC — danh sách | `suppliers` | `list_suppliers` |
| NCC — form mới | `supplier_new` | (form) |
| NCC — tạo/sửa | `supplier_create` / `supplier_update` | `save_supplier` |
| NCC — xem sửa | `supplier_edit` | `get_supplier` |
| NCC — ngưng / xóa | `supplier_deactivate` / `supplier_delete` | `deactivate_supplier` / `delete_supplier` |
| Phiếu nhập — DS | `receipts` | `list_receipts` |
| Phiếu nhập — mới / tạo | `receipt_new` / `receipt_create` | `receipt_form_data` / `save_receipt` |
| Phiếu nhập — chi tiết / sửa | `receipt_detail` / `receipt_update` | `get_receipt` / `save_receipt` |
| Hủy / xác nhận phiếu | `receipt_cancel` / `receipt_confirm` | `cancel_receipt` / `confirm_receipt` |
| Xem tồn kho | `stock` | `list_stock` |
| **Tổng tiền nhập (báo cáo)** | (reporting gọi) | `get_purchase_totals` |

---

## 9. Tài khoản (portal nhân viên)

Router: `app/modules/identity/router/employee.py` (prefix `/portal`, gắn dưới identity API)  
Service quản trị: `AdminAccountService` — `app/modules/identity/service/admin.py`  
Chi tiết TK: `AccountService` — `app/modules/identity/service/account.py`

| Chức năng | Route | Service |
|-----------|-------|---------|
| DS khách hàng | `employee_customers` | `AdminAccountService.search_accounts` (+ `account_status_summary`) |
| DS nhân viên | `employee_accounts` | cùng `search_accounts` (role EMPLOYEE) |
| Xem KH / NV | `employee_customer` / `employee_account` | `AccountService.get_account_details` |
| Form sửa KH | `employee_customer_edit` | `get_account_details` |
| Lưu sửa KH | `employee_customer_save` | `AdminAccountService.edit_managed_account` |

**Admin** (không phải menu NV, cùng lớp service): tạo TK `create_managed_account`, khóa/mở `set_account_lock` — router `app/modules/identity/router/admin.py`.

Đổi mật khẩu portal: `portal_password_form` / `portal_password_save` — `account.py` router → `AccountService.change_password`.

---

## 10. Hàm liên quan “tổng tiền” (tóm tắt nhanh)

| Mục đích | Hàm | File |
|----------|-----|------|
| Doanh thu / COGS kỳ (dashboard + thống kê năm) | `get_sales_stats` | `ordering/service.py`, `ordering/repository.py` |
| Doanh thu theo variant (heatmap/quý) | `get_variant_revenues` | `ordering/service.py`, `ordering/repository.py` |
| Tổng hợp dashboard (revenue, gross_profit, …) | `get_dashboard` | `reporting/service.py` |
| Tổng thu/chi/LN + top quý | `get_quarterly_statistics` | `reporting/service.py` |
| Tổng tiền nhập kỳ | `get_purchase_totals` | `inventory/service.py` |
| Tổng thanh toán HĐ (snapshot) | `_normalize_invoice_snapshot` / list invoices | `ordering/staff_portal_service.py` |
| Biểu thức SQL tổng HĐ | `_invoice_total_expr` | `ordering/repository.py` |
| Format VND UI báo cáo | `_format_vnd` | `reporting/router.py` |
| Format VND UI đơn NV | `_vnd` | `ordering/staff_portal_service.py` |

---

## Gợi ý đọc luồng

Luồng chuẩn: **Route → Service → Repository** (theo `AGENTS.md`).  
Khi tìm “ai tính tổng tiền thống kê”: bắt đầu từ `reporting.router.statistics` / `dashboard` → `reporting.service.get_*` → `ordering.service.get_sales_stats` / `inventory.service.get_purchase_totals`.
