# Plan: Sửa 4 lỗi quan trọng từ review PR 15

> Trạng thái: **dev đã duyệt 28/11/2026** (chat): GD-1 và GD-2 theo đề xuất; GD-3 không gộp. Nhánh `feature/identity` (PR 15).

## Goal

Sửa 4 lỗi quan trọng mà review PR 15 tìm thấy. Sau khi sửa:

1. App khởi động được khi chưa cấu hình Redis/SMTP.
2. Kiểm tra cặp username/password SMTP chạy đúng.
3. Docker Compose khớp với `.env.example`.
4. Request tới file tĩnh không xác thực hoặc gia hạn phiên trong DB.

Không đổi hành vi của endpoint nào.

## Context đã đọc

- `app/config/settings.py`, `app/redis/engine.py`, `app/modules/notification/smtp.py`
- `app/security/session.py`, `app/main.py`
- `infra/docker-compose.yml`, `.env.example` (working tree của dev **đang có thay đổi chưa commit**: đã bỏ comment `REDIS_URL`, `SMTP_*` và `GOOGLE_*`)
- `docs/api_contract_identity_v1.md` (dòng 11 mô tả middleware)
- `tests/identity/conftest.py`
- Lịch sử commit: dev đổi tài khoản Postgres mặc định trong compose sang `sobie_admin` ở commit d8e55ad.

## Thay đổi

| # | File | Thay đổi |
|---|---|---|
| 1 | `app/config/settings.py` | Đặt `REDIS_URL`, `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_FROM` mặc định `""`. Đặt `SMTP_PASSWORD` thành `Field(default="", repr=False)` giống `GOOGLE_CLIENT_SECRET`. Kiểm tra cấu hình ở runtime vẫn giữ nguyên: `get_redis()` báo lỗi khi `REDIS_URL` rỗng, `_send_message()` báo lỗi khi thiếu `SMTP_HOST`/`SMTP_FROM`. |
| 2 | `app/modules/notification/smtp.py` | Đổi điều kiện thành `if bool(Config.SMTP_USERNAME) != bool(Config.SMTP_PASSWORD): raise RuntimeError(...)`. Kết quả: cả hai rỗng thì gửi không đăng nhập; cả hai có giá trị thì `login()`; chỉ có một trong hai thì báo lỗi. Giữ nguyên phần còn lại. |
| 3a | `infra/docker-compose.yml` | Đổi tên biến `REDDIS_PASSWORD` thành `REDIS_PASSWORD` (2 chỗ: `command` và `healthcheck`). Giữ nguyên giá trị mặc định. |
| 3b | `.env.example` | Sửa **trực tiếp trên bản working tree**, giữ các thay đổi chưa commit của dev. Đổi `DATABASE_URL` thành `postgresql+asyncpg://sobie_admin:sobie_admin@localhost:5432/sobieDB` theo GD-1. Đổi `REDIS_URL` thành `redis://:my_redis_password@localhost:6379/0` theo GD-2. Thêm một dòng comment ghi rằng hai giá trị này là mặc định của `infra/docker-compose.yml` cho môi trường local. |
| 4a | `app/security/session.py` | Thêm tham số `public_path_prefixes: tuple[str, ...] = ()` cho `SessionMiddleware`. Trong `dispatch`, kiểm tra Origin như cũ trước. Nếu `path` bắt đầu bằng một prefix trong danh sách: gán `request.state.auth_portal = SessionPortal.STOREFRONT`, `request.state.auth_session = None` rồi `return await call_next(request)`, không gọi `authenticate_session`. Thêm comment ngắn ghi lý do. |
| 4b | `app/main.py` | Gọi `app.add_middleware(SessionMiddleware, api_prefix=API_PREFIX, public_path_prefixes=("/static/",))`. |
| 4c | `docs/api_contract_identity_v1.md` | Bổ sung một câu ở mục middleware: request tới `/static/` không xác thực và không gia hạn phiên. |

Không có endpoint nào đổi logic. Trang tĩnh không phải endpoint có sơ đồ sequence, nên không cần sửa `docs/sequence/`.

## Ràng buộc cho Codex

- Không dùng skill superpowers và gitnexus.
- Không commit, không push. Không chạy `docker compose up/down` và không động tới DB hay seed.
- Chỉ sửa các file trong bảng trên. Nếu buộc phải sửa file khác thì dừng lại và báo lý do.
- Giữ nguyên các thay đổi chưa commit của dev trong `.env.example`, `app/modules/catalog/*`, `app/static/css/storefront.css`, `app/shared/web/templates/_storefront/footer.html`, `docs/sequence/catalog/get-home.md` và `infra/postgres/seed.sql`. Không revert, không format lại.
- Không sửa test trong `tests/`. Các kiểm tra kỹ thuật đặt trong `.artifact/` theo AGENTS.md.
- Không đổi `pyproject.toml` hoặc `poetry.lock`.

