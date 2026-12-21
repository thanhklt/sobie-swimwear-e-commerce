# Sobie — thương mại điện tử đồ bơi

Dự án tổ chức theo **modular monolith** với chín module nghiệp vụ và module kỹ thuật notification.

Hiện repo **chỉ có khung thư mục / file** (mỗi file chỉ có docstring mô tả trách nhiệm). Chưa chọn framework, chưa khai báo thư viện, chưa có API, kết nối database hay logic nghiệp vụ.

## Tài liệu

| Tài liệu | Vị trí |
|---|---|
| Business requirements | [specs/business-requirements/BR-GIAIDOAN1.md](specs/business-requirements/BR-GIAIDOAN1.md) |
| Use case theo module | [specs/use-cases/](specs/use-cases/README.md) |
| Data model hiện hành | [specs/entity-model/data_model_v2.dbml](specs/entity-model/data_model_v2.dbml) (bản vẽ Mermaid: [data_model_v2.md](specs/entity-model/data_model_v2.md)) |
| Entity diagram (SDD Tầng 3) | [specs/entity-model/entity_diagram_v2.md](specs/entity-model/entity_diagram_v2.md) |
| Schema và dữ liệu mẫu PostgreSQL | [infra/postgres/init.sql](infra/postgres/init.sql), [infra/postgres/seed.sql](infra/postgres/seed.sql) |
| Quy tắc cho agent | [AGENTS.md](AGENTS.md) |

## Tài khoản test (dev / demo)

Do [infra/postgres/seed.sql](infra/postgres/seed.sql) tạo khi khởi tạo database trống. Chỉ dùng cho môi trường local, không dùng cho production. Đăng nhập bằng email.

| Vai trò | Email đăng nhập | Mật khẩu | Trang đăng nhập |
|---|---|---|---|
| Admin | `admin123@gmail.com` | `admin123` | Portal nội bộ |
| Nhân viên | `nhanvien123@gmail.com` | `nhanvien123` | Portal nội bộ |
| Nhân viên | `nhanvien2@example.com`, `nhanvien3@example.com` | `nhanvien2`, `nhanvien3` | Portal nội bộ |
| Khách hàng | `khachhang123@gmail.com` | `khachhang123` | Storefront |
| Khách hàng | `khachhang2@example.com` | `khachhang2` | Storefront |
| Khách hàng | `khachhang3@example.com` | `khachhang3` | Storefront |
| Khách hàng (đã khóa) | `khachhang4@example.com` | `khachhang4` | Storefront |

Mọi sản phẩm đều lấy từ sobie.vn và dùng ảnh trên Cloudflare R2; seed không còn sản phẩm dùng ảnh local. Tài khoản `khachhang123@gmail.com` có sẵn giỏ hàng (SP-0006 và SP-0045), 15 sản phẩm yêu thích, 12 đơn mẫu cố định `S5D…` và các đơn sinh tự động. Danh sách yêu thích có đủ sản phẩm còn hàng, hết hàng và ngừng bán (SP-0022). Các khách `khachhang2`–`khachhang24@example.com` đăng ký rải từ trước năm dữ liệu đầu tiên đến gần đây, có giỏ và danh sách yêu thích rỗng.

