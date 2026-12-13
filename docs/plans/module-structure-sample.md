# Cấu trúc module mẫu — áp dụng cho `ordering`

Ngày 12/12/2026. Trạng thái: **dev đã duyệt 12/12/2026** ("Oke, hãy lập plan thực thi": GD-S1 đến GD-S6, GD-A, GD-B theo đề xuất). Kế hoạch thực thi ở `docs/plans/restructure-execution.md`. Route theo `docs/plans/route-contract-b.md` (dev đã chốt phương án B).

Chọn `ordering` làm mẫu vì đây là module lộn xộn nhất hiện nay:
- 3 router đặt tên theo nghiệp vụ nhưng chứa lẫn trang của nhân viên. Ví dụ `cancellation_router.py` chứa cả danh sách đơn, xác nhận và bàn giao.
- 4 file service, trong đó `staff_portal_service.py` dài 871 dòng.
- 3 file repository chia không theo tiêu chí nào.
- Template trộn giữa gốc, `_partials/` và `staff/`.

## 1. Khung chung cho mọi module

```
app/modules/<module>/
├── __init__.py        docstring: phạm vi, UC, bảng sở hữu, module phụ thuộc
├── facade.py          cửa công khai duy nhất cho module khác
├── errors.py          mọi exception nghiệp vụ của module
├── schemas.py         Pydantic (tách thư mục schemas/ khi quá ~400 dòng)
├── models/            ORM, một file cho mỗi nhóm bảng
├── routers/           chia theo TẦNG + TÀI NGUYÊN (khớp URL)
├── services/          chia theo NHÓM USE CASE (khớp UC)
├── repository/        chia theo NHÓM BẢNG (khớp models/)
├── presenters/        (khi cần) dựng view-model, định dạng số, PDF, Excel
├── jobs.py            (khi cần) job nền, chỉ main.py gọi
└── templates/
    ├── storefront/<tài-nguyên>/...
    ├── portal/<tài-nguyên>/...
    ├── _common/       partial dùng ở cả storefront và portal của CHÍNH module này
    └── _public/       (khi cần) component cho module KHÁC include, xem mục 7
```

Mỗi thư mục chia theo một tiêu chí riêng, và tiêu chí đó nối thẳng với một thứ bạn đã biết:

| Bạn đang có | Tìm ở |
|---|---|
| URL `/portal/ordering/orders/...` | `routers/portal_orders.py`, rồi `templates/portal/orders/` |
| URL `/api/v1/storefront/ordering/...` | `routers/api_storefront.py` |
| Mã UC (ví dụ UC-23) | `services/<nhóm UC>.py`, bảng ở mục 3 |
| Tên bảng (ví dụ `ordering.invoice`) | `models/invoice.py`, rồi `repository/invoices.py` |
| Tên template trong lỗi Jinja `ordering/portal/orders/list.html` | `app/modules/ordering/templates/portal/orders/list.html` (bỏ tiền tố module là ra đường dẫn) |

### Quy tắc đặt tên