## Kiểm chứng

Codex tạo `.artifact/pr15_fix_check.py` (chạy được bằng `poetry run python .artifact/pr15_fix_check.py`) để kiểm tra:

1. **Settings:** chạy subprocess với `cwd` là thư mục tạm không có `.env`, chỉ đặt `DATABASE_URL`, `SECRET_KEY`, `SHIPPING_FEE`, `SEPAY_API_KEY`. Import `app.config.settings` phải thành công. Gọi `app.redis.engine.get_redis()` phải ra `RuntimeError`.
2. **SMTP:** thay `SMTP`/`SMTP_SSL` bằng lớp giả và monkeypatch `Config`, kiểm 4 trường hợp:
   - username và password cùng rỗng: gửi, không `login`;
   - cả hai có giá trị: có `login`;
   - chỉ có username: `RuntimeError`;
   - chỉ có password: `RuntimeError`.
3. **Middleware:** dùng `TestClient(app)` và thay `app.state.identity.sessions.authenticate_session` bằng hàm đếm số lần gọi. Gửi cookie `storefront_session`:
   - `GET /static/css/storefront.css`: 200 và hàm được gọi 0 lần;
   - `GET /` với `Accept: text/html`: hàm được gọi 1 lần;
   - `POST /static/css/storefront.css` không có `Origin`: vẫn 403.
4. **Compose:** `docker compose -f infra/docker-compose.yml config` chạy không lỗi và không còn chuỗi `REDDIS`.
5. **Hồi quy:** nếu có `UC01_TEST_DATABASE_URL`, chạy `poetry run pytest -q -p no:cacheprovider tests`. Nếu không có, ghi rõ là chưa chạy.

Báo cáo gồm lệnh đã chạy, kết quả từng mục và `git diff --stat`.

## Câu hỏi mở [GD]

- **GD-1** Hướng đồng bộ tài khoản DB. Đề xuất: sửa `.env.example` theo compose (`sobie_admin`/`sobie_admin`/`sobieDB`), vì dev đã chủ động đổi compose ở d8e55ad. Phương án còn lại: đổi compose về `sobie`/`change-me`/`sobie`.
- **GD-2** Ghi mật khẩu Redis mặc định cho local (`my_redis_password`, giống compose) vào `REDIS_URL` mẫu. Phương án còn lại: để `REDIS_URL=redis://:<REDIS_PASSWORD>@localhost:6379/0` và cho dev tự điền.
- **GD-3** Lỗi nhỏ `SECRET_KEY=my_super_secret_key` trong `.env.example` **không** nằm trong plan này. Có muốn gộp vào không (để trống và bắt buộc phải có giá trị lúc khởi động)?

**Dev chốt 28/11/2026:** GD-1 sửa `.env.example` theo compose. GD-2 ghi mật khẩu Redis mặc định vào `REDIS_URL` mẫu. GD-3 không làm trong plan này; dev xử lý cùng phần SePay.

## Kết quả

Ngày 28/11/2026, Codex đã thực thi đủ 7 thay đổi (1, 2, 3a, 3b, 4a, 4b, 4c). Claude đã đối chiếu diff và chạy lại `.artifact/pr15_fix_check.py`: 3/3 kiểm tra đạt (Settings, SMTP, middleware). `docker compose config` hợp lệ và không còn `REDDIS`. Các thay đổi chưa commit của dev trong catalog, CSS, footer, seed và sequence catalog không bị động tới.

Chưa xác minh:

- Hồi quy (cập nhật 28/11/2026): đã tạo database `uc01test` trên Postgres Docker, nạp `init.sql` và `seed.sql` (bản working tree). Lệnh `poetry run python -m pytest -q -p no:cacheprovider tests` cho kết quả **108 đạt, 1 bỏ qua**. Ca bỏ qua là UC-06 AC-9, vì chưa đặt `UC06_BOOTSTRAP_DATABASE_URL`. Sau đó đã tạo thêm database `uc01bootstrap`, chỉ nạp `init.sql`, rồi chạy lại `tests/identity/test_uc06_create_account.py`: **14/14 đạt, gồm cả AC-9**. Toàn suite có 109/109 ca đạt. `sobieDB` không bị động tới.
- Mục 4: request `/static/` không gia hạn phiên. **Dev chốt 28/11/2026:** giữ thay đổi và không sửa BR-GIAIDOAN1 hay UC-02, vì tải file tĩnh luôn đi kèm một trang HTML, mà trang đó vẫn gia hạn phiên.
- Contract tổng trên Drive vẫn nhắc `csrf_token`, trong khi contract Identity đã chuyển sang kiểm tra `Origin`. Lệch này có từ trước plan.