- Đơn hàng sinh tự động (mã `H…`) trải từ 01/01 của năm (hiện tại − 2) đến lúc chạy seed, khoảng 2.000 đơn: tăng dần theo năm, cao điểm tháng 5–8, nhiều hơn vào cuối tuần và ngày đôi (6/6, 12/12…). Khoảng 90% giao thành công, 7% bị hủy, 3% giao thất bại; đơn vài ngày gần nhất còn ở các bước đang xử lý. Đơn chia cho ba nhân viên để thống kê theo nhân viên có dữ liệu. Số đơn đổi theo ngày chạy seed.
- Tồn kho có sản phẩm hết hàng, còn một size, tồn thấp và tồn thường. PN-0001 là tồn đầu kỳ, mỗi tháng có một phiếu nhập bù đã xác nhận (ngày 1, 8h sáng), thêm một phiếu nháp và một phiếu đã hủy. Có nhà cung cấp đang hợp tác và đã ngừng hợp tác.
- Đơn mẫu `S5D…` bao phủ các trạng thái. Hai đơn chờ xác nhận của khách demo có ba và năm dòng. Đơn QR mẫu gồm một đơn đã thanh toán và giao thành công, một đơn bị hệ thống hủy do quá hạn. Mọi đơn giao thành công đều có hóa đơn.
- Khuyến mãi mẫu gồm giảm theo sản phẩm (SP-0024 giảm 20%, SP-0057 giảm 10%), giảm theo đơn (5% từ 1.000.000₫, 8% từ 2.000.000₫) và voucher. `HE2026` (15%, từ 300.000₫), `SOBIE10` (10%, từ 500.000₫), `Sobie15` (15%, từ 500.000₫) có thứ tự trang chủ 1–3. `HETHAN5` đã hết hạn. Seed có thêm ví dụ sắp diễn ra, hết lượt và đã tắt.
- Cả chín bộ sưu tập đều có ảnh. Seed đặt vị trí trang chủ lần lượt cho Seaside Holidays, So Hot, LANE, Ocean và Sibling. Hè 2026, Demo, Chubby và Phụ kiện đi biển để trống vị trí. Chubby có ảnh và chưa có sản phẩm.

Nạp lại dữ liệu mẫu (xóa toàn bộ dữ liệu local):

```bash
docker compose -f infra/docker-compose.yml down -v
docker compose -f infra/docker-compose.yml up -d postgres redis
```

## Module

Một module nghiệp vụ dùng chung **một tên** cho: thư mục use case `specs/use-cases/<module>/`, schema PostgreSQL, `TableGroup` trong data model và package `app/modules/<module>/`.

| Module | BR | Phạm vi | Bảng | Use case |
|---|---|---|---|---|
| `identity` | BR-001 | Vai trò, tài khoản (gồm thông tin cá nhân của cả 3 vai trò), phiên đăng nhập | role, account, session | UC-01 → 08 |
| `catalog` | BR-002 | Sản phẩm, biến thể, giá bán theo size, phân loại, ảnh | category, collection, gender, size, color, product, product_collection, variant, gallery | UC-09 → 17 |
| `shopping` | BR-002, BR-003 | Giỏ hàng, danh sách yêu thích | cart, cart_item, wishlist, wishlist_item | UC-18, 38 |
| `ordering` | BR-003 | Đặt hàng, VietQR, vòng đời đơn, hủy đơn, hóa đơn | payment (phương thức), order, order_detail, order_status_history, invoice | UC-19 → 24, 26, 27 |
| `payment` | BR-006 | Webhook SePay, tự đối soát chuyển khoản | bank_transaction | UC-25 |
| `promotion` | BR-004 | Khuyến mãi theo sản phẩm, theo hóa đơn, voucher | promotion, product_promotion, order_promotion, code_promotion | UC-28 → 31 |
| `inventory` | BR-005 | Nhà cung cấp, phiếu nhập, tồn kho, giá vốn | supplier, goods_receipt, goods_receipt_detail, stock | UC-32 → 35, 39 |
| `shipping` | BR-006 | Bàn giao vận chuyển, API dành cho `shipping_mock/` | (không có) | UC-36, 40 |
| `reporting` | BR-007 | Dashboard, chỉ đọc | (không có) | UC-37 |
| `notification` | Không có BR riêng | Gửi email | Không có bảng | UC-01 và giai đoạn 2 (nhắc giỏ hàng, báo giảm giá) |

## Cấu trúc thư mục

```text
soobin-swimwear-e-commerce/
├── app/
│   ├── main.py                     # Khởi tạo ứng dụng, đăng ký router
│   ├── config/settings.py          # Nạp cấu hình từ biến môi trường
│   ├── database/
│   │   ├── engine.py               # Async engine, session factory
│   │   └── transaction.py          # Transaction đi qua nhiều module
│   ├── redis/engine.py             # Client Redis dùng chung, tạo lười khi dùng lần đầu
│   ├── security/session.py         # Middleware phiên, kiểm tra vai trò
│   ├── shared/                     # Dùng chung, không mang nghiệp vụ, không import app.modules
│   │   ├── money.py                # VND / Decimal, ROUND_HALF_UP
│   │   ├── formatting.py           # Định dạng tiền, ngày giờ hiển thị
│   │   └── web/                    # rendering.py, query.py, schemas.py (ErrorMessage),
│   │                               # templates/layouts/, templates/components/
│   ├── static/css/
│   └── modules/
│       ├── identity/               # routers/, services/, repository/, css/, templates/
│       ├── notification/           # facade.py, services/, templates/email/
│       ├── catalog/
│       ├── shopping/
│       ├── ordering/               # có thêm jobs.py (tự hủy đơn QR quá hạn)
│       ├── payment/
│       ├── promotion/
│       ├── inventory/
│       ├── shipping/               # không có repository/, models/
│       └── reporting/              # không có repository/, models/; có presenters/
├── tests/<module>/                 # Test theo module: test_ucXX_acN_<slug>
├── specs/                          # BR, use case, data model
├── infra/                          # Hạ tầng PostgreSQL
├── pyproject.toml
├── .env.example
└── AGENTS.md
```