- **Router:** `routers/<tầng>_<tài-nguyên>.py`, với tầng là `storefront`, `portal`, `api` hoặc `internal`. Mỗi file tự khai báo prefix đầy đủ theo contract B. `routers/__init__.py` gom thành một `router` cho `main.py`.
- **Service:** `services/<nhóm-use-case>.py`, chỉ dùng hàm cấp module. Một service có thể phục vụ nhiều router. Ví dụ `cancellation.py` phục vụ cả khách hủy và nhân viên hủy (UC-22).
- **Repository:** `repository/<nhóm-bảng>.py`, chỉ dùng hàm cấp module. Tên hàm bắt đầu bằng `create_`, `read_`, `update_`, `delete_` hoặc `soft_delete_`; áp dụng cho cả 5 động từ: hàm **trả về** một bản ghi thì `<động-từ>_a_<thực-thể>` (`read_a_order`, `update_a_order`), trả về nhiều bản ghi thì `<động-từ>_<thực-thể>s` (`read_orders`, `delete_cart_items`). Chi tiết ở `docs/plans/restructure-execution.md` mục R-REPO.
- **Schemas:** mọi đầu vào của request (path, query, form, JSON body) đi qua một Pydantic model trong `schemas.py`. Router không đọc `request.form()`, `request.json()`, `request.query_params` và không nhận tham số trần. JSON trả về cũng phải đi qua Pydantic model trong `schemas.py` (R-SCHEMA-OUT).
- **Template:** `<tầng>/<tài-nguyên>/<trang>.html`. Partial dùng ở cả hai tầng của module đặt trong `_common/`; component cho module khác đặt trong `_public/` (mục 7). Partial có tiền tố `_` và đặt cạnh trang dùng nó. Dùng `snake_case`. Tên đầy đủ khi render là `<module>/<tầng>/<tài-nguyên>/<trang>.html`.
- **Không re-export** trong `services/__init__.py` hay `repository/__init__.py`. Nơi dùng import theo module (`from app.modules.ordering.services import checkout`, rồi gọi `checkout.place_cod_order(...)`) để monkeypatch trong test vẫn có tác dụng (AGENTS §2).

### Chiều phụ thuộc (chỉ đi xuống)

```
main.py ──► routers/__init__.py ──► routers/*.py ──► services/*.py ──► repository/*.py ──► models/
                                         │                 │
                                         ├─► schemas.py    ├─► facade của module khác
                                         ├─► errors.py     └─► errors.py
                                         └─► presenters/
module khác ──► facade.py ──► services/*.py
```

- Router không import `repository` hay `models`.
- Service không import `fastapi.Request` và không chọn tên template.
- Hai service trong cùng module được gọi nhau. Ví dụ `staff_orders` gọi `cancellation`.

## 2. `ordering` sau khi tổ chức lại

```
app/modules/ordering/
├── __init__.py
├── facade.py
├── errors.py                     ◄ gom 9 exception đang rải ở 3 file service
├── schemas.py
├── models/
│   ├── __init__.py
│   ├── order.py                  (giữ nguyên)
│   └── invoice.py                (giữ nguyên)
├── routers/
│   ├── __init__.py               gom các router con
│   ├── storefront_checkout.py    /checkout, /checkout/cod, /checkout/qr
│   ├── storefront_orders.py      /account/orders/...  (gồm hủy đơn, hóa đơn của khách)
│   ├── portal_orders.py          /portal/ordering/orders/...  (gồm invoice.pdf)
│   ├── portal_invoices.py        /portal/ordering/invoices/...
│   └── api_storefront.py         /api/v1/storefront/ordering/discount-preview
├── services/
│   ├── __init__.py               (rỗng)
│   ├── checkout.py               UC-19, UC-20, UC-31
│   ├── customer_orders.py        UC-21
│   ├── cancellation.py           UC-22 (khách và nhân viên)
│   ├── staff_orders.py           UC-23, UC-40, UC-41 (tìm đơn)
│   ├── invoices.py               UC-27
│   ├── invoice_jobs.py           UC-26
│   ├── shipping_status.py        UC-36 (shipping gọi qua facade)
│   └── sales_stats.py            UC-37 (reporting gọi qua facade)
├── repository/
│   ├── __init__.py               (rỗng)
│   ├── orders.py                 order, order_detail, order_status_history, payment
│   ├── invoices.py               invoice, invoice_job
│   └── stats.py                  truy vấn tổng hợp cho báo cáo
├── presenters/
│   └── invoice_pdf.py            (chuyển từ invoice_pdf.py)
├── jobs.py                       (giữ nguyên)
└── templates/
    ├── storefront/
    │   ├── checkout/
    │   │   └── page.html
    │   └── orders/
    │       ├── list.html
    │       ├── detail.html
    │       ├── placed.html
    │       ├── invoice.html
    │       ├── _order_totals.html
    │       ├── _payment_qr.html
    │       └── _invoice_body.html
    ├── portal/
    │   ├── orders/
    │   │   ├── list.html
    │   │   ├── _results.html
    │   │   ├── _detail_panel.html
    │   │   └── _filters_custom.html
    │   └── invoices/
    │       ├── list.html
    │       ├── _results.html
    │       ├── _meta_grid.html
    │       └── _lines_totals.html
    └── _common/
        └── _discounted_unit_price.html
```

