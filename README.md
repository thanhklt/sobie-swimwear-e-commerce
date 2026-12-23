# Sobie · Thương mại điện tử đồ bơi - V1

<p align="center">
  <a href="README.md">Tiếng Việt</a> | <a href="README.en.md">English</a> | <a href="README.jp.md">日本語</a>
</p>

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![HTMX](https://img.shields.io/badge/HTMX-3366CC)
![Jinja](https://img.shields.io/badge/Jinja-B41717)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Redis](https://img.shields.io/badge/Redis-DC382D)

Sobie kết nối website bán đồ bơi với cổng vận hành cửa hàng. Khách chọn mẫu, kích cỡ và đặt hàng trên **Storefront**. Nhân viên theo dõi đơn, quản lý tồn kho và xử lý giao hàng trên **Portal**.

[Xem giao diện](#showcase) · [Chạy thử](#start) · [Kiến trúc](#architecture) · [Tài liệu](#docs)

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

**Sobie** là thương hiệu chuyên kinh doanh đồ bơi và phụ kiện đi biển. Website kết nối hoạt động bán hàng trực tuyến với một kho hàng. Mỗi đơn khách đặt trên Storefront cập nhật số lượng còn bán theo từng size và xuất hiện trên Portal để nhân viên tiếp nhận.

<a id="showcase"></a>
## 2. Giao diện

### Storefront · Trang chủ

[![Trang chủ Sobie với thanh tìm kiếm, danh mục và nút Khám phá sản phẩm](images/storefront.png)](images/storefront.png)

### Portal · Tổng quan bán hàng

[![Bảng tổng quan của nhân viên với doanh thu, lợi nhuận gộp, trạng thái đơn và sản phẩm bán chạy trên dữ liệu mẫu](images/portal.png)](images/portal.png)

### Portal · Thống kê

[![Tab Thống kê của nhân viên với bảng thu chi, biểu đồ so sánh lợi nhuận theo năm và doanh thu sản phẩm theo quý](images/portal-statistics.png)](images/portal-statistics.png)

<a id="features"></a>
## 3. Chức năng theo vai trò

Sơ đồ phân rã chức năng (BFD) chia website thành **8 nhóm chức năng**. Mỗi cột mô tả một nhóm nghiệp vụ và các thao tác thuộc nhóm đó.

[![Sơ đồ BFD của Sobie với tám nhóm chức năng từ quản lý tài khoản đến báo cáo và tìm kiếm](images/sobie_bfd.webp)](images/sobie_bfd.webp)

- **Khách vãng lai** duyệt danh mục, xem bộ sưu tập, tìm và lọc sản phẩm. Khi khách đăng nhập, hệ thống đồng bộ giỏ hàng với tài khoản.
- **Khách hàng** quản lý hồ sơ và danh sách yêu thích, chọn size, áp dụng voucher, đặt đơn COD và theo dõi đơn đến khi nhận hàng.
- **Nhân viên** quản lý sản phẩm, nhà cung cấp, phiếu nhập và khuyến mãi. Trên Portal, nhân viên tìm và xác nhận đơn, bàn giao cho vận chuyển, theo dõi doanh thu và xuất báo cáo Excel.
- **Admin** quản lý tài khoản, tạo tài khoản theo vai trò và chuyển đổi quyền giữa nhân viên và Admin.

**Trình giả lập vận chuyển** mô phỏng việc lấy hàng và cập nhật kết quả giao. Khi giao thành công, hệ thống tạo tác vụ xuất hóa đơn. Nếu giao thất bại, hệ thống hoàn lại số lượng theo từng size.

<a id="stack"></a>
## 4. Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Ứng dụng web | Python 3.11+, FastAPI, Jinja2, Pydantic Settings |
| Truy cập dữ liệu | SQLModel, SQLAlchemy AsyncIO, asyncpg |
| Lưu trữ | PostgreSQL, Redis |
| Xuất hóa đơn và báo cáo | fpdf2, openpyxl |
| Môi trường phát triển | Poetry, Docker Compose |
| Kiểm thử | pytest, Playwright |

<a id="architecture"></a>
## 5. Kiến trúc hệ thống

### 5.1. Kiến trúc tổng thể

Sobie dùng kiến trúc **Modular Monolith**. Storefront và Portal cùng chạy trên một ứng dụng FastAPI, dùng chung PostgreSQL và Redis. Các module gọi nhau qua hàm Python bên trong ứng dụng. Trình giả lập vận chuyển chạy ở tiến trình riêng và trao đổi với Sobie qua HTTP.

```mermaid
flowchart TB
    Customer["Khách truy cập và khách hàng"] --> Store
    Staff["Nhân viên và Admin"] --> Portal
    subgraph Sobie["Sobie · FastAPI"]
        Store["Storefront"] --> Routes
        Portal["Portal"] --> Routes
        Routes["Router và kiểm tra quyền truy cập"] --> Services
        Webhook["Webhook giao nhận"] --> Services
        Jobs["Tác vụ nền"] --> Services
        Services["Service của từng module"] --> Repos["Repository của từng module"]
    end
    Repos --> PG[("PostgreSQL")]
    Repos --> Redis[("Redis")]
    Services -->|Cache| Redis
    Services -->|Đăng nhập| Google["Google OIDC"]
    Services -->|Gửi OTP| Mail["Máy chủ SMTP"]
    Services -->|Lưu ảnh sản phẩm| R2["Cloudflare R2"]
    Services -->|Bàn giao đơn| Carrier["Trình giả lập vận chuyển"]
    Carrier -->|Cập nhật giao nhận| Webhook
```

- **Giao diện và phân quyền** - FastAPI trả trang HTML qua Jinja2 và cung cấp các endpoint JSON. Storefront phục vụ khách mua hàng. Portal kiểm tra vai trò nhân viên hoặc Admin trước khi cho phép truy cập chức năng nội bộ.
- **Dữ liệu** - PostgreSQL lưu tài khoản, sản phẩm, tồn kho, đơn hàng và các giao dịch nghiệp vụ. Redis lưu dữ liệu xác minh đăng ký có thời hạn, bộ nhớ đệm của catalog và bảng xếp hạng sản phẩm bán chạy.
- **Tác vụ nền** - [Vòng đời ứng dụng](app/main.py) khởi động tác vụ xử lý hóa đơn đang chờ và tác vụ cập nhật sản phẩm bán chạy khi bật `TOP_SELLERS_JOB_ENABLED`. Các tác vụ này chạy trong tiến trình FastAPI.

### 5.2. Ranh giới và phối hợp giữa các module

[Điểm khởi tạo ứng dụng](app/main.py) đăng ký router của 9 module. Mỗi module tự quản lý việc truy cập dữ liệu của mình. Khi cần dữ liệu hoặc thao tác thuộc module khác, service gọi các hàm mà module đó công bố qua `facade.py`.

Sơ đồ dưới đây thể hiện các lời gọi chính. Mũi tên đi từ module gọi đến module cung cấp chức năng.

```mermaid
flowchart LR
    identity -->|Gửi OTP| notification
    identity -->|Khởi tạo giỏ hàng| shopping
    search --> identity
    search --> catalog
    search --> ordering
    reporting -->|Số liệu bán hàng| ordering
    reporting -->|Thông tin sản phẩm| catalog
    ordering -->|Đọc và cập nhật giỏ| shopping
    ordering -->|Xác nhận ưu đãi| promotion
    ordering -->|Khóa và trừ tồn| catalog
    ordering -->|Yêu cầu hoàn tồn| inventory
    inventory -->|Cập nhật tồn theo size| catalog
    ordering -->|Bàn giao đơn| shipping
    shipping -->|Kết quả giao hàng| ordering
```

Hai module còn lại trong [mã nguồn](app/modules/) có vai trò riêng. [notification](app/modules/notification/facade.py) cung cấp chức năng gửi email nội bộ. [payment](app/modules/payment/router.py) mới có khung router và chưa được đăng ký trong FastAPI. Luồng COD hiện do `ordering` xử lý.

### 5.3. Kiến trúc luồng đặt hàng

Khi [đặt hàng](app/modules/ordering/services/checkout.py), `ordering` gọi `shopping` để đọc giỏ, `catalog` để khóa và trừ tồn theo size, `promotion` để xác nhận ưu đãi. Các module dùng chung một phiên cơ sở dữ liệu trong giao dịch đặt hàng.

```mermaid
flowchart TD
    Store[Storefront] --> Route
    subgraph Ordering
        Route[Router] --> Checkout[Service đặt hàng]
        Checkout --> Orders[Repository đơn hàng]
    end
    subgraph Catalog
        Facade[Facade catalog] --> Stock[Service tồn kho]
        Stock --> Items[Repository biến thể]
    end
    Checkout --> Cart[Facade shopping]
    Checkout --> Facade
    Checkout --> Promo[Facade promotion]
    Orders --> DB[(PostgreSQL)]
    Items --> DB
```

Router nhận và kiểm tra đầu vào. Service điều phối nghiệp vụ và quản lý giao dịch. Repository đọc, ghi dữ liệu trong phạm vi module sở hữu bảng.

<a id="data"></a>
## 6. Thiết kế dữ liệu

[![Mô hình dữ liệu Sobie](images/data_model.png)](images/data_model.png)

<a id="engineering"></a>
## 7. Điểm kỹ thuật

### 7.1. Xác thực và phân quyền

Sobie sử dụng **Session Authentication (xác thực dựa trên phiên)** cho cả Storefront và Portal. Sau khi đăng nhập thành công, máy chủ tạo phiên và gửi mã phiên cho trình duyệt qua cookie. Trong các yêu cầu tiếp theo, máy chủ dùng mã này để xác định người dùng trước khi kiểm tra quyền truy cập.

- **Xác thực tài khoản** - Khách hàng có thể đăng ký bằng email với mã OTP hoặc đăng nhập qua Google. Với tài khoản dùng mật khẩu, [module identity](app/modules/identity/repository/accounts.py) dùng `pgcrypto` của PostgreSQL để tạo và kiểm tra hash bcrypt với cost 10.
- **Quản lý phiên** - Storefront và Portal dùng hai cookie riêng, `storefront_session` và `portal_session`. Với mỗi yêu cầu có cookie, [dịch vụ xác thực](app/modules/identity/services/sessions.py) kiểm tra phiên trên máy chủ và gia hạn nếu phiên còn hiệu lực.
- **Phân quyền theo vai trò (RBAC)** - Các route khai báo vai trò được phép truy cập qua [`require_roles()`](app/security/session.py). Ví dụ, trên [Portal](app/modules/identity/routers/portal_accounts.py), chỉ Admin được tạo tài khoản và đổi vai trò. Nhân viên đã đăng nhập vẫn bị từ chối nếu truy cập trực tiếp các route này.

### 7.2. Concurrency Control

- **Pessimistic Locking** - Khi hai khách cùng đặt sản phẩm cuối cùng của một size, hệ thống khóa dữ liệu bằng `FOR UPDATE` trước khi kiểm tra tồn kho. Giao dịch thứ hai phải chờ giao dịch đầu tiên nhả khóa rồi mới kiểm tra số lượng còn lại.

  Việc kiểm tra tồn, ghi nhận lượt ưu đãi, trừ kho và tạo đơn diễn ra trong **cùng một giao dịch**. Nếu một bước thất bại, hệ thống hoàn tác toàn bộ thay đổi. Khi khách [hủy đơn](app/modules/ordering/services/cancellation.py), hệ thống hoàn tồn trong giao dịch xử lý hủy.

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

### 7.3. Cache với Redis

Storefront đọc bốn nhóm dữ liệu từ Redis. Sơ đồ thể hiện tên khóa, thời gian lưu tối đa (TTL) và nội dung của từng nhóm.

```mermaid
flowchart LR
    R[("Redis")] --> P["catalog:products"]
    R --> T["catalog:taxa"]
    R --> V["catalog:home_vouchers"]
    R --> S["reporting:top_sellers:week"]
    P -->|60 phút| PD["Tên, ảnh, khoảng giá và mức giảm<br/>Các size và tình trạng còn hàng"]
    T -->|60 phút| TD["Danh mục, bộ sưu tập, giới tính,<br/>kích cỡ và menu điều hướng"]
    V -->|Tối đa 60 phút| VD["Mã voucher, phần trăm giảm<br/>và giá trị đơn tối thiểu"]
    S -->|30 phút| SD["Top 15 sản phẩm trong 7 ngày gần nhất<br/>Mã sản phẩm và số lượng giao thành công"]
```

- **Dữ liệu Storefront** - Khi cache trống hoặc Redis không phản hồi, [module catalog](app/modules/catalog/cache.py) lấy dữ liệu từ PostgreSQL. Riêng [voucher trang chủ](app/modules/catalog/services/home.py), hệ thống rút ngắn TTL nếu có mốc thay đổi hiệu lực trong vòng 60 phút tới.
- **Cập nhật sau khi đặt hàng** - [Checkout](app/modules/ordering/services/checkout.py) kiểm tra tồn và ưu đãi trực tiếp trong giao dịch. Sau khi commit, hệ thống xóa cache danh sách sản phẩm nếu một size hết hàng hoặc đơn dùng ngân sách chiến dịch. Cache voucher trang chủ được xóa khi voucher hết lượt hoặc chiến dịch hết ngân sách.
- **Sản phẩm bán chạy** - Khi bật `TOP_SELLERS_JOB_ENABLED`, [tác vụ nền](app/modules/reporting/jobs.py) tính lại bảng xếp hạng, ghi vào Redis với thời hạn 30 phút rồi chờ 10 phút trước lần cập nhật tiếp theo. Nếu cache trống, sai định dạng hoặc Redis gặp lỗi, [dịch vụ báo cáo](app/modules/reporting/services/top_sellers.py) tính trực tiếp từ dữ liệu bán hàng.

Ngoài bốn khóa cache trên, [module identity](app/modules/identity/repository/challenges.py) còn dùng Redis để lưu trạng thái đăng ký, giới hạn tần suất gửi OTP và đếm lượt đăng nhập bằng mật khẩu theo IP.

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

Để thử luồng giao nhận, xem [hướng dẫn chạy Shipping Simulator](README.md#chạy-shipping-simulator-uc-36). Ứng dụng và trình giả lập dùng chung `SHIPPING_MOCK_TOKEN` trong `.env`.

<a id="tests"></a>
## 10. Kiểm thử

Các bài kiểm thử được nhóm theo module. Tên dạng `test_ucXX_acN_...` giúp đối chiếu từng bài với tiêu chí chấp nhận trong [đặc tả use case](specs/use-cases/README.md).

```powershell
# Chạy riêng nhóm đặt hàng
poetry run pytest tests/ordering

# Chạy toàn bộ bộ kiểm thử
poetry run pytest
```

Nếu máy chưa có trình duyệt Chromium cho Playwright, chạy `poetry run playwright install chromium` trước khi chạy các bài kiểm thử giao diện.

<a id="docs"></a>
## 11. Tài liệu

| Nội dung | Nguồn |
|---|---|
| Yêu cầu kinh doanh | [Phạm vi giai đoạn 1](specs/business-requirements/BR-GIAIDOAN1.md) |
| Luồng nghiệp vụ và tiêu chí chấp nhận | [Danh sách use case](specs/use-cases/README.md) |
| Thực thể và quan hệ | [Entity diagram](specs/entity-model/entity_diagram_v2.md) |
| Mô hình và dữ liệu mẫu | [DBML](specs/entity-model/data_model_v2.dbml) · [Khởi tạo PostgreSQL](infra/postgres/init.sql) · [Dữ liệu mẫu](infra/postgres/seed.sql) |

<a id="roadmap"></a>
## 12. Lộ trình

Phạm vi thanh toán theo [đặc tả](specs/use-cases/README.md) được chia thành hai giai đoạn.

- **Giai đoạn 1** — [Thanh toán khi nhận hàng (COD)](specs/use-cases/ordering/UC-19-place-order-cod.md).
- **Giai đoạn 2** — [Thanh toán VietQR](specs/use-cases/ordering/UC-20-place-order-qr.md), [đối soát qua SePay](specs/use-cases/payment/UC-25-confirm-bank-transfer.md) và [tự hủy đơn quá hạn](specs/use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md).

Theo [cấu hình mặc định](app/config/settings.py), `QR_PAYMENT_ENABLED=False`. Trang thanh toán hiển thị lựa chọn QR ở trạng thái vô hiệu hóa và chỉ cho đặt đơn COD.