## Cấu trúc mỗi module

```text
app/modules/<module>/
├── __init__.py      # Phạm vi, bảng sở hữu, use case, phụ thuộc
├── facade.py        # Cửa công khai duy nhất cho module khác
├── errors.py        # Exception nghiệp vụ
├── schemas.py       # Model Pydantic cho mọi đầu vào và JSON trả về
├── models/          # Lớp ORM, một file cho mỗi nhóm bảng
├── routers/         # <storefront|portal|api|internal>_<tài-nguyên>.py; __init__.py gom một router
├── services/        # Hàm cấp module, chia theo nhóm use case
├── repository/      # Hàm cấp module, chia theo nhóm bảng; tên create_/read_/update_/delete_
├── presenters/      # (khi cần) định dạng, biểu đồ, PDF, Excel
├── jobs.py          # (khi cần) job nền
└── templates/       # storefront/<tài-nguyên>/, portal/<tài-nguyên>/, _common/, _public/
```

Khuôn đầy đủ và lý do: `docs/plans/module-structure-sample.md`; luật chi tiết trong `AGENTS.md` mục 2–3. URL theo phương án B (`docs/plans/route-contract-b.md`): storefront `/<tài-nguyên>`, portal `/portal/<module>/<tài-nguyên>`, JSON `/api/v1/<storefront|portal>/<module>/...`.

Request đi theo luồng `Route → Service → Repository → Database`. Module khác chỉ gọi qua `facade.py`. Repository, model và bảng chỉ được truy cập trong module sở hữu. Router nhận `session_factory` qua `SessionFactoryDep` rồi truyền xuống service. Service truyền cùng session cho các module tham gia một transaction, chẳng hạn khi trừ tồn kho, áp khuyến mãi và tạo đơn.

## Trạng thái và phần còn chờ

- Chưa chọn framework web, ORM, công cụ migration; `pyproject.toml` chưa khai báo thư viện.
- `init.sql` và `seed.sql` đã chạy thử trên PostgreSQL 16 (21/11/2026).
- Docker Compose chạy PostgreSQL 16 và tự nạp `init.sql` rồi `seed.sql` khi volume còn trống (`docker compose -f infra/docker-compose.yml up -d`).

## Chạy Shipping Simulator (UC-36)

1. Đặt `SHIPPING_MOCK_TOKEN` trong `.env` của Sobie. Từ gốc repo, chạy `python -m uvicorn app.main:app --port 8000` trong môi trường Python của Sobie.
2. Simulator đọc chung file `.env` ở gốc repo và dùng chung biến `SHIPPING_MOCK_TOKEN`. Nếu đổi địa chỉ Sobie, cập nhật `SOBIE_BASE_URL` trong file đó.
3. Tạo môi trường Python riêng trong `shipping_mock/`, chạy `python -m pip install .`, rồi chạy `python -m shipping_mock` từ thư mục `shipping_mock/`. Simulator chạy ở cổng `SHIPPING_MOCK_PORT` trong `.env` gốc repo (mặc định 8001, khác cổng 8000 của Sobie). Mở [Shipping Simulator](http://127.0.0.1:8001).

Nhân viên mở **Đơn hàng** (`/portal/ordering/orders`), chọn đơn **Đã xác nhận** rồi bấm **Bàn giao vận chuyển** trong khung chi tiết. Đơn sẽ xuất hiện trên simulator với mã và trạng thái. Simulator giao tiếp qua HTTP với Sobie và chỉ cần URL cùng token.