## 3. Bảng ánh xạ cũ → mới

### Router

| Endpoint (`name`) | File hiện tại | File mới | URL mới |
|---|---|---|---|
| `checkout`, `checkout_cod`, `checkout_qr` | `router.py` | `routers/storefront_checkout.py` | `/checkout`, `/checkout/cod`, `/checkout/qr` |
| `customer_orders`, `customer_order_detail`, `order_placed` | `router.py` | `routers/storefront_orders.py` | `/account/orders`, `/account/orders/{order_code}`, `.../placed` |
| `customer_cancel_order` | `cancellation_router.py` | `routers/storefront_orders.py` | `/account/orders/{order_code}/cancel` |
| `customer_order_invoice` | `invoice_router.py` | `routers/storefront_orders.py` | `/account/orders/{order_code}/invoice` |
| `ordering_discount_preview` | `router.py` | `routers/api_storefront.py` | `/api/v1/storefront/ordering/discount-preview` |
| `employee_orders`, `employee_order_detail`, `employee_confirm_order`, `employee_cancel_order`, `employee_handoff_order` | `cancellation_router.py` | `routers/portal_orders.py` | `/portal/ordering/orders/...` |
| `employee_invoice_pdf` | `invoice_router.py` | `routers/portal_orders.py` | `/portal/ordering/orders/{order_code}/invoice.pdf` |
| `staff_invoices`, `staff_invoice_detail` | `invoice_router.py` | `routers/portal_invoices.py` | `/portal/ordering/invoices/...` |

### Service

| Hàm | File hiện tại | File mới |
|---|---|---|
| `build_checkout_quote`, `preview_cart_discount`, `place_cod_order`, `place_qr_order`, `_place_order` và các hàm phụ | `service.py` | `services/checkout.py` |
| `list_customer_orders`, `get_customer_order`, `net_line_amounts` | `service.py` | `services/customer_orders.py` |
| `cancel_order` | `cancellation_service.py` | `services/cancellation.py` |
| `list_staff_orders`, `get_staff_order`, `staff_order_exists`, `confirm_order`, `search_staff_orders`, `empty_staff_orders_page` | `staff_portal_service.py` | `services/staff_orders.py` |
| `handoff_order` | `service.py` **và** `staff_portal_service.py` (bản thứ hai chỉ mở session rồi gọi bản đầu) | `services/staff_orders.py`, gộp còn một hàm → GD-S4 |
| `list_staff_invoices`, `get_staff_invoice`, `empty_staff_invoices_page` | `staff_portal_service.py` | `services/invoices.py` |
| `customer_invoice_id_for_order`, `get_customer_invoice`, `get_staff_invoice` | `invoice_service.py` | `services/invoices.py` (trùng tên `get_staff_invoice` với hàm trên → GD-S4) |
| `process_pending_invoice` | `service.py` | `services/invoice_jobs.py` |
| `list_shipping_orders`, `update_shipping_status` | `service.py` | `services/shipping_status.py` |
| `get_sales_stats`, `get_variant_revenues`, `get_customer_revenues`, `get_staff_revenues`, `delivered_variant_sales` | `service.py` | `services/sales_stats.py` |
| 9 exception (`EmptyCartError`, `MissingShippingInfoError`, `InsufficientStockError`, `DiscountChangedError`, `ShippingStatusConflict`, `OrderNotFound`, `CancellationError`, `CancellationReasonError`, `InvoiceUnavailableError`) | `service.py`, `cancellation_service.py`, `invoice_service.py` | `errors.py` |

