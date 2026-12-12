# Plan con — Giai đoạn 5: session factory qua DI; catalog và identity sang hàm cấp module

Ngày 12/12/2026. Trạng thái: **dev đã duyệt 12/12/2026** ("Duyệt, gọi astra 6.3 light fastmode thực thi": GD-P1, P3, P4, P6 theo đề xuất; GD-P2 đã chốt; GD-P5: Codex `gpt-6.3-astra` effort `low`, service tier `priority`, chạy tuần tự 5.0 → 5a → 5b, Claude kiểm chứng).

Nền: `refactor/code_structure` @ `dc0e290` (giai đoạn 1–4 xong, script cấu trúc 0 vi phạm).

## Hiện trạng

### catalog
- `service.py` (1561 dòng): class `CatalogService(session_factory, repository)` với 39 method, kèm các hàm cấp module cho tồn kho (`get_stock`, `lock_stock`, `deduct_stock`, …) và tìm kiếm portal.
- `repository.py` (1128 dòng): class `CatalogRepository`, 68 method (đã đổi tên theo R-REPO).
- Phụ thuộc vào class:
  - `main.py` tạo `app.state.catalog = CatalogService(session_factory)`.
  - Router lấy qua `CatalogServiceDep` (`routers/_dependencies.py`).
  - `facade.py` tự tạo một instance qua `_get_catalog_service()`.
- Test: `tests/conftest.py` và 6 file test catalog, shopping gán `app.state._state["catalog"] = CatalogService(...)`. `tests/catalog/test_uc10_uc11_product_listing.py` có `FixtureRepository(CatalogRepository)` và `DiscountFixtureRepository` để tiêm dữ liệu giả.

### identity
- `service/`: 5 class (`AccountService`, `AdminAccountService`, `SessionService`, `GoogleAuthService`, `EmailRegistrationService`) và `build_identity_services(session_factory, send_email, redis | challenge_store, google_oidc, accounts, sessions)`.
- `repository/`: class `AccountRepository`, `SessionRepository`, `ChallengeStore`/`RedisChallengeStore`.
- Phụ thuộc vào class:
  - `main.py` tạo `app.state.identity`.
  - `routers/_web.py` và `facade.py` gọi qua `request.app.state.identity.<x>`.
- Test: `tests/conftest.py`, `tests/identity/conftest.py` dựng lại bằng `build_identity_services(...)` với kho OTP giả, OIDC giả, mail giả. 15 chỗ trong test của catalog, identity, ordering, reporting, shopping thay hàm bằng `monkeypatch.setattr(app.state.identity.sessions, "authenticate_session", ...)` hoặc `app.state.identity.account`.

## Job 5.0 — `session_factory` cất trong state, giao bằng `Depends` (làm TRƯỚC 5a, 5b)

### Hiện trạng: 3 cách lấy session song song
| Cách | Ở đâu |
|---|---|
| A. `request.app.state.shopping_session_factory` truyền xuống service | ordering (17), shopping (11), catalog `storefront_products`, `shopping/facade.py` — 32 chỗ trong 11 file |
| B. Dependency `_db` kiểu `get_db()` tự mở session | `promotion/routers/_portal.py`, `shipping/routers/internal_shipping.py` (16 hàm service nhận `db`) |
| C. Import thẳng `app.database.engine.session_factory` | `inventory/services/_database.py`, `reporting/services/dashboard.py`, `statistics.py`, `search/routers/portal_search.py`, `catalog/facade.py` |

### Mẫu chung sau job 5.0
- `main.py`: `app.state.session_factory = session_factory` (đổi tên từ `shopping_session_factory`). Job nền vẫn nhận `session_factory` trực tiếp từ `main.py`.
- File mới `app/database/dependencies.py`:
  ```python
  def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
      return request.app.state.session_factory

  SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]
  ```
- Router khai báo `session_factory: SessionFactoryDep` rồi truyền xuống service (cách A, đổi nguồn lấy). Dependency dùng chung như `shopping.facade.load_header_counts` cũng nhận `SessionFactoryDep`.
- Cách B: promotion và shipping bỏ `_db`. Router nhận `SessionFactoryDep`; service mở session bằng `async with session_factory() as db` như các module khác. Hàm nội bộ nhận `db` giữ nguyên.
- Cách C: inventory, reporting, search bỏ import `app.database.engine` trong module, nhận `session_factory` từ router. `catalog/facade.py` xử lý ở job 5a (bỏ `_get_catalog_service`).
- `SessionMiddleware` (`app/security`) không chạy trong DI: đọc `request.app.state.session_factory` và truyền vào `identity.facade.authenticate_session` (sửa ở job 5b; ở 5.0 chỉ đổi tên thuộc tính).
- **Luật mới** (ghi vào AGENTS.md §2 và thêm vào `check_structure.py` thành luật `SESSION`): trong `app/modules/**` không đọc `request.app.state` và không import `app.database.engine`; router lấy session factory qua `SessionFactoryDep`. Chỉ `app/main.py`, `app/database`, `app/security`, `app/error` được đọc `app.state`.

