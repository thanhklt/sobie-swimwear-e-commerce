# Sobie · Thương mại điện tử đồ bơi - V1

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Redis](https://img.shields.io/badge/Redis-DC382D)

Sobie kết nối website bán đồ bơi với cổng vận hành cửa hàng. Khách chọn mẫu, kích cỡ và đặt hàng trên **Storefront**. Nhân viên theo dõi đơn, quản lý tồn kho và xử lý giao hàng trên **Portal**.

[Xem giao diện](#showcase) · [Chạy thử](#start) · [Kiến trúc](#architecture) · [Tài liệu](#docs)

<!-- TODO: Thêm logo và liên kết demo công khai khi có. -->

## Mục lục

| Sản phẩm | Thiết kế | Phát triển |
|---|---|---|
| [1. Tổng quan](#overview) | [4. Công nghệ](#stack) | [8. Cấu trúc thư mục](#structure) |
| [2. Giao diện](#showcase) | [5. Kiến trúc](#architecture) | [9. Chạy thử](#start) |
| [3. Chức năng](#features) | [6. Dữ liệu](#data) | [10. Kiểm thử](#tests) |
| [12. Lộ trình](#roadmap) | [7. Điểm kỹ thuật](#engineering) | [11. Tài liệu](#docs) · [13. Tác giả](#authors) |

<a id="overview"></a>
## 1. Tổng quan

<p align="center">
  <img src="images/sobie_logo.webp" alt="Logo thương hiệu Sobie" width="240">
</p>

**Sobie** là thương hiệu chuyên kinh doanh đồ bơi và phụ kiện đi biển. Hệ thống giúp thương hiệu mua bán, trao đổi hàng hóa và dịch vụ qua Internet, rút ngắn khoảng cách giữa người bán và người mua đồng thời giảm nhiều chi phí vận hành truyền thống.

<a id="showcase"></a>
## 2. Giao diện

| Storefront · Khách mua hàng | Portal · Nhân viên cửa hàng |
|---|---|
| *[Thêm ảnh trang chi tiết sản phẩm]* | *[Thêm ảnh trang xử lý đơn]* |
| Chọn kích cỡ và kiểm tra tình trạng còn hàng. | Kiểm tra mặt hàng và xác nhận đơn. |

<!-- TODO: Thay mỗi ô ảnh bằng ![Mô tả ảnh](đường-dẫn-tương-đối). Ẩn thông tin cá nhân trên ảnh. -->

**Kịch bản demo** — Chọn một sản phẩm còn hàng, thêm vào giỏ và đặt đơn COD. Sao chép mã đơn, mở Portal bằng tài khoản nhân viên rồi tìm mã vừa tạo. Sau khi xác nhận, quay lại Storefront để xem trạng thái mới.

<a id="features"></a>
## 3. Chức năng theo vai trò

| Vai trò | Công việc chính |
|---|---|
| Khách vãng lai | Xem bộ sưu tập, tìm sản phẩm và đăng ký tài khoản. |
| Khách hàng | Lưu sản phẩm yêu thích, quản lý giỏ hàng, áp dụng voucher và theo dõi đơn. |
| Nhân viên | Quản lý sản phẩm, nhập kho, thiết lập khuyến mãi, xử lý đơn và xem báo cáo. |
| Admin | Tạo tài khoản và chuyển đổi vai trò giữa nhân viên và Admin. |

<a id="stack"></a>
## 4. Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Ứng dụng web | Python 3.11+, FastAPI, Pydantic Settings |
| Truy cập dữ liệu | SQLModel, SQLAlchemy AsyncIO, asyncpg |
| Lưu trữ | PostgreSQL, Redis |
| Xuất hóa đơn và báo cáo | fpdf2, openpyxl |
| Môi trường phát triển | Poetry, Docker Compose |
| Kiểm thử | pytest, Playwright |

Xem [cấu hình phụ thuộc](pyproject.toml) và [phiên bản đã khóa](poetry.lock).

<a id="architecture"></a>
## 5. Kiến trúc hệ thống

Sobie tổ chức các module trong cùng một ứng dụng FastAPI theo mô hình **Modular Monolith**. Mỗi module sở hữu dữ liệu của mình và cung cấp các hàm dùng chung qua `facade.py`.

Sơ đồ dưới đây minh họa cách module đặt hàng yêu cầu module kho xử lý tồn kho.

```mermaid
flowchart TD
    Store[Storefront] --> Route
    subgraph Ordering
        Route[Router] --> Checkout[Service đặt hàng]
        Checkout --> Orders[Repository đơn hàng]
    end
    subgraph Inventory
        Facade[Facade kho] --> Stock[Service kho]
        Stock --> Items[Repository kho]
    end
    Checkout --> Facade
    Orders --> DB[(PostgreSQL)]
    Items --> DB
```

Router nhận và kiểm tra đầu vào. Service điều phối nghiệp vụ và quản lý giao dịch. Repository đọc, ghi dữ liệu trong phạm vi module sở hữu bảng.

<a id="data"></a>
## 6. Thiết kế dữ liệu

Khi đọc [sơ đồ dữ liệu](specs/entity-model/data_model_v2.md), có thể lần theo một đơn hàng qua ba nhóm dữ liệu.

| Câu hỏi | Module liên quan |
|---|---|
| Ai đặt hàng và đã chọn những gì? | `identity`, `shopping`, `catalog` |
| Mua bao nhiêu, được giảm bao nhiêu và còn đủ hàng không? | `ordering`, `promotion`, `inventory` |
| Đơn được thanh toán và giao như thế nào? | `payment`, `shipping` |

[Mô hình DBML](specs/entity-model/data_model_v2.dbml) · [Khởi tạo PostgreSQL](infra/postgres/init.sql) · [Dữ liệu mẫu](infra/postgres/seed.sql)

<a id="engineering"></a>
## 7. Điểm kỹ thuật

### 7.1. Các bài toán khi vận hành cửa hàng trực tuyến

- **Pessimistic Locking** - Khi hai khách cùng đặt sản phẩm cuối cùng của một size, hệ thống khóa dữ liệu bằng `FOR UPDATE` trước khi kiểm tra tồn kho. Giao dịch thứ hai phải chờ giao dịch đầu tiên nhả khóa rồi mới kiểm tra số lượng còn lại.
1/ Hệ thống khóa dữ liệu của giao dịch 2 bằng `FOR UPDATE` 
2/ kiểm tra tồn từng, ghi nhận lượt ưu đãi, trừ kho và tạo đơn trong **cùng một transaction**. 
3/ Nếu bất kỳ bước nào thất bại, toàn bộ thay đổi được hoàn tác. Khi khách [hủy đơn](app/modules/ordering/services/cancellation.py), hệ thống hoàn tồn trong giao dịch xử lý hủy.

  <details>
  <summary>Xem code Python rút gọn từ luồng đặt hàng</summary>

  Trong [checkout.py](app/modules/ordering/services/checkout.py), các module cùng nhận một session `db`. Ví dụ dưới đây lược bớt phần tính giá, lập danh sách `lines` và các tham số tạo đơn.

  ```python
  async with session_factory() as db, transaction(db):
      quantities = await shopping_facade.list_cart_variant_quantities(
          db, account_key, for_update=True
      )
      stock = await catalog_facade.lock_stock(db, quantities, mode="update")

      for variant_key, quantity in quantities.items():
          locked = stock.get(variant_key)
          if locked is None or quantity > locked["quantity"]:
              raise errors.InsufficientStockError("Không đủ hàng cho size đã chọn.")

      # ... Kiểm tra giá, lập lines và xác nhận ưu đãi đã chọn.
      if selected_promotion_key:
          consumed = await promotion_facade.consume_promotion(db, selected_promotion_key)
          if not consumed:
              raise errors.DiscountChangedError("Ưu đãi không còn hiệu lực.")

      for line in lines:
          await catalog_facade.deduct_stock(db, line.variant_key, line.quantity)

      order = await order_repository.create_a_order(db, ...)  # Lược bớt tham số
      # ... Lưu chi tiết, lịch sử trạng thái và xóa các dòng đã đặt khỏi giỏ.
  ```

  Nếu tạo đơn thất bại sau khi đã trừ kho, [transaction(db)](app/database/transaction.py) rollback cả số lượng đã trừ lẫn lượt ưu đãi đã dùng. Khi giao dịch thành công, các thay đổi được commit cùng nhau.

  </details>

- **Discount Validation** - Ưu đãi hiển thị trong giỏ hàng có thể hết lượt trước khi khách đặt hàng. Khi khách [xác nhận đơn](app/modules/ordering/services/checkout.py), hệ thống kiểm tra lại giá, ngân sách và số lượt ưu đãi còn lại. Nếu ưu đãi không còn hợp lệ, hệ thống dừng tạo đơn và yêu cầu khách xác nhận lại tổng tiền.

- **Order State Transition** - Khi [nhận kết quả giao hàng](app/modules/ordering/services/shipping_status.py), hệ thống khóa đơn và đối chiếu trạng thái hiện tại với trạng thái trước khi chuyển để tránh xử lý trùng. Nếu giao thất bại, hệ thống hoàn kho. Nếu giao thành công, hệ thống ghi nhận thanh toán COD và tạo tác vụ xuất hóa đơn trong cùng giao dịch cập nhật trạng thái. Hóa đơn được xử lý sau khi commit.

- **Sales Data Aggregation** - Thay vì đối chiếu nhiều bảng Excel, nhân viên chọn kỳ báo cáo theo tháng, quý hoặc năm. [Module báo cáo](app/modules/reporting/services/statistics.py) chia khoảng thời gian đã chọn thành từng kỳ, lấy số liệu từ module đơn hàng và tổng hợp doanh thu, giá vốn, lợi nhuận. [Bảng xếp hạng sản phẩm bán chạy](app/modules/reporting/services/top_sellers.py) giúp cửa hàng xác định mặt hàng cần ưu tiên nhập thêm.

### 7.2. Xác thực, xử lý dữ liệu và tác vụ nền

- **Xác thực.** Tài khoản dùng mật khẩu lưu hash bcrypt. Tài khoản chỉ đăng nhập bằng Google có thể để trống trường hash.
- **Tiền và thời gian.** Hệ thống tính tiền bằng số nguyên VND hoặc `Decimal`, làm tròn theo `ROUND_HALF_UP`. Thời gian được lưu theo UTC và hiển thị theo `Asia/Ho_Chi_Minh`.
- **Vận chuyển và tác vụ nền.** Xem [trình giả lập vận chuyển](shipping_mock/) để thử các tình huống giao hàng và [sơ đồ trình tự](docs/sequence/) để theo dõi các bước xử lý tự động.

<a id="structure"></a>
## 8. Cấu trúc thư mục

```text
app/
├── main.py           # Khởi tạo ứng dụng, đăng ký router và tác vụ nền
├── modules/          # Các module nghiệp vụ và thông báo
├── security/         # Hạ tầng bảo mật
└── shared/           # Tiện ích và giao diện dùng chung
infra/                # Docker Compose và tập lệnh PostgreSQL
shipping_mock/        # Giả lập vận chuyển
specs/                # Yêu cầu, use case và mô hình dữ liệu
docs/sequence/        # Sơ đồ trình tự theo module
tests/                # Kiểm thử theo module
```

<a id="start"></a>
## 9. Chạy thử trên máy cá nhân

Cài Python 3.11 trở lên, Poetry và Docker có Compose. Mở PowerShell tại thư mục gốc dự án.

**Bước 1. Cài thư viện và tạo cấu hình local**

```powershell
poetry install --no-root --with test
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Mở `.env`, điền các giá trị cần thiết theo [cấu hình mẫu](.env.example) và đối chiếu thông tin kết nối với [Docker Compose](infra/docker-compose.yml). Giữ thông tin đăng nhập riêng trên máy.

**Bước 2. Khởi động PostgreSQL và Redis**

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
docker compose -f infra/docker-compose.yml ps
```

Đợi PostgreSQL khởi tạo xong. Dữ liệu mẫu được nạp khi khởi tạo cơ sở dữ liệu trống.

**Bước 3. Chạy ứng dụng**

```powershell
poetry run uvicorn app.main:app --reload
```

Mở [Storefront](http://127.0.0.1:8000/) và thử [kịch bản demo](#showcase).

<!-- TODO: Thêm đường dẫn đăng nhập Portal và hướng dẫn cấp tài khoản demo phù hợp với môi trường của bạn. -->

<a id="tests"></a>
## 10. Kiểm thử

Các bài kiểm thử được nhóm theo module. Tên dạng `test_ucXX_acN_...` giúp đối chiếu từng bài với tiêu chí chấp nhận trong [đặc tả use case](specs/use-cases/README.md).

```powershell
# Chạy riêng nhóm đặt hàng
poetry run pytest tests/ordering

# Chạy toàn bộ bộ kiểm thử
poetry run pytest
```

<!-- TODO: Bổ sung điều kiện chạy kiểm thử trình duyệt và kết quả của lần chạy gần nhất. -->

<a id="docs"></a>
## 11. Tài liệu

| Nội dung | Nguồn |
|---|---|
| Yêu cầu kinh doanh | [Phạm vi giai đoạn 1](specs/business-requirements/BR-GIAIDOAN1.md) |
| Luồng nghiệp vụ và tiêu chí chấp nhận | [Danh sách use case](specs/use-cases/README.md) |
| Thực thể và quan hệ | [Entity diagram](specs/entity-model/entity_diagram_v2.md) |
| Luồng xử lý từng endpoint | [Sequence diagrams](docs/sequence/) |
| API khi chạy local | [Swagger UI](http://127.0.0.1:8000/docs) |

<a id="roadmap"></a>
## 12. Lộ trình

Phạm vi thanh toán theo [đặc tả](specs/use-cases/README.md) được chia thành hai giai đoạn.

- **Giai đoạn 1** — [Thanh toán khi nhận hàng (COD)](specs/use-cases/ordering/UC-19-place-order-cod.md).
- **Giai đoạn 2** — [Thanh toán VietQR](specs/use-cases/ordering/UC-20-place-order-qr.md), [đối soát qua SePay](specs/use-cases/payment/UC-25-confirm-bank-transfer.md) và [tự hủy đơn quá hạn](specs/use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md).

<!-- TODO: Ghi trạng thái triển khai thực tế và mốc phát hành nếu đã công bố. -->

<a id="authors"></a>
## 13. Tác giả

| Thành viên | Phần phụ trách | Liên hệ |
|---|---|---|
| [Họ tên] | [Vai trò và đóng góp chính] | [GitHub hoặc email công khai] |