### Repository

| Hàm | File hiện tại | File mới |
|---|---|---|
| Đơn, chi tiết đơn, lịch sử trạng thái, thanh toán (`create_customer_order`, `list_orders_for_account`, `list_staff_orders`, `confirm_order`, `handoff_order`, `lock_order`, `record_cancellation`, `shipping_order_for_update`, …) | `repository.py`, `cancellation_repository.py` | `repository/orders.py` |
| Hóa đơn và job hóa đơn (`enqueue_invoice`, `claim_invoice`, `create_delivery_invoice`, `list_staff_invoices`, `customer_invoice_id`, `staff_invoice_by_id`, …) | `repository.py`, `invoice_repository.py` | `repository/invoices.py` |
| Thống kê (`get_sales_stats`, `get_variant_revenues`, `get_customer_revenues`, `get_staff_revenues`, `delivered_variant_sales`) | `repository.py` | `repository/stats.py` |

### Template

| Hiện tại (`ordering/...`) | Mới (`ordering/...`) |
|---|---|
| `checkout.html` | `storefront/checkout/page.html` |
| `orders.html`, `order_detail.html`, `order_placed.html`, `customer_invoice.html` | `storefront/orders/list.html`, `detail.html`, `placed.html`, `invoice.html` |
| `_order_totals.html`, `_payment_qr.html`, `_invoice_body.html` | `storefront/orders/_order_totals.html`, `_payment_qr.html`, `_invoice_body.html` |
| `staff/orders.html`, `staff/_orders_results.html`, `staff/_order_detail_panel.html`, `staff/_filters_custom.html` | `portal/orders/list.html`, `_results.html`, `_detail_panel.html`, `_filters_custom.html` |
| `staff/invoices.html`, `staff/_invoices_results.html`, `staff/_invoice_meta_grid.html`, `staff/_invoice_lines_totals.html` | `portal/invoices/list.html`, `_results.html`, `_meta_grid.html`, `_lines_totals.html` |
| `_partials/discounted_unit_price.html` | `_common/_discounted_unit_price.html` |

## 4. Code mẫu

`routers/__init__.py`:

```python
"""Gom router của module ordering; chỉ main.py import file này."""

from fastapi import APIRouter

from . import api_storefront, portal_invoices, portal_orders, storefront_checkout, storefront_orders

router = APIRouter()
for sub in (storefront_checkout, storefront_orders, portal_orders, portal_invoices, api_storefront):
    router.include_router(sub.router)
```

`routers/portal_orders.py` (rút gọn):

```python
from fastapi import APIRouter

from app.modules.ordering import errors
from app.modules.ordering.services import cancellation, staff_orders
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/ordering/orders", tags=["ordering"])


# UC-23 Xác nhận đơn hàng — Main 1–3 (specs/use-cases/ordering/UC-23-confirm-order.md)
@router.get("", name="employee_orders")
async def employee_orders(request: Request, actor: Employee, query: StaffOrdersQuery):
    page = await staff_orders.list_staff_orders(request.app.state.shopping_session_factory, query)
    return templates.TemplateResponse(request, "ordering/portal/orders/list.html", page)
```

`services/staff_orders.py` (rút gọn):

```python
"""UC-23 xác nhận đơn, UC-40 bàn giao, UC-41 tìm đơn trên portal."""

from app.modules.identity import facade as identity_facade
from app.modules.ordering import errors
from app.modules.ordering.repository import orders as order_repository


async def confirm_order(session_factory, order_code: str, employee_key) -> str:
    ...
```

`facade.py`:

```python
from .services import sales_stats, shipping_status, staff_orders
from .errors import ShippingStatusConflict as ShippingStatusConflict


async def get_sales_stats(db, starts_at, ends_before):
    return await sales_stats.get_sales_stats(db, starts_at, ends_before)
```