### Test
- `monkeypatch.setitem(app.state._state, "shopping_session_factory", x)` (9 file) → `monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: x)`.
- `assert_awaited_once_with(app.state.shopping_session_factory, ...)` (2 file) → `app.state.session_factory`.
- `tests/inventory/conftest.py` patch `database.session_factory`, `tests/reporting/conftest.py`: đổi sang `dependency_overrides`.
- Không đổi assert ngoài tên thuộc tính trên.

### Kiểm chứng 5.0
- `check_structure.py` (thêm luật `SESSION`) 0 vi phạm; `git grep shopping_session_factory` rỗng.
- Test các module có file đổi (ordering, shopping, catalog, promotion, shipping, inventory, reporting với `uc37_test`, search, identity).
- Mở app dev: trang storefront và portal chính đều 200.

## Thiết kế (job 5a catalog, 5b identity)

### Nguyên tắc chung (theo khuôn ordering)
- Service và repository chỉ dùng **hàm cấp module**. Không còn class, không còn `app.state.catalog` / `app.state.identity`.
- `session_factory` truyền tường minh từ router qua `SessionFactoryDep` (job 5.0).
- Phụ thuộc hạ tầng lấy bằng hàm cấp module, không tiêm qua constructor:
  - Redis: `app.redis.engine.get_redis()`.
  - Gửi mail: `app.modules.notification.facade.send_email`.
  - Google OIDC: `identity/google_oidc.get_google_oidc()`.
- Test thay thế bằng `monkeypatch.setattr(<module>, "<tên>", ...)` trên đúng module service hoặc repository (GD-P1).
- Facade giữ nguyên tên và chữ ký hàm public. Riêng `identity.facade.authenticate_session` và `load_account_summary` sẽ gọi service qua tham chiếu module thay vì `request.app.state.identity`.

### catalog — `services/` theo nhóm UC (GD-C)
| File | Nội dung |
|---|---|
| `services/home.py` | UC-09 trang chủ (`get_home_page`, thẻ sản phẩm, banner) |
| `services/browse.py` | UC-10, UC-11: điều hướng, tìm kiếm, lọc, sắp xếp, phân trang |
| `services/product_detail.py` | UC-12 chi tiết sản phẩm, bảng size |
| `services/info_pages.py` | UC-13 trang thông tin (chỉ trả dữ liệu, không trả tên template) |
| `services/products.py` | UC-14, UC-15, UC-16: sản phẩm portal, biến thể, giá theo size, bộ ảnh |
| `services/taxonomy.py` | UC-17 danh mục, bộ sưu tập, thứ tự trang chủ, banner |
| `services/stock.py` | tồn kho và giá vốn cho inventory, ordering (`get_stock`, `lock_stock`, …) |
| `services/lookups.py` | tra cứu cho module khác qua facade (biến thể giỏ, sản phẩm yêu thích, ảnh đại diện, quick add, biến thể tồn kho, tìm sản phẩm portal) |
| `services/_common.py` | hàm phụ dùng chung (`_fold_accents`, `_card_price`, …) |

`repository/` chia theo nhóm bảng: `products.py` (product, gallery), `variants.py` (variant, tồn kho, giá), `taxonomy.py` (category, collection, product_collection), `storefront.py` (truy vấn đọc tổng hợp cho trang chủ và listing). Tên hàm R-REPO giữ nguyên như hiện có.

### identity — `services/` (đổi tên gói `service/` thành `services/` theo khuôn)
| File | Nội dung |
|---|---|
| `services/sessions.py` | đăng nhập, đăng xuất, xác thực phiên (từ `SessionService`) |
| `services/registration.py` | UC-01 đăng ký email OTP (từ `EmailRegistrationService` + `_otp_flow`) |
| `services/google.py` | đăng ký và đăng nhập Google (từ `GoogleAuthService`) |
| `services/accounts.py` | hồ sơ, mật khẩu, tài khoản portal (từ `AccountService` + hàm cấp module hiện có) |
| `services/admin.py` | quản lý tài khoản, khóa/mở, tìm kiếm (từ `AdminAccountService`) |
| `services/_rules.py` | giữ nguyên |

`repository/accounts.py`, `repository/sessions.py`, `repository/challenges.py`: hàm cấp module. Kho OTP Redis lấy client bằng `get_redis()`.

### Test (không đổi assert, không đổi tên test)
- `tests/conftest.py`, `tests/identity/conftest.py`: thay `build_identity_services(...)` và `app.state._state["catalog"] = CatalogService(...)` bằng monkeypatch các hàm hoặc biến cấp module tương ứng (session factory test, kho OTP giả, OIDC giả, mail giả).
- 15 chỗ `app.state.identity.<x>` và các chỗ `app.state.catalog` trong test của 6 module: đổi đích monkeypatch sang module service mới.
- `FixtureRepository(CatalogRepository)`: viết lại thành monkeypatch các hàm của `catalog.repository.*` với cùng dữ liệu giả.