`main.py` chỉ còn một dòng cho cả module: `app.include_router(ordering_router)`, thay cho 3 dòng hiện tại. Template được đăng ký tự động bằng cách quét `app/modules/*/templates`.

## 5. Những gì không đổi

- `models/`, `schemas.py`, `jobs.py`, bảng DB, `init.sql`, `seed.sql`.
- `name=` của mọi route, chữ ký hàm public, thông báo lỗi, transaction, thứ tự khóa.
- Tên file test (`tests/ordering/test_ucXX_*.py`). Chỉ đổi đường dẫn import và đích monkeypatch (ví dụ `ordering.service.STORE_SHIPPING_FEE` → `ordering.services.checkout.STORE_SHIPPING_FEE`).
- Tên file sơ đồ `docs/sequence/ordering/*.md`. Chỉ đổi URL và tên participant.

## 6. Câu hỏi mở `[GD]`

- **GD-S1** `[GD]`: Đặt tên file router theo `<tầng>_<tài-nguyên>.py` như trên, hay chia thư mục con `routers/storefront/orders.py`? Đề xuất: tên phẳng, vì mỗi module có ít router.
- **GD-S2** `[GD]`: Có tạo `presenters/` không? Ordering chỉ có `invoice_pdf.py`. Thư mục này sẽ có ích hơn ở reporting, nơi router đang dài 729 dòng vì dựng biểu đồ và định dạng số. Đề xuất: có.
- **GD-S3** `[GD]`: Gom exception vào `errors.py`? Router `except errors.X` thay vì import từng service. Đề xuất: có.
- **GD-S4** `[GD]`: Gộp các hàm trùng. `handoff_order` có hai bản (một bản chỉ mở session rồi gọi bản kia). `get_staff_invoice` có hai bản khác nhau: bản ở `invoice_service.py` tra theo mã hóa đơn, bản ở `staff_portal_service.py` tra theo mã đơn. Đề xuất: giữ một `handoff_order` nhận `session_factory`; đổi tên hai hàm kia thành `get_staff_invoice_by_id` và `get_staff_invoice_by_order`.
- **GD-S5** `[GD]`: Thứ tự thực thi. Đề xuất: (1) layout và component dùng chung cùng `SessionMiddleware` theo contract B, (2) `ordering` theo mẫu này, (3) catalog, (4) identity, (5) các module nhỏ. Mỗi bước một plan, một PR.
- Các câu mở từ đề xuất trước, mẫu này **giả định theo đề xuất**:
  - GD-A: service chỉ dùng hàm cấp module. Ordering đã đúng; catalog và identity sẽ phải đổi.
  - GD-B: thư mục giao diện tên `storefront/` và `portal/`, khớp với contract B.

## 7. `presenters/` và phần dùng chung giữa các module

### `presenters/` để làm gì

Chứa code **biến dữ liệu service trả về thành thứ một trang hoặc một file cần hiển thị**: định dạng số và ngày, dựng tọa độ biểu đồ, gom view-model, sinh PDF hoặc Excel. Presenter không có quy tắc nghiệp vụ, không chạm DB, không nhận `Request`.

```
router ──► service ──► (dữ liệu nghiệp vụ) ──► presenter ──► (dữ liệu hiển thị) ──► template / file
```

Ví dụ thật:
- `reporting/router.py` (729 dòng) có `_format_millions`, `_nice_axis_max`, `_bar_height_percent`, `_build_pie_chart` (tính góc và tọa độ SVG cho biểu đồ tròn). Các hàm này chuyển sang `reporting/presenters/charts.py`, router chỉ còn đọc request, gọi service, gọi presenter, render.
- `reporting/excel_export.py` → `reporting/presenters/excel.py`. `ordering/invoice_pdf.py` → `ordering/presenters/invoice_pdf.py`.