### Thứ tự và người thực thi
1. **Job 5.0 — SessionFactoryDep**, rồi **job 5a — catalog**, rồi **job 5b — identity**. Chạy tuần tự vì cả ba đều sửa router và `tests/conftest.py` của nhiều module.
2. Sau mỗi job, Claude kiểm chứng:
   - script cấu trúc;
   - `import app.main`;
   - test các module có file đổi (gồm reporting với DB `uc37_test`);
   - soát assert;
   - mở app các trang của module.

   Đạt thì commit.

## Ràng buộc
- Không đổi hành vi, URL, `name=`, thông báo lỗi, transaction, thứ tự khóa. Không động DB, `infra/`, `.env`, dependency.
- Không commit hay push khi dev chưa yêu cầu (ngoài commit cục bộ từng job trên `refactor/code_structure` như các giai đoạn trước).
- Không dùng skill superpowers và gitnexus.

## Kiểm chứng và điều kiện đạt
- `check_structure.py` 0 vi phạm. Thêm luật mới vào script: `services/` và `repository/` không có `class` ngoài exception, dataclass và model dữ liệu (GD-P4).
- Không còn `app.state.catalog`, `app.state.identity`, `build_identity_services`, `CatalogService`, `CatalogRepository` trong `app/` và `tests/`.
- Test các module liên quan không có lỗi mới so với baseline (8 lỗi baseline: 6 UC-03, 2 UC-14 AC-35; 1 fail UC-18 AC-21).

## Câu hỏi mở `[GD]` (đã chốt 12/12/2026)
- **GD-P1** `[GD]`: Cách thay phụ thuộc trong test: monkeypatch hàm hoặc biến cấp module (ví dụ `monkeypatch.setattr(identity_sessions, "authenticate_session", ...)`, `monkeypatch.setattr(challenges, "get_redis", lambda: fake)`) thay cho tiêm qua constructor. Đề xuất: đồng ý, giống cách ordering và shopping đang làm.
- ~~GD-P2~~ **Đã chốt 12/12/2026:** bỏ hẳn `app.state.catalog` và `app.state.identity`; `session_factory` cất trong `app.state` (đổi tên từ `shopping_session_factory`), giao cho route bằng `SessionFactoryDep` — job 5.0.
- **GD-P3** `[GD]`: Chia `services/` của catalog và identity như hai bảng trên? Người thực thi được điều chỉnh tên file nếu code cho thấy cách chia hợp lý hơn, và phải ghi lại lý do.
- **GD-P4** `[GD]`: Thêm luật `CLASS` vào `check_structure.py` (cấm class nghiệp vụ trong `services/` và `repository/`)? Đề xuất: có.
- **GD-P5** `[GD]`: Người thực thi job 5.0, 5a, 5b: Codex `gpt-6.2-sol` effort high, sub-agent Claude, hay Claude làm trực tiếp? Đề xuất: Codex chạy tuần tự (theo cách bạn chọn ở giai đoạn 3), Claude kiểm chứng.

- **GD-P6** `[GD]`: Thêm luật `SESSION` vào `check_structure.py` và AGENTS.md như mục job 5.0? Đề xuất: có.

## Kết quả

Thực thi 12–13/12/2026 bằng Codex `gpt-6.3-astra` effort `low`, tier `priority`, tuần tự; Claude kiểm chứng ngoài sandbox sau mỗi job.

| Job | Nội dung | Commit |
|---|---|---|
| — | Luật SESSION, CLASS vào `check_structure.py` và AGENTS.md | `5a5d5c1` |
| 5.0 | `app.state.session_factory` + `SessionFactoryDep`; gom 3 cách lấy session; `EmailService` thành hàm | `c4239f9` |
| 5a | catalog: `services/` 8 file theo UC, `repository/` theo nhóm bảng, bỏ `app.state.catalog` | `b0a83e5` |
| 5b | identity: `services/` 5 file, `repository/` hàm cấp module, bỏ `app.state.identity` và `build_identity_services` | xem `git log` |

- `check_structure.py` toàn dự án 0 vi phạm, kể cả SESSION và CLASS.
- Sau mỗi job: test ordering, shopping, promotion, shipping, inventory, reporting (DB `uc37_test`), search, catalog, identity: 630 passed, 3 skipped, chỉ còn lỗi baseline (1 fail UC-18 AC-21, 2 error UC-14 AC-35, 6 error UC-03 môi trường).
- App dev: trang catalog, identity (đăng nhập, đăng xuất hai cổng), portal đều 200, log không lỗi.
- Claude sửa thêm: khôi phục 3 file `docs/plans/` mà Codex sửa câu chữ để `git grep` rỗng (job 5.0); sửa 2 docstring tiếng Việt hỏng mã hóa (job 5a).
- `[GD]` từ Codex: thêm `default_session()` trong `app/database/dependencies.py` cho nhánh facade quick add khi không có `db`; `repository/_queries.py` chứa biểu thức SQL dùng chung; facade identity nhận thêm tham số session factory (middleware truyền vào); hàm phân trang nội bộ identity đổi tên `search_accounts_page`.