Vì sao không để trong service: service được facade và nhiều router dùng lại, và được test theo AC. Cách hiển thị thì đổi theo trang (storefront ghi "₫" liền số, portal ghi " đ"). Vì sao không để trong router: router nên mỏng để đọc là thấy luồng. Module nào không có code loại này (shopping, search, shipping, …) thì **không tạo** `presenters/`.

### Phần dùng chung: chia theo "có mang nghiệp vụ hay không"

| Loại | Ví dụ thật trong dự án | Đặt ở đâu | Module khác dùng thế nào |
|---|---|---|---|
| **1. Hạ tầng**, không biết gì về nghiệp vụ | engine DB, `transaction`, Redis, `Config`, `SessionMiddleware`, `require_roles`, trang lỗi | giữ nguyên `app/database/`, `app/redis/`, `app/config/`, `app/security/`, `app/error/` | import thẳng |
| **2. Tiện ích thuần**, không biết gì về nghiệp vụ | `app/utils.py` (`discounted_price`, `percent_of`); định dạng tiền đang viết lặp ở 7 hàm trong 5 file (`shared/web/rendering.py`, `reporting/router.py`, `promotion/service.py`, `ordering/staff_portal_service.py`, `ordering/invoice_pdf.py`) | `app/shared/money.py`, `app/shared/formatting.py` (giữ đủ 3 kiểu hiển thị đang có: storefront "₫", portal " đ", thông báo khuyến mãi "đ") | import thẳng |
| **3. Giao diện dùng chung**, không mang nghiệp vụ | layout portal đang nằm ở `identity/_layouts/portal.html` (7 module kế thừa), 2 bộ icon, nút đăng xuất `identity/_partials/logout.html` (header storefront và sidebar khách include), pagination | `app/shared/web/templates/layouts/` và `components/` | `extends` / `include` thẳng |
| **4. Thứ mang nghiệp vụ của một module** mà module khác cần | `ORDER_STATUS_LABELS` đang có **hai bản** (ordering và reporting); thẻ "thêm nhanh vào giỏ" `catalog/_partials/quick_add.html` được shopping include | **ở lại module chủ** | Python: qua `facade.py`. Template: chỉ include từ `<module>/_public/` |

Quy tắc:
- `app/shared/` **không bao giờ import `app.modules.*`** và template của nó không include template của module. Hiện header storefront và sidebar khách đang include `identity/_partials/logout.html`, sai chiều này: nút đăng xuất chuyển vào `shared`.
- Không lập module "common" chứa đồ nghiệp vụ. Thứ gì có nghiệp vụ thì thuộc đúng một module chủ. Ví dụ nhãn trạng thái đơn thuộc `ordering`, reporting lấy qua `ordering.facade`.
- `_public/` là "facade của template": module khác chỉ được include file trong `<module>/templates/_public/`, và dữ liệu cho component đó cũng lấy qua facade. Ví dụ catalog đã có sẵn `facade.quick_add_options`. Script kiểm tra import (`check_imports.py`) mở rộng thêm luật này cho template.
- Trong module, partial dùng ở cả storefront và portal đặt ở `_common/`, khác với `_public/` (cho module khác) và `app/shared/` (toàn hệ thống).

`app/shared/` sau khi gom:

```
app/shared/
├── money.py              ← app/utils.py
├── formatting.py         tiền 3 kiểu, ngày giờ Asia/Ho_Chi_Minh
└── web/
    ├── rendering.py      (giữ; dùng formatting.py cho filter Jinja)
    ├── query.py          (giữ)
    └── templates/
        ├── layouts/      base.html, storefront.html, portal.html, auth.html
        └── components/   icons.html, order_icons.html, pagination.html, logout.html,
                          storefront_header.html, storefront_footer.html, portal_header.html,
                          admin_sidebar.html, employee_sidebar.html, customer_sidebar.html, not_found.html
```

- **GD-S6** `[GD]`: Chấp nhận 4 loại trên, thư mục `_public/` cho template xuất ra và việc gom `app/utils.py` cùng các hàm định dạng tiền vào `app/shared/`? Đề xuất: có.
